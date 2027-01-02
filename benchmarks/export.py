#!/usr/bin/env python3
"""Build benchmarks/runs.csv from a private run registry, or check the published file.

    python3 benchmarks/export.py <path/to/runs.jsonl>   # rewrite registry rows, keep report rows
    python3 benchmarks/export.py --missing <path/to/runs.jsonl>   # list new runs without a row, write nothing
    python3 benchmarks/export.py --check

Only the fields built in row() are published. An unknown model, engine, build or
weights label or server flag stops the export, so a new one is always reviewed by hand.
"""

import csv
import json
import re
import sys
from pathlib import Path

CSV = Path(__file__).with_name("runs.csv")
FIELDS = ("id date model weights engine build ctx kv draft batch ubatch image prompt_tokens "
          "completion_tokens pp_tps tg_tps ttft_s peak_vram_mib peak_ram_mib task_check source "
          "note server_args").split()

MODELS = {
    "Qwen4-35B-A3B": "Qwen4-35B-A3B",
    "Muse-Glimmer-1.5-30B": "Muse Glimmer 1.5 30B",
    "Ornith-1.5-35B-A3B (qwen35moe)": "Ornith 1.5 35B-A3B",
    "Strata-Inkling-2-Mini-ISTA-IQ3_S-256k": "Inkling 2 Mini",
    "Strata-Qwen3.8-Flash-Next-IQ3_S-256k-vision": "Qwen3.8 Flash-Next",
}
ENGINES = (("llama.cpp Vulkan", "llama.cpp Vulkan"), ("llama.cpp ROCm", "llama.cpp ROCm"),
           ("Avalon", "Avalon ROCm"), ("Strata-rdna3", "Strata-rdna3 HIP"), ("Strata", "Strata HIP"))
BUILDS = (("b13028 c8abb2d84", "b13028 (c8abb2d84)"), ("b12995 e86f02bcd", "b12995 (e86f02bcd)"),
          ("strix-halo-vulkan-mtp-test", "strix-halo MTP fork (ba5354d)"),
          ("bd30fae5f", "bd30fae5f, ROCm 10.2"),
          ("q4-lite 0.1.75.1", "0.2.28, q4-lite 0.1.75.1"),
          ("obraz 0.2.2", "strata-inkling 0.1.70"),
          ("v2.0.1 40aeb2f", "v2.0.1 (40aeb2f), local patches"),
          ("0.2.22 / Qwen 0.1.69", "0.2.22, Qwen 0.1.69"),
          ("0.2.28 / Qwen 0.1.73", "0.2.28, Qwen 0.1.73"))
WEIGHTS = (("ISTA GSQ-RCO IQ3_S", "GSQ-RCO IQ3_S"), ("GSQ-RCO IQ3_S", "GSQ-RCO IQ3_S"),
           ("UD-IQ4_XS", "UD-IQ4_XS"), ("UD-Q6_K_XL", "UD-Q6_K_XL"), ("UD-Q4_K_XL", "UD-Q4_K_XL"),
           ("AD-Q4_K/IQ4_XS", "AD-Q4_K/IQ4_XS"))
# These series store time to the visible answer and a PP averaged over two prefills.
SKIP_SERIES = {"2026-12-11-strata-rdna3", "2026-12-12-strata-rdna3-vision", "2026-12-12-strata-pool-workers"}
# Several requests per start, so the rows were copied by hand. Left out on purpose: short prompts, the draft
# limit sweep, repeats, and the TurboQuant ROCm starts stopped by the VRAM guard (see docs/qwen3.8-27b.md).
SKIP_SERIES |= {f"2026-12-28-qwen27-{name}" for name in (
    "rocm-vs-vulkan", "rocm-obrazy", "turboquant-rocm", "rocm-obrazy-gpu", "q8q4-odbior", "q8q4-kontekst",
    "rocm-odbior-koncowy")}
