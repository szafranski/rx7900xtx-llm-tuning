# Tuning Qwen3.8-27B on a Radeon RX 7900 XTX

> August and September 2026, on the earlier Ryzen 5 5600 / 32 GB host, plus [December checks](#december-2026-check) on Vulkan and [ROCm](#december-2026-rocm-instead-of-the-vulkan-fork). Other models are in the [main README](../README.md).

A measurement log from tuning a single 24 GB RDNA3 card for local LLM
inference: power cap, undervolt, clock limit, speculative decoding, KV cache
types, context length. Raw per-request data, the scripts that produced it, and
an English write-up of what each number does and does not support.

Hardware and build pins are in [docs/setup.md](setup.md). Everything here
comes from one machine.

## What is worth reading here

| | |
|---|---|
| [September: GSQ IQ3_S vs Q4, including actual 254K input](2026-09-gsq-iq3s-vs-q4.md) | About 4.77 GiB less VRAM, no general speedup. One cold 254K-input request completed with medium reasoning and MTP at 21.70 GiB total VRAM. Separate build and methodology from the August measurements below. |
| [A gate that detects a bad undervolt by what the model *says*](output-stability.md) | The usual check is "it didn't crash and tok/s held". Ours failed silently at -150 mV, so that check would have passed it. |
| [2.00x from speculative decoding on a dense model](speculative-decoding.md) | And why a published null result on a mixture-of-experts model of similar size is also correct. |
| [`ngram-map-k` is invisible to single-shot benchmarks](speculative-decoding.md#the-n-gram-component-only-pays-off-across-turns) | Neutral on one request, -21% wall time across a ten-turn session. |
| [A 128K window is not equally usable for every task](context-and-quality.md#the-window-is-not-usable-to-the-same-degree-for-every-task) | Same facts, more filler: at 120K key retrieval held at 14/16 while counting scattered entries reached 0/16, by undercounting in every one of these reasoning-off runs. Asked to list those entries instead, the model names the complete set two thirds of the time and still miscounts them, so this is mostly bad arithmetic over what it can see. A needle pass measures the part that survives. |
| [Turning reasoning on erased every one of those errors, and there are two ways to make it cheaper](context-and-quality.md#reasoning-on-the-errors-above-do-not-appear-at-all) | 64/64 against 19/64 on the same 120K material, at 17.3x the median latency and ~2500 reasoning tokens per counting answer. Effort `low` and a reasoning budget of 512 both hold the score for a third to a fifth of the tokens, and they are [not the same kind of lever](context-and-quality.md#two-levers-one-soft-and-one-hard): the effort level is an instruction in the prompt that the model declined in 6 of 32 counting queries and that invalidates the whole prompt cache, while the budget is a hard cap the server closes itself. |
| [Neither KV cache type is deterministic, and one is markedly less so](context-and-quality.md#neither-cache-type-is-deterministic) | Same prompt, same seed, greedy: the next-token distribution moves by up to 0.0017 with `q8_0` and 0.0144 with `turbo4`. Output-hash gates are only as sensitive as the decoded text. |
| [Energy per token misleads when the setting changes the token count](power-and-undervolt.md#energy-per-token-is-the-wrong-metric-when-the-setting-changes-the-token-count) | The setting with the best J/token cost up to 4.8x more energy per answer. |
| [`GGML_VK_DISABLE_MMVQ=0` disables MMVQ](rejected-settings.md#ggml_vk_disable_mmvq-responds-to-presence-not-value) | It is read with `getenv` and branches on presence. Cost us 9.1% of decode. |

## What is not new here

Worth saying up front, because the headline numbers are not the contribution.

Roughly 2x from speculative decoding on a dense model is consistent with what
others have published. That undervolting this card improves efficiency at a
small throughput cost is widely reported anecdotally, and our figures line up
with those reports. Neither is presented as a discovery.

The part we could not find an existing writeup of, and went looking for, is a
check that an undervolt did not quietly change inference output. The advice we
found treats "no crash, same tok/s" as sufficient. On this card an offset past
-100 mV silently stopped taking effect without crashing anything, so that check
would have reported success. What we built instead, and what it does and does
not establish, is [docs/output-stability.md](output-stability.md).

## Headline numbers

Speculation and stability figures come from a 30-minute soak at
272 W / -75 mV / 2200 MHz, 128K context, 1200 tokens per request. The power
figures come from the cap and clock sweeps, two runs per setting, on identical
generated text. Every row names its file in `data/manifest.csv`.

| | |
|---|---:|
| decode, no speculation | 23.8 tok/s |
| decode, `draft-mtp,ngram-map-k` | 47.6 tok/s |
| board power vs stock 303 W | -9.9% |
| energy per token vs stock | -7.9% (-13.9% with the clock cap) |
| throughput cost of the cap | -2.2% |
| junction max over 30 minutes | 86 C |
| perplexity before / after soak | 5.9335 / 5.9335 |

![Speculative decoding during the soak](../charts/speculation-soak.svg)

![Throughput moves, generated text does not](../charts/output-stability.svg)

## December 2026 check

Measured on 28 December 2026 with the Ryzen 7 5700X, 64 GB of RAM and a newer commit
of the same fork (`tqp-v0.4.0`, `bcb85fc`). UD-Q4_K_XL weights, 147,456 context, KV
`q8_0`/`turbo4`, `draft-mtp,ngram-map-k` with a maximum of 3, projector loaded. One run
per length, a question about source code, 1024 tokens out, nothing cached.

| Prompt | PP | TG | TTFT s | Draft accepted | Run |
|---:|---:|---:|---:|---:|---|
| 26,004 | 592.3 | 48.4 | 43.93 | 592/903 | `9aa04c2c6ccb#26k` |
| 130,096 | 313.6 | 30.3 | 414.98 | 601/936 | `9aa04c2c6ccb#130k` |

Peak VRAM for the whole server run was 23,429 MiB, with about 1.1 GiB free. Both
answers were cut at the token limit, the first one while still reasoning, and were
not graded.

## December 2026: ROCm instead of the Vulkan fork

Also measured on 28 December 2026, with upstream llama.cpp b13584 (`30b3543c9`) built for
HIP and gfx1100 on ROCm 7.14.1. Same weights, batch 4096, `draft-mtp,ngram-map-k` with a
maximum of 3, and nothing cached. The run IDs are in
[runs.csv](../benchmarks/runs.csv), and every row is a single request.

| Setup | Prompt | PP | TG | TTFT s | Run |
|---|---:|---:|---:|---:|---|
| Vulkan fork, `q8_0`/`turbo4`, 147,456 context, 2 slots, projector | 26,004 | 592.3 | 48.4 | 43.93 | `9aa04c2c6ccb#26k` |
| ROCm, `q8_0`/`q8_0`, 131,584 context, 1 slot, no projector | 26,004 | 804.6 | 56.2 | 32.34 | `ab42c23de4d4#26k` |
| ROCm, `q8_0`/`q4_0`, 131,072 context, 1 slot, projector | 26,004 | 809.2 | 51.6 | 32.16 | `6294bb54fa5d#26k` |
| ROCm, `q8_0`/`q4_0`, 147,456 context, 1 slot, projector, ubatch 512 | 26,004 | 804.9 | 47.1 | 32.32 | `4cd6a3046f20#26k` |
| Vulkan fork, as above | 130,096 | 313.6 | 30.3 | 414.98 | `9aa04c2c6ccb#130k` |
| ROCm, `q8_0`/`q8_0`, as above | 130,096 | 529.8 | 34.3 | 245.61 | `ab42c23de4d4#130k` |
| ROCm, `q8_0`/`q4_0`, 131,072 context, as above | 119,519 | 552.7 | 30.7 | 216.28 | `6294bb54fa5d#120k` |
| ROCm, `q8_0`/`q4_0`, 147,456 context, as above | 139,890 | 536.7 | 27.6 | 260.69 | `4cd6a3046f20#140k` |

On the same prompts, ROCm processed 26,004 tokens 36% faster and 130,096 tokens 69%
faster. This compares two complete setups, not only the backends: the cache type for
values, context, slots and projector differ. Generation differed by 16% and 13% in the
`q8_0`/`q8_0` run, but the later ROCm runs were close to the Vulkan numbers. The answers
and draft acceptance differ in each run, so we do not claim a generation speedup.

In short tests with a draft maximum of 2, 3, 4 and 5, no value was best on both backends.
We kept 3.

### Building the q8_0/q4_0 attention kernels

`q8_0` keys with `q4_0` values take less VRAM than `q8_0` for both. The main and draft
caches took 3,536 MiB at a 131,072 context, against 4,642 MiB with `q8_0`/`q8_0` at
131,584. That made room for the projector on the GPU. A default b13584 build has no vector
attention kernel for this pair. The source converts both to f16 in that case and its own
warning calls this slow. Add the pair at build time:

```
-DGGML_CUDA_FA_QUANTS="q4_0-q4_0;q8_0-q8_0;f16-f16;bf16-bf16;f8_e4m3-f8_e4m3;q8_0-q4_0"
```

The option also applies to HIP builds, despite its name. The list is the default one plus
`q8_0-q4_0`. Prompt speed matched `q8_0`/`q8_0`. We did not time the default build with
this pair, so the gain from the extra kernel is unknown. We also did not run
`test-backend-ops` for it.

The model returned three of three markers from the 119,519, 130,995 and 139,890-token
prompts. That is a retrieval check, not proof that `q4_0` values leave quality unchanged.

### VRAM

These numbers are for one slot and the projector on the GPU.

| Context | ubatch | Lowest free VRAM | Desktop |
|---:|---:|---:|---|
| 131,072 | 1024 | 977 MiB | display off |
| 139,264 | 512 | 610 MiB | display on |
| 147,456 | 512 | 815 MiB | display off |

With no model loaded, the desktop used about 450 MiB with the display on. We estimate that
147,456 would leave about 495 MiB free with the display on, close to our 512 MiB reserve.
We did not test that. We chose 139,264 for a larger margin and measured it with the
display on.

TurboQuant on ROCm did not fit within that reserve. The same fork, built for HIP with two
slots, left 24 MiB free at a 147,456 context and 40 MiB at 131,072, so our guard stopped
it. Its recurrent state buffer took 1,197 MiB, against 326 MiB in b13584 with two slots.
With one slot and the experimental `--gdn-replay` flag the buffer shrank to 324 MiB, but
the guard still stopped it when the 26k prompt started.

### Images

A 3840x2160 image took 36.26 s to the first token with the projector on the CPU
(`5946155d8ba9#image-4k`) and 3.40 s on the GPU (`0a37fd59fd90#image-4k`). Encoding alone
took 33.5 s and 0.53 s. The CPU run had a 131,584 context, one slot and a draft maximum of
4. The GPU run had 98,304, two slots and a maximum of 3.

The two builds resize large images differently. One 3840x2160 test image became 2,074
tokens in b13584 and 4,080 in the fork. ROCm read 9 of 10 five-digit numbers in small print
and swapped two digits in the tenth (`7541276c1873#small-print`). The fork read all 10
(`d64bee209aa3#small-print`). One image cannot show whether the token count caused it.

## Configuration we settled on

This is the August and September setup on the Vulkan fork.

GPU, applied at boot by `scripts/amdgpu-profile.sh` with read-back verification
and rollback:

```
power cap  272 W     (factory 303 W; never raised)
undervolt  -75 mV
max SCLK   2200 MHz
ASPM       default
```

Server:

```
--ctx-size 131072 --n-gpu-layers 99
--cache-type-k q8_0 --cache-type-v turbo4
--cache-type-k-draft q8_0 --cache-type-v-draft turbo4
--ubatch-size 1024 --batch-size 4096 --parallel 1 --threads 10
--temp 0.6 --top-p 0.95 --top-k 20 --min-p 0.05
--spec-type draft-mtp,ngram-map-k
--spec-draft-n-max 3 --spec-draft-p-min 0.60
--reasoning on --reasoning-effort medium
--reasoning-budget 8192 --reasoning-format deepseek
--mmproj mmproj-Q8_0.gguf --image-min-tokens 1024
```

Set `RADV_PERFTEST=nogttspill`. Do not set `GGML_VK_DISABLE_MMVQ` at all, not
even to `0`.

That is a single-stream configuration, which is what almost everything here was
measured against. Serving several agents from one server needs `--parallel` above
1 and `--kv-unified`, and behaves differently enough to be worth its own file:
[docs/concurrency.md](concurrency.md). Those runs are held to a lower
standard than the rest, and say so.

`turbo4` and `ngram-map-k` exist only in the fork this was built from;
[docs/setup.md](setup.md#which-results-depend-on-the-fork) separates the
fork-dependent results from the ones that do not depend on the fork.

## Limitations

- One card, one machine, one model. Nothing here addresses silicon variation.
- Several results depend on a `llama.cpp` fork and cannot be reproduced upstream.
- The quality gate scored 24/24 in every condition. That is a ceiling, not a
  win, and is [reported as such](context-and-quality.md#the-quality-gate-hit-its-ceiling).
- Sample sizes are small and stated per file in `data/manifest.csv`.
- Our first repeatability gate was wrong. The
  [corrected one](output-stability.md#why-position-by-position-and-not-run-against-run)
  is what produced the results above.

## Layout

```
docs/     the write-up, one file per topic
data/     raw per-request records, one file per experiment
          manifest.csv maps every file to the experiment, the GPU profile in
          effect, the producing script, its record count and its SHA-256
prompts/  the fixed prompts and replayed session the benchmarks use
scripts/  the benchmark harness and the GPU profile script
charts/   SVG charts and make_charts.py, which regenerates them from data/
```

Every figure quoted in `docs/` names the file it came from. If one does not,
that is a bug worth reporting.

Start with [docs/setup.md](setup.md), then
[docs/methodology.md](methodology.md) if you intend to trust a number, then
whichever result file you came for.

`scripts/check.sh` re-validates the data files, rebuilds the manifest and the
charts, and fails if anything committed is stale.

## Reusing this

Scripts and code under `scripts/` and `charts/` are MIT; see [LICENSE](../LICENSE).
Measurements under `data/` are CC BY 4.0; see
[data/LICENSE](../data/LICENSE). The scripts are commented in Polish; `docs/` is
the English account of what they do.

Everything here remains one machine's measurements. If you reproduce any of it
on another card, an issue is welcome; [CONTRIBUTING.md](../CONTRIBUTING.md) says
what makes such a report readable.
