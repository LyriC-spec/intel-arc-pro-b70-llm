#!/bin/bash
# b70-wake-and-pick.sh - runs INSIDE the llama-swap container in front of llama-server (see the `cmd` macro in
# examples/llama-swap-two-cards.yaml):  b70-wake-and-pick.sh /app/llama-server --device SYCL0 ... --alias NAME ...
#
# 1. Pick a card (only with B70_PICK=auto), under the lock $LOCK:
#    a card is busy if a process in the container has it open via DRM (fdinfo drm-pdev) or a live reservation
#    exists ($RUN/reserved of that card). A card is faulty if its sleeper reports the state "error" (fell off the
#    bus, failed wakes, locked). Order: the preferred card (B70_PREFER) if free and not faulty, even if it sleeps;
#    then free awake cards; then free sleeping cards, primary before secondary each time. A faulty card is only
#    taken if nothing else is free (the start then fails quickly instead of waiting for a card llama-swap will
#    not clear). No free card: wait up to PICK_WAIT_S (llama-swap stops an evicted model before starting the new
#    one). Write the reservation "PID model time", release the lock.
#    Why the faulty check: one of our cards dropped off the bus while idle, and eleven starts in a row failed
#    with HTTP 500 because the wrapper kept picking it while the other card was free.
# 2. Without the lock: wake the card through its sleeper (b70-power-sleeper.sh) and wait until it reports "on".
# 3. Under the lock: empty /dev/dri, create only the nodes of the chosen card, exec llama-server (same PID).
#    A helper process holds the lock until the server has opened the card (fdinfo), then removes the reservation.
#    After that the next start may swap the nodes: a running server keeps its file descriptors (tested: swapping
#    nodes under a running server on card 2, still 45 tokens/s). So SYCL0 is always exactly the chosen card and
#    the llama-swap config needs no device selection per model.
#  Without B70_PICK the script only wakes the card given by B70_CARD and, with B70_OWN_NODES=1, creates its nodes.
#
# Container requirements: /sys mounted read-only as usual, CAP_MKNOD and a device cgroup rule for DRM
#   (e.g. --device-cgroup-rule='c 226:* rmw'), the sleepers' run directories mounted (RUN_PRIMARY, RUN_SECONDARY),
#   flock and grep available.
#
# Environment
#   B70_PICK=auto            pick the card per start (two cards behind one llama-swap)
#   B70_PREFER=primary|secondary  with B70_PICK=auto: try this card first (set it per model in the llama-swap env:)
#   B70_CARD=primary|secondary   fixed card without B70_PICK
#   B70_OWN_NODES=1          create the DRM nodes of B70_CARD (without B70_PICK)
#   B70_PRIMARY_BRIDGE=0x1b21:0x2461  see b70-egpu-init.sh
#   RUN_PRIMARY=/b70-run/primary  RUN_SECONDARY=/b70-run/secondary   sleeper run directories as mounted
#   WAKE_MAX_S=420  PICK_WAIT_S=120  OPEN_MAX_S=600
#
# Translated from the German script we run in production (same logic).
RUN_PRIMARY=${RUN_PRIMARY:-/b70-run/primary}; RUN_SECONDARY=${RUN_SECONDARY:-/b70-run/secondary}
RUN=$RUN_PRIMARY; [[ "${B70_CARD:-primary}" == secondary ]] && RUN=$RUN_SECONDARY
MAX_S=${WAKE_MAX_S:-420}; LOCK=$RUN_PRIMARY/card-pick.lock; PRIMARY_BRIDGE=${B70_PRIMARY_BRIDGE:-0x1b21:0x2461}
z() { printf '%s wake-and-pick: %s\n' "$(date '+%F %T')" "$*" >&2; printf '%s wake-and-pick: %s\n' "$(date '+%F %T')" "$*" >> "$RUN/wake.log" 2>/dev/null; }
vd() { echo "$(cat /sys/bus/pci/devices/$1/vendor 2>/dev/null):$(cat /sys/bus/pci/devices/$1/device 2>/dev/null)"; }
primary_card() { local p d; for p in /sys/bus/pci/devices/*; do [[ "$(vd $(basename $p))" == 0x8086:0xe223 ]] || continue
    for d in $(readlink -f $p | tr '/' ' '); do [[ "$(vd $d)" == "$PRIMARY_BRIDGE" ]] && { basename $p; return 0; }; done; done; return 1; }
secondary_card() { local p b; b=$(primary_card || true); for p in /sys/bus/pci/devices/*; do
    [[ "$(vd $(basename $p))" == 0x8086:0xe223 && "$(basename $p)" != "$b" ]] && { basename $p; return 0; }; done; return 1; }
card_of() { if [[ "$1" == secondary ]]; then secondary_card; else primary_card; fi; }
make_nodes() { local g=$1 n ma mi; mkdir -p /dev/dri; rm -f /dev/dri/card* /dev/dri/renderD*
  for n in $(ls /sys/bus/pci/devices/$g/drm 2>/dev/null | grep -E '^(card|renderD)[0-9]+$'); do
    IFS=: read -r ma mi < /sys/class/drm/$n/dev && mknod -m 666 /dev/dri/$n c "$ma" "$mi"
  done; }

if [[ "${B70_PICK:-}" == auto ]]; then
  declare -A RUN_OF=([primary]=$RUN_PRIMARY [secondary]=$RUN_SECONDARY)
  MODEL=$(printf '%s\n' "$@" | grep -A1 -x -- '--alias' | tail -1); MODEL=${MODEL:-?}
  exec 9>"$LOCK"
  # busy: card open (fdinfo of another process) or live reservation of another start
  busy() { local k=$1 g l pid; g=$(card_of "$k" || true); l=${RUN_OF[$k]}
    if [[ -n "$g" ]] && grep -ls "drm-pdev:[[:space:]]*$g" /proc/[0-9]*/fdinfo/* 2>/dev/null | cut -d/ -f3 | grep -qvx "$$"; then return 0; fi
    if [[ -s "$l/reserved" ]]; then read -r pid _ < "$l/reserved"; [[ "$pid" != "$$" ]] && kill -0 "$pid" 2>/dev/null && return 0; fi
    return 1; }
  awake() { [[ "$(cat "${RUN_OF[$1]}/state" 2>/dev/null)" == on ]]; }
  faulty() { [[ "$(cat "${RUN_OF[$1]}/state" 2>/dev/null)" == error ]]; }
  pick() { local k v=${B70_PREFER:-}
    if [[ "$v" == primary || "$v" == secondary ]] && ! busy $v && ! faulty $v; then echo $v; return 0; fi
    for k in primary secondary; do busy $k || faulty $k || ! awake $k || { echo $k; return 0; }; done
    for k in primary secondary; do busy $k || faulty $k || { echo $k; return 0; }; done
    for k in primary secondary; do busy $k || { echo $k; return 0; }; done; return 1; }
  flock -w 900 9 || { z "ERROR card-pick lock not free after 900 s ($MODEL)"; exit 1; }
  t0=$(date +%s)
  until CARD=$(pick); do
    (( $(date +%s) - t0 >= ${PICK_WAIT_S:-120} )) && { z "ERROR no card free after ${PICK_WAIT_S:-120} s ($MODEL; primary $(busy primary && echo busy || echo free), secondary $(busy secondary && echo busy || echo free))"; exit 1; }
    flock -u 9; sleep 2; flock -w 900 9 || exit 1
  done
  RUN=${RUN_OF[$CARD]}
  printf '%s %s %s\n' "$$" "$MODEL" "$(date +%s)" > "$RUN/reserved"
  trap 'rm -f "$RUN/reserved"; exit 143' TERM INT
  z "card pick: $MODEL on $CARD${B70_PREFER:+ (preferred $B70_PREFER)} (state $(cat "$RUN/state" 2>/dev/null); primary $(faulty primary && echo faulty || { awake primary && echo awake || echo asleep; }), secondary $(faulty secondary && echo faulty || { awake secondary && echo awake || echo asleep; }))"
  flock -u 9
fi

if [[ "$(cat $RUN/state 2>/dev/null)" != on ]]; then
  t0=$(date +%s); z "card not on ($(cat $RUN/state 2>/dev/null || echo unknown)), wake request"; : > "$RUN/wake"
  while [[ "$(cat $RUN/state 2>/dev/null)" != on ]]; do
    [[ "$(cat $RUN/state 2>/dev/null)" == error ]] && { z "sleeper reports error, starting llama-server anyway (will fail)"; break; }
    [[ $(( $(date +%s) - t0 )) -ge $MAX_S ]] && { z "timeout $MAX_S s, starting anyway"; break; }
    sleep 1
  done
  z "wait ended after $(( $(date +%s) - t0 )) s, state $(cat $RUN/state 2>/dev/null)"
fi

if [[ "${B70_PICK:-}" == auto ]]; then
  flock -w 900 9 || { z "ERROR node lock not free after 900 s ($MODEL)"; rm -f "$RUN/reserved"; exit 1; }
  g=$(card_of "$CARD" || true)
  if [[ -n "$g" ]]; then make_nodes "$g"; z "card $CARD $g for $MODEL, nodes: $(ls /dev/dri | tr '\n' ' ')"
  else mkdir -p /dev/dri; rm -f /dev/dri/card* /dev/dri/renderD*; z "ERROR card $CARD not in the PCI tree, llama-server starts without nodes (will fail)"; fi
  # helper: holds the lock (fd 9) until this process (llama-server after exec) has opened the card
  ( p=$$; t=0
    while kill -0 $p 2>/dev/null && (( t < ${OPEN_MAX_S:-600} * 2 )); do
      [[ -n "$g" ]] && grep -qs "drm-pdev:[[:space:]]*$g" /proc/$p/fdinfo/* && break; sleep 0.5; t=$(( t + 1 ))
    done
    if kill -0 $p 2>/dev/null && grep -qs "drm-pdev:[[:space:]]*$g" /proc/$p/fdinfo/*; then z "card $CARD opened by $MODEL (PID $p) after $(( t / 2 )) s, lock released"
    else z "WARNING $MODEL (PID $p) did not open card $CARD within $(( t / 2 )) s (exited or timeout), lock released"; fi
    rm -f "$RUN/reserved" ) </dev/null >/dev/null 2>&1 &
  trap - TERM INT
  exec 9>&-
elif [[ "${B70_OWN_NODES:-0}" == 1 ]]; then
  g=$(card_of "${B70_CARD:-primary}")
  if [[ -n "$g" ]]; then make_nodes "$g"; z "card ${B70_CARD:-primary} $g, nodes: $(ls /dev/dri | tr '\n' ' ')"
  else mkdir -p /dev/dri; rm -f /dev/dri/card* /dev/dri/renderD*; z "ERROR no card ${B70_CARD:-primary} in the PCI tree, llama-server starts without nodes (will fail)"; fi
fi
exec "$@"
