# Operations: power saving, thermals, two cards, stability

## Power saving: switch the enclosure off when idle

An eGPU enclosure with a B70 draws **69 W at the wall** while idle with the driver
bound. D3cold is out of reach for a tunnelled hotplug device: there is no ACPI node,
and power comes from the enclosure's own supply. So we switch the enclosure off.

How it works:

1. llama-swap unloads the model after `ttl: 300` (5 minutes; 10 until 6 December).
2. A small "sleeper" service waits another 60 s without a loaded model
   (`SLEEP_AFTER_S=60`; it was 10 minutes), then
   **removes the card from PCI, then the enclosure's top bridge**, checks that both
   are gone, and switches a smart plug off: **0 W**.
3. A wrapper in front of `llama-server` (the `cmd` in llama-swap) wakes the card on
   request: plug on (at least 10 s after off), wait for `xe` to bind, rescan after
   15/35 s if needed, power-cycle after 30 s, give up after 60 s. After three failed
   attempts it stops trying and raises an alert.

Scripts: [../scripts/](../scripts/) (`b70-power-sleeper.sh`, `b70-wake-and-pick.sh`,
`b70-egpu-init.sh`, systemd units).

**Remove the enclosure bridge too.** After a power cut the AG02's PCI bridges stayed
registered in the kernel. On power-on the card read `0xffffffff` and `xe` failed
with "Running in SR-IOV VF mode … Failed to reset GuC state (-EPROTO)". A rescan did
not help; removing the enclosure bridge and rescanning its parent did.

**Never cut power while `xe` is bound.** Thunderbolt noticed, PCI did not: the kernel
kept the device including its 32 GB BAR, followed by drm warnings and "Runtime PM
usage count underflow".

Wake times, request to first answer, including model load:

| Setup | Card on `xe` | First answer |
|---|---:|---:|
| AG02 on a TB4 port | 5 s | 18 s |
| AG02 on a TB5 port | 4–6 s | 22–27 s |
| Core X (incl. automatic BAR repair) | 9 s | 48 s (incl. loading a 25 GB model) |

Switching between loaded models takes 20–48 s. Reading a full 256K context takes
about 8 minutes on Qwen3.8 27B and 3 minutes on Ornith 1.5 35B.

Pitfalls:

* A health check every 30 s kept the model loaded and defeated power saving. We
  replaced it with a passive status reporter and one wake probe per day.
* A smart plug on weak Wi-Fi (−83 dBm) stopped answering. The card could not be woken
  and the sleeper locked it after three attempts. Put the plug where the Wi-Fi is good,
  or use a wired one.

## Thermals and power

AG02 enclosure, 11 minutes of sustained mixed load:

| Sensor | Value |
|---|---|
| Package (die) | max 75 °C |
| **VRAM** | **92 °C** (limit 105 °C) |
| Board power (1-s means from `energy1`) | 242 W max, 234 W mean |
| Clock | 2,492 MHz |
| Throttling | 528 of 750 s, almost only reason `pl2` (power limit), never thermal |

Blowing the dust out of the fan changed nothing (within 1–2 K). In a Razer Core X,
30 minutes of dense-model load: 75 °C die, 88 °C VRAM, no thermal throttling.

* Watch `temp3` (VRAM), not only the package temperature.
* `xe` exposes `temp2` (package), `temp3` (VRAM), `fan1_input`, `energy1_input`. There
  is no `pwm`; the fan speed cannot be set under Linux.
* Power during model load: 272–297 W at the wall for card plus enclosure.

## Two cards behind one llama-swap

Two B70, one per enclosure, one endpoint, see
[examples/llama-swap-two-cards.yaml](../examples/llama-swap-two-cards.yaml).

* **Rejected first: two llama-swap instances with "peers".** Peer requests time out
  after 60 s by default (`peers.<id>.timeouts.responseHeader`), waking a card takes
  longer, and two instances cannot pick the free card.
* **Now: one llama-swap, router `matrix`**, rule "any two models" (`+card & +card`).
  The wake wrapper chooses the card when a server starts: a card is busy if a process
  has its DRM node open; free and awake before free and asleep. A card whose sleeper
  reports `error` is skipped as long as the other one is free. `B70_PREFER` in a model's
  `env:` asks for one card first.
* **Twins:** every model X exists as `X.1` and `X.2` (`unlisted`). A selector X with
  `strategy: spillover, spillover: 1` sends the next request to the second twin when
  the first is busy. That twin starts on the free card, so the same model can run on
  both cards at once.
* `globalConcurrencyLimit: 2`: a third concurrent request gets **HTTP 429** with
  `Retry-After: 1` right away instead of waiting silently.
* Selectors do not apply to `/upstream/<model>` paths; use the twin names there.

Measured: two different models in parallel cost nothing (40.7 tok/s alone, 40.0–40.6
in parallel). The same model on both cards ran at 45.0 / 44.9 tok/s with bit-identical
output.

**Router caveat:** stock llama-swap's matrix solver picks what to evict by definition
order, not by recency, and may evict a model that is *computing* (the new request then
waits for it to finish). We patched the router to prefer evicting an idle
model, and to share spillover counters between selectors that point at the same twins
(e.g. aliases): [../patches/llama-swap/](../patches/llama-swap/). As of llama-swap v279 the new `capacity` router and `fit` selector do not
consider running requests either.

