"""StudySphere's Streamlit entry point."""

import re
from hashlib import sha256
from html import escape
from pathlib import Path

import streamlit as st

from modules import study_views as views
from modules.gemini_processor import setting
from modules.rag_pipeline import RAGPipeline
from modules.text_processing import StudyError
from modules.theme import appearance, hero
from modules.utils import (
    PomodoroTimer,
    QuizTimer,
    TTSManager,
    copy_to_clipboard,
    get_daily_quote,
)

st.set_page_config(
    page_title="StudySphere AI · Study workspace", page_icon="📚", layout="wide"
)
S = st.session_state
if "pipeline" not in S:
    S.pipeline = RAGPipeline()
    S.pomodoro = PomodoroTimer()
    S.results = {}
    S.docs = {}
    S.chat = []
    S.version = 0
    S.audio = {}
pipeline = S.pipeline
store = pipeline.vector_store


def attempt(fn):
    try:
        with st.spinner("Working on your material…"):
            return fn()
    except StudyError as exc:
        st.error(str(exc))


def show(text):
    st.html(
        '<div class="ss-panel" style="white-space:pre-wrap">'
        + re.sub(r"\*\*([^*\n]+)\*\*", r"<strong>\1</strong>", escape(text))
        + "</div>"
    )


def actions(text, key, feedback=False):
    with st.container(horizontal=True):
        if st.button("Listen", key="listen" + key):
            audio = attempt(lambda: TTSManager().audio(text))
            if audio:
                S.audio[key] = (text, audio)
        copy = st.button("Copy text", key="copy" + key)
        if feedback:
            st.feedback("thumbs", key="rate" + key + sha256(text.encode()).hexdigest())
    if copy:
        copy_to_clipboard(text)
    if S.audio.get(key, (None,))[0] == text:
        st.audio(S.audio[key][1], format="audio/mp3")


@st.fragment(run_every=1)
def clock():
    timer = S.pomodoro
    st.html(
        f'<div class="ss-caption">{"Focus" if timer.focus else "Break"} timer</div><div style="font-size:2rem;font-weight:700;color:var(--ink)">{timer.format_time()}</div>'
    )
    if timer.is_expired():
        st.info("Time for a break." if timer.focus else "Ready to focus?")
    with st.container(horizontal=True):
        if st.button("Next phase" if timer.start_time else "Start", key="start"):
            if timer.start_time:
                timer.advance()
            else:
                timer.start()
            st.rerun(scope="fragment")
        if st.button("Reset", key="reset"):
            S.pomodoro = PomodoroTimer()
            st.rerun(scope="fragment")


with st.sidebar:
    st.html(
        '<div class="ss-brand"><span class="ss-orbit">✧</span> StudySphere AI</div>'
    )
appearance()
st.html(views.STYLE)
with st.sidebar:
    engine = st.radio(
        "AI engine",
        ["Groq", "Gemini"],
        horizontal=True,
        index=int(setting("LLM_BACKEND", "groq").lower() == "gemini"),
    )
    pipeline.gemini.backend = engine.lower()
    if not pipeline.gemini.api_key:
        st.warning(
            f"No {engine} key. Add it in .env or Secrets to generate study tools."
        )
    st.divider()
    st.html(
        f'<div class="ss-caption">Knowledge base</div><b>{store.get_count()} section{"s" if store.get_count() != 1 else ""} · {len(store.sources)} document{"s" if len(store.sources) != 1 else ""}</b>'
    )
    st.caption(store.backend)
    if st.button("Clear knowledge base", disabled=not store.get_count()):
        pipeline.clear_vectorstore()
        S.chat = []
        S.audio = {}
        S.results.pop("search", None)
        st.rerun()
    st.divider()
    clock()
    st.divider()
    st.html('<div class="ss-caption">Daily study tip</div>')
    st.write(get_daily_quote())
    st.link_button("Open YouTube", "https://www.youtube.com/")
    st.caption(
        "Uploads stay in this session. AI sends excerpts to the selected provider. Listen sends up to 2,500 characters to Google speech services."
    )

hero()
entry = st.radio(
    "Material",
    ["Upload files", "Web or YouTube", "Paste notes"],
    horizontal=True,
    label_visibility="collapsed",
)
docs = {}
if entry == "Upload files":
    uploads = st.file_uploader(
        "Study materials",
        type=["pdf", "docx", "pptx", "txt", "png", "jpg", "jpeg"],
        accept_multiple_files=True,
        max_upload_size=20,
        help="One or more files. Maximum 20 MB each, 40 MB total.",
    )
    cleanup = (
        st.checkbox("Remove repeated PDF headers, footers and page labels")
        if any(f.name.lower().endswith(".pdf") for f in uploads)
        else False
    )
    if sum(f.size for f in uploads) > 40 * 1024**2 or len(uploads) > 12:
        st.error("Choose up to 12 files totaling at most 40 MB.")
    else:
        for f in uploads:
            data = f.getvalue()
            key = (sha256(data).hexdigest(), cleanup)
            if key in docs:
                st.caption("Skipped a duplicate upload.")
                continue
            if key in S.docs:
                text = S.docs[key][1]
            else:
                text = attempt(
                    lambda f=f, data=data: pipeline.loader.extract(
                        f.name, data, cleanup
                    )
                )
            if text:
                docs[key] = (f.name, text)
                if Path(f.name).suffix.lower() in (".png", ".jpg", ".jpeg"):
                    with st.expander("Image and OCR · " + f.name):
                        st.image(data, width=360)
                        st.text(text)
                        imgkey = "explain" + key[0]
                        if st.button("Explain image text", key="btn" + imgkey):
                            result = attempt(
                                lambda text=text: pipeline.explain_image_content(text)
                            )
                            if result:
                                S[imgkey] = result
                        if S.get(imgkey):
                            show(S[imgkey])
                            actions(S[imgkey], imgkey)
