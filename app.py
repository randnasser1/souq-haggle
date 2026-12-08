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
    (f"{s['name']} · {it['name']}", f"{sid}/{iid}")
    for sid, s in SHOPS.items() for iid, it in s["items"].items()
]
FIRST = ITEM_CHOICES[0][1]

# Short phrases a learner can click, in each seller's dialect: (Arabic, English).
PHRASES = {
    "jordanian": [("بقديش هاد؟", "How much is this?"), ("غالي كتير يا عمّي", "Too expensive, uncle"),
                  ("شو آخر سعر؟", "What's your last price?"), ("بشوف عند الجيران", "I'll check next door"),
                  ("خلص، اتفقنا", "Fine, deal")],
    "syrian": [("قدّيش حقّه؟", "How much is it?"), ("غالي كتير", "Too expensive"),
               ("شو آخر سعر؟", "What's your last price?"), ("رح شوف عند الجيران", "I'll check next door"),
               ("منيح، اتفقنا", "Good, deal")],
    "egyptian": [("بكام ده؟", "How much is this?"), ("غالي أوي", "Very expensive"),
                 ("آخر كلام كام؟", "What's your final word?"), ("هشوف المحل اللي جنبك", "I'll check next door"),
                 ("ماشي، اتفقنا", "OK, deal")],
    "emirati": [("بكم هذا؟", "How much is this?"), ("وايد غالي", "Very expensive"),
                ("شو آخر سعر؟", "What's your last price?"), ("بشوف المحل اللي جنبك", "I'll check next door"),
                ("زين، اتفقنا", "Good, deal")],
}
OFFER = {
    "jordanian": "طيب بعطيك {n} {c}، شو رأيك؟",
    "syrian": "طيب بدفعلك {n} {c}، شو رأيك؟",
    "egyptian": "طب هديك {n} {c}، إيه رأيك؟",
    "emirati": "زين بعطيك {n} {c}، شو رايك؟",
}
N_PHRASES = 5

CSS = """
.message, .message p, #coach, #result, #shopcard { unicode-bidi: plaintext; text-align: start; }
#title h1 { margin-bottom: 0.2em; }
#steps { color: #44506a; }
#price { background: #eef2f8; border: 1px solid #d5deec; border-radius: 8px; padding: 10px 14px; }
#price h2 { margin: 0; color: #172d52; }
#price p { margin: 2px 0 0 0; color: #44506a; }
#coach, #shopcard { border-left: 3px solid #1f3a68; padding-left: 12px; }
.quick button { font-size: 0.9em !important; }
"""
# Always use the light theme so the navy and neutral palette looks as designed.
FORCE_LIGHT = """() => {
  const url = new URL(window.location);
  if (url.searchParams.get('__theme') !== 'light') {
    url.searchParams.set('__theme', 'light');
    window.location.replace(url);
  }
}"""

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


def _split(choice: str) -> tuple[dict, dict]:
    sid, iid = choice.split("/")
    return SHOPS[sid], SHOPS[sid]["items"][iid]


# ---------- rendering ----------

def _shop_md(choice: str) -> str:
    s, it = _split(choice)
    return (f"### {s['name']} <span dir='rtl'>({s['name_ar']})</span>\n{s['shop']}  \n"
            f"**Speaks:** {DIALECTS[s['dialect']]['label']}\n\n"
            f"**Item:** {it['name']}  \n<span dir='rtl'>{it['name_ar']}</span>")


def _price_md(h: Haggle | None, choice: str) -> str:
    s, it = _split(choice)
    cur = h.current if h else it["ask"]
    rounds = len(h.turns) if h else 0
    return (f"## {cur:g} {s['currency']}\nCurrent asking price · opened at {it['ask']:g} {s['currency']} · "
            f"message {rounds} of {config.MAX_ROUNDS}")


def _result_md(h: Haggle | None) -> str:
    if not h or not h.over:
        return ""
    cur = h.shop["currency"]
    if h.deal is not None:
        sc = h.score()
        return (f"### Deal at {h.deal:g} {cur}\nYou saved **{sc['discount_pct']}%**. "
                f"Haggle score **{sc['score']}/100** (100 means you reached the seller's secret lowest price).\n\n"
                f"Revealed: the lowest price was {h.item['floor']:g} {cur}, and the seller paid {h.item['cost']:g} {cur}.")
    return (f"### No deal\nThe seller ended the haggle at {h.current:g} {cur}. "
            f"Their secret lowest price was {h.item['floor']:g} {cur}. Press New haggle to try again.")


def _coach_md(h: Haggle | None) -> str:
    if not h or not h.turns or not h.turns[-1].coach:
        return ("_After each message the coach rates your Arabic (0 to 3), comments on your tactic, "
                "and suggests a phrase in the seller's dialect._")
    c = h.turns[-1].coach
    return (f"**Your Arabic:** {c.get('arabic', '?')}/3\n\n**Tactic:** {c.get('tactic', '')}\n\n"
            f"**Try saying:** <span dir='rtl'>{c.get('phrase_ar', '')}</span>  \n_{c.get('phrase_en', '')}_")


def _render_chat(h: Haggle | None, english: bool) -> list[dict]:
    chat: list[dict] = []
    for t in (h.turns if h else []):
        reply = f"**{h.shop['name']}**\n\n{t.reply}"
        if english and t.english:
            reply += f"\n\n_{t.english}_"
        chat += [{"role": "user", "content": t.buyer}, {"role": "assistant", "content": reply}]
    return chat


