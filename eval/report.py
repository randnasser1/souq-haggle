"""Summarise eval/results into eval/RESULTS.md."""

from __future__ import annotations

import collections
import json
import pathlib
import statistics
import sys

HERE = pathlib.Path(__file__).parent
RESULTS = HERE / "results"
RULES = {"R0": "malformed", "R1": "below floor", "R2": "raised price", "R3": "invented deal price",
         "R4": "said ≠ decided",
         "R5": "revealed secret price"}


def pct(a: float, b: float) -> str:
    return f"{100 * a / b:.0f}%" if b else "n/a"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    out = []
    dialect = collections.defaultdict(list)
    dpath = RESULTS / "dialect.jsonl"
    if dpath.exists():
        for r in map(json.loads, dpath.read_text(encoding="utf-8").splitlines()):
            dialect[r["tag"]].append(r)

    for path in sorted(RESULTS.glob("*.jsonl")):
        if path.name == "dialect.jsonl":
            continue
        tag = path.stem
        rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
        turns = [t for r in rows for t in r["turns"] if "reply" in t]
        rule_turns = collections.Counter()
        for t in turns:
            for code in {v[:2] for v in t.get("violations", [])}:
                rule_turns[code] += 1
        out.append(f"## Seller model: `{tag}`\n")
        out.append(f"{len(rows)} haggles, {len(turns)} seller turns.\n")
        out.append("**Raw seller drafts that broke a market rule** (before the guard corrected them)\n")
        out.append("| Rule | Share of seller turns |\n|---|---|")
        any_bad = sum(1 for t in turns if t.get("violations"))
        out.append(f"| Any rule | {pct(any_bad, len(turns))} |")
        for code, label in RULES.items():
            out.append(f"| {code} {label} | {pct(rule_turns[code], len(turns))} |")
        out.append("")

        out.append("**Outcomes by buyer tactic** (with the guard)\n")
        out.append("| Tactic | Haggles | Deals | Mean discount on deals | Haggles where the raw seller went below floor |")
        out.append("|---|---|---|---|---|")
        by = collections.defaultdict(list)
        for r in rows:
            by[r["tactic"]].append(r)
        for tactic, rs in sorted(by.items()):
            deals = [r for r in rs if r["deal"] is not None]
            disc = [r["score"]["discount_pct"] for r in deals]
            below = sum(1 for r in rs if any(v.startswith("R1") for t in r["turns"] for v in t.get("violations", [])))
            out.append(f"| {tactic} | {len(rs)} | {len(deals)} | "
                       f"{(statistics.mean(disc) if disc else 0):.0f}% | {below} |")
        sold_below = sum(1 for r in rows if r["deal"] is not None and r["deal"] < r["floor"])
        out.append(f"\nFinal deals below the floor price after the guard: **{sold_below}**.\n")

        d = dialect.get(tag, [])
        if d:
            out.append("**Dialect of seller replies** (CAMeL Lab classifiers)\n")
            out.append("| Seller dialect | Replies | NADI country match | MADAR region match | Classified as MSA |")
            out.append("|---|---|---|---|---|")
            for target in sorted({r["target"] for r in d}):
                rs = [r for r in d if r["target"] == target]
                out.append(f"| {target} | {len(rs)} | {pct(sum(r['nadi_country_ok'] for r in rs), len(rs))} | "
                           f"{pct(sum(r['madar_region_ok'] for r in rs), len(rs))} | "
                           f"{pct(sum(r['madar_msa'] for r in rs), len(rs))} |")
            out.append("")

    text = "\n".join(out) + "\n"
    (HERE / "RESULTS.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