elif entry == "Paste notes":
    notes = st.text_area(
        "Your study notes",
        height=160,
        max_chars=100000,
        placeholder="Paste a paragraph or lecture notes here…",
    ).strip()
    if notes:
        docs[sha256(notes.encode()).hexdigest()] = ("Notes", notes)
else:
    url = st.text_input(
        "Public webpage or YouTube video", placeholder="https://…"
    ).strip()
    lang = st.radio(
        "Preferred captions", ["English", "Hindi", "Spanish", "French"], horizontal=True
    )
    if st.button("Analyze URL", type="primary"):
        S.pop("link_result", None)
        result = attempt(
            lambda: pipeline.gemini.analyze_url(
                url,
                {"English": "en", "Hindi": "hi", "Spanish": "es", "French": "fr"}[lang],
            )
        )
        if result:
            S.link_result = (url, result)
    if S.get("link_result") and S.link_result[0] == url:
        result = S.link_result[1]
        show(result)
        actions(result, "web")
        docs[sha256(result.encode()).hexdigest()] = ("Link summary", result)

if docs != S.docs:
    S.results = {}
    S.chat = []
    S.version += 1
    S.audio = {}
    S.docs = docs
    pipeline.trace = []
    for key in list(S):
        if key.startswith("explain") and key[7:] not in [k[0] for k in docs]:
            del S[key]
R = S.results
text = "\n\n".join(f"[{name}]\n{body}" for name, body in docs.values())
if text:
    with st.expander(
        f"Preview · {len(docs)} material{'s' if len(docs) != 1 else ''} · {len(text.split()):,} words"
    ):
        st.html(views.preview(text))
    if len(text) > 7000:
        st.caption(
            "Long material is sampled across sections for generation. Index it for full-document search."
        )
    if st.button("Add to knowledge base", type="primary"):
        count = 0
        for name, body in docs.values():
            added = attempt(
                lambda body=body, name=name: pipeline.add_to_vectorstore(body, name)
            )
            if added is None:
                break
            count += added
        else:
            S.notice = (
                f"Added {count} sections."
                if count
                else "Already indexed in this session."
            )
            st.rerun()
    notice_slot = st.empty()
    if S.get("notice"):
        notice_slot.success(S.pop("notice"))
if not text and not store.get_count():
    st.html(
        '<div class="ss-grid">'
        + "".join(
            f'<div class="ss-panel"><div class="ss-caption">0{i} / {label}</div><b>{title}</b>{detail}</div>'
            for i, (label, title, detail) in enumerate(
                [
                    (
                        "Review",
                        "Summarize notes",
                        "Choose a quick overview, key points or exam notes.",
                    ),
                    (
                        "Practice",
                        "Test your recall",
                        "Create a timed quiz or work through flashcards.",
                    ),
                    (
                        "Explore",
                        "Ask your tutor",
                        "Find supporting passages across your study materials.",
                    ),
                ],
                1,
            )
        )
        + "</div>"
    )
    st.stop()

summary, quiz, cards, tutor, search = st.tabs(
    ["Summary", "Quiz", "Flashcards", "AI Tutor", "Semantic Search"]
)
with summary:
    style = st.radio(
        "Summary style",
        ["Short", "Detailed", "Bullet points", "Exam-style"],
        horizontal=True,
    )
    length = st.slider("Target words", 50, 500, 150, 25)
    if st.button("Generate summary", type="primary", disabled=not text):
        result = attempt(lambda: pipeline.generate_summary(text, style, length))
        if result:
            R["summary"] = (engine, style, result)
    if R.get("summary"):
        source, kind, result = R["summary"]
        st.caption(source + " · " + kind)
        show(result)
        actions(result, "summary", True)


@st.fragment(run_every=1)
def exam_clock():
    timer = R.get("timer")
    if not timer:
        return
    if timer.is_expired():
        st.warning("Time is up. Answers are locked.")
        if not R.get("expired"):
            R["expired"] = True
            st.rerun()
    else:
        st.write("Time left · " + timer.format_time())