# Runs up to here were compared with runs.csv by hand. Move the date after each review.
# Left out on purpose: 7d3482f1171b and 3850285b5e1c, same-day 240k repeats of published Qwen4 rows.
# Nemo: two 240k report rows below the same context limit. Short checks are on the model page.
# Flash-Next: none of 56 requests triggered the parser edge case.
SKIP_SERIES |= {"2026-12-31-nemo-vision-0248", "2026-12-31-flash-next-parser"}
REVIEWED_UNTIL = "2026-12-31T22:30"
DROP_ARGS = {"--host", "--port", "--alias", "--verbosity", "-lv", "--timeout", "--sleep-idle-seconds"}
ALLOWED_ARGS = set("""
    --batch-size --cache-prompt --cache-ram --cache-reuse --cache-type-k --cache-type-k-draft
    --cache-type-v --cache-type-v-draft --chat-template-kwargs --ctx-size --draft --draft-conf
    --draft-fallback --draft-model --draft-tap --expert-cache
    --expert-profile --fit --flash-attn --gpu-layers --gpu-layers-draft --jinja --kv --kv-offload
    --kv-resident --kv-unified --max-context --metrics --min-p --mmproj --model --moe-cache-cpu-share
    --moe-cache-mib --mtp --mtp-draft-vocab --n-cpu-moe --native --native-dense-gguf --no-context-shift --no-webui
    --pack --parallel --ple --ple-gguf --ple-io --predict --prefill --presence-penalty
    --prompt-cache-spread --reasoning --reasoning-budget --reasoning-effort --reasoning-format
    --repeat-penalty --serve --spec --spec-draft-model --spec-draft-n-max --spec-draft-n-min
    --spec-draft-n-ubatch --spec-draft-p-min --spec-draft-ubatch-size --spec-min-p --spec-type --temp
    --top-k --top-p --ubatch-size --vision --vision-reader --vram-reserve-mib
    -b -c -ctk -ctkd -ctv -ctvd -fa -m -ncmoe -ngl -np -ot -ub
""".split())
NOTES = {
    "3860464bf1b4": "False negative of the answer checker, speed is valid",
    "3ad614e2b601": "Separate 128k request in this start was refused by the model; this 32k row is valid",
    "8d55224b7861": "Separate 128k request in this start was refused by the model; this 32k row is valid",
    "0383db049932": "Client failed after the measurement, answer not checked",
    "d78d61d0b9d5": "Image reader on the CPU; text request; task_check fails on one misread image out of 8",
    "9925a7ecae5d": "Image reader on the GPU; text request; task_check fails on one misread image out of 8",
}


def label(value, table, anchored=False):
    for prefix, public in table:
        if value.startswith(prefix) if anchored else prefix in value:
            return public
    raise SystemExit(f"Unknown label, add it by hand: {value!r}")


def clean_args(args):
    out, skip = [], False
    for arg in map(str, args):
        if skip:
            skip = False
        elif arg in DROP_ARGS:
            skip = True
        elif not out and arg.startswith(("/", "llama-server")):
            continue  # the binary
        elif re.match(r"--?[a-zA-Z]", arg) and arg not in ALLOWED_ARGS:
            raise SystemExit(f"Unknown server flag, review it by hand: {arg.split('=')[0]}")
        else:
            out.append(arg.rsplit("/", 1)[-1] if arg.startswith(("/", ".../")) else arg)
    return out


def after(args, *names):
    found = [args[i + 1] for i, a in enumerate(args[:-1]) if a in names]
    return found[-1] if found else ""


def draft(args):
    kind = after(args, "--spec-type")
    if after(args, "--draft") == "dflash2":
        return f"DFlash2, max {after(args, '--spec')}" if "--spec" in args else "DFlash2"
    if "--mtp" in args:
        return f"MTP, max {after(args, '--spec')}"
    if kind in ("", "none"):
        return "off"
    names = {"draft-mtp": "MTP", "draft-dflash2": "DFlash2", "ngram-map-k": "n-gram"}
    text = " + ".join(names[k] for k in kind.split(","))
    limit = after(args, "--spec-draft-n-max")
    return f"{text}, max {limit}" if limit else text


def coherent(prompt, pp, ttft, slack=1.1):
    """True when TTFT and PP describe the same request."""
    return 0.9 <= ttft / (prompt / pp) <= slack


