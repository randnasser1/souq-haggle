"""Do the sellers really speak their dialects? Classify every reply with CAMeL Lab dialect-ID models.

Two independent classifiers (Inoue et al., 2021):
  MADAR-26  city level (25 Arab cities + MSA): we score country and region.
  NADI      country level (21 countries), the only one with a UAE label.

Usage:  pip install -r requirements-eval.txt
        python -m eval.dialect        -> eval/results/dialect.jsonl
"""

from __future__ import annotations

import json
import pathlib
import sys

HERE = pathlib.Path(__file__).parent
RESULTS = HERE / "results"

MADAR = "CAMeL-Lab/bert-base-arabic-camelbert-mix-did-madar-corpus26"
NADI = "CAMeL-Lab/bert-base-arabic-camelbert-mix-did-nadi"

# MADAR city codes -> (country, region)
CITY = {
    "AMM": ("jordanian", "levant"), "SAL": ("jordanian", "levant"),
    "DAM": ("syrian", "levant"), "ALE": ("syrian", "levant"),
    "BEI": ("lebanese", "levant"), "JER": ("palestinian", "levant"),
    "CAI": ("egyptian", "egypt"), "ALX": ("egyptian", "egypt"), "ASW": ("egyptian", "egypt"),
    "DOH": ("qatari", "gulf"), "RIY": ("saudi", "gulf"), "JED": ("saudi", "gulf"), "MUS": ("omani", "gulf"),
    "BAG": ("iraqi", "iraq"), "BAS": ("iraqi", "iraq"), "MOS": ("iraqi", "iraq"),
    "SAN": ("yemeni", "yemen"), "KHA": ("sudanese", "nile"),
    "RAB": ("moroccan", "maghreb"), "FES": ("moroccan", "maghreb"), "ALG": ("algerian", "maghreb"),
    "TUN": ("tunisian", "maghreb"), "SFX": ("tunisian", "maghreb"),
    "TRI": ("libyan", "maghreb"), "BEN": ("libyan", "maghreb"), "MSA": ("msa", "msa"),
}
REGION = {"jordanian": "levant", "syrian": "levant", "egyptian": "egypt", "emirati": "gulf"}
NADI_COUNTRY = {"Jordan": "jordanian", "Syria": "syrian", "Egypt": "egyptian", "UAE": "emirati"}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    from transformers import pipeline  # heavy import, only here

    madar = pipeline("text-classification", model=MADAR, top_k=1)
    nadi = pipeline("text-classification", model=NADI, top_k=1)
    out = RESULTS / "dialect.jsonl"
    with out.open("w", encoding="utf-8") as f:
        for path in sorted(RESULTS.glob("*.jsonl")):
            if path.name == "dialect.jsonl":
                continue
            for row in map(json.loads, path.read_text(encoding="utf-8").splitlines()):
                target = row["dialect"]
                for i, turn in enumerate(row["turns"]):
                    text = (turn.get("reply") or "").strip()
                    if not text:
                        continue
                    m = madar(text[:512])[0][0]["label"]
                    n = nadi(text[:512])[0][0]["label"]
                    country, region = CITY.get(m, ("other", "other"))
                    rec = {"tag": path.stem, "shop": row["shop"], "tactic": row["tactic"], "turn": i,
                           "target": target, "madar": m, "nadi": n,
                           "madar_country_ok": country == target, "madar_region_ok": region == REGION[target],
                           "madar_msa": m == "MSA", "nadi_country_ok": NADI_COUNTRY.get(n) == target}
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    print(f"{path.stem:10s} {row['shop']:10s} {target:10s} madar={m} nadi={n}")


if __name__ == "__main__":
    main()
