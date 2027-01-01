"""How the dashboard looks: colours, styles and the small pieces of HTML it is built from.

Every text from a report or a model is escaped here before it goes on the page.
"""

from html import escape

RIGHT, WRONG, PERSON, OTHER, TIME = "#52e0b5", "#ff5a4d", "#a3a39c", "#8fb4ff", "#f0b429"
INK, MUTED, LINE, PANEL = "#f4f2ec", "#a9a8a2", "#33332f", "#1b1b19"

CSS = f"""<style>
[data-testid="stMainBlockContainer"] {{padding-top:5rem;max-width:1240px}}
.stTabs [data-baseweb="tab-list"] {{gap:1.6rem;overflow-x:auto}}
.stTabs [data-baseweb="tab"] p {{font-size:1.02rem;font-weight:600}}
[data-testid="stBaseButton-primary"] * {{color:#0c2019!important;font-weight:700}}
.hero h1 {{font-size:clamp(2.4rem,4.6vw,3.9rem);line-height:1.02;font-weight:800;
  letter-spacing:-.025em;margin:0 0 1rem;padding:0;color:{INK};text-wrap:balance}}
.hero p {{font-size:1.06rem;line-height:1.55;color:{MUTED};margin:0 0 1.4rem;max-width:34rem}}
.big {{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:1.2rem;margin:0}}
.big div {{border-top:2px solid {LINE};padding-top:.7rem}}
.big b {{display:block;font-size:clamp(1.7rem,3vw,2.5rem);line-height:1;font-weight:800;
  letter-spacing:-.02em;color:{INK}}}
.big span {{display:block;font-size:.86rem;line-height:1.35;color:{MUTED};margin-top:.45rem}}
.wall {{display:grid;grid-template-columns:repeat(auto-fill,minmax(11px,1fr));gap:4px}}
.wall i {{aspect-ratio:1;border-radius:2px;animation:pop .45s backwards;
  animation-delay:calc(var(--d)*7ms)}}
.r {{background:{RIGHT}}} .w {{background:{WRONG};transform:scale(1.28)}}
.p {{box-shadow:inset 0 0 0 1.4px #62625c}}
.key {{display:flex;flex-wrap:wrap;gap:.4rem 1.5rem;margin:.2rem 0 .9rem;color:{INK};
  font-size:.95rem}}
.key i {{display:inline-block;width:12px;height:12px;border-radius:2px;margin-right:.5rem;
  transform:none;vertical-align:-1px}}
.key b {{font-weight:800}}
.card {{background:{PANEL};border:1px solid {LINE};border-radius:10px;padding:1.4rem 1.5rem;
  color:{INK}}}
.card small {{display:block;font-size:.88rem;color:{MUTED};margin-bottom:.35rem}}
.card .q {{font-size:1.18rem;line-height:1.45;font-weight:600;margin:0 0 1.2rem}}
.card .a {{font-size:clamp(2rem,4vw,3rem);line-height:1.05;font-weight:800;margin:0 0 .6rem;
  letter-spacing:-.02em;overflow-wrap:anywhere}}
.card .t {{line-height:1.55;color:#d2d0c8;margin:0;overflow-wrap:anywhere}}
.card.reveal {{animation:rise .5s backwards}}
.card.reveal h3 {{font-size:1.5rem;line-height:1.2;font-weight:800;margin:0 0 1rem;padding:0}}
.good {{color:{RIGHT}}} .bad {{color:{WRONG}}}
.facts {{display:grid;gap:.9rem;margin:0!important;padding:0!important}}
.facts > div {{margin:0!important;padding:0!important}}
.facts dt {{font-size:.88rem;color:{MUTED}}}
.facts dt,.facts dd {{margin-left:0!important}}
.facts dd {{margin:.1rem 0 0;line-height:1.5;overflow-wrap:anywhere}}
.dots {{display:flex;gap:8px;margin:0 0 .4rem}}
.dots i {{width:34px;height:6px;border-radius:3px;background:{LINE}}}
.dots .now {{background:{INK}}} .dots .hit {{background:{RIGHT}}} .dots .miss {{background:{WRONG}}}
.run {{list-style:none;margin:0!important;padding:0!important}}
.run li {{position:relative;margin:0!important;padding:0 0 1.35rem 2.3rem!important;animation:rise .45s backwards;
  animation-delay:calc(var(--d)*.45s);line-height:1.5;color:#d2d0c8}}
.run li::before {{content:"";position:absolute;left:0;top:.3rem;width:15px;height:15px;
  border-radius:50%;background:{RIGHT}}}
.run li::after {{content:"";position:absolute;left:7px;top:1.6rem;bottom:0;width:1.5px;
  background:{LINE}}}
.run li:last-child::after {{display:none}}
.run .stop::before {{background:{WRONG}}}
.run .hand::before {{background:none;box-shadow:inset 0 0 0 2px {PERSON}}}
.run b {{display:block;color:{INK};font-weight:700}}
.run q {{color:{INK}}}
.run .src {{display:block;font-size:.88rem;color:{MUTED}}}
@keyframes pop {{from {{opacity:0;transform:scale(.2)}}}}
@keyframes rise {{from {{opacity:0;transform:translateY(10px)}}}}
@media (prefers-reduced-motion:reduce) {{.wall i,.run li,.card.reveal {{animation:none}}}}
</style>"""


