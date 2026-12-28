# Muse Glimmer 1.5 30B on an RX 7900 XTX

Tested from 20 to 28 December 2026 with unsloth's UD-Q4_K_XL weights and the
DFlash2 Q4_K_M drafter on llama.cpp ROCm. Model and drafter fit in VRAM with a
262,144-token context and q8_0 KV cache.

The weights, the drafter and the projector are in
[unsloth/Muse-Glimmer-1.5-30B-GGUF](https://huggingface.co/unsloth/Muse-Glimmer-1.5-30B-GGUF).
For images use llama.cpp [b13584](https://github.com/ggml-org/llama.cpp/releases/tag/b13584) or newer.

## Command

```bash
llama-server \
  --model Muse-Glimmer-1.5-30B-UD-Q4_K_XL.gguf \
  --spec-draft-model dflash-Muse-Glimmer-1.5-30B-Q4_K_M.gguf \
  --spec-type draft-dflash2 --spec-draft-n-max 5 \
  --ctx-size 262144 --parallel 1 --gpu-layers 999 --gpu-layers-draft 999 \
  --flash-attn on --fit off \
  --cache-type-k q8_0 --cache-type-v q8_0 \
  --cache-type-k-draft q8_0 --cache-type-v-draft q8_0 \
  --batch-size 2048 --ubatch-size 1024 --cache-ram 0 --no-context-shift --jinja \
  --chat-template-kwargs '{"reasoning_effort":"low"}'
```

For images add `--mmproj <projector> --mmproj-offload --image-max-tokens 1024`.

## Long prompts

| Build | Prompt | Output | PP | TG | TTFT s | Peak VRAM MiB | Run |
|---|---:|---:|---:|---:|---:|---:|---|
| b13028 | 120,000 | 256 | 731.7 | 83.0 | 164.02 | 21134 | `3637bed41580#120k` |
| b13028 | 245,000 | 256 | 582.6 | 76.3 | 420.59 | 21134 | `3637bed41580#245k` |
| b13584, question about code | 59,997 | 1024 | 813.5 | 46.8 | 73.84 | 22442 | `1c026f001404#60k` |
| b13584, question about code | 243,683 | 1024 | 586.9 | 37.4 | 415.49 | 22442 | `1c026f001404#240k` |
| b13584, image at the end | 250,008 | 98 | 578.7 | 65.4 | 432.5 | 23218 | `d7a99cf5015f#250k-image` |

The first two prompts were raw code cut inside a table of hex constants. The
output continued that table, which is easy to draft. The next two asked a question
about the code, with a newer build, longer answers, the projector loaded and reasoning
effort `medium`. They are closer to normal work. DFlash2 acceptance was 25% and 27%.
The last request read a code from a 3840x2160 image after 249,000 tokens of text and
answered correctly.

## Batch size

60,005-token code prompt, 256 tokens out, context 262,144, one run each.

| Batch / ubatch | PP | TG | TTFT s | Peak VRAM MiB | Run |
|---|---:|---:|---:|---:|---|
| 512 / 512 | 765.7 | 50.9 | 78.38 | 20132 | `a5d0a6b528e6#code-60k` |
| 2048 / 512 | 793.7 | 53.6 | 75.61 | 20325 | `fca2a31ee90d#code-60k` |
| 2048 / 1024 | 833.2 | 56.7 | 72.03 | 21249 | `4d463116126e#code-60k` |
| 2048 / 2048 | 841.4 | 52.2 | 71.33 | 23050 | `7683753bd08d#code-60k` |

`2048/2048` was 1% faster than `2048/1024` for prompts and used 1.8 GiB more
VRAM. We kept `2048/1024`.

## Draft length

About 16,000 prompt tokens, 1024 tokens out, one run each.

| DFlash2 max | Code TG | Documentation TG | Draft accepted, code / docs | Runs |
|---:|---:|---:|---|---|
| 2 | 51.5 | 56.4 | 61% / 71% | `d9396ff92d4f` |
| 4 | 64.6 | 70.5 | 47% / 54% | `e5f7a81653e7` |
| 6 | 62.8 | 76.6 | 31% / 41% | `11babe2fc0ad` |
| 8 | 56.2 | 70.3 | 26% / 36% | `ac60e0e0fb6c` |

Four to six was the best range. We use 5, which we did not test in this series.

## q8_0 or f16 KV cache

On six real code and documentation prompts from 2,000 to 60,000 tokens, f16
changed TG by between -7% and +15%, with different answers in each pair. There
was no consistent winner. f16 used about 0.4 GiB more VRAM at a 65,536 context.

## Images

b13028 does not know the Muse projector and exits during loading:

```
mtmd_init_from_file: error: load_hparams: unknown projector type: muse-glimmer-1.5
srv    load_model: failed to load multimodal model, '/projector/mmproj.gguf'
srv  server_run_i: exiting due to model loading error
```

b13584 (`30b3543c9`) loads it. With `--image-max-tokens 1024` the projector's
compute buffer was 262 MiB, against 1434 MiB with a limit of 4096. A 3840x2160
image became 1008 tokens and large text on it was read correctly. We did not test
small print or photos.

Reasoning can use the whole output limit. One request with a 512-token limit
returned no visible text. A later test with a 4096 limit and simpler questions
worked.
