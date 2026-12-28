# NemoChonk Nano 95B-A7B on an RX 7900 XTX

Tested from 20 to 22 December 2026 with the Ultra pack on
[Strata](https://github.com/Niko1221/Strata) HIP. The Ultra and Vision files are in
[strata-engine/NemoChonk-Nano-95B-A7B-Preview-Strata](https://huggingface.co/strata-engine/NemoChonk-Nano-95B-A7B-Preview-Strata).

The model does not fit in VRAM. The engine keeps 22 to 36% of the experts on the
card and the rest in RAM. At 256k it reached the 50 GiB container memory limit we had set. The host has 64 GB.
We did not look for the minimum.

| Setup | Prompt | Output | PP | TG | TTFT s | Run |
|---|---:|---:|---:|---:|---:|---|
| Text, 0.1.85 | 31,913 | 256 | 982.3 | 54.9 | 32.65 | `b3dc49e22239#32k` |
| Text, 0.1.85 | 245,629 | 8 | 706.9 | 52.1 | 347.8 | `b3dc49e22239#245k` |
| Text, 0.1.88 | 60,213 | 300 | 1089.2 | 57.5 | 55.66 | `e97237ec1a18#60k` |
| Text, 0.1.88 | 239,948 | 300 | 803.0 | 49.4 | 299.38 | `e97237ec1a18#240k` |
| 4K image at the end, encoder on CPU, 0.1.88 | 241,212 | 172 | 632.9 | 48.2 | 443.1 | `0da8c25316ba#241k-image-cpu` |
| 4K image at the end, encoder on GPU, 0.1.88 | 241,212 | - | 602.2 | 44.3 | 403.3 | `2d033b811dd6#241k-image-gpu` |

The 245k request was a needle test and the answer was correct. Its TG comes from
8 tokens, so do not compare it with the 240k row. On one identical 240k request our
0.1.88 profiles read the prompt 13 to 14% faster than our 0.1.85 profile and generated
11 to 13% slower. Memory settings and the number of experts in VRAM differed too, so
this does not isolate the version. With an 8,192 context the model generated about
62 tok/s on short prompts.

## Engine arguments

```
--model NemoChonk-Nano-95B-A7B-Ultra.strata --ctx 262144
--vision NemoChonk-Nano-95B-A7B-Vision.strata --vision-mode gpu
```

The VRAM reserve is a separate Control setting, `vram_reserve_mib`.

## Image encoder on CPU or GPU

| | CPU encoder | GPU encoder |
|---|---:|---:|
| `vram_reserve_mib` | 1024 | 3840 |
| First token for a 3840x2160 image | 65.6 s | 4.7 s |
| TG, short text | 66.7 | 58.1 |
| TG after 241k tokens | 48.2 | 44.3 |
| Experts in VRAM | 33.4% | 22.5% |

Use the GPU encoder if you send images often, and the CPU encoder if you mostly
work with text.

The reserve matters. With the encoder on the GPU, 2048 MiB ran out of our safety
margin on a 4K image, and 2560 MiB did so on a 1600x1600 image. A square image
costs more than a 4K frame here, because the engine splits it into 55x55 cells
instead of 31x55. The run with 3840 MiB handled both.

## Images

With Control and NemoChonk 0.1.85 from Strata 0.2.35, our image request failed:

```
image_token_count 1 placeholders vs 207 image tokens
```

The template inserted one image placeholder while the engine expected one per
grid cell. Control 0.1.87 expands it. With that version and NemoChonk 0.1.88 the
same image worked.

## Tokenizer error at first start

```
the model's tokenizer is missing (/tokenizer/vocab.json); run setup again
```

We had mounted the tokenizer directory read-only and Control could not create
`vocab.json`. Generate the tokenizer directory first, then mount the result.
