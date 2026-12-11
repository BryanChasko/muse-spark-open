# official sources on muse spark open

read 2026-12-11. each entry names its url, the facts it states with numbers,
and where it conflicts with the readme or another source.

## meta docs: muse spark open overview

- url: https://dev.meta.ai/docs/muse-spark-open
- type: meta developer docs
- read: 2026-12-11
- summary: the meta model api overview for the open-weight release of muse
  spark. it covers the two ways to run it (self-host or hosted provider),
  the single model variant table, architecture notes, checkpoint weights,
  hardware floors, license links, and the launch partner list.
- facts:
  - 816b total parameters, 42b active per token.
  - sparse mixture of experts, multimodal input (text, image, audio, video),
    text output.
  - context window 1,048,576 tokens.
  - bf16 checkpoint about 1.65 tb of weights; serves on eight gpus such as
    8 x b300.
  - nvfp4 checkpoint about 537 gb of weights; serves on a single 4-gpu
    nvidia blackwell node.
  - serving needs memory past the weights for kv cache, activations, and
    runtime overhead: budget roughly 2 tb of vram for bf16.
  - license: muse model license plus acceptable use policy (links point at
    the hugging face repo).
  - self-host runtimes named: sglang, vllm, and other runtimes on the deploy
    page.
  - hosted path: call through a hosted provider api, no gpus to provision.
  - model catalogs: amazon sagemaker ai, google cloud model garden,
    microsoft foundry model catalog.
  - inference platforms: baseten, fireworks ai, groq, modal, nebius,
    together ai.
  - gateway: openrouter.
- status: read

## hugging face model card: muse-spark-open-816b-a42b-nvfp4

- url: https://huggingface.co/meta-models/Muse-Spark-Open-816B-A42B-NVFP4
- type: model card plus license text (gated weights, sign-up form required)
- read: 2026-12-11
- summary: the weight card for the nvfp4 checkpoint. it repeats the headline
  shape (816b total, 42b active, 1m context) and adds the layer-level
  architecture table, the perception encoder spec, recommended inference
  parameters, the vram floors per checkpoint, the supported frameworks, and
  the full muse model license with the revenue trigger.
- facts:
  - release date october 15, 2026.
  - 816b total, 42b active parameters; mixture-of-experts transformer with
    perception encoder.
  - context length 1m at inference.
  - language model: hidden size 8192, 62 layers, 256 experts with 8 active
    per token (top-k routing), grouped-query attention with 128 q heads and
    16 kv heads, head dim 64, gated attention with qk-norm, untied
    input/output embeddings (vocab 202,048).
  - perception encoder: 1.8b params, 50 layers, 1536 hidden dim, 16 heads,
    14x14 patch size, 4096 output dim.
  - recommended inference parameters: temperature 1.0, top_p 1.0, top_k
    disabled; reasoning effort high or xhigh for complex problem solving,
    coding, and agentic tasks.
  - vram floors: at least 700 gb for nvfp4, 2 tb for bf16.
  - supported frameworks: sglang, vllm, hugging face, tensorrt-llm,
    unsloth, llama.cpp; also runs on two mac studios with m5 ultra via mlx.
  - license: muse model license. products using the software display
    "built with muse spark open". model-as-a-service businesses with over
    usd 20m aggregate gross revenue in any consecutive 12 months must notify
    meta and sign a separate written agreement first.
- status: read

## conflicts and reconciliations

- context window: meta docs say 1,048,576 tokens, the model card says 1m.
  same figure, the card rounds. readme open question on surviving context
  stays open until a run measures it.
- readme lists "active per token unmeasured here": now measured by both
  sources as 42b active per token.
- readme said "license: meta open-weights license": the precise name from
  both sources is the muse model license plus acceptable use policy, with
  the usd 20m model-as-a-service trigger. readme fixed 2026-12-11.
- readme says multimodal lives with ember for this lab: both sources confirm
  spark open itself takes image, audio, and video input. the lab still runs
  text-only fixtures first, so no fixture change follows.
- vram floor: meta docs say "roughly 2 tb for bf16", the card says "at
  least 700 gb nvfp4, 2 tb bf16". consistent; both are floors, not measured
  rows. no measured numbers exist yet.

## dev.meta.ai model page and canonical repo, read 2026-12-13

- urls: https://dev.meta.ai/models/muse-spark-open and
  https://huggingface.co/meta-models/Muse-Spark-Open-816B-A42B
- summary: the model page lists deployment partners (aws sagemaker
  jumpstart, baseten, fireworks, google cloud model garden, groq,
  hugging face, modal, nebius, openrouter, together, azure) beside the
  download link. the canonical hugging face repo is the bf16
  `Muse-Spark-Open-816B-A42B` (65 safetensors shards); the
  `-NVFP4` repo above is the quantized variant card.
- facts: both repos gated manual, no hugging face inference provider
  mapping at read time. openrouter model id `meta/muse-spark-open`.
  attempted 2026-12-13 with the workspace key: 401 api key expired, so
  no measured row follows yet.
- conflicts: supersedes any earlier lab note that no hosted endpoint
  exists; partners host the model. hosted apis are reference only for
  this lab: the repo analyzes self-hosted shapes (see
  `docs/cost-and-usage-projections.md`), so no partner call is part of
  the run plan.
