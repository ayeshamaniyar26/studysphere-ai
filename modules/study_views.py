import re
from html import escape

STYLE = """<style>
.stApp details summary,.stApp details summary:hover{background:var(--paper)!important;color:var(--ink)!important}
.stApp details summary:hover{box-shadow:inset 3px 0 var(--accent)}
.ss-preview,.ss-reply,.ss-ask{background:var(--paper);color:var(--ink);border:1px solid var(--line);border-radius:20px;padding:clamp(16px,2vw,28px);overflow-wrap:anywhere}
.ss-preview,.ss-body{white-space:pre-wrap;line-height:1.75}
.ss-preview{margin-top:10px;max-height:310px;overflow:auto;-webkit-text-fill-color:var(--ink);border-radius:12px}
.ss-row{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}
.ss-track{display:flex;gap:5px;margin:10px 0 16px}
.ss-track i{flex:1;height:6px;border-radius:6px;background:var(--line)}
.ss-track .done{background:var(--accent)}
.ss-track .current{outline:2px solid var(--accent);outline-offset:1px}
.ss-face{position:relative;isolation:isolate;overflow:hidden;display:flex;flex-direction:column;min-height:285px;padding:clamp(18px,3vw,32px);border-radius:24px;color:white;background:radial-gradient(ellipse at 100% 0%,#784add,transparent 65%),linear-gradient(130deg,#261854,#4731a0);box-shadow:0 12px 0 -5px #aa93ed,0 24px 0 -11px #aa93ed66;margin-bottom:18px}
.ss-face.back{background:radial-gradient(ellipse at right top,#087975,transparent 65%),linear-gradient(125deg,#092e40,#10575e);box-shadow:0 12px 0 -5px #65beb7,0 24px 0 -11px #65beb766}
.ss-face:before,.ss-face:after{content:"";position:absolute;z-index:-1;width:350px;height:160px;bottom:-55px;right:-110px;border-radius:100%;border:1px solid #ffffff42;transform:rotate(-32deg);box-shadow:0 0 0 15px #ffffff0a,0 0 0 30px #ffffff0a,0 0 0 45px #ffffff0a}
.ss-face:after{transform:rotate(32deg);right:auto;left:-200px;top:-68px}
.ss-tag{border:1px solid #ffffff55;border-radius:30px;background:#ffffff15;padding:6px 14px;font-size:.8rem;font-weight:700;letter-spacing:.1em;text-transform:uppercase}
.ss-prompt{margin:auto;text-align:center;font-weight:650;letter-spacing:-.02em;line-height:1.4;text-wrap:balance;max-width:42ch;font-size:clamp(1.4rem,2.4vw,2rem);padding:30px 0;overflow-wrap:anywhere;white-space:pre-wrap}
.ss-prompt.long{font-size:1.2rem;max-width:64ch;font-weight:500;line-height:1.6}
@media(prefers-reduced-motion:no-preference){.ss-prompt{animation:reveal .32s ease-out}@keyframes reveal{from{opacity:0;transform:perspective(550px) rotateX(-38deg)}}}
.ss-ask{margin:0 0 20px auto;width:fit-content;max-width:87%;background:var(--accent);color:var(--on);border-radius:20px 20px 4px 20px;padding:14px 22px;white-space:pre-wrap}
.ss-reply{border-top:3px solid var(--accent);box-shadow:0 8px 22px #24146008}
.ss-reply .ss-brand{margin-bottom:16px;font-size:1.04rem}
.ss-ref,.ss-id{background:color-mix(in srgb,var(--accent) 12%,var(--paper));border-radius:7px;font-weight:700;padding:2px 7px;font-size:.82rem;vertical-align:middle;color:var(--ink)}
.ss-sources{border-top:1px solid var(--line);margin-top:20px;padding-top:16px}
.ss-source{display:flex;align-items:baseline;gap:10px;margin-top:10px;font-size:.94rem}
.ss-source span:last-child{min-width:0}
.st-key-deck_controls button{border-radius:24px;padding-inline:16px}
</style>"""


def preview(text):
    return (
        '<div class="ss-caption">Extracted text</div><div class="ss-preview" tabindex="0" role="region" aria-label="Extracted text">'
        + escape(text)
        + "</div>"
    )


def deck(state):
    i = state["pos"]
    n = len(state["cards"])
    done = state["studied"]
    back = state["flipped"]
    body = state["cards"][i]["back" if back else "front"]
    rail = "".join(
        f'<i class="{"done" if j in done else ""} {"current" if j == i else ""}"></i>'
        for j in range(n)
    )
    return f"""<div class="ss-row"><div class="ss-caption">Active recall</div><strong>{len(done)} of {n} studied</strong></div>
    <div class="ss-track" aria-hidden="true">{rail}</div>
    <div class="ss-face {"back" if back else ""}">
    <div class="ss-row"><span class="ss-tag">{"✓ &nbsp; Answer" if back else "✧ &nbsp; Question"}</span><strong>{i + 1:02} &nbsp; / &nbsp; {n:02}</strong></div>
    <div class="ss-prompt {"long" if len(body) > 110 else ""}">{escape(body)}</div>
    <div class="ss-row"><span>{"✓ Studied" if i in done else "In practice"}</span><span aria-hidden="true">✧ &nbsp; ✦</span></div></div>"""


def conversation(question, answer):
    sources = {}

    def cite(m):
        label = m[1].strip()
        number = sources.setdefault(label, len(sources) + 1)
        return f'<span class="ss-ref" title="{escape(label)}">[{number}]</span>'

    pattern = r"(?:【|\[)([^【】\[\]\n]{1,300}?§\s*\d+)(?:】|\])"
    parts = []
    start = 0
    for m in re.finditer(pattern, answer):
        parts.extend([escape(answer[start : m.start()]), cite(m)])
        start = m.end()
    parts.append(escape(answer[start:]))
    body = re.sub(r"\*\*([^*<>\n]+)\*\*", r"<strong>\1</strong>", "".join(parts))
    refs = ""
    if sources:
        refs = '<div class="ss-sources"><div class="ss-caption">Cited sections</div>'
        for label, num in sources.items():
            name, section = label.rsplit("§", 1)
            refs += f'<div class="ss-source"><span class="ss-id">{num}</span><span>{escape(name.strip())} · Section {escape(section.strip())}</span></div>'
        refs += "</div>"
    return f"""<div class="ss-ask">{escape(question)}</div><div class="ss-reply">
    <div class="ss-brand"><span class="ss-orbit">✧</span>StudySphere Tutor</div><div class="ss-body">{body}</div>{refs}</div>"""
