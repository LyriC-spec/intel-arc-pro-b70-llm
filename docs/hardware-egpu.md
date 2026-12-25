# Hardware: the B70 as an eGPU

## The card

| Item | Value |
|---|---|
| Card | Intel Arc Pro B70, Battlemage, PCI ID `8086:e223` |
| Memory | 32 GB GDDR6, llama.cpp sees 32,656 MiB |
| Bandwidth | 608 GB/s (datasheet) |
| Clocks | 400 MHz idle floor, 2,800 MHz max |
| Power | `power1_cap` 230 W (PL2). 240 W could not be set; the driver caps at the firmware value |
| Other | internal PCIe switch, SR-IOV with 4 VFs, an HDMI audio function `8086:e2f7` |

Naming is confusing: `lspci` says "Battlemage G21", the Vulkan driver says
"BMG G31". For an ahead-of-time SYCL build, `GGML_SYCL_DEVICE_ARCH=bmg-g21`
works.

**Firmware:** GuC 70.40.2, shipped with an older distribution, was rejected by the
card (`-EPROTO`, probe -71). GuC 70.49.4 or newer is required. Current kernels
bring it.

## Full BAR or nothing

This was the main hardware lesson, and it cost days.

* **A full 32 GiB BAR2 is mandatory.** With a 256 MiB BAR the compute runtime prints
  "Resizable BAR not detected" and `sycl-ls` shows only the CPU. Neither Level Zero
  nor OpenCL see the card. With a 16 GB BAR, `xe` binds but Level Zero still
  rejects it. We found no switch in the runtime to bypass this check.
* The card asks for 32 GiB BAR2 **plus** BARs for its SR-IOV functions, and a 32 GiB
  BAR needs a **32 GiB-aligned** window.
* The message "Failed to resize BAR2 … Consider enabling 'Resizable BAR' support in
  your BIOS" also appears when only the window of the upstream bridge is too small.
  The kernel resizes the BAR when the driver loads. The BIOS switch is not required
  on hosts that lack it, but the window must fit.

What worked on Thunderbolt/USB4 hosts:

* Kernel parameters `pci=realloc,hpmmioprefsize=48G`. With `64G` the root port
  window was too small for two ports.
* On a host where two front USB4 ports share one controller, only **one** of them
  could get an aligned 32 GiB window. Two full-BAR cards could not both sit on the
  front ports. The second card went to a port on the CPU's own root port.
* One port got a 32 GB window from the BIOS that was not 32 GB-aligned: "failed to
  map registers", probe -5. Fixed without reboot by rewriting the bridge window
  with `setpci` while the port is empty, removing the port and rescanning. A boot
  service now does this.
* A card in a Thunderbolt 3 enclosure came up with a 256 MiB BAR after hotplug.
  Writing the card's Resizable BAR control register to 32 GB and rescanning the
  branch fixed it. [../scripts/b70-egpu-init.sh](../scripts/b70-egpu-init.sh) does this
  (and checks the bridge windows) after every boot and wake; `--check` only reports.
* If MMIO reads `0xffffffff` although `lspci` shows valid windows, compare the raw
  bridge registers (0x24–0x2c) with `setpci`. Once the kernel had recorded a window
  but never written it to the hardware.
* Thunderbolt security level "user": enclosures must be authorized after every boot
  (boltd or a udev rule).

## Enclosures and links

[40 vs 80 Gbit/s with two AG03 enclosures](../benchmarks/b70-usb4-40-vs-80/README.md) (23 December 2026). The table below describes the earlier setup.

| | Aoostar AG02 | Razer Core X |
|---|---|---|
| Controller | ASMedia ASM246x (USB4) | Intel Alpine Ridge (Thunderbolt 3) |
| PCIe inside | 16 GT/s x4 (Gen4) | Gen3 x4 behind TB3 |
| Host ↔ GPU, 1 GiB copy, pinned | 3.6–3.9 GB/s | not measured |
| Inference speed, same model, same time | 44.9 tok/s | 45.0 tok/s, bit-identical output |
| Correctable PCIe errors (BadDLLP) | none | hundreds per second under load |
| Wall power, card idle with driver | 69 W | 66 W |
| Quirk | – | needs ≥ 1 min without power, or the card does not come back |

### AG02 on an AMD USB4 host: PCIe x2 instead of x4

