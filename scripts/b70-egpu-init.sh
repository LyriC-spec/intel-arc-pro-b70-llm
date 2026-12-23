#!/usr/bin/env bash
# b70-egpu-init.sh - bring an Intel Arc Pro B70 (8086:e223) in a Thunderbolt/USB4 enclosure up with the full
# 32 GiB BAR2 and bound to xe, or report why it is not healthy.
#
# Why this exists
#   * Level Zero (SYCL) rejects the card unless BAR2 covers all 32 GiB of VRAM ("Resizable BAR not detected").
#     xe itself binds happily with a small BAR ("Small BAR device"), so "xe is bound" is not enough.
#   * On hotplug the kernel also reserves space for 7 SR-IOV VFs (~56 GiB), finds no room and hands out the
#     minimum. xe's later resize (resource2_resize) only widens the lowest bridge and fails with ENOSPC.
#     If the size is already set in the card's Resizable BAR control register when the branch is enumerated,
#     the kernel sizes all bridge windows top-down correctly.
#   * After power cycles, enclosure bridges can come back with COMMAND=0 / empty windows while the kernel still
#     believes its old values. MMIO then reads 0xffffffff and xe fails ("Failed to reset GuC state (-EPROTO)").
#     We also saw the kernel assign a bridge prefetch window without ever writing it to the hardware.
#
# What it does
#   1. authorize the enclosure in the Thunderbolt tree (if boltd has not done it)
#   2. find the card (primary = the e223 with $B70_PRIMARY_BRIDGE in its PCI path, secondary = any other e223)
#   3. healthy = xe bound, BAR2 >= 32 GiB, card answers (vendor 8086), memory decoding on, and every bridge
#      window on the path equals the hardware register and decodes
#   4. otherwise repair (up to two rounds): unbind xe, memory decoding off, write the BAR2 size into the
#      Resizable BAR control register, remove the enclosure branch, rescan its parent bridge, rewrite bridge
#      windows that differ from what the kernel assigned, drivers_probe
#   A card that does NOT answer while xe still holds it is never removed: on our host that froze the machine.
#   Report it and reboot instead.
#
# Requirements: kernel cmdline with enough hotplug MMIO, e.g. pci=realloc,hpmmioprefsize=48G (see docs/hardware-egpu.md);
#   setpci (pciutils); run as root.
# Usage: b70-egpu-init.sh [--check]     --check only reports, changes nothing
# Exit: 0 healthy, 1 not healthy / error
#
# Environment
#   B70_CARD=primary|secondary          which card (default primary)
#   B70_PRIMARY_BRIDGE=0x1b21:0x2461    vendor:device of a bridge that only the primary card's enclosure has
#                                       (default: ASMedia ASM246x of a USB4 enclosure). With two identical
#                                       enclosures use the root port the primary one hangs on, for us 0x8086:0x7ec4
#   B70_ENCLOSURE_BRIDGES="0x8086:0x15da 0x8086:0x5786 0x1b21:0x2461"  topmost bridge of each supported enclosure
#                                       (Intel Alpine Ridge: Razer Core X; Intel JHL9480: Aoostar AG03;
#                                       ASMedia ASM246x: Minisforum AG02)
#   B70_ENCLOSURE_NAMES="Razer:Core X|ASMedia:246x|Intel:TBT5"  Thunderbolt vendor_name:device_name to authorize
#   B70_BAR2_LOG2MB=15                  BAR2 size as log2(MiB); 15 = 32 GiB, 14 = 16 GiB
#   B70_AFTER_INIT=/path/to/hook        optional command run after a healthy primary card (e.g. link speed policy)
#
# Translated from the script we run in production (same logic); the --check mode is new for this copy.
set -euo pipefail
CHECK=0; [[ "${1:-}" == --check ]] && CHECK=1
BAR2_LOG2MB=${B70_BAR2_LOG2MB:-15}
CARD=${B70_CARD:-primary}
PRIMARY_BRIDGE=${B70_PRIMARY_BRIDGE:-0x1b21:0x2461}
ENCLOSURE_BRIDGES=${B70_ENCLOSURE_BRIDGES:-0x8086:0x15da 0x8086:0x5786 0x1b21:0x2461}
ENCLOSURE_NAMES=${B70_ENCLOSURE_NAMES:-Razer:Core X|ASMedia:246x|Intel:TBT5}
log(){ printf 'b70-egpu-init: %s\n' "$*"; }
vd(){ echo "$(cat /sys/bus/pci/devices/$1/vendor 2>/dev/null):$(cat /sys/bus/pci/devices/$1/device 2>/dev/null)"; }
primary_card() { local p d; for p in /sys/bus/pci/devices/*; do [[ "$(vd $(basename $p))" == 0x8086:0xe223 ]] || continue
    for d in $(readlink -f $p | tr '/' ' '); do [[ "$(vd $d)" == "$PRIMARY_BRIDGE" ]] && { basename $p; return 0; }; done; done; return 1; }
secondary_card() { local p b; b=$(primary_card || true); for p in /sys/bus/pci/devices/*; do
    [[ "$(vd $(basename $p))" == 0x8086:0xe223 && "$(basename $p)" != "$b" ]] && { basename $p; return 0; }; done; return 1; }
find_gpu(){ if [[ "$CARD" == secondary ]]; then secondary_card; else primary_card; fi; }
# BAR2 of the card at least 32 GiB (sysfs resource, line 3 = BAR2)
bar_full(){ local s e f; read -r s e f < <(sed -n 3p /sys/bus/pci/devices/$1/resource); (( e > s && e - s + 1 >= (1<<35) )); }
bar_text(){ local s e f; read -r s e f < <(sed -n 3p /sys/bus/pci/devices/$1/resource); (( e > s )) && echo "$(( (e - s + 1) >> 20 )) MiB" || echo "none"; }
# bridges on the path to the card; their prefetch window as the kernel holds it (sysfs resource, line 16),
# encoded as the register values at 0x24 0x28 0x2c
path_bridges(){ local d; for d in $(readlink -f /sys/bus/pci/devices/$1 | tr '/' ' '); do [[ "$d" != "$1" && -f /sys/bus/pci/devices/$d/resource ]] && echo $d; done; true; }
window_kernel(){ local s e f; read -r s e f < <(sed -n 16p /sys/bus/pci/devices/$1/resource); (( e > s )) || return 1
  printf "%08x %08x %08x" $(( ((((e >> 16) & 0xfff0) | 1) << 16) | (((s >> 16) & 0xfff0) | 1) )) $(( s >> 32 )) $(( e >> 32 )); }
window_hw(){ setpci -s $1 0x24.l 0x28.l 0x2c.l | paste -sd' '; }
answers(){ [[ "$(setpci -s $1 VENDOR_ID 2>/dev/null)" == 8086 ]]; }
driver(){ basename "$(readlink /sys/bus/pci/devices/$1/driver 2>/dev/null || echo none)"; }
# write bridge windows that differ from the kernel's view
align_windows(){ local d want have a b c; for d in $(path_bridges $1); do want=$(window_kernel $d) || continue; have=$(window_hw $d)
    [[ "$have" == "$want" ]] && continue
    log "window $d: register $have, kernel $want -> writing"; read -r a b c <<<"$want"; setpci -s $d 0x28.l=$b 0x2c.l=$c 0x24.l=$a
  done; }
reason=""
healthy(){ local d want; reason=""
  [[ "$(driver $1)" == xe ]] || { reason="driver $(driver $1)"; return 1; }
  bar_full $1 || { reason="BAR2 $(bar_text $1)"; return 1; }
  answers $1 || { reason="card does not answer (vendor $(setpci -s $1 VENDOR_ID 2>/dev/null || echo ?))"; return 1; }
  (( 0x$(setpci -s $1 COMMAND) & 2 )) || { reason="memory decoding of the card is off"; return 1; }
  for d in $(path_bridges $1); do want=$(window_kernel $d) || continue
    [[ "$(window_hw $d)" == "$want" ]] || { reason="window $d: register $(window_hw $d), kernel $want"; return 1; }
    (( 0x$(setpci -s $d COMMAND) & 2 )) || { reason="bridge $d does not decode"; return 1; }
  done; }
is_enclosure_bridge(){ local x; for x in $ENCLOSURE_BRIDGES; do [[ "$(vd $1)" == "$x" ]] && return 0; done; return 1; }
# branch to remove and bridge to rescan: topmost enclosure bridge above the card and its parent
enclosure(){ local d prev=""; for d in $(readlink -f /sys/bus/pci/devices/$1 | tr '/' ' '); do [[ -e /sys/bus/pci/devices/$d/device ]] || continue
    is_enclosure_bridge $d && { echo "$d $prev"; return 0; }; prev=$d; done; return 1; }
enclosure_tb(){ local v n x; v=$(cat $1/vendor_name 2>/dev/null); n=$(cat $1/device_name 2>/dev/null)
  local IFS='|'; for x in $ENCLOSURE_NAMES; do [[ "$v:$n" == "$x" ]] && return 0; done; return 1; }
authorize(){ local d; for d in /sys/bus/thunderbolt/devices/*; do [[ -f $d/authorized ]] && enclosure_tb $d || continue
    if [[ "$(cat $d/authorized)" != 1 ]]; then (( CHECK )) && { log "CHECK: $(basename $d) not authorized"; return 0; }
      printf 1 > $d/authorized; log "authorized: $(basename $d)"; fi; return 0; done; return 1; }

if (( CHECK )); then
  authorize || log "CHECK: no supported enclosure in the Thunderbolt tree"
  g=$(find_gpu || true); [[ -n "$g" ]] || { log "CHECK: 8086:e223 ($CARD) not in the PCI tree"; exit 1; }
  if healthy $g; then log "CHECK OK: xe on $g ($CARD), BAR2 $(bar_text $g)"; exit 0; fi
  log "CHECK: $g ($CARD) not healthy: $reason"; exit 1
fi

for _ in $(seq 1 30); do authorize && break; sleep 1; done
authorize || { log "ERROR: no supported enclosure in the Thunderbolt tree"; exit 1; }
for _ in $(seq 1 20); do g=$(find_gpu || true); [[ -n "$g" ]] && break; sleep 1; done
g=$(find_gpu || true)
if [[ -z "$g" ]]; then log "B70 not in the PCI tree; rescanning"; printf 1 > /sys/bus/pci/rescan; sleep 5; g=$(find_gpu || true); fi
[[ -n "$g" ]] || { log "ERROR: 8086:e223 missing"; exit 1; }
for _ in $(seq 1 15); do [[ -L /sys/bus/pci/devices/$g/driver ]] && break; sleep 1; done

repair(){ local g=$1 ctl new branch top parent d
  if answers $g; then
    [[ "$(driver $g)" == none ]] || printf '%s' $g > /sys/bus/pci/devices/$g/driver/unbind
    # ECAP15 = Resizable BAR capability; +8 = control register of the first resizable BAR. Check that it
    # belongs to BAR2 (index bits 2:0 == 2), then set the size field (bits 13:8) to log2(MiB).
    if [[ -n "$BAR2_LOG2MB" ]] && ctl=$(setpci -s $g ECAP15+8.l 2>/dev/null) && (( (0x$ctl & 0x7) == 2 )); then
      setpci -s $g COMMAND=0000
      new=$(printf "%08x" $(( (0x$ctl & ~0x3f00) | (BAR2_LOG2MB << 8) ))); setpci -s $g ECAP15+8.l=$new
      log "BAR2 $ctl -> $(setpci -s $g ECAP15+8.l) (2^$BAR2_LOG2MB MiB)"
    else log "WARNING: Resizable BAR register of $g not set (${ctl:-unreadable})"; fi
  elif [[ "$(driver $g)" != none ]]; then
    log "ERROR: $g does not answer and $(driver $g) still holds it; a dead card is not removed (that froze our host). Reboot."; exit 1
  else log "$g does not answer and has no driver: rescan first"; fi
  branch=$(enclosure $g) || { log "ERROR: no enclosure bridge ($ENCLOSURE_BRIDGES) above $g"; exit 1; }
  read -r top parent <<<"$branch"
  log "removing branch $top and rescanning $parent"
  for d in $(readlink -f /sys/bus/pci/devices/$g | tr '/' ' '); do [[ -f /sys/bus/pci/devices/$d/power/control ]] && printf on > /sys/bus/pci/devices/$d/power/control; done
  printf 1 > /sys/bus/pci/devices/$top/remove; sleep 3
  printf 1 > /sys/bus/pci/devices/$parent/rescan
  for _ in $(seq 1 10); do g=$(find_gpu || true); [[ -n "$g" ]] && break; sleep 1; done
  [[ -n "$g" ]] || return 0
  align_windows $g
  for _ in $(seq 1 15); do [[ "$(driver $g)" == xe ]] && break; sleep 1; done
  if [[ "$(driver $g)" == none ]]; then log "xe not bound, drivers_probe $g"; printf '%s' $g > /sys/bus/pci/drivers_probe || true
    for _ in $(seq 1 15); do [[ "$(driver $g)" == xe ]] && break; sleep 1; done; fi
}
for round in 1 2; do
  healthy $g && break
  log "$g ($CARD): $reason -> repair, round $round"
  repair $g
  g=$(find_gpu || true); [[ -n "$g" ]] || { log "ERROR: 8086:e223 gone after rescan"; exit 1; }
done
if healthy $g; then
  log "OK: xe on $g ($CARD), BAR2 $(bar_text $g), $(readlink -f /dev/dri/by-path/pci-$g-render 2>/dev/null)"
  if [[ "$CARD" == primary && -n "${B70_AFTER_INIT:-}" ]]; then "$B70_AFTER_INIT" || log "WARNING: $B70_AFTER_INIT rc=$?"; fi
  exit 0
else
  log "ERROR: $g ($CARD) not healthy after two rounds: $reason"; exit 1
fi
