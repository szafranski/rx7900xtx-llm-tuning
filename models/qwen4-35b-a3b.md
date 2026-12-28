# Qwen4-35B-A3B on an RX 7900 XTX

Tested from 4 to 28 December 2026. All experts fit in VRAM with IQ3_S and IQ4_XS
weights. The n-gram table (`per_layer_token_embd`, 20.3 GiB in Q8_0) stays in
system RAM as a memory-mapped file.

## Command

262,144 context with images and MTP, llama.cpp b13028 Vulkan:

```bash
llama-server \
  -m Qwen4-35B-A3B-GSQ-RCO-IQ3_S-00001-of-00002.gguf \
  --ple Qwen4-35B-A3B-engram-Q8_0.gguf_file \
  --mmproj mmproj-Qwen4-35B-A3B-BF16.gguf \
  -ot per_layer_token_embd=CPU -ngl 999 --fit off -fa on -np 1 \
  -c 262144 -b 2048 -ub 1024 -ctk q8_0 -ctv q8_0 \
  --spec-type draft-mtp --spec-draft-n-max 2 --spec-draft-n-ubatch 256 \
  -ctkd q4_0 -ctvd q4_0 --no-context-shift --jinja
```

Weights: [ISTA-DASLab GSQ-RCO](https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF).
The n-gram table comes from [unsloth](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF).

## Strata-rdna3