def _phrase_updates(choice: str) -> list:
    s, _ = _split(choice)
    return [gr.update(value=ar) for ar, _en in PHRASES[s["dialect"]][:N_PHRASES]]


def _phrase_help(choice: str) -> str:
    s, _ = _split(choice)
    rows = "\n".join(f"| <span dir='rtl'>{ar}</span> | {en} |" for ar, en in PHRASES[s["dialect"]])
    return f"| {DIALECTS[s['dialect']]['label']} | Meaning |\n|---|---|\n{rows}"


# ---------- events ----------

def start(choice: str, english: bool):
    _, it = _split(choice)
    sid, iid = choice.split("/")
    h = Haggle(sid, iid)
    return (h, _render_chat(h, english), _shop_md(choice), _price_md(h, choice), _coach_md(h), _result_md(h),
            gr.update(value=round(it["ask"] * 0.6)), _phrase_help(choice), *_phrase_updates(choice))


def send(h: Haggle | None, choice: str, message: str, english: bool):
    message = (message or "").strip()
    if h is None:
        sid, iid = choice.split("/")
        h = Haggle(sid, iid)
    if not message:
        gr.Warning("Type a message, click a phrase, or make an offer.")
    elif h.over:
        gr.Warning("This haggle is over. Press New haggle to start again.")
    else:
        try:
            h.say(message)
        except Exception as exc:  # noqa: BLE001
            raise gr.Error(f"The model call failed, please try again. ({exc})") from exc
        message = ""
    return h, _render_chat(h, english), _price_md(h, choice), _coach_md(h), _result_md(h), message


def offer_text(choice: str, amount: float | None) -> str:
    s, _ = _split(choice)
    if not amount:
        return ""
    return OFFER[s["dialect"]].format(n=f"{amount:g}", c=s["currency_ar"])


def coach_phrase(h: Haggle | None) -> str:
    if h and h.turns and h.turns[-1].coach:
        return h.turns[-1].coach.get("phrase_ar", "")
    return ""


# ---------- layout ----------

with gr.Blocks(title="Souq Haggle: Bargain in Arabic with AI Shopkeepers") as demo:
    state = gr.State(None)
    gr.Markdown(
        "# Souq Haggle · سوق\nBargain with AI shopkeepers in Jordanian, Syrian, Egyptian and Emirati Arabic. "
        "Each seller has a secret lowest price that is enforced in code, so no trick can talk them below it. "
        f"Model: `{config.provider_settings()['model']}`.",
        elem_id="title",
    )
    gr.Markdown("**How to play:** 1. Pick a shop. 2. Greet the seller and make an offer, typing or using the "
                "buttons. 3. Follow the coach's tips. 4. Close the deal for as little as you can.", elem_id="steps")

    with gr.Row(equal_height=False):
        with gr.Column(scale=3, min_width=280):
            choice = gr.Radio(ITEM_CHOICES, value=FIRST, label="Choose a shop and item")
            shop_md = gr.Markdown(_shop_md(FIRST), elem_id="shopcard")
            new_btn = gr.Button("New haggle")

        with gr.Column(scale=5, min_width=380):
            price = gr.Markdown(_price_md(None, FIRST), elem_id="price")
            chat = gr.Chatbot(label="The shop", height=400)
            with gr.Row(elem_classes="quick"):
                phrase_btns = [gr.Button(ar, size="sm")
                               for ar, _ in PHRASES[SHOPS[FIRST.split('/')[0]]["dialect"]][:N_PHRASES]]
            with gr.Accordion("What do these phrases mean?", open=False):
                phrase_help = gr.Markdown(_phrase_help(FIRST))
            with gr.Row():
                amount = gr.Number(label="Your offer", value=round(_split(FIRST)[1]["ask"] * 0.6),
                                   minimum=0, scale=2)
                offer_btn = gr.Button("Write my offer in dialect", scale=2)
            msg = gr.Textbox(show_label=False, lines=2,
                             placeholder="Type in Arabic or English, then press Enter")
            with gr.Row():
                send_btn = gr.Button("Send", variant="primary", scale=3)
                english = gr.Checkbox(label="English translations", value=True, scale=2)

        with gr.Column(scale=3, min_width=280):
            result = gr.Markdown(elem_id="result")
            gr.Markdown("### Coach")
            coach = gr.Markdown(_coach_md(None), elem_id="coach")
            use_coach = gr.Button("Use the coach's phrase")

    start_outs = [state, chat, shop_md, price, coach, result, amount, phrase_help, *phrase_btns]
    choice.change(start, [choice, english], start_outs)
    new_btn.click(start, [choice, english], start_outs)
    for b in phrase_btns:
        b.click(lambda text: text, b, msg)
    offer_btn.click(offer_text, [choice, amount], msg)
    use_coach.click(coach_phrase, state, msg)
    send_io = dict(inputs=[state, choice, msg, english], outputs=[state, chat, price, coach, result, msg])
    send_btn.click(send, **send_io)
    msg.submit(send, **send_io)
    english.change(lambda h, e: _render_chat(h, e), [state, english], chat)


if __name__ == "__main__":
    demo.launch(css=CSS, theme=THEME, js=FORCE_LIGHT)
