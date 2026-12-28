# Benchmark table

[runs.csv](runs.csv) has one row per measured request or per repeated request in
one server start. A blank field means the value was not recorded or the engine
default was used.

## Columns

| Column | Meaning |
|---|---|
| `id` | UTC start time and a run hash. A `#` suffix separates several measurements from one run. |
| `weights`, `engine`, `build` | Quantization, inference engine, and its version or commit |
| `ctx` | Allocated context in tokens, not the prompt length |
| `kv` | Cache type for keys and values of the main model |
| `draft` | Speculative decoding method and maximum draft length |
| `batch`, `ubatch` | Set explicitly. Blank means the engine default. |
| `image` | Image size in pixels when the request had one |
| `prompt_tokens`, `completion_tokens` | Actual input and output length |
| `pp_tps`, `tg_tps` | Prompt processing and generation, tokens per second. Most values come from the server, some `report` rows were timed by the client. |
| `ttft_s` | Seconds from sending the request to the first token, reasoning included |
| `peak_vram_mib` | Peak VRAM of the whole card, sampled about twice a second. Short spikes can be missed. It covers the whole server run, so rows from one run share it. |
| `peak_ram_mib` | Peak RAM used on the host. It covers other processes too. |
| `task_check` | `pass` or `fail` from the test script. For speed tests it mostly means that the request completed. |
| `source` | `registry` rows come from the automatic run log, `report` rows were copied by hand from a test report |
| `server_args` | Arguments with local paths, ports and names removed. Blank for some `report` rows; the other columns then hold the settings that matter for speed. |

## What is included

A run from the log is published when it completed, has a prompt length, PP, TG and
TTFT, and the TTFT matches prompt length divided by PP within 10%. The last rule
removes rows that mix values from different requests. Three Strata series that
stored a different TTFT, and runs whose log entry does not list the server
arguments, are left out of the automatic export. So are the ROCm tests of Qwen3.8-27B from
28 December, which sent several requests per start. Their values are added by hand.

Failed starts and stopped runs have no speeds, so they are on the
[model pages](../models/) instead.

The rows cover 4 to 28 December 2026. Earlier measurements are in
[data/](../data/README.md) for Qwen3.8-27B and in [flash-next/](flash-next/) for
Qwen3.8 Flash-Next, explained on its [model page](../models/qwen3.8-flash-next.md).

## Updating

```bash
python3 benchmarks/export.py path/to/runs.jsonl
scripts/check.sh
```

The export ends with a list of completed runs that got no row. Add a `report` row
for each one worth publishing, then move `REVIEWED_UNTIL` in `export.py` forward.
`export.py --missing path/to/runs.jsonl` prints the same list and writes nothing.

The run log itself is private. The script publishes a fixed list of fields and
stops at any model, engine, build or server flag it does not know. It cannot
recognise a secret inside a known flag, so read the diff before publishing.