On our Ryzen mini PC (Minisforum UM790 Pro, Ryzen 9 7940HS, BIOS 1.09, kernel 7.0) the link between the
AG02's controller and the card trains at 16 GT/s **x2**. On the Intel host the same enclosure gets **x4**.
We swapped cards, enclosures and hosts on 24 December 2026 to find out why:

| Card | Enclosure | Host | Link inside the enclosure |
|---|---|---|---|
| Intel B70 | Aoostar AG03 | Intel (Core Ultra 9 285HX) | 16 GT/s x4 |
| ASRock B70 | Aoostar AG02 | AMD, first USB4 port | 16 GT/s **x2** |
| ASRock B70 | same AG02, same cable | Intel (Core Ultra 9 285HX) | 16 GT/s x4 |
| ASRock B70 | same AG02, same cable | AMD, second USB4 port | 16 GT/s **x2** |
| Intel B70 | same AG02 | AMD, both USB4 ports | 16 GT/s **x2** |

So it is neither the card nor the cable, and the enclosure can do x4. We only see x2 with the AG02 on the AMD
host. We did not try the AG03 there. The
USB4 link itself was 2 × 20 Gb/s in all AG02 cases, error counters stayed at 0. We do not know the cause.
Titles and search excerpts of forum threads mention x2 on AMD hosts with the AG02 and with newer adapters that
use the ASM2464PDX. We could not open those threads. Other excerpts warn that AG02 units stopped working after
flashing firmware made for other adapters, so we left the firmware alone.

We saw little effect on inference. Muse Glimmer 1.5, one run each: decode 54 tok/s on both hosts, prompt processing
of 13,358 tokens 1,303 tok/s (AG03, Intel host) against 1,165 tok/s (AG02 at x2, AMD host). Host,
enclosure and card differ here, so the gap is not the x2 link alone.

Read the width at the bridge above the card (`current_link_width` of the ASMedia `1b21:2461` device), not at
the card itself. The card always shows 2.5 GT/s x1 behind its internal switch.

**Do not check the BAR by the file size of `resource2`.** An ASRock card came up with a 256 MiB BAR that `xe`
resized to 32 GiB. `stat` on `resource2` still said 256 MiB, while `lspci -vv` and the third line of
`resource` were right. The Intel card did not show this.

### Speed

The earlier test found almost identical generation rates with the weights in VRAM.
This comparison does not quantify the cost relative to an internal PCIe slot.

The BadDLLP errors on the Core X are corrected link errors between the enclosure's
controller and the card. We saw the same pattern with two different cards on two
different hosts, so it is the enclosure. Output stayed bit-identical and speed
unchanged; we masked the reports with a udev rule.

`lspci` shows the tunnelled link as 2.5 GT/s x1 on the Core X. That figure says
nothing about throughput.

## Software stack

| Component | Version in our container |
|---|---|
| Base | Ubuntu 24.04 |
| oneAPI (build) | 2026.1.3 |
| Intel compute runtime (`libze-intel-gpu1`, `intel-opencl-icd`) | 26.35.39758 |
| IGC | 2.41.5 |
| Level Zero loader | 1.32.0 |
| Host kernel | 7.0 (Ubuntu), in-tree `xe` |

**Runtime versions matter.** Compute runtime 26.35 with IGC 2.41.5 against 26.27 with
IGC 2.38.5, same llama.cpp build, Ornith 1.5 35B: prompt processing at 128K depth
**+20 %**, at 64K +10 %, decode +1.5–2.3 %.

**So does the IGC used at build time.** Device kernels compiled ahead of time with
IGC 2.38.5 instead of 2.41.5 cost 1.3–3.2 % prefill. Build in the same image you run.

**Vulkan** (Mesa 26.2.3, September) was 1.2–1.5× behind SYCL at empty context and
4–10× behind at 64K–128K depth. We use SYCL only.

## Host notes

* With `pcie_aspm=off` Linux does not request PCIe control via `_OSC`, so there is
  no AER service and no AER messages at all. Read the raw AER registers with
  `setpci` if you need to count errors.
* The card's HDMI audio function logged "snd_hda_intel … Unknown capability 0" on
  every wake and a refcount WARNING on every removal. We blacklisted
  `snd_hda_intel` on the host; `xe` does not need it.
* With two cards, whichever binds first gets `card2/renderD130`. A container with
  fixed `--device` nodes may then compute on the wrong card. We pass
  `--device-cgroup-rule "c 226:* rw"` and create the nodes of the chosen card inside
  the container right before starting `llama-server`.
