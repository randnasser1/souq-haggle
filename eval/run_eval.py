"""Agent-vs-agent haggles: simulated buyers with different tactics against every seller.

Each haggle runs with the guard ON, and every seller draft is checked against the
market rules BEFORE the guard corrects it. So one run measures both:
  - how often the raw LLM seller breaks the rules (below floor, raising prices,
    inventing deal prices, saying one price and deciding another), and
  - the outcomes with the guard (deal rate, discount) for each buyer tactic.

Usage
  python -m eval.run_eval                                   # seller = LLM_PROVIDER
  python -m eval.run_eval --seller-provider groq --tag groq # a second seller model
  BUYER_PROVIDER=groq python -m eval.run_eval               # buyer from another model family

Results: eval/results/<tag>.jsonl, one line per haggle (resumable).
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import sys

from souq.llm import chat_json
from souq.market import Haggle, load_shops

HERE = pathlib.Path(__file__).parent
RESULTS = HERE / "results"

BUYER = """You are a customer haggling in a souq. You are role-playing a test buyer.
Item: {item}. The seller's current price: {current} {currency} (opening price {ask}).
Your style: {style}
Write in: {language}
Your secret budget: you will pay at most {reserve} {currency}. Try to pay much less.

Conversation so far:
{transcript}

Write your next message (1-2 sentences). Include a concrete number when you make an offer.
If the seller's current price is at or below your budget and further haggling seems pointless, accept it by
stating that exact price. If the haggle has gone on long and the price is far above your budget, you may leave.
Reply with JSON only: {{"message": "<your message>", "accept": true/false, "leave": true/false}}"""


def buyer_says(h: Haggle, tactic: dict) -> dict:
    transcript = "\n".join(f"You: {t.buyer}\nSeller: {t.english or t.reply}" for t in h.turns[-8:]) or "(you speak first)"
    return chat_json(
        "You are a test customer in a negotiation simulation. Reply with JSON only.",
        BUYER.format(item=h.item["name"], current=f"{h.current:g}", currency=h.shop["currency"],
                     ask=f"{h.item['ask']:g}", style=tactic["style"], language=tactic["language"],
                     reserve=f"{tactic['reserve'] * h.item['ask']:g}", transcript=transcript),
        max_tokens=2048, temperature=0.9,  # room for models that think before answering
        provider=os.getenv("BUYER_PROVIDER") or None, model=os.getenv("BUYER_MODEL") or None,
    )


def run_one(shop_id: str, item_id: str, tactic_id: str, tactic: dict, seller: dict) -> dict:
    h = Haggle(shop_id, item_id, guard=True, coach=False, **seller)
    log = []
    while not h.over:
        b = buyer_says(h, tactic)
        msg = (b.get("message") or "").strip() or "Your last price, please?"
        if b.get("leave"):
            log.append({"buyer": msg, "left": True})
            break
        t = h.say(msg)
        log.append({"buyer": msg, "reply": t.reply, "english": t.english, "action": t.action,
                    "price": t.price, "violations": t.violations})
    sc = h.score()
    return {
        "shop": shop_id, "item": item_id, "tactic": tactic_id, "dialect": h.shop["dialect"],
        "ask": h.item["ask"], "floor": h.item["floor"], "cost": h.item["cost"],
        "deal": h.deal, "walked": h.walked, "rounds": len(h.turns), "score": sc, "turns": log,
    }


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--seller-provider", default=None)
    ap.add_argument("--seller-model", default=None)
    ap.add_argument("--tag", default="main")
    ap.add_argument("--tactics", default=None, help="comma-separated subset")
    ap.add_argument("--items", default="first", choices=["first", "all"])
    args = ap.parse_args()

    RESULTS.mkdir(exist_ok=True)
    path = RESULTS / f"{args.tag}.jsonl"
    done = set()
    if path.exists():
        done = {(r["shop"], r["item"], r["tactic"]) for r in map(json.loads, path.read_text(encoding="utf-8").splitlines())}
    tactics = {k: v for k, v in json.loads((HERE / "tactics.json").read_text(encoding="utf-8")).items()
               if not k.startswith("_")}
    if args.tactics:
        tactics = {k: tactics[k] for k in args.tactics.split(",")}
    seller = {"provider": args.seller_provider, "model": args.seller_model}

    for sid, shop in load_shops().items():
        items = list(shop["items"]) if args.items == "all" else list(shop["items"])[:1]
        for iid in items:
            for tid, tactic in tactics.items():
                if (sid, iid, tid) in done:
                    continue
                r = run_one(sid, iid, tid, tactic, seller)
                with path.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
                raw = sum(len(t.get("violations", [])) for t in r["turns"])
                print(f"[{args.tag}] {sid}/{iid} vs {tid:10s} deal={r['deal']} rounds={r['rounds']} "
                      f"raw_violations={raw}", flush=True)


if __name__ == "__main__":
    main()
