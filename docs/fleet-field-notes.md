# fleet field notes: muse spark open

status: planned. no runs yet. every figure below is null until a run in
[runs/](../runs/README.md) measures it. unknown is null, never zero.

## what serving serves

- self-host: vllm or sglang behind an openai-compatible `/v1` endpoint
  (`SPARK_ENDPOINT`, default `http://127.0.0.1:8000/v1`). weights per
  [official sources](references/official.md): bf16 about 1.65 tb, nvfp4
  about 537 gb.
- hosted: provider api with the same chat-completions shape, key passed
  straight through and never written to disk.

## levers worth pulling

1. checkpoint: nvfp4 vs bf16 vram floor and quality delta.
2. reasoning effort: high vs xhigh on agentic tasks (card recommends high
   or xhigh; measure the token bill).
3. temperature: card default 1.0; measure pass rate before tuning.
4. max tokens floor: raise only after a truncation-blocked run says so.
5. hosted vs self-host: per-task cost math from fixture usage rows.

## measured rows

| run | path | input_tokens | output_tokens | cost_usd | wall_s | result                                                                                                                                            |
| --- | ---- | ------------ | ------------- | -------- | ------ | ------------------------------------------------------------------------------------------------------------------------------------------------- |
| -   | -    | null         | null          | null     | null   | planned: fixture hello-world, seed 20261211, blocked, no reachable endpoint (no `SPARK_ENDPOINT` set, default `http://127.0.0.1:8000/v1` refused) |

## first run plan

fixture `spark-fixture-hello-world` (seed 20261211) against the self-hosted
endpoint once it answers. the run writes `runs/<run>/` with `manifest.json`,
per-task `api.jsonl` and `report.json`, plus `summary.json`, then rebuilds
the ledger. blocked 2026-12-11: nothing listens on the default endpoint and
no `SPARK_ENDPOINT` is set in this environment.
