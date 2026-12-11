# cost and usage projections

status: scenario-only. no measured usage exists in this repo, so every
number below is an estimate labeled with its source. measured rows replace
estimates when a fixture run lands. this file follows the ergo shape:
project the self-hosted open weights from published floors and instance
prices, and keep unknowns null.

hosted partner apis are out of scope for this lab. the dev.meta.ai page
lists partners (openrouter, groq, together, fireworks, and others), but
hosted numbers would not tell us anything about running the open weights
ourselves, which is the whole point of the repo. no partner calls.

## what a finished task could cost

self-hosted cost is instance time, not tokens: cost per done task =
hourly rate x wall hours / tasks finished in that wall time. throughput
(tokens per second) and startup time on these shapes are unmeasured, so
no per-task figure is quoted yet. the worked scenarios below only price
the instance hour; they do not claim a task cost.

## checkpoints and floors (published)

| checkpoint | weights on disk | vram floor with kv cache and overhead | source                   |
| ---------- | --------------- | ------------------------------------- | ------------------------ |
| nvfp4      | about 537 gb    | at least 700 gb                       | model card (official.md) |
| bf16       | about 1.65 tb   | about 2 tb                            | model card (official.md) |

both checkpoints are gated manual on hugging face
(`Muse-Spark-Open-816B-A42B` bf16, `Muse-Spark-Open-816B-A42B-NVFP4`
quantized). fetching weights needs license acceptance first; the fetch
time and any egress are not priced here.

## ec2 shapes that fit, priced 2026-12-13

on-demand linux prices from the aws price list api, us-west-2, checked
2026-12-13. spec only: launching is a separate decision.

| instance         | hourly usd | ram      | gpu memory       | fits                                            |
| ---------------- | ---------- | -------- | ---------------- | ----------------------------------------------- |
| p5en.48xlarge    | 63.296     | 2048 gib | 8x h200, 1128 gb | nvfp4 (700 gb floor)                            |
| p5.48xlarge      | 55.04      | 2048 gib | 8x h100, 640 gb  | neither floor; weights alone exceed it          |
| p6-b200.48xlarge | 113.9328   | 2048 gib | 8x b200, 1432 gb | nvfp4; bf16 floor (2 tb) still exceeds one node |

worked instance-hour scenarios (arithmetic on the checked rates, not
task costs): one hour on p5en is usd 63.30, on p6-b200 usd 113.93. an
eight-hour fixture session is usd 506.37 on p5en or usd 911.46 on
p6-b200, before storage and data transfer. at these rates the full
fixture track is a deliberate spend, not routine test traffic, which is
why this repo stays scenario-only until a run is funded on purpose.

bf16 at a 2 tb floor is a multi-node shape (gb300 nvl72 class per the
nvidia partner post on the model page). no single ec2 instance above
fits it; multi-node pricing is unpriced here and stays null.

## storage and fetch (estimates, unpriced)

- disk must hold the checkpoint plus runtime: at least 600 gb free for
  nvfp4, at least 1.8 tb for bf16 (weights plus headroom, estimate).
- instance ram on the shapes above (2048 gib) covers loading without
  swap pressure; smaller shapes were not specced because the vram floor
  already rules them out.

## what a first measured run must record

startup seconds, resident and gpu memory, tokens per second, wall per
task, and the instance-hour rate actually paid, in one run folder under
`runs/` with ledger rows. until then every throughput and per-task
figure in this repo stays null.

## rules for replacing estimates

- one change per run; the first fixture run fixes the seed and records
  startup, memory, throughput, and cost.
- unknown stays null. a projection is never quoted as a measurement.