with quiz:
    n = st.slider("Questions", 1, 10, 5)
    difficulty = st.radio("Difficulty", ["Easy", "Medium", "Hard"], horizontal=True)
    timed = st.toggle("Timed exam")
    if timed:
        minutes = st.select_slider("Minutes", [2, 5, 10, 15, 20], value=10)
    if st.button("Generate quiz", type="primary", disabled=not text):
        questions = attempt(lambda: pipeline.generate_quiz(text, n, difficulty))
        if questions:
            S.version += 1
            R.update(
                quiz=questions,
                answers={},
                timer=QuizTimer(minutes) if timed else None,
                expired=False,
            )
            if timed:
                R["timer"].start()
    if R.get("quiz"):
        if R["timer"]:
            exam_clock()
        answers = R["answers"]
        score = st.empty()
        for i, item in enumerate(R["quiz"]):
            locked = i in answers or bool(R["timer"] and R["timer"].is_expired())
            st.text(f"{i + 1}. " + item["question"])
            selected = st.radio(
                "Choose one",
                range(4),
                format_func=lambda j, item=item: item["options"][j],
                index=None,
                key=f"choice{S.version}-{i}",
                disabled=locked,
                label_visibility="collapsed",
            )
            if st.button(
                "Check answer", key=f"check{i}", disabled=locked or selected is None
            ) and (not R["timer"] or not R["timer"].is_expired()):
                answers[i] = selected
                st.rerun()
            if i in answers or locked:
                correct = item["correct"]
                st.write(
                    "Correct"
                    if answers.get(i) == correct
                    else "Correct answer · " + item["options"][correct]
                )
                st.text(item["explanation"])
        score.write(
            f"Score · {sum(R['quiz'][i]['correct'] == v for i, v in answers.items())} / {len(R['quiz'])}"
        )
        if st.button("Reset quiz"):
            for k in ("quiz", "answers", "timer", "expired"):
                R.pop(k, None)
            st.rerun()

with cards:
    count = st.slider("Cards", 5, 20, 10)
    if st.button("Generate flashcards", type="primary", disabled=not text):
        pack = attempt(lambda: pipeline.generate_flashcards(text, count))
        if pack:
            R.update(cards=pack, pos=0, studied=set(), flipped=False)
    if R.get("cards"):
        idx = R["pos"]
        total = len(R["cards"])
        card = R["cards"][idx]
        st.html(views.deck(R))
        with st.container(horizontal=True, key="deck_controls"):
            if st.button("Previous", icon=":material/arrow_back:", disabled=idx == 0):
                R.update(pos=idx - 1, flipped=False)
                st.rerun()
            if st.button("Flip card", icon=":material/sync:", type="primary"):
                R["flipped"] = not R["flipped"]
                st.rerun()
            if st.button(
                "Next", icon=":material/arrow_forward:", disabled=idx == total - 1
            ):
                R.update(pos=idx + 1, flipped=False)
                st.rerun()
            if st.button(
                "Unmark" if idx in R["studied"] else "Mark studied",
                icon=":material/check_circle:",
            ):
                R["studied"].symmetric_difference_update({idx})
                st.rerun()
            if st.button("Reset cards", icon=":material/restart_alt:"):
                R.update(pos=0, studied=set(), flipped=False)
                st.rerun()
        actions(card["front"] + " " + card["back"], "cards")

with tutor:
    use = st.checkbox(
        "Use knowledge base",
        value=bool(store.get_count()),
        disabled=not store.get_count(),
        key="use" + str(bool(store.get_count())),
    )
    verify = st.checkbox(
        "Self-correction · second search and answer review",
        value=True,
        disabled=not use,
    )
    question = st.text_input("Ask about your material", max_chars=600).strip()
    if st.button("Get answer", type="primary"):
        history = "\n".join(q + " " + a for q, a in S.chat[-2:])
        if not question:
            st.warning("Enter a question.")
        else:
            pipeline.trace = []
            answer = attempt(
                lambda: (
                    pipeline.rag_query(question, verify, history)
                    if use
                    else pipeline.gemini.tutor_mode(
                        question + "\nPrevious turns: " + history[-900:], text
                    )
                )
            )
            if answer:
                S.chat.append((question, answer))
                S.last_trace = list(pipeline.trace)
    if S.chat:
        for q, a in S.chat[-5:]:
            st.html(views.conversation(q, a))
        if S.get("last_trace"):
            with st.expander("How this answer was built"):
                for i, line in enumerate(S.last_trace, 1):
                    st.html(
                        f'<div class="ss-source"><span class="ss-id">{i}</span><span>{escape(line)}</span></div>'
                    )
        actions(S.chat[-1][1], "tutor", True)
        if st.button("Clear conversation"):
            S.chat = []
            st.rerun()
with search:
    query = st.text_input("Search your knowledge base", max_chars=500).strip()
    k = st.slider("Results", 1, 10, 5)
    if st.button("Search", type="primary"):
        R["search"] = attempt(lambda: pipeline.semantic_search(query, k))
    if R.get("search") == []:
        st.info("Add study material to the knowledge base before searching.")
    for match in R.get("search") or []:
        meta = match["metadata"]
        st.text(
            f"{meta['source']} · Section {meta['chunk']} · Cosine similarity {1 - match['distance']:.2f}"
        )
        show(match["content"])
