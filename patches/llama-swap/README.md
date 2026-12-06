# llama-swap: busy-aware eviction for the matrix router

[busy-aware-eviction-v279.patch](busy-aware-eviction-v279.patch) applies to llama-swap
`v279` (`git apply`), 5 files, +122 / −5, including tests.

## The problem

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

## What the patch does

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
