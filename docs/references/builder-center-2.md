# community writing on muse spark open, part 2

community writing, not meta documentation. when a post and a meta page
disagree, the meta page wins. when either disagrees with a measured run in
`runs/`, the run is reported next to the published figure. read 2026-12-13
via search snippets; full bodies not re-read.

## metaamuse model page: one version, no successor

- url: https://metaamuse.com/models/spark-open/
- summary: model index page: as of december 3, 2026 there is one version
  of muse spark open, with no new checkpoint, deprecation date, or
  successor announced.
- facts: single version as of 2026-12-03. one-command hugging face
  inference endpoints plus sglang and vllm; llama.cpp quants 2-bit to
  8-bit.
- conflicts: none; version singularity matches official.md.

## artificialwatch model page: third-party scores

- url: https://artificialwatch.com/model/muse-spark-open
- summary: model index with third-party scores: lm arena 1,522.1,
  livebench 48.5, vals ai 45.4, artificial analysis 24.9, epoch ai 155.4.
  bench index 12 of 17 open-weights models.
- facts: 816b total / 42b active, 1.8b perception encoder, 1m context,
  text image video audio in, text out, reasoning low through xhigh
  default xhigh, bf16 and nvfp4 weights gated under the muse model
  license.
- conflicts: third-party scores are not meta scores and not lab rows;
  quote with the source named. the 1.8b perception encoder matches the
  official card figure.

## jootc release brief: desk-side claim and license note

- url: https://jootc.com/en/p/202610196739
- summary: release brief repeating the 816b figure and the license terms,
  plus the striking claim that the model can run on a desk with two apple
  mac studios powered by m5 ultra.
- facts: 816 total parameters. license muse model license plus acceptable
  use policy.
- conflicts: the two-mac-studio claim is press-reported, not measured
  here; the official vram floors say 700 gb nvfp4 minimum. keep both
  labeled until a run settles it.