Tested on 28 December. It gave the highest PP and TG we have recorded for this model
at 240k, but the engines ran with different draft settings and the answer was short.
[Strata-rdna3](https://github.com/nicejunjie/Strata-rdna3) v2.0.1 (`40aeb2f`), GSQ-RCO
IQ3_S, DFlash2, 262,144 context, int8 KV. The image encoder ran on the CPU in the runs
below, up to the [image reader comparison](#image-reader-on-the-cpu-or-the-gpu). All
experts were in VRAM.

| Prompt | Output | PP | TG | TTFT s | Peak VRAM MiB | Run |
|---:|---:|---:|---:|---:|---:|---|
| 25,746 | 96 | 5942.3 | 254.8 | 4.36 | 19927 | `d737935fda4d#26k` |
| 240,014 | 76 | 5596.4 | 245.0 | 43.03 | 19927 | `d737935fda4d#240k` |

- Both answers are short. TG depends on how well the draft fits the text. In the same
  run, 1,536-token answers reached 334.5 tok/s for code, 192.7 for Polish prose and
  345.1 for a follow-up on the cached 240k prompt.
- The 240,014-token prompt is the one used in the [Avalon](#avalon) table.
- `--kv-grow` crashed at start with a GPU memory access fault. We run without it.
- We patched the build locally: kernels for GGUF tensor types 18 and 22, a fix for
  answers lost when the thinking ended with a quote or a backtick, and a server-side
  logit bias. The unpatched release may not run these weights.
- 25 of 25 tool-call tasks passed. In a blind check of Polish answers, Strata
  without the draft made as many language errors as Avalon (8.7 and 9.2 per 10,000
  characters).

### Image reader on the CPU or the GPU

Same day, same engine arguments, 262,144 context. Only the image reader differs. One run
per variant, so treat the numbers as single observations. Our first build had only the
CPU reader; the GPU (HIP) reader for gfx1100 had to be built separately.

| | CPU reader | GPU reader |
|---|---:|---:|
| Median TTFT, six small images, s | 4.59 | 0.40 |
| TTFT, large 4K screenshot (4,148 prompt tokens), s | 94.61 | 5.04 |
| VRAM used when ready, MiB | 19689 | 21735 |
| Lowest free VRAM during the run, MiB | 4724 | 2678 |
| Code answer, TG | 334.3 | 334.5 |
| 240,048-token text prompt, PP / TG | 5575 / 233.0 | 5608 / 233.2 |
| Run | `d78d61d0b9d5` | `9925a7ecae5d` |

- The GPU reader costs about 2 GiB of VRAM. Text speed was similar in these two runs.
- Both variants misread the same one of 8 images. That single image is why both runs
  have `task_check=fail` in [runs.csv](../benchmarks/runs.csv); the speeds are valid.
- Both rows in runs.csv have identical server arguments because the reader is set in the
  engine config. The `note` column says which is which.
- Later single checks with the GPU reader: two 4K screenshots in one question gave 8 of 8
  values, two image requests sent together were both correct, and a photo was described
  mostly right. Long sessions were not tested.

## Vulkan or ROCm

Same llama.cpp build (b13028), UD-IQ4_XS weights, `-ub 512`, 131,072 prompt
tokens, 512 out, one run each.

| Backend | Draft | PP | TG | TTFT s | Peak VRAM MiB | Run |
|---|---|---:|---:|---:|---:|---|
| Vulkan | off | 1357.0 | 80.3 | 96.62 | 21680 | `25843633608a` |
| ROCm | off | 1367.1 | 43.8 | 95.9 | 22073 | `43d8070b785c` |
| Vulkan | MTP, max 2 | 1231.8 | 105.7 | 106.43 | 23154 | `0bebfc26b632` |
| ROCm | MTP, max 2 | 1262.8 | 54.1 | 103.83 | 23635 | `11ca6a33dd58` |

With IQ3_S weights, a 1280x800 image and 241,000 tokens the gap was larger:

| Backend | PP | TG | TTFT s | Peak VRAM MiB | Run |
|---|---:|---:|---:|---:|---|
| Vulkan | 1456.9 | 71.6 | 165.5 | 21290 | `a1195ab34cd3` |
| ROCm | 1059.6 | 31.7 | 227.54 | 21902 | `0f7ffde1bcb0` |

At 32,768 tokens ROCm processed the prompt 10% faster (2389 against 2166 tok/s)
and Vulkan generated 66% faster (94 against 57 tok/s), medians of two
without MTP. With MTP, generation was 129 tok/s on Vulkan and 83 on ROCm.

## Ubatch 1024 at 128k

Vulkan, UD-IQ4_XS, 131,072 prompt tokens.

| Ubatch | Draft | PP | TG | TTFT s | Peak VRAM MiB | Run |
|---:|---|---:|---:|---:|---:|---|
| 512 | off | 1356.7 | 80.5 | 96.64 | 21738 | `d7f40c1f3881` |
| 1024 | off | 1772.1 | 80.0 | 74.0 | 21932 | `b116f16fc993` |
| 1024 | MTP, max 2 | 1615.6 | 106.3 | 81.16 | 23844 | `cb60443acb06` |

Raising ubatch from 512 to 1024 cut the wait by 23 s.

## MTP settings at 256k

Vulkan, GSQ-RCO IQ3_S, `-ub 1024`, about 240,000 prompt tokens, 512 out.

| Draft max | Draft ubatch | PP | TG | TTFT s | Peak VRAM MiB | Draft accepted | Run |
|---:|---:|---:|---:|---:|---:|---:|---|
| off | - | 1489.7 | 70.2 | 161.16 | 21239 | - | `c4a5ebd926e1` |
| 2 | default | 1293.3 | 83.1 | 185.64 | 24241 | 61% | `91cab6a733aa` |
| 2 | 512 | 1316.8 | 96.0 | 182.32 | 23113 | 72% | `9a085e1c5332` |
| 2 | 256 | 1271.7 | 112.0 | 188.78 | 22373 | 92% | `e834d86a1175` |
| 3 | 256 | 1304.7 | 81.7 | 184.0 | 22368 | 55% | `70869bd18b33` |

- `--spec-draft-n-ubatch 256` lowered peak VRAM by 1.8 GiB. The default left only
  319 MiB free.
- The TG differences follow draft acceptance, and the prompts differed between
  runs. Do not read them as a speedup from ubatch itself.
- MTP slows down the prompt. For short answers after a 240k prompt the run
  without a draft finished first.

## Larger weights

UD-Q6_K_XL fits at 262,144 context when 24 layers of experts go to RAM
(`-ncmoe 24`).

| Prompt | PP | TG | TTFT s | Peak VRAM MiB | Run |
|---:|---:|---:|---:|---:|---|
| 119,985 | 793.0 | 42.7 | 151.46 | 16974 | `b5ef912ccbde` |
| 240,012 | 723.9 | 40.3 | 331.73 | 20565 | `0fde129f93df` |

## Avalon

[Avalon](https://github.com/freriadoc/Avalon) `bd30fae5f` on ROCm 10.2, GSQ-RCO
IQ3_S, the same 240,014-token prompt in each run.

| Draft | Draft K cache | Batch / ubatch | PP | TG | TTFT s | Peak VRAM MiB | Run |
|---|---|---|---:|---:|---:|---:|---|
| MTP, max 2 | q4_0 | 2048 / 1024 | 2897.5 | 12.7 | 82.88 | 21755 | `4d6e08c13e39` |
| off | - | 2048 / 1024 | 3233.4 | 100.4 | 74.28 | 20371 | `9fa97056ed12` |
| off | - | 4096 / 4096 | 4294.0 | 100.2 | 55.94 | 21286 | `d2b14a18c1a8` |
| MTP, max 2 | q8_0 | 4096 / 4096 | 4055.0 | 150.9 | 59.24 | 22574 | `0831c72fc9b0` |

**Why MTP was slow.** The draft's index cache inherits `-ctkd`. Avalon's GPU
version of `QSA_DECODE` accepts F32, F16 and Q8_0 for that cache, but not Q4_0, so
the operation ran on the CPU. Use `-ctkd q8_0`. Changing only this flag, with a
64k context and two 1,504-token prompts, moved the operation to the GPU and raised
TG from about 35 to 159 and 167 tok/s with the same draft acceptance. The table
above also changes the batch size between the two MTP rows.

**Slow start.** `--load-mode none` cut the time until the server was ready from
about 100 s to 11 s.

**Check the answers.** At temperature 0 this setup repeated itself on a short raw
prompt, and changing batch size or MTP changed the text. Vulkan also looped on a
raw prompt and answered normally through the chat template. In one large coding
task Avalon passed 0 of 9 basic check groups and Vulkan 5 of 9, one attempt each
with different effective reasoning budgets. One template syntax error in Avalon's
code caused several of its failures. That is too little data to blame the engine,
but do your own quality test before relying on it.

## Chinese characters in other languages

With the IQ3_S weights on Avalon, 7 of 40 Polish answers contained Chinese
characters in the visible text, 8 of 40 when reasoning is counted. A logit bias of
-3 on every token with Han characters gave 0 of 40. About half of the answers in
both groups hit the output limit, so their endings are unknown. A hard ban also
gave 0 of 40, but it damaged Chinese text that tool calls had to copy.

Sending the bias list with every request added about 10% to the 95th percentile
TTFT. Setting it once at server start with `-l TOKEN_ID-3` avoided that (0.265 s
against 0.268 s without a bias). In that second test 4 of 12 answers had Chinese
characters without the bias and 0 of 12 with it.