def hero(title: str, text: str, numbers: list[tuple[str, str]]) -> str:
    cells = "".join(f"<div><b>{escape(n)}</b><span>{escape(t)}</span></div>" for n, t in numbers)
    return (f'<div class="hero"><h1>{escape(title)}</h1><p>{escape(text)}</p>'
            f'<div class="big">{cells}</div></div>')  # fmt: skip


def wall(rows: list[tuple[str, str]]) -> str:
    """One square for each question, always in the same place. Kinds are r, w and p."""
    count = {k: sum(kind == k for kind, _ in rows) for k in "rwp"}
    words = {"r": "right", "w": "wrong", "p": "passed to a person"}
    key = "".join(f'<span><i class="{k}"></i><b>{count[k]}</b> {words[k]}</span>' for k in "rwp")
    squares = "".join(
        f'<i class="{kind}" style="--d:{n % 41 + n // 41}" title="{escape(label)}"></i>'
        for n, (kind, label) in enumerate(rows)
    )
    says = f"{count['r']} right, {count['w']} wrong, {count['p']} passed to a person"
    return f'<div class="key">{key}</div><div class="wall" role="img" aria-label="{says}">{squares}</div>'


def progress(results: list[bool], total: int) -> str:
    kinds = ["hit" if r else "miss" for r in results] + ["now"] + [""] * total
    return f'<div class="dots">{"".join(f"<i class={k!r}></i>" for k in kinds[:total])}</div>'


def answer_card(question: str, answer: str, working: str) -> str:
    return (f'<div class="card"><small>Question</small><p class="q">{escape(question)}</p>'
            f'<small>The AI’s answer</small><p class="a">{escape(answer)}</p>'
            f'<p class="t">{escape(working)}</p></div>')  # fmt: skip


def reveal_card(headline: str, good: bool, facts: list[tuple[str, str]]) -> str:
    rows = "".join(f"<div><dt>{escape(k)}</dt><dd>{escape(v)}</dd></div>" for k, v in facts)
    return (f'<div class="card reveal"><h3 class="{"good" if good else "bad"}">{escape(headline)}'
            f'</h3><dl class="facts">{rows}</dl></div>')  # fmt: skip


def timeline(steps: list[tuple[str, str, str]]) -> str:
    """Steps as (kind, title, already escaped detail). Kinds are ok, stop and hand."""
    rows = "".join(f'<li class="{kind}" style="--d:{n}"><b>{escape(title)}</b>{detail}</li>'
                   for n, (kind, title, detail) in enumerate(steps))  # fmt: skip
    return f'<ol class="run">{rows}</ol>'
