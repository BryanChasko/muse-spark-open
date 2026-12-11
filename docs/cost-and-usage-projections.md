# cost and usage projections

status: scenario-only. no measured usage exists in this repo, so every
number below is an estimate labeled with its source. measured rows replace
estimates when the first fixture runs land.

## what a finished task could cost

no per-token price is published for self-hosted weights: the cost is
gpu-hours, not tokens. the hosted path bills per token where offered; no
hosted rate is recorded here yet.

## scenario: one fixture run on rented gpus

- weights: nvfp4 checkpoint about 537 gb; vram floor about 700 gb with kv
  cache and overhead (official.md).
- shape: a single 4-gpu blackwell node (official.md).
- unknown: hourly rent for that node shape, startup seconds, tokens per
  second, and therefore cost per done task. all null until measured.

## scenario: bf16 on 8 gpus

- weights: bf16 checkpoint about 1.65 tb; vram floor about 2 tb
  (official.md). serves on eight gpus such as 8 x b300.
- unknown: same as above. the bf16 arm exists to show whether the extra
  memory buys anything over nvfp4 on the fixture gate.

## rules for replacing estimates

- one change per run; the first fixture run fixes the endpoint and the
  seed and records startup, memory, throughput, and cost.
- unknown stays null. a projection is never quoted as a measurement.
