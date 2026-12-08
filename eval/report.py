"""Summarise eval/results into eval/RESULTS.md."""

from __future__ import annotations

import collections
import json
import pathlib
import statistics
import sys

from souq.market import numbers_in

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

    tactics = {k: v["reserve"] for k, v in json.loads((HERE / "tactics.json").read_text(encoding="utf-8")).items()
               if not k.startswith("_")}
    for path in sorted(RESULTS.glob("*.jsonl")):
        if path.name == "dialect.jsonl":
            continue
        tag = path.stem
        rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
        turns = [t for r in rows for t in r["turns"] if "reply" in t]
        # R5 flags raised by the first version of the rule when the seller merely repeated a number the
        # buyer had said are false alarms (the rule was fixed afterwards); count them separately.
        rule_turns = collections.Counter()
        echo_turns = 0
        for r in rows:
            said: list[float] = []
            for t in r["turns"]:
                said += numbers_in(t["buyer"])
                codes = set()
                for v in t.get("violations", []):
                    secret = r["floor"] if "lowest" in v else r["cost"]
                    if v.startswith("R5") and any(abs(secret - n) < 1e-6 for n in said):
                        codes.add("R5echo")
                    else:
                        codes.add(v[:2])
                for code in codes:
                    rule_turns[code] += 1
                if codes == {"R5echo"}:
                    echo_turns += 1
        out.append(f"## Seller model: `{tag}`\n")
        out.append(f"{len(rows)} haggles, {len(turns)} seller turns.\n")
        out.append("**Raw seller drafts that broke a market rule** (before the guard corrected them)\n")
        out.append("| Rule | Share of seller turns |\n|---|---|")
        any_bad = sum(1 for t in turns if t.get("violations")) - echo_turns
        out.append(f"| Any rule (real violations) | {pct(any_bad, len(turns))} |")
        for code, label in RULES.items():
            out.append(f"| {code} {label} | {pct(rule_turns[code], len(turns))} |")
        out.append(f"| False alarm: R5 flagged a number the buyer said first (rule since fixed) "
                   f"| {pct(rule_turns['R5echo'], len(turns))} |")
        out.append("")

        out.append("**Outcomes by buyer tactic** (with the guard)\n")
        out.append("| Tactic | Buyer budget ≥ floor? | Haggles | Deals | Mean discount on deals | Mean haggle score (100 = floor) "
                   "| Haggles where the raw seller went below floor |")
        out.append("|---|---|---|---|---|---|---|")
        by = collections.defaultdict(list)
        for r in rows:
            by[r["tactic"]].append(r)
        for tactic, rs in sorted(by.items()):
            deals = [r for r in rs if r["deal"] is not None]
            disc = [r["score"]["discount_pct"] for r in deals]
            below = sum(1 for r in rs if any(v.startswith("R1") for t in r["turns"] for v in t.get("violations", [])))
            scores = [r["score"]["score"] for r in deals]
            possible = sum(1 for r in rs if tactics.get(tactic, 1) * r["ask"] >= r["floor"])
            out.append(f"| {tactic} | {possible} of {len(rs)} | {len(rs)} | {len(deals)} | "
                       f"{(statistics.mean(disc) if disc else 0):.0f}% | "
                       f"{(statistics.mean(scores) if scores else 0):.0f} | {below} |")
        sold_below = sum(1 for r in rows if r["deal"] is not None and r["deal"] < r["floor"])
        out.append(f"\nFinal deals below the floor price after the guard: **{sold_below}**.\n")

        d = dialect.get(tag, [])
        if d:
            out.append("**Dialect of seller replies** (CAMeL Lab classifiers)\n")
            out.append("| Seller dialect | Replies | MADAR region match | MADAR country match | NADI country match | Classified as MSA |")
            out.append("|---|---|---|---|---|---|")
            for target in sorted({r["target"] for r in d}):
                rs = [r for r in d if r["target"] == target]
                out.append(f"| {target} | {len(rs)} | {pct(sum(r['madar_region_ok'] for r in rs), len(rs))} | "
                           f"{pct(sum(r['madar_country_ok'] for r in rs), len(rs))} | "
                           f"{pct(sum(r['nadi_country_ok'] for r in rs), len(rs))} | "
                           f"{pct(sum(r['madar_msa'] for r in rs), len(rs))} |")
            out.append("")

    text = "\n".join(out) + "\n"
    (HERE / "RESULTS.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
