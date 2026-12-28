# Qwen3.8 Flash-Next on an RX 7900 XTX

The model does not fit in VRAM: the engine keeps part of the experts on the card
and the rest in RAM. The December results use GSQ-RCO IQ3_S weights and a host with
64 GB of RAM. Peak RAM use on the host was 56 to 58 GiB, so 64 GB is a tight fit.

If you have [32 GB of RAM](#32-gb-of-ram), see the IQ3_XXS and EXL3 results below.

Downloads: [GSQ-RCO GGUF](https://huggingface.co/ISTA-DASLab/Qwen3.8-Flash-Next-GSQ-RCO-GGUF) (IQ3_S and
IQ3_XXS), [EXL3 2.50 bpw](https://huggingface.co/r0b0tlab/Qwen3.8-Flash-Next-EXL3-2.50bpw),
[MTP head for llama.cpp](https://huggingface.co/drluoto/Qwen3.8-Flash-Next-MTP-GGUF).
Engines: [Strata](https://github.com/Niko1221/Strata), [Strata-rdna3](https://github.com/nicejunjie/Strata-rdna3),
[rocm_exl3](https://github.com/CarouselAether/rocm_exl3).

## Strata at 257k tokens

The four upstream runs generated 512 tokens each, one request per server start.
The Strata-rdna3 run differs: it handled a 33k request first, had a reasoning
budget of 128 tokens and an output limit of 1536. The 257k prompt did not use the
prompt cache.

| Engine | Prompt | PP | TG | TTFT s | Peak VRAM MiB | Run |
|---|---:|---:|---:|---:|---:|---|
| Strata 0.2.22 | 256,688 | 1994.2 | 70.2 | 129.03 | 22264 | `fc5524ff22e1` |
| Strata 0.2.22 | 256,688 | 2034.4 | 66.6 | 126.49 | 22262 | `b83605495870` |
| Strata 0.2.28 | 256,688 | 2013.1 | 66.5 | 127.84 | 22263 | `7fc0c214286f` |
| Strata 0.2.28 | 256,688 | 2025.0 | 69.9 | 127.09 | 22263 | `c9fc5f06cd11` |
| Strata-rdna3, images on | 256,646 | 3081.5 | 80.5 | 83.97 | 23070 | `66ba286235cd#256k` |
| Strata-rdna3 | 256,688 | 3136.8 | 85.1 | 82.17 | 24100 | `4ee0faa06cda#B2-256k` |

Versions 0.2.22 and 0.2.28 performed the same within the spread of two runs.
[Strata-rdna3](https://github.com/nicejunjie/Strata-rdna3) (commit
`c3869ba76ecc`) returned the first reasoning token 45 s sooner, but visible text
came only after 167 s, because it processed the prompt twice. The next section
explains why. The run with images enabled had no reasoning budget, processed the
prompt once and showed visible text after 90 s. It used `--vram-reserve-mib 3072`,
and its summary stopped unfinished when the context was full. With the different settings, its TG is not directly comparable.

## Strata and Strata-rdna3 at 33k tokens

Same session, order A, B, A, B, with a reasoning budget of 128 tokens.

| Engine | PP, first prefill | TG | First token s | First visible text s | Run |
|---|---:|---:|---:|---:|---|
| Strata 0.2.28 | 1517.2 | 73.8 | 22.87 | 40.36 | `1a9c64d149b3#A1` |
| Strata-rdna3 | 2711.7 | 84.8 | 12.57 | 25.36 | `f7262ac44542#B1` |
| Strata 0.2.28 | 2087.2 | 73.8 | 16.23 | 33.80 | `bfc8f240876d#A2` |
| Strata-rdna3 | 2008.3 | 77.3 | 19.19 | 31.64 | `4ee0faa06cda#B2` |

With images enabled, Strata-rdna3 reached PP 2193.2, TG 84.7 and a first token after
15.45 s on the same text (`f69244790ceb#32k`).

Both engines process the whole prompt a second time when the reasoning budget
closes the thinking phase. That is why visible text comes so much later than the
first token. On average Strata-rdna3 showed visible text after 28.5 s and Strata
after 37.1 s. Both solved 3 of 3 short quality tasks.

Strata-rdna3 needs a VRAM reserve here. With `--vram-reserve-mib 512` and `1024`
free VRAM fell under our safety limit during loading. `1536` worked and left
about 460 MiB free.

## Strata arguments

```
--serve --pack packs/iq3_s
--native Qwen3.8-Flash-Next-GSQ-RCO-IQ3_S-00001-of-00002.gguf
--ple-gguf Qwen3.8-Flash-Next-GSQ-RCO-IQ3_S-00002-of-00002.gguf
--expert-profile expert-profile.bin --expert-cache auto
--max-context 262144 --kv int8 --kv-resident 32768
--mtp mtp/rt --spec 3 --spec-min-p 0.5
--ple-io direct --prefill 8192 --vram-reserve-mib 3072 --vision
```

Strata-rdna3 ran as
`rdna3/run.py iq3-1gpu --no-vision --prompt-cache 0 --vram-reserve-mib 1536`.

## llama.cpp b13028 ROCm

One cold start with a 65,536 context and `--moe-cache-mib 512` took 61.9 s until
the server was ready and generated 20 tok/s on a short prompt. A cold Strata start
took 47.5 s. The first requests ran with a cold expert cache, so this is not a
warm-speed comparison.

## CPU upgrade

Going from a Ryzen 5 5600 to a Ryzen 7 5700X did not speed up Strata 0.2.22 at
32.8k tokens. The medians of three requests were PP 2100 before and 2067 after,
TG 66.4 before and 61.9 after.

## 32 GB of RAM

October 2026, Ryzen 5 5600. Two setups worked in short tests.

### llama.cpp with an expert cache

GSQ-RCO IQ3_XXS weights, llama.cpp `f2cc7282`, ROCm 7.14.1, 65,536 context, q8_0 KV,
`-b 1024 -ub 1024`, thinking off, 512 tokens out, container limit 28 GiB. Mean of
two uncached requests per row.

| `--moe-cache-mib` | Prompt | PP | TG | Lowest free RAM GiB | Data |
|---:|---:|---:|---:|---:|---|
| 0 | 64,035 | 612.0 | 13.3 | 2.31 | [json](../benchmarks/flash-next/moe-cache-65k-ab-2026-10-12/comparison.json) |
| 512 | 64,035 | 610.3 | 17.4 | 1.78 | [json](../benchmarks/flash-next/moe-cache-65k-ab-2026-10-12/comparison.json) |

The 512 MiB expert cache raised generation by 31% and left less free RAM. The prompt
was synthetic, and we did not test long sessions this way.

### EXL3 2.50 bpw

32,768 context, thinking on (medium) and off, two conversations each with real tool
calls. All 36 normal requests succeeded, and four requests longer than the context
got the expected HTTP 400. Rates are medians per request.

| Thinking | Longest prompt | PP | TG | Lowest free RAM GiB | Lowest free VRAM MiB | Data |
|---|---:|---:|---:|---:|---:|---|
| medium | 28,009 | 442.2 | 23.9 | 3.78 | 13.1 | [json](../benchmarks/flash-next/exl3-pi32k-stability-2026-10-02/pi32k-summary.json) |
| off | 28,462 | 465.3 | 23.8 | 3.86 | 13.2 | [json](../benchmarks/flash-next/exl3-pi32k-stability-2026-10-02/pi32k-summary.json) |

Only 13 MiB of VRAM was free, which leaves no room for anything else on the card. The run
needed a patched `libhsa` and these settings:

```bash
export EXL3_BC_ATTN=0
export MALLOC_MMAP_THRESHOLD_=1048576
export MALLOC_TRIM_THRESHOLD_=131072
export MALLOC_ARENA_MAX=2
# engine: -cs 32768 -cq 8,8 -mcs 288 -mct 6 -chunk_size 1024 -rcs 0.125
```

**Crash when the prompt prefix changes.** The server exited with code 139 in
`bc_attn.py:586`, `ext.BC_Attention.run`, in all four configurations we could run.
With `EXL3_BC_ATTN=0` the same sequence passed twice. We did not find the root cause.
Clean `main` (`871dce3`) crashed too, and we did not test the workaround there.
[Crash](../benchmarks/flash-next/exl3-pi32k-stability-2026-10-02/gpu-fault-repro-summary.json),
[workaround](../benchmarks/flash-next/exl3-pi32k-stability-2026-10-02/bcattn-off-summary.json).

**RAM growth.** Over eight different 13k prompts the process heap grew by 1952 MiB.
With the three `MALLOC_` settings it grew by 98 MiB at the same speed. This was a
short test, one run per variant, and it does not rule out a slow leak.
[Data](../benchmarks/flash-next/exl3-pi32k-stability-2026-10-02/ram-growth-summary.json).

## How much context fits with an image and 64 GB of RAM?

We tested up to 244,484 input tokens with an image. On 3 November an older Strata
build finished that request under a 57 GiB container limit, with little memory to
spare:

| Prompt | Output | PP | TG | Peak anonymous + shared memory GiB | Lowest free RAM GiB | Data |
|---:|---:|---:|---:|---:|---:|---|
| 244,484 | 512 | 944.2 | 57.7 | 53.35 | 5.19 | [json](../benchmarks/flash-next/strata-common-64gb-2026-11-08/physical-64gb.json) |

The container hit its limit and the kernel had to reclaim memory, but nothing was
killed. Other programs on the same host reduce the margin.

On 29 November two newer builds ran the same 237k request with an image. One start
each, IQ3_S, int8 KV, MTP 3, image encoder on the CPU, 512 tokens out. The
257k results at the top of this page had no image.

| Strata | Prompt | PP | TG | Lowest free RAM GiB | Peak VRAM GiB | Data |
|---|---:|---:|---:|---:|---:|---|
| 0.2.18 | 237,242 | 1926.2 | 68.5 | 3.63 | 22.35 | [json](../benchmarks/flash-next/strata-hip-ab-2026-11-29/comparison.json) |
| 0.2.22 | 237,242 | 2063.4 | 64.8 | 4.07 | 22.32 | [json](../benchmarks/flash-next/strata-hip-ab-2026-11-29/comparison.json) |

## llama.cpp with 96 GB of RAM

30 October, IQ3_S, llama.cpp `f2cc7282`, ROCm 7.14.1, 131,072 context, q8_0 KV,
`-b 1024 -ub 1024`.

**MTP did not pay off.** With a draft length of 3, the whole request took longer at
every length from 8k to 123k. This needed a local fix for a draft crash. One run per
row, 512 MiB expert cache, 512 tokens out.

| Draft | Prompt | PP | TG | Whole request s | Data |
|---|---:|---:|---:|---:|---|
| off | 32,768 | 573.1 | 14.35 | 92.8 | [json](../benchmarks/flash-next/flashnext-iq3s-cache-mtp-context-2026-10-30/mtp-ab.json) |
| MTP, max 3 | 32,768 | 522.3 | 15.71 | 95.3 | [json](../benchmarks/flash-next/flashnext-iq3s-cache-mtp-context-2026-10-30/mtp-ab.json) |
| off | 122,880 | 438.5 | 12.79 | 320.2 | [json](../benchmarks/flash-next/flashnext-iq3s-cache-mtp-context-2026-10-30/mtp-ab.json) |
| MTP, max 3 | 122,880 | 403.1 | 12.77 | 344.9 | [json](../benchmarks/flash-next/flashnext-iq3s-cache-mtp-context-2026-10-30/mtp-ab.json) |

**Prompt reuse works.** On real source files, a follow-up that reused 102,452 cached
tokens started in 5 s instead of 247 s. 2048 MiB expert cache, no MTP, short answers.

| Prompt | New tokens | TTFT s | TG | Data |
|---:|---:|---:|---:|---|
| 102,400 | 102,400 | 247.21 | 17.3 | [json](../benchmarks/flash-next/flashnext-iq3s-cache-mtp-context-2026-10-30/real-context.json) |
| 103,983 | 1,531 | 4.98 | 16.7 | [json](../benchmarks/flash-next/flashnext-iq3s-cache-mtp-context-2026-10-30/real-context.json) |

## About the older data

The October and November numbers come from the former
`rx7900xtx-qwen3.8-flash-next-tuning` repository. The linked files are reduced to
measurements and settings. The full log is private, and some prompts are not
available, so those runs cannot be repeated exactly. We left out the September
llama.cpp results because the build had a correctness bug that was fixed later.
