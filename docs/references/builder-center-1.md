# community writing on muse spark open, part 1

community writing, not meta documentation. when a post and a meta page
disagree, the meta page wins. when either disagrees with a measured run in
`runs/`, the run is reported next to the published figure. read 2026-12-12
via search snippets; full bodies not re-read.

## whatworks.dev release brief

- url: https://whatworks.dev/t/meta-muse-spark-open-weights
- summary: release brief for the october 15, 2026 weights release: 816b
  total, 42b active, 1m context, built for coding and agentic work.
- facts: release date 2026-10-15. launch runtimes: sglang, vllm,
  tensorrt-llm, transformers, llama.cpp, mlx, unsloth.
- conflicts: none with the readme; matches official.md headline numbers.

## aicoder release report

- url: https://aicoder.com/news/news-20261016-meta-muse-spark-open-816b-open-weights
- summary: release report with the meta scorecard at xhigh effort and the
  architecture table (256 experts per layer, top-8 routing, 62 layers,
  hidden 8192, 1,048,576 context).
- facts: reported scores deepSWE 60.0 percent, mcp-atlas 89.2, jobbench
  61.8. 62 layers, hidden 8192, 256 experts with 8 active per token.
- conflicts: benchmark figures are meta-reported, not independently
  measured; this lab quotes them as published until runs/ says otherwise.

## university-365 hardware brief

- url: https://www.university-365.com/post/muse-spark-open-meta-s-816b-open-weight-agent-model-and-the-hardware-it-takes-to-run
- summary: hardware-focused brief: deployment floor of four to eight
  blackwell gpus, license stops short of open source.
- facts: floor 4 to 8 blackwell gpus. meta comparison table places the
  model first on mcp-atlas 89.2 and jobbench 61.8 among eight open-weight
  models. last tested 2026-11-19, re-check trigger-based (max 6 months).
- conflicts: none with the readme; the gpu floor matches official.md
  vram guidance in shape.

## codersera run guide

- url: https://codersera.com/blog/muse-spark-open-complete-guide-2026/
- summary: practical run guide: license, hardware, and launch commands for
  sglang and vllm. notes the model leads on agentic tool-use benchmarks
  while trailing kimi k3 and glm 5.3 on coding.
- facts: supported engines sglang, vllm, tensorrt-llm, transformers,
  unsloth, llama.cpp. sglang launch via `pip install sglang` then
  `python3 -m sglang.launch_server`.
- conflicts: relative coding rank (behind kimi k3, glm 5.3) is press
  synthesis of the card's own comparisons, not a new measurement.
