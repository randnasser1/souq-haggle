"""Souq Haggle: the web demo.

Run:  python app.py   then open http://127.0.0.1:7860
"""

from __future__ import annotations

import logging

import gradio as gr

from souq import config
from souq.dialects import DIALECTS
from souq.market import Haggle, load_shops

logging.basicConfig(level=logging.WARNING)

SHOPS = load_shops()
ITEM_CHOICES = [
    (f"{s['name']} · {it['name']} ({DIALECTS[s['dialect']]['label']})", f"{sid}/{iid}")
    for sid, s in SHOPS.items() for iid, it in s["items"].items()
]

CSS = """
.message, .message p, #coach, #deal { unicode-bidi: plaintext; text-align: start; }
#coach, #deal { border-left: 3px solid #1f3a68; padding-left: 12px; }
#title h1 { margin-bottom: 0; }
"""
NAVY = gr.themes.Color(
    c50="#eef2f8", c100="#d5deec", c200="#aebfdb", c300="#7f97c2", c400="#5370a6",
    c500="#33528a", c600="#1f3a68", c700="#172d52", c800="#10213d", c900="#0b1730",
    c950="#070f20",
)
THEME = gr.themes.Base(
    primary_hue=NAVY, secondary_hue=NAVY, neutral_hue="stone",
    font=[gr.themes.GoogleFont("Inter"), "Segoe UI", "sans-serif"],
).set(button_primary_background_fill="#1f3a68", button_primary_background_fill_hover="#172d52",
      button_primary_text_color="#ffffff")


def _shop_md(choice: str) -> str:
    sid, iid = choice.split("/")
    s, it = SHOPS[sid], SHOPS[sid]["items"][iid]
    return (f"### {s['name']} ({s['name_ar']})\n{s['shop']}. Speaks {DIALECTS[s['dialect']]['label']}.\n\n"
            f"**Item:** {it['name']}  \n<span dir='rtl'>{it['name_ar']}</span>\n\n"
            f"**Asking price:** {it['ask']:g} {s['currency']}")


def _status_md(h: Haggle | None) -> str:
    if not h:
        return ""
    cur = f"{h.current:g} {h.shop['currency']}"
    if h.deal is not None:
        sc = h.score()
        return (f"### Deal at {h.deal:g} {h.shop['currency']}\n"
                f"You saved **{sc['discount_pct']}%** on the opening price. "
                f"Haggle score: **{sc['score']}/100** (100 = the seller's secret lowest price).\n\n"
                f"_The seller's lowest price was {h.item['floor']:g}; they paid {h.item['cost']:g}._")
    if h.walked:
        return f"### No deal\nThe seller ended the haggle. Last price: {cur}. Lowest possible was {h.item['floor']:g}."
    return f"**Current price:** {cur} · round {len(h.turns)}/{config.MAX_ROUNDS}"


def _coach_md(h: Haggle | None) -> str:
    if not h or not h.turns or not h.turns[-1].coach:
        return "### Coach\n_Make an offer. Try it in Arabic for a better score._"
    c = h.turns[-1].coach
    arabic = c.get("arabic", "?")
    return (f"### Coach\n**Tactic:** {c.get('tactic', '')}\n\n**Your Arabic:** {arabic}/3\n\n"
            f"**Try saying:** <span dir='rtl'>{c.get('phrase_ar', '')}</span>  \n_{c.get('phrase_en', '')}_")


def start(choice: str):
    sid, iid = choice.split("/")
    h = Haggle(sid, iid)
    return h, [], _shop_md(choice), _status_md(h), _coach_md(None)


def send(h: Haggle | None, chat: list, choice: str, message: str, english: bool):
    message = (message or "").strip()
    if h is None:
        h, chat, *_ = start(choice)
    if not message:
        return h, chat, _status_md(h), _coach_md(h), ""
    if h.over:
        gr.Warning("This haggle is over. Press New haggle to start again.")
        return h, chat, _status_md(h), _coach_md(h), message
    try:
        t = h.say(message)
    except Exception as exc:  # noqa: BLE001
        raise gr.Error(f"The model call failed: {exc}") from exc
    reply = f"**{h.shop['name']}**\n\n{t.reply}"
    if english and t.english:
        reply += f"\n\n_{t.english}_"
    chat = chat + [{"role": "user", "content": message}, {"role": "assistant", "content": reply}]
    return h, chat, _status_md(h), _coach_md(h), ""


with gr.Blocks(title="Souq Haggle: Bargain in Arabic with AI Shopkeepers") as demo:
    state = gr.State(None)
    gr.Markdown(
        "# Souq Haggle · سوق\n"
        "Bargain with AI shopkeepers who speak Jordanian, Syrian, Egyptian and Emirati Arabic. "
        "Each seller has a secret lowest price enforced by the server, so no trick can talk them below it. "
        f"A coach agent scores your Arabic and your tactics. Model: `{config.provider_settings()['model']}`.",
        elem_id="title",
    )
    with gr.Row():
        with gr.Column(scale=3):
            choice = gr.Dropdown(ITEM_CHOICES, value=ITEM_CHOICES[0][1], label="Shop and item")
            new_btn = gr.Button("New haggle")
            shop_md = gr.Markdown(_shop_md(ITEM_CHOICES[0][1]))
            status = gr.Markdown(elem_id="deal")
        with gr.Column(scale=5):
            chat = gr.Chatbot(label="The shop", height=500)
            msg = gr.Textbox(label="Your message (Arabic or English)", lines=2,
                             placeholder="بقديش هاد؟ غالي كتير، بعطيك ٨ دنانير  /  That's too expensive, I'll give you 8")
            with gr.Row():
                send_btn = gr.Button("Send", variant="primary")
                english = gr.Checkbox(label="Show English translations", value=True)
        with gr.Column(scale=3):
            coach = gr.Markdown(_coach_md(None), elem_id="coach")

    new_btn.click(start, choice, [state, chat, shop_md, status, coach])
    choice.change(start, choice, [state, chat, shop_md, status, coach])
    send_btn.click(send, [state, chat, choice, msg, english], [state, chat, status, coach, msg])
    msg.submit(send, [state, chat, choice, msg, english], [state, chat, status, coach, msg])


if __name__ == "__main__":
    demo.launch(css=CSS, theme=THEME)
