#!/usr/bin/env bash
# b70-power-sleeper.sh - power saving for an Intel Arc Pro B70 in a Thunderbolt/USB4 enclosure on a smart plug.
# Runs as root on the host, one instance per card (systemd unit, see systemd/).
#
# Sleep: when the card has been idle for SLEEP_AFTER_S, remove the card's PCI branch, then the enclosure's top
#   bridge, then switch the plug off (Tasmota HTTP API). Measured: enclosure + card 69 W -> 0 W.
# Wake:  the wrapper b70-wake-and-pick.sh (inside the llama-swap container) creates $RUN/wake; the sleeper switches
#   the plug on, waits for the card, helps it along if it shows up without a driver, runs b70-egpu-init.sh and
#   sets $RUN/state to "on". First answer after a wake took 18-27 s for us.
# State file $RUN/state: on | off | waking | sleeping | error. Log $RUN/sleeper.log. Lines containing "ERROR" are
#   meant for monitoring (we push them to Uptime Kuma).
#
# Idle source (IDLE_SOURCE):
#   swap  idle = llama-swap /running reports no model (one card per llama-swap)
#   card  idle = no process has this card open (DRM fdinfo drm-pdev) and no live reservation $RUN/reserved
#         (written by b70-wake-and-pick.sh from picking the card until llama-server has opened it); use this when
#         one llama-swap drives several cards
#
# Lessons that shaped it (each was a real incident):
#   * Never remove a card that has fallen off the bus while xe is still bound (config space reads 0xffff):
#     doing so froze our host. Such a card is left alone and the plug is not touched. The state becomes "error"
#     at once, so b70-wake-and-pick.sh uses the other card. Never cut the plug while xe is bound either; that is
#     how a card ends up in this state.
#   * For a card that fell off, the log says WARNING for the first SELF_HEAL_S and only then ERROR "host reboot
#     needed", repeated every DEAD_REPORT_S. We have not seen a card come back by itself. By hand it came back three
#     times without a reboot, see "Stability" in docs/operations.md.
#   * Without llama-swap reachable for SWAP_GONE_S the card is considered idle (it once stayed on for 21 h).
#   * Some enclosures do not come back after a very short power-off (a Razer Core X on a TB5 port needed about a
#     minute; set PAUSE_MIN_S=120 for it). An early wake waits for the rest of the pause.
#   * After plug-off some enclosures keep their PCI bridges in the kernel; on power-on the kernel only renumbers
#     them, COMMAND stays 0, the card reads 0xffffffff and xe fails with -EPROTO. Hence: remove the enclosure's top
#     bridge before switching off, and on wake remove/rescan the branch if the card shows up without xe.
#   * Three failed wakes in a row: plug off, lock ($RUN/locked), wake requests refused until the lock is removed.
#   * Device-node trap: if a container got fixed --device nodes at start and the other card bound first, the nodes
#     point at the wrong card. The sleeper checks the container's nodes (CONTAINER_NAME) before reporting "on".
#     With b70-wake-and-pick.sh creating nodes per start this check is moot; leave CONTAINER_NAME unset then.
#
# Environment (defaults in brackets)
#   RUN [/run/b70/primary]  SWAP_URL [http://127.0.0.1:8080]  PLUG (Tasmota IP/hostname, required)
#   B70_CARD [primary]  B70_PRIMARY_BRIDGE [0x1b21:0x2461]  B70_INIT [/usr/local/sbin/b70-egpu-init.sh]
#   ENCLOSURE_PRIMARY ["ASMedia 246x"]  ENCLOSURE_SECONDARY ["Razer Core X"]  (Thunderbolt "vendor_name device_name")
#   SLEEP_AFTER_S [600] TICK_S [5] PAUSE_MIN_S [10] ON_HELP_S [15] ON_HELP2_S [35] ON_CYCLE_S [30] ON_GIVEUP_S [60]
#   MAX_FAILURES [3] SWAP_GONE_S [600] IDLE_SOURCE [swap] RESERVED_MAX_S [900] SWAP_UNIT [] CONTAINER_NAME []
#   DEAD_CHECK_S [60] DEAD_REPORT_S [600] SELF_HEAL_S [2700]
#   Aoostar AG03: its Thunderbolt name is "Intel TBT5", so set ENCLOSURE_PRIMARY or ENCLOSURE_SECONDARY to that.
#
# Translated from the German script we run in production (same logic, same timings). This English copy has been
# syntax-checked and smoke-tested in observe-only mode, not run through full sleep/wake cycles.
set -uo pipefail
RUN="${RUN:-/run/b70/primary}"; SWAP_URL="${SWAP_URL:-http://127.0.0.1:8080}"
PLUG="${PLUG:?set PLUG to the Tasmota address}"; SLEEP_AFTER_S="${SLEEP_AFTER_S:-600}"; TICK_S="${TICK_S:-5}"
PAUSE_MIN_S="${PAUSE_MIN_S:-10}"; ON_HELP_S="${ON_HELP_S:-15}"; ON_HELP2_S="${ON_HELP2_S:-35}"; ON_CYCLE_S="${ON_CYCLE_S:-30}"
ON_GIVEUP_S="${ON_GIVEUP_S:-60}"; MAX_FAILURES="${MAX_FAILURES:-3}"; SWAP_GONE_S="${SWAP_GONE_S:-600}"
IDLE_SOURCE="${IDLE_SOURCE:-swap}"; RESERVED_MAX_S="${RESERVED_MAX_S:-900}"; SWAP_UNIT="${SWAP_UNIT:-}"
DEAD_CHECK_S="${DEAD_CHECK_S:-60}"; DEAD_REPORT_S="${DEAD_REPORT_S:-600}"; CONTAINER_NAME="${CONTAINER_NAME:-}"
SELF_HEAL_S="${SELF_HEAL_S:-2700}"; dead_since=0; dead_error=0
B70_INIT="${B70_INIT:-/usr/local/sbin/b70-egpu-init.sh}"; PRIMARY_BRIDGE="${B70_PRIMARY_BRIDGE:-0x1b21:0x2461}"
ENCLOSURE_PRIMARY="${ENCLOSURE_PRIMARY:-ASMedia 246x}"; ENCLOSURE_SECONDARY="${ENCLOSURE_SECONDARY:-Razer Core X}"
RENDER=; CARD=; ENCL=
mkdir -p "$RUN"; chmod 777 "$RUN"
z() { printf '%s %s\n' "$(date '+%F %T')" "$*" | tee -a "$RUN/sleeper.log"; }
# "on" and "off" also reset the clock of report_dead
state() { local rc; printf '%s' "$1" > "$RUN/state.new" && mv -f "$RUN/state.new" "$RUN/state"; rc=$?; [[ "$1" == on || "$1" == off ]] && { dead_since=0; dead_error=0; }; return $rc; }
# up to three attempts; a Tasmota plug on weak WiFi sometimes needs seconds after a pause
plug() { local i r; for i in 1 2 3; do r=$(curl -fsS --connect-timeout 5 -m 12 "http://$PLUG/cm?cmnd=Power%20$1" 2>/dev/null) && [[ "$r" == *POWER* ]] && { echo "$r"; return 0; }; sleep 1; done; return 1; }
plug_state() { local i r; for i in 1 2 3; do r=$(curl -fsS --connect-timeout 5 -m 12 "http://$PLUG/cm?cmnd=Power" 2>/dev/null | grep -oE 'ON|OFF') && { echo "$r"; return 0; }; sleep 1; done; return 1; }
vd() { echo "$(cat /sys/bus/pci/devices/$1/vendor 2>/dev/null):$(cat /sys/bus/pci/devices/$1/device 2>/dev/null)"; }
primary_card() { local p d; for p in /sys/bus/pci/devices/*; do [[ "$(vd $(basename $p))" == 0x8086:0xe223 ]] || continue
    for d in $(readlink -f $p | tr '/' ' '); do [[ "$(vd $d)" == "$PRIMARY_BRIDGE" ]] && { basename $p; return 0; }; done; done; return 1; }
secondary_card() { local p b; b=$(primary_card || true); for p in /sys/bus/pci/devices/*; do
    [[ "$(vd $(basename $p))" == 0x8086:0xe223 && "$(basename $p)" != "$b" ]] && { basename $p; return 0; }; done; return 1; }
find_gpu() { if [[ "${B70_CARD:-primary}" == secondary ]]; then secondary_card; else primary_card; fi; }
# PIDs that have this card open via DRM (independent of the node, also from containers)
card_pids() { local g; g=$(find_gpu) || return 0; grep -ls "drm-pdev:[[:space:]]*$g" /proc/[0-9]*/fdinfo/* 2>/dev/null | cut -d/ -f3 | sort -u | tr "\n" " "; }
# DRM nodes of the card via by-path (numbers depend on bind order)
nodes() { local g; g=$(find_gpu) || { RENDER=/dev/dri/b70-missing; CARD=/dev/dri/b70-missing; return 1; }
  RENDER=$(readlink -f /dev/dri/by-path/pci-$g-render 2>/dev/null || echo /dev/dri/b70-missing); CARD=$(readlink -f /dev/dri/by-path/pci-$g-card 2>/dev/null || echo /dev/dri/b70-missing); }
# dead = on the bus, xe bound, config space reads 0xffff or cannot be read (card fell off the bus, driver hangs)
card_dead() { local g c; g=$(find_gpu) || return 1; [[ -L /sys/bus/pci/devices/$g/driver && "$(basename "$(readlink /sys/bus/pci/devices/$g/driver)")" == xe ]] || return 1
  c=$(timeout 5 od -An -tx1 -N2 "/sys/bus/pci/devices/$g/config" 2>/dev/null | tr -d ' \n'); [[ "$c" == ffff || -z "$c" ]]; }
# WARNING while the card may still come back by itself, ERROR after SELF_HEAL_S
report_dead() { local now d what; now=$(date +%s); (( dead_since > 0 )) || dead_since=$now; d=$(( now - dead_since ))
  what="card $(find_gpu || echo ?) does not answer (config space 0xffff, xe bound): nothing removed, plug unchanged ($(plug_state))"
  if (( d < SELF_HEAL_S )); then z "$1: WARNING $what; for $(( d / 60 )) min, waiting up to $(( SELF_HEAL_S / 60 )) min for it to come back"
  else dead_error=1; z "$1: ERROR $what; not back after $(( d / 60 )) min, host reboot needed"; fi; }
card_on() { local g; g=$(find_gpu) || return 1; [[ -L /sys/bus/pci/devices/$g/driver && "$(basename "$(readlink /sys/bus/pci/devices/$g/driver)")" == xe ]] || return 1; card_dead && return 1; nodes || return 1; [[ -c $RENDER && -c $CARD ]]; }
running() { curl -s -m 5 "$SWAP_URL/running" 2>/dev/null; }
# reservation by b70-wake-and-pick.sh ($RUN/reserved), valid for at most RESERVED_MAX_S
reserved() { [[ -s "$RUN/reserved" ]] && (( $(date +%s) - $(stat -c %Y "$RUN/reserved" 2>/dev/null || echo 0) < RESERVED_MAX_S )); }
card_busy() { local p; p=$(card_pids); if [[ -n "${p// /}" ]]; then BUSY_REASON="open, PID $p"; return 0; fi
  if reserved; then BUSY_REASON="reserved: $(head -c 80 "$RUN/reserved" | tr -d '\n')"; return 0; fi; BUSY_REASON=""; return 1; }
container_nodes() { local a; [[ -n "$CONTAINER_NAME" ]] || return 0
  a=$(docker inspect "$CONTAINER_NAME" --format '{{.State.Running}} {{range .HostConfig.Devices}}{{.PathOnHost}} {{end}}' 2>/dev/null) || return 0; [[ "$a" == true* ]] && echo "${a#true }"; return 0; }
nodes_match() { local want; want=$(container_nodes); [[ -n "${want// /}" ]] || return 0; nodes || return 0; [[ " $want " == *" $RENDER "* && " $want " == *" $CARD "* ]]; }
report_nodes() { z "$1: ERROR node trap: card ${B70_CARD:-primary} $(find_gpu || echo ?) has $CARD $RENDER, container $CONTAINER_NAME has $(container_nodes); llama-swap would hit another card. State error, card stays on."; nodes_reported=$(date +%s); }
# enclosure present in the Thunderbolt tree (connected, authorized or not)
enclosure_present() { local d v n w; [[ "${B70_CARD:-primary}" == secondary ]] && w="$ENCLOSURE_SECONDARY" || w="$ENCLOSURE_PRIMARY"
  for d in /sys/bus/thunderbolt/devices/*; do v=$(cat $d/vendor_name 2>/dev/null); n=$(cat $d/device_name 2>/dev/null); [[ "$v $n" == "$w" ]] && { ENCL="$v $n"; return 0; }; done
  for d in /sys/bus/thunderbolt/devices/*; do v=$(cat $d/vendor_name 2>/dev/null); n=$(cat $d/device_name 2>/dev/null)
  [[ "$v $n" == "$ENCLOSURE_PRIMARY" || "$v $n" == "$ENCLOSURE_SECONDARY" ]] && { ENCL="$v $n"; return 0; }; done; return 1; }
is() { [[ "$(vd $1)" == "$2:$3" ]]; }
# branch to remove when sleeping: TB3 enclosure (Intel Alpine Ridge 15da) or TB5/USB4 enclosure (Intel JHL9480
# 5786, Aoostar AG03) = topmost such bridge;
# USB4 enclosure (ASMedia 2461) = the switch directly below the lowest ASMedia bridge, i.e. the card's own switch
branch_of() { local d asm="" br=""; for d in ${1//\// }; do [[ -e /sys/bus/pci/devices/$d/device ]] || continue
    { is $d 0x8086 0x15da || is $d 0x8086 0x5786; } && { echo $d; return 0; }
    [[ -n "$asm" && -z "$br" ]] && ! is $d 0x1b21 0x2461 && br=$d
    is $d 0x1b21 0x2461 && { asm=$d; br=""; }; done
  [[ -n "$br" ]] && { echo $br; return 0; }; return 1; }
# topmost enclosure bridge above the card (15da, 5786 or 2461)
enclosure_top() { local d; for d in ${1//\// }; do [[ -e /sys/bus/pci/devices/$d/device ]] || continue; is $d 0x8086 0x15da || is $d 0x8086 0x5786 || is $d 0x1b21 0x2461 && { echo $d; return 0; }; done; return 1; }
plug_off() { local r; r=$(plug Off) || r=""; if [[ -n "$r" ]]; then z "$1: plug off: $r"; else z "$1: WARNING plug $PLUG did not answer Off (three attempts), enclosure may still have power"; fi; date +%s > "$RUN/plug-off-since"; }
wait_pause() { local since rest; [[ "$(plug_state)" == OFF ]] || return 0; since=$(cat "$RUN/plug-off-since" 2>/dev/null || echo 0)
  rest=$(( PAUSE_MIN_S - ($(date +%s) - since) )); (( rest > 0 )) || return 0; z "wake: minimum pause, waiting $rest s"; sleep "$rest"; }
authorize_tb() { local d v n; for d in /sys/bus/thunderbolt/devices/*; do [[ -f $d/authorized && "$(cat $d/authorized)" == 0 ]] || continue
  v=$(cat $d/vendor_name 2>/dev/null); n=$(cat $d/device_name 2>/dev/null)
  [[ "$v $n" == "$ENCLOSURE_PRIMARY" || "$v $n" == "$ENCLOSURE_SECONDARY" ]] && { printf 1 > $d/authorized; z "wake: $v $n authorized ($(basename $d))"; }; done; }
# card on the bus without xe: remove the enclosure branch, rescan the bridge above; card missing: authorize and rescan
help_along() { local g top parent d; if card_dead; then report_dead "wake: $1"; return; fi; authorize_tb
  g=$(find_gpu) || { z "wake: $1: card not on the bus, authorization checked, PCI rescan"; printf 1 > /sys/bus/pci/rescan; return; }
  top=$(enclosure_top "$(readlink -f /sys/bus/pci/devices/$g)") || { z "wake: $1: ERROR no enclosure bridge above $g, PCI rescan only"; printf 1 > /sys/bus/pci/rescan; return; }
  parent=$(basename "$(readlink -f /sys/bus/pci/devices/$top/..)")
  z "wake: $1: card $g on the bus, driver $(basename "$(readlink /sys/bus/pci/devices/$g/driver 2>/dev/null || echo none)"), removing $top and rescanning $parent"
  for d in $(readlink -f /sys/bus/pci/devices/$g | tr '/' ' '); do [[ -f /sys/bus/pci/devices/$d/power/control ]] && printf on > /sys/bus/pci/devices/$d/power/control; done
  timeout 60 sh -c "echo 1 > /sys/bus/pci/devices/$top/remove" || z "wake: $1: removing $top timed out"
  sleep 3; printf 1 > /sys/bus/pci/devices/$parent/rescan; }
failures() { cat "$RUN/failures" 2>/dev/null || echo 0; }
locked() { [[ -e "$RUN/locked" ]]; }
unlock() { [[ -e "$RUN/locked" ]] && z "$1: lock released ($(cat "$RUN/locked"))"; rm -f "$RUN/locked"; echo 0 > "$RUN/failures"; }

go_sleep() {
  local g path br top t0 open r
  nodes || true
  g=$(find_gpu) || { z "sleep: no card in the PCI tree, switching the plug off only"; plug Off >/dev/null; state off; return 0; }
  if card_dead; then report_dead sleep; state error; dead_reported=$(date +%s); return 1; fi
  if [[ -n "$(fuser $RENDER $CARD 2>/dev/null)" ]]; then z "sleep: aborted, card is open (PID $(fuser $RENDER $CARD 2>/dev/null | tr -s ' '))"; return 1; fi
  open=$(card_pids); if [[ -n "${open// /}" ]]; then z "sleep: aborted, card $g is open (fdinfo, PID $open)"; return 1; fi
  r=$(running)
  if [[ "$IDLE_SOURCE" == card ]]; then if reserved; then z "sleep: aborted, card reserved ($(head -c 80 "$RUN/reserved" | tr -d '\n'))"; return 1; fi
  elif [[ -z "$r" ]]; then z "sleep: llama-swap not reachable, sleeping anyway"; elif [[ "$r" != *'"running":[]'* ]]; then z "sleep: aborted, llama-swap has a model after all"; return 1; fi
  path=$(readlink -f "/sys/bus/pci/devices/$g"); br=$(branch_of "$path" || true); top=$(enclosure_top "$path" || true)
  [[ -n "$br" && -e /sys/bus/pci/devices/$br/remove ]] || { z "sleep: ERROR enclosure branch not found ($path)"; state error; return 1; }
  state sleeping; t0=$(date +%s); z "sleep: removing branch $br (card $g)"
  if ! timeout 60 sh -c "echo 1 > /sys/bus/pci/devices/$br/remove"; then z "sleep: ERROR removal timed out, plug stays ON"; state error; return 1; fi
  sleep 2; z "sleep: branch gone after $(( $(date +%s) - t0 )) s, PCI card now: $(find_gpu || echo none), node: $(ls $RENDER 2>&1 | tail -1)"
  if find_gpu >/dev/null; then z "sleep: ERROR card still on the bus after removal ($(find_gpu)), plug stays ON"; state error; return 1; fi
  if [[ -n "$top" && "$top" != "$br" && -e /sys/bus/pci/devices/$top/remove ]]; then
    if timeout 30 sh -c "echo 1 > /sys/bus/pci/devices/$top/remove"; then z "sleep: enclosure bridge $top removed (fresh bridges on power-on)"
    else z "sleep: WARNING removing enclosure bridge $top timed out, switching off anyway (card is already gone)"; fi
  fi
  plug_off sleep; sleep 3; z "sleep: plug reports $(plug_state)"; state off; return 0
}

wake() {
  local t0 t dt helped=0 cycled=0 r
  if locked; then z "wake: ERROR refused, locked ($(cat "$RUN/locked")); release: rm $RUN/locked"; state error; return 1; fi
  if card_dead; then report_dead "wake: refused"; state error; dead_reported=$(date +%s); return 1; fi
  t0=$(date +%s); state waking
  wait_pause
  r=$(plug On) || r=""; [[ -n "$r" ]] && z "wake: plug on: $r" || z "wake: WARNING plug $PLUG did not answer On (three attempts), waiting for the card anyway"; t=$(date +%s)
  while ! card_on; do
    dt=$(( $(date +%s) - t ))
    if (( dt > ON_GIVEUP_S )); then
      echo $(( $(failures) + 1 )) > "$RUN/failures"
      z "wake: ERROR card not on xe $ON_GIVEUP_S s after power-on (enclosure: $(enclosure_present && echo "$ENCL" || echo missing), PCI: $(find_gpu || echo missing); failure $(failures) in a row)"
      if (( $(failures) >= MAX_FAILURES )); then
        printf '%s, %s failures' "$(date '+%F %H:%M')" "$(failures)" > "$RUN/locked"
        plug_off wake; z "wake: ERROR LOCKED after $(failures) failures, plug off, no more attempts until rm $RUN/locked"
      fi
      state error; return 1
    fi
    if (( dt > ON_CYCLE_S && cycled == 0 )) && ! find_gpu >/dev/null; then
      cycled=1; z "wake: card not on the bus after $ON_CYCLE_S s (enclosure: $(enclosure_present && echo "$ENCL" || echo missing)), plug off for $PAUSE_MIN_S s and on again"
      plug_off wake; sleep "$PAUSE_MIN_S"; z "wake: plug on again: $(plug On)"
    elif (( dt > ON_HELP_S && helped == 0 )); then
      helped=1; help_along "not on xe after $ON_HELP_S s"
    elif (( dt > ON_HELP2_S && helped == 1 )); then
      helped=2; help_along "still not on xe after $ON_HELP2_S s"
    fi
    sleep 1
  done
  enclosure_present || ENCL=unknown
  # xe is already bound here; the init script verifies BAR and windows and runs its post-init hook
  B70_CARD="${B70_CARD:-primary}" "$B70_INIT" >>"$RUN/sleeper.log" 2>&1 || z "wake: WARNING $B70_INIT rc=$?"
  nodes || true; unlock wake >/dev/null; echo 0 > "$RUN/failures"
  z "wake: card on after $(( $(date +%s) - t0 )) s, $(( $(date +%s) - t )) s after plug on ($ENCL, $(find_gpu), xe, $RENDER $(stat -c '%t:%T' $RENDER))"
  if ! nodes_match; then report_nodes wake; state error; return 1; fi
  state on; return 0
}

dead_reported=0; dead_checked=0; nodes_reported=0
if card_on && ! nodes_match; then report_nodes start; state error
elif card_on; then state on; z "start: card on, plug $(plug_state), SLEEP_AFTER_S=$SLEEP_AFTER_S (card ${B70_CARD:-primary}, idle source $IDLE_SOURCE)"
elif card_dead; then report_dead start; state error; dead_reported=$(date +%s)
else state off; z "start: card not on (plug $(plug_state)), waiting for a wake request (card ${B70_CARD:-primary}, idle source $IDLE_SOURCE)"; fi
idle_since=""; gone_since=""; lock_reported=0
while true; do
  st=$(cat "$RUN/state" 2>/dev/null)
  # detect a dead card (every DEAD_CHECK_S while on) and repeat the report every DEAD_REPORT_S
  if [[ "$st" == on || "$st" == error ]] && (( $(date +%s) - dead_checked >= DEAD_CHECK_S )); then
    dead_checked=$(date +%s)
    if card_dead; then
      if [[ "$st" == on ]] || (( $(date +%s) - dead_reported >= DEAD_REPORT_S )) || (( dead_since > 0 && dead_error == 0 && $(date +%s) - dead_since >= SELF_HEAL_S )); then report_dead card; dead_reported=$(date +%s); fi
      state error; st=error; idle_since=""; gone_since=""
    elif [[ "$st" == on ]] && ! nodes_match; then
      report_nodes state; state error; st=error; idle_since=""; gone_since=""
    fi
  fi
  if [[ "$st" == error && ! -e "$RUN/wake" ]] && (( nodes_reported > 0 && $(date +%s) - nodes_reported >= DEAD_REPORT_S )) && card_on && ! nodes_match; then report_nodes state; fi
  if [[ ( "$st" == error || "$st" == off ) && ! -e "$RUN/wake" ]] && card_on && nodes_match; then
    z "state: card ready after all ($(find_gpu), xe), state was $st, now on"; unlock state; state on; idle_since=""; gone_since=""; nodes_reported=0
  fi
  if locked && (( $(date +%s) - lock_reported >= 600 )); then lock_reported=$(date +%s); z "lock: ERROR wake locked ($(cat "$RUN/locked")); release: rm $RUN/locked"; fi
  if [[ -e "$RUN/wake" ]]; then
    rm -f "$RUN/wake"
    if card_on && ! nodes_match; then report_nodes wake-request; state error
    elif card_on; then state on; z "wake request: card was already on"; else wake || true; fi
    idle_since=""; gone_since=""
  elif [[ "$(cat "$RUN/state" 2>/dev/null)" == on && "$IDLE_SOURCE" == card ]]; then
    if card_busy; then [[ -n "$idle_since" ]] && z "idle: ended (card $BUSY_REASON)"; idle_since=""; gone_since=""
    else
      [[ -z "$idle_since" ]] && { idle_since=$(date +%s); z "idle: card free (no process, no reservation), sleeping in $SLEEP_AFTER_S s"; }
      if [[ $(( $(date +%s) - idle_since )) -ge $SLEEP_AFTER_S ]]; then go_sleep || true; idle_since=""; fi
    fi
  elif [[ "$(cat "$RUN/state" 2>/dev/null)" == on ]]; then
    r=$(running)
    if [[ "$r" == *'"running":[]'* ]]; then
      gone_since=""
      [[ -z "$idle_since" ]] && { idle_since=$(date +%s); z "idle: no model loaded, sleeping in $SLEEP_AFTER_S s"; }
      if [[ $(( $(date +%s) - idle_since )) -ge $SLEEP_AFTER_S ]]; then go_sleep || true; idle_since=""; fi
    elif [[ -z "$r" ]]; then
      # llama-swap not reachable (container gone, unit failed); do not count while its unit is starting
      idle_since=""
      if [[ -n "$SWAP_UNIT" && "$(systemctl is-active "$SWAP_UNIT" 2>/dev/null)" == activating ]]; then gone_since=""
      else
        [[ -z "$gone_since" ]] && { gone_since=$(date +%s); z "idle: llama-swap not reachable, sleeping in $SWAP_GONE_S s"; }
        if [[ $(( $(date +%s) - gone_since )) -ge $SWAP_GONE_S ]]; then go_sleep || true; gone_since=""; fi
      fi
    else
      [[ -n "$idle_since" ]] && z "idle: ended (${r:0:60})"; idle_since=""; gone_since=""
    fi
  fi
  sleep "$TICK_S"
done
