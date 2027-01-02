# Local LLMs on a Radeon RX 7900 XTX

What runs on one 24 GB RDNA3 card with 64 GB of system RAM, how fast, with which
flags, and what failed. Everything was measured on one desktop with
`llama.cpp` (Vulkan and ROCm), Strata, Avalon and EXL3.

The full table is [benchmarks/runs.csv](benchmarks/runs.csv): one row per
measurement, with build, context, KV type, speeds, memory and server arguments.
GitHub can search inside it.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/overview-dark.svg">
  <img src="charts/overview-light.svg" width="880" alt="Generation and prompt speed of nine setups at about 250,000 input tokens. The table below has these numbers and one shorter run.">
</picture>

## What runs at long context

One representative row per setup, with the prompt processed from scratch.
PP is prompt processing and TG is generation, both in tokens per second. TTFT is
the time to the first token.

| Model | Weights and engine | Prompt tokens | PP | TG | TTFT | Peak VRAM | Details |
|---|---|---:|---:|---:|---:|---:|---|
| Qwen4-35B-A3B | GSQ-RCO IQ3_S, Strata-rdna3 with local patches, DFlash2 | 240,014 | 5596 | 245 | 43 s | 19.5 GiB | [page](models/qwen4-35b-a3b.md#strata-rdna3) |
| Qwen4-35B-A3B | GSQ-RCO IQ3_S, llama.cpp Vulkan, MTP | 240,015 | 1272 | 112 | 189 s | 21.8 GiB | [page](models/qwen4-35b-a3b.md) |
| Qwen4-35B-A3B | GSQ-RCO IQ3_S, Avalon ROCm, no draft | 240,014 | 4294 | 100 | 56 s | 20.8 GiB | [page](models/qwen4-35b-a3b.md#avalon) |
| Qwen3.8 Flash-Next | GSQ-RCO IQ3_S, Strata-rdna3, MTP | 256,646 | 3082 | 80 | 84 s | 22.5 GiB | [page](models/qwen3.8-flash-next.md) |
| Qwen3.8 Flash-Next | GSQ-RCO IQ3_S, Strata HIP, MTP | 256,688 | 2025 | 70 | 127 s | 21.7 GiB | [page](models/qwen3.8-flash-next.md) |
| Muse Glimmer 1.5 30B | UD-Q4_K_XL, llama.cpp ROCm, DFlash2 | 243,683 | 587 | 37 | 415 s | 21.9 GiB | [page](models/muse-glimmer-1.5-30b.md) |
| Inkling 2 Mini | GSQ-RCO IQ3_S, Strata HIP, DFlash2 | 226,978 | 757 | 25 | 300 s | 20.8 GiB | [page](models/inkling-2-mini.md) |
| NemoChonk Nano 95B-A7B | Ultra, Strata HIP 0.1.100, lookup | 239,948 | 1922 | 60 | 125 s | 22.9 GiB | [page](models/nemochonk-nano-95b.md) |
| Qwen3.8-27B | UD-Q4_K_XL, llama.cpp ROCm, MTP, no projector | 130,096 | 530 | 34 | 246 s | 23.4 GiB | [notes](docs/qwen3.8-27b.md#december-2026-rocm-instead-of-the-vulkan-fork) |
| Qwen3.8-27B | UD-Q4_K_XL, llama.cpp Vulkan fork, MTP | 130,096 | 314 | 30 | 415 s | 22.9 GiB | [notes](docs/qwen3.8-27b.md#december-2026-check) |
| Qwen3.8-27B | GSQ-RCO IQ3_S, llama.cpp Vulkan fork, MTP | 253,887 | 183 | 18 | not recorded | 21.7 GiB | [notes](docs/2026-09-gsq-iq3s-vs-q4.md#actual-long-input-on-gsq) |

[Ornith 1.5 35B-A3B](models/ornith-1.5-35b-a3b.md) was tested up to 32k tokens.

## Read this before you compare numbers

- This is not a ranking. The rows use different weights, prompts, engines and answer
  lengths. Most are single runs, so treat a difference of a few percent as noise.
- A completed run means the server returned tokens. It says nothing about answer
  quality unless the page mentions a check.
- Many 512-token generations ignored the end-of-text token. The tail can repeat,
  and repeated text makes speculative decoding look faster. Muse wrote 76 tok/s when
  it continued a table of hex constants and 37 tok/s when it answered a question
  about code of similar length, on a newer build and with a longer answer.
- The Qwen4 answer on Strata-rdna3 had only 76 tokens. Longer answers ranged from 193
  to 345 tok/s, depending on the text. [Details](models/qwen4-35b-a3b.md#strata-rdna3).
- With a reasoning budget, both Strata engines process a Flash-Next prompt twice, so
  visible text comes much later. [Details](models/qwen3.8-flash-next.md).
- The 254k row for the 27B model is from September, on an older CPU with 32 GB of
  RAM. Its prompt took 23 minutes to process. The 130k rows are from December and are
  not in the chart, because their prompt is shorter.
- The table is a selection, not every run. The rules are in
  [benchmarks/README.md](benchmarks/README.md).

## Findings and error messages

- **`unknown projector type: muse-glimmer-1.5`.** llama.cpp b13028 rejects the
  Muse projector. [b13584 loads it](models/muse-glimmer-1.5-30b.md#images).
- **`image_token_count 1 placeholders vs 207 image tokens`.** NemoChonk image
  requests failed on Strata 0.2.35 with Control 0.1.85 and
  [worked with Control 0.1.87 and NemoChonk 0.1.88](models/nemochonk-nano-95b.md#images).
- **MTP on Avalon dropped generation to 12.7 tok/s.** The draft cache type
  `-ctkd q4_0` moved an operation to the CPU.
  [`-ctkd q8_0` fixed it](models/qwen4-35b-a3b.md#avalon).
- **Vulkan generated faster than ROCm for Qwen4** in llama.cpp b13028: 1.55 to 1.95
  times as fast at 32k and 128k with IQ4_XS, and 2.26 times at 241k with IQ3_S and
  an image. [Same-build comparison](models/qwen4-35b-a3b.md#vulkan-or-rocm).
- **ROCm processed long Qwen3.8-27B prompts faster than our Vulkan fork**, by 69% at 130k
  tokens, in setups that also differ in cache type and slots.
  [Numbers and settings](docs/qwen3.8-27b.md#december-2026-rocm-instead-of-the-vulkan-fork).
- **`no FlashAttention vector kernel compiled for K/V types q8_0-q4_0`.** Add the pair to
  [`GGML_CUDA_FA_QUANTS`](docs/qwen3.8-27b.md#building-the-q8_0q4_0-attention-kernels),
  also for HIP builds.
- **A smaller MTP draft ubatch saved 1.8 GiB of VRAM** at 256k context.
  [Numbers](models/qwen4-35b-a3b.md#mtp-settings-at-256k).
- **MTP made Ornith slower on a Vulkan fork and faster on ROCm.**
  [Numbers](models/ornith-1.5-35b-a3b.md).
- **Qwen4 put Chinese characters into Polish answers.** A small negative logit
  bias [removed them in our sample](models/qwen4-35b-a3b.md#chinese-characters-in-other-languages).
- **Flash-Next runs with 32 GB of RAM** in llama.cpp and EXL3.
  [Settings, speeds and a crash workaround](models/qwen3.8-flash-next.md#32-gb-of-ram).
- **An undervolt can change answers without a crash.**
  [How we check for it](docs/output-stability.md).
- **`GGML_VK_DISABLE_MMVQ=0` disables MMVQ.** The variable is
  [read by presence, not by value](docs/rejected-settings.md#ggml_vk_disable_mmvq-responds-to-presence-not-value).
- **KV cache quantization, reasoning budgets and long-context counting errors** on
  Qwen3.8-27B are in [context and quality](docs/context-and-quality.md).

## Hardware

| | |
|---|---|
| GPU | Radeon RX 7900 XTX 24 GB (Navi 31, gfx1100) |
| GPU profile | 272 W power cap, -75 mV, 2200 MHz maximum, see [power and undervolt](docs/power-and-undervolt.md) |
| CPU | Ryzen 7 5700X since the evening of 5 December 2026, Ryzen 5 5600 before |
| RAM | 64 GB in November and December, 96 GB on 30 and 31 October, 32 GB before that |
| OS | Bazzite (Fedora based), Mesa RADV for Vulkan |

The August and September build is pinned in [docs/setup.md](docs/setup.md).

## Layout

```
models/                  one page per model: settings, results, failures
benchmarks/              runs.csv, its column guide and the export script
docs/                    the Qwen3.8-27B study, start with docs/qwen3.8-27b.md
data/ prompts/ scripts/  raw data and tools for that study
charts/                  charts and the script that draws them
```

`scripts/check.sh` validates the data, the links and the numbers quoted in
`models/`.

This repository was called `rx7900xtx-qwen3.8-27b-tuning`. GitHub redirects the old
address. The former front page is now [docs/qwen3.8-27b.md](docs/qwen3.8-27b.md).

## License

Code and `docs/` are MIT, see [LICENSE](LICENSE). Measurements in `data/` and
`benchmarks/`, this page and the text in `models/` are
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). `prompts/` contains
llama.cpp source under [its own license](prompts/LICENSE.llama.cpp).
Model weights are not included.

Results from another card are welcome as an issue.
[CONTRIBUTING.md](CONTRIBUTING.md) lists what to include.
