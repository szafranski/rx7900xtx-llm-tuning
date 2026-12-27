# Ornith 1.5 35B-A3B on an RX 7900 XTX

Tested on 6 December 2026 with `Ornith-1.5-35B-A3B-AD-Q4_K-IQ4_XS-Shisa-12K-MTP-Q4_0.gguf`,
fully in VRAM. The longest prompt was 32,768 tokens.

A file with this exact name is in
[BillFan666/Ornith-1.5-35B-A3B-ADQ4-Shisa12K-MTP-GGUF](https://huggingface.co/BillFan666/Ornith-1.5-35B-A3B-ADQ4-Shisa12K-MTP-GGUF).
We did not record a hash to confirm that it is the same one.

| Engine | Draft | Prompt | PP | TG | TTFT s | Peak VRAM MiB | Run |
|---|---|---:|---:|---:|---:|---:|---|
| llama.cpp Vulkan, MTP fork | off | 32,768 | 1807.4 | 117.3 | 18.13 | 19930 | `c15104acea1a` |
| llama.cpp Vulkan, MTP fork | MTP, max 2 | 32,768 | 1481.0 | 79.8 | 22.13 | 20408 | `4b98e7f15e63` |
| llama.cpp Vulkan, MTP fork | MTP, max 3 | 32,768 | 1481.1 | 96.5 | 22.12 | 20726 | `da6b47972755` |
| llama.cpp ROCm b12995 | off | 32,768 | 3072.8 | 84.9 | 10.66 | 20471 | `aa467cf5ea11` |
| llama.cpp ROCm b12995 | MTP, max 2 | 32,768 | 2835.7 | 115.6 | 11.56 | 21324 | `d43d18e35d52` |

Each row is the second of two 32k requests with 512 generated tokens.

- Without a draft, Vulkan generated 38% faster and ROCm processed the prompt 70%
  faster.
- MTP raised generation by 36% on ROCm. On the Vulkan fork it lowered it by 32%.
  Draft acceptance was 62% on ROCm and 33% on Vulkan, so the two backends were
  not drafting equally well.
- The Vulkan build is a [fork](https://github.com/drluoto/llama.cpp) at commit
  `ba5354d`, not upstream. These rows do not compare upstream backends.

## Command

ROCm with MTP:

```bash
llama-server -m Ornith-1.5-35B-A3B-AD-Q4_K-IQ4_XS-Shisa-12K-MTP-Q4_0.gguf \
  -ngl 999 -fa on -c 34816 -np 1 --fit off \
  --spec-type draft-mtp --spec-draft-n-max 2
```

## Larger ubatch

In `llama-bench` without a draft, `-ub 2048` raised prompt speed by 28 to 32% for
prompts of 2048 tokens and longer, and used about 1.75 GiB more VRAM. On ROCm
generation did not change. On a second Vulkan fork (TurboQuant) it cut generation
at 32k from 133 to 82 tok/s, so `-ub 512` or `1024` was the better choice there.