def row(run):
    m = run.get("metrics") or {}
    if run["source"] != "own" or run["termination"] != "completed" or run["series"] in SKIP_SERIES:
        return None
    if not all(m.get(k) for k in ("prompt_tokens", "pp_tps", "tg_tps", "ttft_s")):
        return None
    if not coherent(m["prompt_tokens"], m["pp_tps"], m["ttft_s"]):
        return None
    if any("argv.json" in str(a) for a in run["config"]["server_args"]):
        return None  # the log points to a file instead of listing the arguments
    args = clean_args(run["config"]["server_args"])
    stamp, tail = run["run_id"].split("-")[0], run["run_id"].rsplit("-", 1)[1]
    image = re.search(r"obrazem.*?(\d+x\d+)|(1 obraz PNG 96x96)", run["test"])
    return {
        "id": f"{stamp}-{tail}", "date": run["started_utc"][:10],
        "model": MODELS.get(run["model"]) or label(run["model"], ()),
        "weights": label(run["quant"], WEIGHTS), "engine": label(run["engine"], ENGINES, anchored=True),
        "build": label(run["build"], BUILDS), "ctx": run["ctx"],
        # Strata's --kv int8 is logged as q8_0; publish the engine's own name.
        "kv": "int8/int8" if after(args, "--kv") == "int8" else f"{run['kv']['k']}/{run['kv']['v']}", "draft": draft(args),
        "batch": after(args, "-b", "--batch-size"), "ubatch": after(args, "-ub", "--ubatch-size"),
        "image": (image[1] or "96x96") if image else "",
        "prompt_tokens": round(m["prompt_tokens"]), "completion_tokens": round(m["completion_tokens"]),
        "pp_tps": round(m["pp_tps"], 1), "tg_tps": round(m["tg_tps"], 1), "ttft_s": round(m["ttft_s"], 2),
        "peak_vram_mib": round(m["peak_vram_mib"]) if m.get("peak_vram_mib") else "",
        "peak_ram_mib": round(m["peak_ram_mib"]) if m.get("peak_ram_mib") else "",
        "task_check": run["task_result"], "source": "registry", "note": NOTES.get(tail, ""),
        "server_args": " ".join(args),
    }


def unpublished(runs, rows):
    """Completed runs after the last review that have no row, so nothing is dropped silently."""
    tails = {r["id"].split("-", 1)[1].split("#")[0] for r in rows}
    return [r for r in runs if r["source"] == "own" and r["termination"] == "completed"
            and r["started_utc"] > REVIEWED_UNTIL and r["run_id"].rsplit("-", 1)[1] not in tails]


def missing(runs):
    for r in unpublished(runs, read()):
        print(f"NOT PUBLISHED: {r['run_id']} {r['series']} {r['test']}")


def load(registry):
    return [json.loads(line) for line in Path(registry).read_text().splitlines() if line.strip()]


def read():
    if not CSV.exists():
        return []
    with CSV.open(newline="") as file:
        reader = csv.DictReader(file)
        assert reader.fieldnames == FIELDS, "unexpected columns"
        return list(reader)


def check():
    rows = read()
    assert rows and len({r["id"] for r in rows}) == len(rows), "empty file or duplicate id"
    for r in rows:
        for key in ("date", "model", "weights", "engine", "build", "source"):
            assert r[key], (r["id"], key)
        assert r["source"] in ("registry", "report"), r["id"]
        # Report rows are picked by hand; their TTFT may include image encoding.
        slack = 1.1 if r["source"] == "registry" else 1.2
        assert coherent(float(r["prompt_tokens"]), float(r["pp_tps"]), float(r["ttft_s"]), slack), r["id"]
        assert not re.search(r"/home/|\.lan\b|(^|\s)/", r["server_args"] + " " + r["note"]), r["id"]
    print(f"runs.csv: {len(rows)} rows ok")


def export(registry):
    runs = load(registry)
    rows = [r for r in map(row, runs) if r] + [r for r in read() if r["source"] == "report"]
    with CSV.open("w", newline="") as file:
        writer = csv.DictWriter(file, FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(sorted(rows, key=lambda r: r["id"]))
    check()
    missing(runs)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--missing":
        sys.exit(missing(load(sys.argv[2])))
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    check() if sys.argv[1] == "--check" else export(sys.argv[1])
