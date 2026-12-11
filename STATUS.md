# status

## 2026-12-11 populate spark

- added `spark_lab/serving.py`: openai-compatible chat-completions client
  (build request, parse reply, per-endpoint cost math, transient-only
  retries), stdlib only, runner-injected so tests stay offline.
- added `tests/test_serving.py`: parse, cost, retry-then-recover,
  no-retry-on-401, budget-exhausted, endpoint defaults. no network calls.
- set fixture seed 20261211 in `evals/tasks.json`.
- filled `docs/references/official.md` from meta docs and the hugging face
  model card (816b/42b, 1,048,576 context, bf16 1.65 tb, nvfp4 537 gb,
  temp 1.0, muse model license with usd 20m trigger) with conflicts
  reconciled; updated `docs/references/README.md` findings.
- added `docs/fleet-field-notes.md`, status planned, null-until-measured.
- first fixture run recorded as planned, blocked: no reachable endpoint
  (no `SPARK_ENDPOINT` set, default `http://127.0.0.1:8000/v1` refused).
- owed: reachable endpoint, first fixture run, first hosted-vs-selfhost
  cost row, readme license-wording fix.

## 2026-12-10 scaffold

- created from [ergo](https://github.com/BryanChasko/ergo) shape: README decision-first, `spark_lab` harness, `evals/tasks.json` fixture tracks, `tests/`, `bin/check`, `docs/references/`, `runs/` ledger.
- owed: first fixture run, first hosted vs self-hosted cost row, references filled from the meta open-weight-models page and the spark model card.
- live: none. no runs yet, no costs published.

- pr open 2026-12-11 as #1; the earlier collaborator denial was session-local to the populate worker. license row now names the muse model license with the usd-20m trigger.
- 2026-12-11 harness increment WI-6/WI-7: runlog upgraded to redact, secrets, profanity, ledger, summary, and scrub; cli gained offline config, ledger, summary, and check; run ledger built at zero rows; bin/check runs the runlog gate; 18 tests pass.
- 2026-12-11 fleet and context WI-4/WI-5: fleet runner with budget, resume, truncation gate, audit, and parallel sweep; context staging with excerpt hashes, escape and git guards, and reading-order prompt; bin/check green, 26 tests pass.
- 2026-12-11 agent loop WI-3: turn loop with one JSON tool call per turn, root-bound worktree tools, max-tokens escalation to 32768, prose nudge, verifier-gated finish, ledger-shaped transcript and report rows; bin/check green, 31 tests pass.
- 2026-12-13 parity WI-13: swept every harness module against glimmer; only intentional diffs (imports, caps, adapters). ported local_cost_usd plus metered_row and a model field on Reply; bin/check green, 34 tests pass.
- 2026-12-13 WI-12 still blocked: no listener on 127.0.0.1:8000, no spark weights or server on host. glimmer measured its first run today; spark has nothing to run against yet.
- 2026-12-13 verdict recorded after a no-spend check: no ec2 instance was launched for spark (us-west-2 running set is two pre-existing t4g boxes, us-east-1 none; no p5en or p6 shape exists). readme now states the conclusion plainly: spark open is projected, not run, because the cheapest fitting shape at usd 63.296/h puts a live fixture track out of reach. no run is funded or pending.
- 2026-12-13 endpoint probe corrected same day: the earlier entry probed the wrong hugging face repo and missed the deployment partners. canonical sources are the dev.meta.ai model page and `meta-models/Muse-Spark-Open-816B-A42B`. hosted partner apis are out of scope for this lab (they would not measure the open weights); one partner attempt was made and abandoned the same day. self-host floor unchanged (about 700 gb vram nvfp4; this host has 261 gb free disk and one rocm card). path forward is projection, not live calls: `docs/cost-and-usage-projections.md` now prices ec2 shapes from the aws price list api (p5en.48xlarge usd 63.296/h fits nvfp4; p6-b200.48xlarge usd 113.9328/h; bf16 needs multi-node). no fixture row until a run is funded on purpose.
- 2026-12-11 evals WI-8: three tracks (fixture, self-host-vs-hosted smoke, paired reference) plus run-once and execute-gated rules; schema test guards version, rules, and per-track acceptance and metrics; bin/check green, 32 tests pass.
- 2026-12-12 docs WI-10/WI-11: builder-center-1 with 4 community sources, findings reconciled (scores quoted as published, runtimes agree), projections scenario-only with nulls, stale license note corrected; bin/check green.
- 2026-12-13 docs WI-10: builder-center-2 with 3 more community sources (version singularity, third-party scores, desk-side claim kept labeled); evals fixture hello-world scaffolded with prompt, reference, and a resolve-to-files test; first runs still blocked, no endpoint; bin/check green, 35 tests pass.
