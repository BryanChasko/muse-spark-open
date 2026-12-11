# getting to know meta muse spark open

a place to learn the meta muse spark open weights the same way [ergo](https://github.com/BryanChasko/ergo) learns amazon ergo: small tasks, measured cost, committed run logs.

status: scaffold. no measured runs yet. every number below is an estimate until a run in [runs/](runs/README.md) says otherwise.

decision: this repo projects spark open, it does not run it. the
cheapest ec2 shape that fits the nvfp4 floor costs usd 63.296 per hour
before storage and transfer ([docs/cost-and-usage-projections.md](docs/cost-and-usage-projections.md)),
so a live fixture track is not affordable as routine test traffic and
no instance is running. the deliverable is the priced projection and
the nulls around it, the same way ergo prices open weights it has not
run. hosted partner apis stay out of scope: they would not measure
the open weights anyway.

## start with the hosting bill, then the agent loop

1. hosting paths and their bills: token, credit, and gpu-hour pricing, including idle cost.
2. one agent turn: the model asks for a tool, the harness runs it, and the test result decides whether the job is done.
3. limits and workarounds: context, output, and serving limits with the fix for each.

the files in [runs/](runs/README.md) are evidence for measured figures, not the tutorial.

## the model: spark open, 816b open weights

| fact    | value                                                                                                              |
| ------- | ------------------------------------------------------------------------------------------------------------------ |
| weights | spark open, listed on the meta open-weight-models page alongside glimmer 30b                                       |
| params  | 816b total per the open-weights listing, active per token unmeasured here                                          |
| input   | text in, text out for this lab; multimodal behavior lives with ember                                               |
| serving | self-host (vllm or sglang) priced as projection only; hosted partner apis out of scope, no run funded              |
| license | muse model license; commercial use over usd 20m in 12 months needs a separate agreement: read the model card first |

open questions stay open until a run is funded on purpose (none is): active per token, context length that survives a long agent loop, throughput on one node, and cost per finished task. they stay null in [docs/cost-and-usage-projections.md](docs/cost-and-usage-projections.md).

## agent jobs: small tasks finish, unsplit tasks stall

each job gets its own git worktree and repeats three steps, copied from ergo:

1. send the task, the conversation so far, and a tool list through the model api.
2. receive a tool call back: a tool name and its arguments.
3. run that tool in the worktree and send its output back as the next message.

one round is a turn. a job ends when the model calls `finish`, or blocks at its turn limit. only the target repo's tests, checks, and gate count as a pass.

## what is here

| path                                 | what it is                                                                      |
| ------------------------------------ | ------------------------------------------------------------------------------- |
| `spark_lab/`                         | python harness: fixed tool allowlist, worktree loop, verifier-gated finish      |
| `evals/tasks.json`                   | fixture tracks with base-fail and reference-pass qualification                  |
| `tests/`                             | offline checks; no live model calls in `bin/check`                              |
| `docs/references/`                   | one file per source, with findings and conflicts                                |
| `docs/fleet-field-notes.md`          | metered rows from runs                                                          |
| `docs/cost-and-usage-projections.md` | scenario-only costs until runs measure                                          |
| `runs/`                              | ledger `calls.jsonl` and `tasks.jsonl`, redact at write, null never zero        |
| `bin/check`                          | ruff format check plus ruff check plus pytest plus runlog check plus shellcheck |

## rules

- fixture first, no live calls in check.
- redact at write, block secrets and profanity at push.
- unknown is null, never zero.
- one change per run.