**Client behaviour on 429** varies: OpenCode 2.3.0 retried 11 times over ~89 s,
OpenCode 1.19.5 gave up after ~5 s, another agent client after 3 tries in ~4 s.

## Stability: what went wrong

| Issue | What we do now |
|---|---|
| `docker kill` on a `llama-server` that was computing caused **two GPU engine resets** 34 ms later ("Engine memory CAT error"). 80–90 hard stops of idle servers never did. | SIGTERM to the server, wait up to 60 s, then end the clients. SIGKILL only on a server that no longer computes. Run containers with `--init`: as PID 1, `llama-server` ignores SIGTERM until its handler is installed after model load |
| After SIGTERM with a request open, `llama-server` stopped computing but exited only when the client disconnected (b12720). | Upstream `b13024` has shutdown fixes (#33404, #33481); not yet verified by us |
| A model that does not fit is **not rejected**: llama.cpp fills VRAM, puts the rest in host memory through the driver, says "loaded", and runs at ~1 % speed. `GGML_SYCL_USM_SYSTEM=0` and `GGML_SYCL_ENABLE_VMM=0` did not prevent it. | Check the buffer sum in the server log; keep it at or below ~31.1 GB (≥ 1.5 GiB free). The build option `GGML_SYCL_HOST_MEM_FALLBACK=OFF` would make it fail instead |
| Muse Q6 at 256K loaded (31.3 GB) and crashed on the first request ("Failed to allocate physical memory"). | Same rule: ≥ 1.5 GiB headroom |
| An NVMe SSD controller error, and 2 s later the card fell off the bus during a model switch. `llama-server` hung, `docker stop` failed, removing the dead card from PCI led to soft lockups and a host stall. Cause open. | The sleeper never removes a card whose config space reads `0xffff` |
| A card fell off the bus while idle. The wrapper kept picking it, and eleven starts in a row failed with HTTP 500 although the other card was free. After 38 minutes we recovered it by hand (remove the branch, power-cycle the enclosure). An earlier version of this page said that it came back by itself. | The wrapper skips a card in state `error`. The sleeper logs a warning for 45 minutes (`SELF_HEAL_S`) before it reports an error. Its message still says that a reboot is needed; the next row shows the way without one |
| Two more losses on 24 December, one per card. One happened just after loading a model: the USB4 link stayed up and everything below the enclosure's top bridge read `0xffffffff`. The other happened under load: the Thunderbolt link dropped and came back within a second, but the card stayed dead. | It came back **without a host reboot**: check that no process and no driver thread still holds the card, remove the branch from PCI, power-cycle the enclosure, run a short generation test, then release the card. Our script took 115 s including the test. A watcher service runs it for the second card; it has not yet had to act on a real failure by itself. If something still holds the card, do not remove it from PCI: that froze the host once. The removal hung in the driver of the card's HDMI audio (`snd_hda_intel`), which we have blacklisted since |
| Idle eGPU went to sleep and woke up again every few seconds (`pciehp: Timeout on hotplug command`, 24,666 log lines in one boot of the AMD host). On the Intel host a card was lost while idle in the same setting. | Runtime power management off for the whole path, see below. It does not explain every loss: both cards that fell off on 24 December had it disabled |
| A card hung while being removed ("MMIO unreliable"), the next wake hung in rescan ("PCODE initialization timed out"). | Manual recovery: remove branch and enclosure bridge, power-cycle |
| Over three days of measurement windows the engine-reset counter did not move. | Count real errors by pattern (`Engine reset`, `GT reset`, `GPU HANG`, `Fault response`, `CAT error`, `wedged`) from a journal cursor; ~30 harmless `xe` lines per wake ("failed to assign" for ROM/VF BARs) are normal |

### Runtime power management off, from the enclosure to the card

`pcieport` and `xe` set `power/control` back to `auto` when they bind, so the rule has to match `bind` as well as `add`:

```
ACTION=="add|bind", SUBSYSTEM=="pci", ATTR{vendor}=="0x8086", ATTR{device}=="0x5786|0xe2ff|0xe2f0|0xe2f1|0xe223", ATTR{power/control}="on"
ACTION=="add|bind", SUBSYSTEM=="pci", ATTR{vendor}=="0x1b21", ATTR{device}=="0x2461", ATTR{power/control}="on"
ACTION=="add", SUBSYSTEM=="thunderbolt", ATTR{device_name}=="TBT5|246x", ATTR{power/control}="on"
```

`8086:5786` is the bridge of the AG03, `1b21:2461` that of the AG02, the others are the switch on the card and
the card itself. These rules run on the Intel host. On the AMD host a script sets the same values; there the messages stopped
(20 in 30 s before, 0 in 60 s after).

## Measurement pitfalls

* Tool-use quality tests scatter a lot: GLM scored 8 to 16 of 19 between identical
  runs. Use at least four runs per arm, or a deterministic measure.
* Mean power of short runs underestimates load: the first minute is model loading at
  ~44 W.
* Thinking models: with `max_tokens` 40 you see no answer. Inkling at temperature 0
  wrote the first 200 tokens into `reasoning_content` and left `content` empty. Once we
  reported "same text" because both outputs were empty.
* After unbinding, `energy1_input` disappears with the device; measure at the wall.
* A stop routine passed eight dry runs against mock servers, but the real `llama-server`
  behaved differently with an open request. Test with the real program.
