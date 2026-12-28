# Inkling 2 Mini on an RX 7900 XTX

Tested from 6 to 13 December 2026 on Strata HIP with the DFlash2 drafter. Two
weight formats: GSQ-RCO IQ3_S and the larger SQv2-20.

Downloads: [IQ3_S](https://huggingface.co/ISTA-DASLab/Inkling-2-Mini-GSQ-RCO-GGUF),
[SQv2-20 and the vision file](https://huggingface.co/strata-engine/Inkling-2-Mini-Strata),
[DFlash2 drafter](https://huggingface.co/strata-engine/Inkling-2-Mini-DFlash2).

| Weights | Context, KV | Draft | Prompt | Output | PP | TG | TTFT s | Run |
|---|---|---|---:|---:|---:|---:|---:|---|
| IQ3_S | 65,536, fp16 | DFlash2 | 34,078 | 125 | 1518.6 | 54.3 | 22.67 | `aeced464fbb2#iq3s` |
| IQ3_S | 262,144, fp16 | DFlash2 | 38,231 | 512 | 1366.2 | 50.6 | 28.11 | `04077602a7fd#38k` |
| SQv2-20 | 65,536, fp16 | DFlash2 | 34,078 | 134 | 1705.5 | 66.2 | 20.26 | `aeced464fbb2#sqv2` |
| IQ3_S | 262,144, fp16 | DFlash2 | 129,977 | 512 | 1034.7 | 63.9 | 125.86 | `6955bc7f886a#draft-on` |
| IQ3_S | 262,144, fp16 | off | 129,977 | 512 | 1035.9 | 24.7 | 125.72 | `6955bc7f886a#draft-off` |
| SQv2-20 | 131,072, fp8 | DFlash2 | 129,996 | 10 | 931.4 | 20.2 | 139.73 | `44ec8a893afb#sqv2-128k` |
| IQ3_S | 262,144, fp16 | DFlash2 | 226,978 | 512 | 756.6 | 24.7 | 300.0 | `04077602a7fd` |

- The draft pair at 130k asked for a list of numbers. The model accepted all 444
  drafted tokens, so 63.9 tok/s is a best case and not a normal speed.
- SQv2-20 generated 22% faster than IQ3_S in one pair at 34k and used about 7 GiB
  more VRAM (21.64 against 14.60 GiB peak).
- The 20.2 tok/s row comes from 10 tokens.
- The 227k result was repeated four times: PP 755 to 757, TG 24.1 to 24.9.

## SQv2-20 crossed our VRAM limit at 256k

We stop a test when free VRAM stays under 700 MiB for three samples. SQv2-20 hit
that limit during prompt processing in three setups:

| Context, KV | Stopped at | Lowest free VRAM |
|---|---|---:|
| 262,144, fp8 | 200,704 of 260,016 prompt tokens | 423 MiB |
| 262,144, fp16 | 94,720 of 260,016 prompt tokens | 357 MiB |
| 131,072, fp16 | 94,720 of 129,996 prompt tokens | 358 MiB |

The engine did not run out of memory by itself, so the real limit may be a little
higher. The 131,072 context with fp8 finished with 1.9 GiB free.

## Engine arguments

```
--native Inkling-2-Mini-GSQ-RCO-IQ3_S.gguf --max-context 262144 --parallel 1
--kv fp16 --kv-offload off --draft dflash2
--vision Inkling-2-Mini-Vision-v2.strata --vision-reader gpu
```

Engine: [Strata](https://github.com/Niko1221/Strata) with strata-inkling 0.1.70
for the 130k and 227k IQ3_S rows, and 0.1.73 for the rest.
