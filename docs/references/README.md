# references

an archive of published sources on meta muse spark open, read before each run. each source has its own entry (url, summary, facts with numbers, conflicts with the readme).

- [official sources](official.md): meta model cards, open-weight-models page, api docs.
- builder center posts: community writing, not meta documentation. when a post and a meta page disagree, the meta page wins.

to add a source: append an entry in the same format, then update the findings below if it changes one.

## findings across sources

read 2026-12-11, from [official sources](official.md). no runs yet, so no
measured rows.

- spark open is 816b total / 42b active, moe with 256 experts and 8 active
  per token, 1,048,576-token context, multimodal input with text output.
- checkpoints: bf16 about 1.65 tb (8 x b300 class), nvfp4 about 537 gb
  (single 4-gpu blackwell node); vram floors at least 700 gb nvfp4, 2 tb
  bf16 including kv cache and overhead.
- recommended inference starting point: temperature 1.0, top_p 1.0, top_k
  disabled, reasoning effort high or xhigh for agentic work.
- license is the muse model license plus acceptable use policy, with the
  usd 20m model-as-a-service trigger. readme still says "meta
  open-weights license" and needs that fix on the next readme pass.
