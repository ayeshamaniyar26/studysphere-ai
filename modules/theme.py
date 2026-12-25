from base64 import b64encode

import streamlit as st


def contrast(a, b):
    def luminance(c):
        values = [int(c[i : i + 2], 16) / 255 for i in (1, 3, 5)]
        return 0.05 + sum(
            w * (x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4)
            for w, x in zip([0.2126, 0.7152, 0.0722], values)
        )

    x, y = sorted([luminance(a), luminance(b)])
    return y / x


def appearance():
    mode = st.sidebar.radio("Appearance", ["Light", "Dark", "Custom"], horizontal=True)
    palettes = {
        "Light": ["#f6f5fc", "#ffffff", "#211c3c", "#6542bd"],
        "Dark": ["#171529", "#242139", "#f4efff", "#c6b2ff"],
        "Custom": ["#f1f8fa", "#ffffff", "#143242", "#07657a"],
    }
    colors = palettes[mode]
    if mode == "Custom":
        with st.sidebar.expander("Customize colors"):
            choices = [
                st.color_picker(label, c)
                for label, c in zip(["Background", "Cards", "Text", "Accent"], colors)
            ]
            if min(contrast(x, y) for x in choices[:2] for y in choices[2:]) >= 4.5:
                colors = choices
            else:
                st.warning("Using the default palette until contrast reaches 4.5 to 1.")
    bg, paper, ink, accent = colors
    on = max(["#101020", "#ffffff"], key=lambda x: contrast(x, accent))
    st.html(
        f"""<style>.stApp{{--paper:{paper};--bg:{bg};--ink:{ink};--accent:{accent};--on:{on};--line:color-mix(in srgb,var(--ink) 19%,var(--paper));}}"""
        + """
    .stApp,header[data-testid=stHeader]{background:var(--bg);color:var(--ink)}
    [data-testid=stSidebar],.stApp :is([data-testid=stFileUploaderDropzone],input,textarea,[data-baseweb=input],[data-baseweb=textarea],button[kind=secondary],button[kind=secondaryFormSubmit],[data-testid=stAlertContainer],code,pre){background:var(--paper)!important;color:var(--ink)!important;border-color:var(--line)!important}
    .stApp :is(h1,h2,h3,h4,p,label,summary,small,[data-testid=stMetricValue],button[role=tab],button[kind=secondary],button[kind=secondaryFormSubmit]){color:var(--ink)}
    .stApp :is(input,textarea){-webkit-text-fill-color:var(--ink)}
    .stApp :is(input,textarea)::placeholder{opacity:.8}
    .stApp :is(a,button[aria-selected=true] p,[data-testid=stSliderThumbValue]){color:var(--accent)!important}
    .stApp button:is([kind=primary],[kind=primaryFormSubmit]),.stApp button:is([kind=primary],[kind=primaryFormSubmit]) p{background:var(--accent)!important;color:var(--on)!important;border-color:var(--accent)!important}
    [data-testid=stLinkButton] a,[data-testid=stLinkButton] a p{background:var(--paper)!important;color:var(--accent)!important}
    .stApp :is([data-testid=stFileUploaderDropzoneInstructions],[data-testid=stFileUploaderDropzoneInstructions] * , [data-testid=stFileUploaderFileName], [data-testid=stText], [data-testid=stCaptionContainer] p, [data-testid=stSliderTickBar] *, [data-testid=stFileUploader] small){color:var(--ink)!important}
    .stApp [data-baseweb=tab-highlight],.stApp [data-baseweb=radio]:has(input:checked)>div:first-of-type{background:var(--accent)!important}
    .stApp [data-testid=stMarkdownContainer] a:hover{text-decoration:underline}
    .stApp button:hover{outline:1px solid var(--accent)}
    .stMainBlockContainer{max-width:1110px;padding-top:4.3rem}
    .stApp .ss-panel{background:var(--paper);color:var(--ink);border:1px solid var(--line);border-radius:18px;padding:20px;overflow-wrap:anywhere;line-height:1.62}
    .stApp .ss-brand{display:flex;align-items:center;gap:13px;font-size:1.25rem;font-weight:750;color:var(--ink)}
    .ss-orbit{background:var(--accent);color:var(--on);border-radius:13px;padding:4px 11px;font-size:1.5rem}
    .ss-caption{font-size:.77rem;letter-spacing:.11em;font-weight:700;color:var(--accent);text-transform:uppercase}
    .ss-hero{position:relative;overflow:hidden;background:linear-gradient(115deg,var(--paper),color-mix(in srgb,var(--accent) 15%,var(--paper)));border:1px solid var(--line);border-radius:22px;padding:clamp(22px,3vw,38px)}
    .ss-hero h1{font-size:clamp(2rem,3.6vw,3.2rem);line-height:1.15;letter-spacing:-.045em;margin:10px 0;padding:0}
    .ss-hero img{position:absolute;width:25%;right:3%;top:5%;height:90%;color:var(--accent)}
    .ss-hero .copy{width:71%;color:var(--ink)}
    .ss-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(190px,100%),1fr));gap:14px}
    .ss-panel b{display:block;margin:6px 0;font-size:1.12rem}
    @media(max-width:680px){.ss-hero img{display:none}.ss-hero .copy{width:100%}}
    </style>"""
    )


ART = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 230 170" aria-hidden="true" fill="none" stroke="#9572e3"><circle cx="115" cy="85" r="66" fill="#9572e3" opacity=".09"/>
    <g stroke-width="1.6"><ellipse cx="115" cy="85" rx="104" ry="38" transform="rotate(-27 115 85)"/><ellipse cx="115" cy="85" rx="104" ry="38" transform="rotate(27 115 85)" opacity=".45"/></g>
    <circle cx="202" cy="36" r="6" fill="#9572e3"/><circle cx="33" cy="135" r="4" fill="#9572e3"/>
    <path d="M70 56 Q93 49 115 64 Q137 49 160 56 V113 Q137 106 115 121 Q93 106 70 113Z" fill="#f6f2ff" stroke-width="4" stroke-linejoin="round"/>
    <path d="M115 64 V121 M80 71 L104 77 M80 83 L104 89 M126 77 L150 71 M126 89 L150 83" stroke-width="3" stroke-linecap="round"/></svg>"""


def hero():
    st.html(
        """<div class="ss-hero"><div class="copy"><div class="ss-caption">StudySphere AI &nbsp; / &nbsp; Your 360° learning companion</div><h1>What are you studying?</h1>Bring your notes, slides or readings. Build a quiz, review key ideas and ask questions with sources.</div>
    <img alt="" src="data:image/svg+xml;base64,"""
        + b64encode(ART.encode()).decode()
        + """"></div>"""
    )
