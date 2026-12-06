# Scripts: B70 eGPU bring-up, power saving, card picking

These are English translations of the scripts that run our two B70 eGPUs every day.
The logic and timings are unchanged; names, messages and comments were translated and
host-specific values (PCI IDs of our enclosures, plug addresses, paths) became variables.

| Script | Runs where | What it does |
|---|---|---|
| [b70-egpu-init.sh](b70-egpu-init.sh) | host, root | Authorizes the enclosure, makes sure the card has the full 32 GiB BAR2 and is bound to `xe`, and repairs it if not (Resizable BAR register, branch remove/rescan, bridge window check). `--check` only reports. |
| [b70-power-sleeper.sh](b70-power-sleeper.sh) | host, root, one per card | Puts an idle card to sleep (remove from PCI, enclosure bridge, smart plug off) and wakes it on request. Refuses to touch a card that fell off the bus while `xe` is bound. |
| [b70-wake-and-pick.sh](b70-wake-and-pick.sh) | inside the llama-swap container, in front of `llama-server` | Picks a free card (awake first), wakes it through its sleeper, creates only that card's `/dev/dri` nodes, then `exec`s `llama-server`. So `--device SYCL0` is always the chosen card. |
| [systemd/](systemd/) | host | Example units: init after boot, one sleeper per card. |

## How the pieces talk

```
request -> llama-swap -> cmd: b70-wake-and-pick.sh llama-server ...
                               |  picks card, writes <run>/reserved
                               |  card asleep? touch <run>/wake, wait for <run>/state == on
                               v
                      b70-power-sleeper.sh (host)  plug on -> wait for xe -> b70-egpu-init.sh -> state on
                               |
            idle 600 s (no DRM user, no reservation) -> remove card + enclosure bridge -> plug off -> state off
```

The run directory of each sleeper (`RUN`, e.g. `/run/b70/primary`) is mounted into the
container (default mount points `/b70-run/primary` and `/b70-run/secondary`). The
container needs `CAP_MKNOD` and a device cgroup rule for DRM (`--device-cgroup-rule='c 226:* rmw'`)
because the wrapper creates the device nodes itself.

## Adapting them

* **Which card is "primary"**: the card whose PCI path contains a bridge with
  `B70_PRIMARY_BRIDGE` (default `0x1b21:0x2461`, the ASMedia ASM246x of a USB4 enclosure).
  With two identical enclosures you need another rule, e.g. the root port.
* **Enclosure types**: `B70_ENCLOSURE_BRIDGES` (PCI IDs of the enclosures' top bridges) and
  `B70_ENCLOSURE_NAMES` / `ENCLOSURE_PRIMARY` / `ENCLOSURE_SECONDARY` (Thunderbolt
  `vendor_name device_name`). Defaults cover an Intel Alpine Ridge TB3 enclosure (Razer
  Core X) and an ASMedia USB4 enclosure (Minisforum AG02).
* **Plug**: Tasmota HTTP API (`/cm?cmnd=Power%20On`). Another plug needs a different
  `plug()` / `plug_state()`.
* **Minimum off time**: a Razer Core X on a TB5 port did not come back after less than
  about a minute without power; `PAUSE_MIN_S=120` for it. The AG02 was fine with 10 s.
* **Kernel**: enough hotplug MMIO, e.g. `pci=realloc,hpmmioprefsize=48G`; see
  [../docs/hardware-egpu.md](../docs/hardware-egpu.md).

## Status of this copy

* `bash -n` and shellcheck (warnings only for unquoted PCI addresses), `b70-egpu-init.sh --check`
  on our host, and the sleeper in observe-only mode (no sleep threshold, plug only queried).
* Not run through full sleep/wake cycles in this translated form. The German originals have
  run daily since October 2026 (one card) and December 2026 (two cards).
* Monitoring is not included: we push every `ERROR` line of the sleeper log to Uptime Kuma
  with a small timer script.

Provided as is, MIT licensed. These scripts write to PCI config space and remove devices
from the bus; read them before you run them, and never cut power while `xe` is bound.
