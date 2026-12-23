# llama-swap patches for two GPUs behind one endpoint

Two patches against llama-swap `v279`, applied in this order with `git apply`:

1. [busy-aware-eviction-v279.patch](busy-aware-eviction-v279.patch): 5 files, +122 / −5,
   including tests. Evict an idle model before a busy one; spillover selectors share their
   counters.
2. [side-requests-on-running-twin-v279.patch](side-requests-on-running-twin-v279.patch):
   2 files, +182 / −10, including tests. Applies on top of patch 1. Small requests
   without tools (such as a client's title request) stay on the twin that is already
   running instead of starting the second one. See the section at the end.

> **Update 2026-12-23:** llama-swap `v280` prefers idle models when it evicts
> ([#1419](https://github.com/mostlygeek/llama-swap/pull/1419), after our
> [#1416](https://github.com/mostlygeek/llama-swap/issues/1416)). You probably do not need
> patch 1 there; we have not tested it ourselves yet.

## Patch 1: busy-aware eviction

### The problem

Two GPUs, one model per GPU, router `matrix` with a set like `+gpu & +gpu`. Model A is
idle, model B is computing a long answer. A request for model C arrives.

Stock llama-swap picks what to evict from the solver's cost order (definition order), not
from what is busy. If it picks B, C waits until B's request has finished (llama-swap does
not cancel running requests), although A could have been stopped at once.

Measured with two dummy servers: C answered after 22.3 s (evicting the busy B after it
finished) instead of 4.3 s (evicting the idle A).

A second, smaller issue: spillover selectors keep their own in-flight counters. If two
selectors point at the same twins (e.g. a model and an alias), a request through one does
not see a request through the other, and the next request queues behind a busy twin
instead of using the free one.

### What the patch does

* `scheduler.BusyAwareSwapper` (new, optional interface): a planner that implements it gets
  the in-flight request count per model when the scheduler asks what to evict.
* `matrixSwapper.EvictionForBusy`: adds a large penalty (1000) to the eviction cost of every
  running model that serves a request, so the solver evicts an idle model whenever one is
  enough. If all candidates are busy, the result is the same as before (the scheduler waits).
  The decision is always solved fresh (the solve cache is keyed only on target and running
  set) and then cached, so `OnSwapStart` logs exactly this decision.
* `FIFO.evictionFor`: uses the busy-aware call when the planner supports it.
* Spillover selectors share one mutex and one in-flight map, keyed by model ID.
* Tests: `internal/router/matrix_busy_test.go` (idle model evicted regardless of order,
  no stale cache, all busy still evicts one, target already running evicts none).

`go vet` clean, `go test ./internal/...` passes. We run it in production with two Arc Pro
B70 since 2026-12-04 (on v259 first, v279 since 2026-12-06).

Written with an AI assistant; provided as is. We intend to offer it
upstream (issue first, as llama-swap's CONTRIBUTING asks).

## Patch 2: side requests stay on the running twin

### The problem

Coding clients such as OpenCode send a second, small request together with the first
message of a session, for example to generate a session title. It goes to the same
model, has no `tools` and is a few hundred tokens long. With a `spillover` selector
(`spillover: 1`) the first request starts twin 1; the title request sees twin 1 busy
and starts twin 2 on the other GPU. Selecting one model therefore woke both GPUs, and
the second one loaded 30 GB only to write a title.

Turning titles off in the client would hide the problem, so we changed the selector.

### What the patch does

* `isSideRequest`: a JSON `POST` of at most 32 KiB whose `tools` field is missing, `null`
  or an empty array. The body is read and put back, so the request is forwarded
  unchanged.
* A side request never takes a cold twin while one is running or starting; it queues on
  the least busy active twin.
* Main requests (with tools) do not count side requests as load. If a side request
  arrives first, the main request that follows still goes to the same twin. Two main
  requests still spill to the second twin as before.
* The selector keeps a second shared counter (`side`) next to the in-flight counter; the
  debug log line shows `side=true|false`.
* Tests: `internal/server/selector_side_test.go` (main then side, side then main, two
  mains still spill, main plus side then a second main spills, counters after release,
  request classification).

`go vet` clean, `go test ./internal/...` passes. Checked with two dummy servers (stock:
both twins started in every order; patched: one twin for main plus title in both orders,
two twins for two main requests) and on the real system with a 30 GB model: message and
title were answered by the same twin, the second GPU stayed asleep. In production since
2026-12-08.
