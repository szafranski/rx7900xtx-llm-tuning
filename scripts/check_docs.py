#!/usr/bin/env python3
"""Check local Markdown links and the numbers quoted from benchmarks/."""

import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COLUMNS = {"Prompt": "prompt_tokens", "Output": "completion_tokens", "PP": "pp_tps",
           "PP, first prefill": "pp_tps", "TG": "tg_tps", "TTFT s": "ttft_s",
           "First token s": "ttft_s", "Peak VRAM MiB": "peak_vram_mib"}
errors = []


def anchors(path):
    text = re.sub(r"^```.*?^```", "", path.read_text(), flags=re.S | re.M)
    seen, out = {}, set()
    for title in re.findall(r"^#+ +(.+?)\s*$", text, flags=re.M):
        title = re.sub(r"\[([^]]*)\]\([^)]*\)", r"\1", title)
        slug = re.sub(r"[^\w\- ]", "", title.lower()).replace(" ", "-")
        seen[slug] = seen.get(slug, -1) + 1
        out.add(f"{slug}-{seen[slug]}" if seen[slug] else slug)
    return out


def check_links():
    count = 0
    for page in ROOT.rglob("*.md"):
        text = re.sub(r"^```.*?^```", "", page.read_text(), flags=re.S | re.M)
        for link in re.findall(r"\]\(([^)\s]+)\)", text) + re.findall(r'src(?:set)?="([^"]+)"', text):
            if re.match(r"[a-z]+:", link):
                continue
            count += 1
            name, _, anchor = link.partition("#")
            target = (page.parent / name) if name else page
            if not target.exists():
                errors.append(f"{page.relative_to(ROOT)}: missing {link}")
            elif anchor and target.suffix == ".md" and anchor not in anchors(target):
                errors.append(f"{page.relative_to(ROOT)}: no heading for {link}")
    return count


def tables(path):
    header = None
    for line in path.read_text().splitlines():
        if not line.startswith("|"):
            header = None
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if header is None:
            header = cells
        elif not re.fullmatch(r"[|\-: ]+", line):
            yield dict(zip(header, cells))


def number(cell):
    try:
        return float(cell.replace(",", ""))
    except ValueError:
        return None


def json_numbers(value):
    if isinstance(value, dict):
        value = list(value.values())
    if isinstance(value, list):
        return [n for v in value for n in json_numbers(v)]
    return [value] if isinstance(value, (int, float)) and not isinstance(value, bool) else []


def check_json_row(page, cells):
    """Every number in the row must occur, at the quoted precision, in the linked file."""
    path = re.search(r"\(([^)]+)\)", cells["Data"])[1]
    known = json_numbers(json.loads((page.parent / path).read_text()))
    quoted = [c.replace(",", "") for t, c in cells.items() if t != "Data" and number(c) is not None]
    for text in quoted:
        digits = len(text.partition(".")[2])
        if not any(abs(n - float(text)) <= 0.5001 * 10 ** -digits for n in known):
            errors.append(f"{page.name}: {text} is not in {path}")
    return len(quoted)


def check_numbers(runs):
    count = 0
    for page in sorted((ROOT / "models").glob("*.md")):
        for cells in tables(page):
            if "Data" in cells:
                count += check_json_row(page, cells)
                continue
            if "Run" not in cells:
                continue
            run_id = cells["Run"].strip("`")
            found = [r for r in runs if r["id"].endswith("-" + run_id)]
            if len(found) != 1:
                errors.append(f"{page.name}: run {run_id} matches {len(found)} rows")
                continue
            for title, field in COLUMNS.items():
                quoted = number(cells.get(title, ""))
                if quoted is None:
                    continue
                count += 1
                if quoted != number(found[0][field]):
                    errors.append(f"{page.name}: {run_id} {title} {quoted} != {found[0][field]!r}")
    # The overview rounds, so look for one row that rounds to the same values.
    for cells in tables(ROOT / "README.md"):
        if "Prompt tokens" not in cells or not cells["TTFT"].endswith(" s"):
            continue
        count += 1
        want = (cells["Prompt tokens"].replace(",", ""), cells["PP"], cells["TG"],
                cells["TTFT"][:-2], cells["Peak VRAM"][:-4])
        if not any(want == (r["prompt_tokens"], f"{float(r['pp_tps']):.0f}", f"{float(r['tg_tps']):.0f}",
                            f"{float(r['ttft_s']):.0f}", f"{float(r['peak_vram_mib'] or 0) / 1024:.1f}")
                   for r in runs):
            errors.append(f"README.md: no run matches {want}")
    return count


with (ROOT / "benchmarks/runs.csv").open(newline="") as file:
    RUNS = list(csv.DictReader(file))
links, numbers = check_links(), check_numbers(RUNS)
print("\n".join(errors) or f"{links} links and {numbers} quoted numbers ok")
sys.exit(bool(errors))
