"""Offline regression suite. Run python -m pytest -q."""

from io import BytesIO
from unittest.mock import Mock

import pytest
from docx import Document
from pptx import Presentation
from streamlit.testing.v1 import AppTest

from modules import FileLoader, VectorStore
from modules.minilm import MemoryCollection
from modules.text_processing import StudyError, excerpt, join_pages
from modules.utils import PomodoroTimer, QuizTimer, TTSManager
from modules.web_sources import parse_url, public_ip, transcript, website, youtube_id


@pytest.mark.parametrize(
    "name,data",
    [
        ("a.txt", b""),
        ("a.png", b"bad"),
        ("a.pdf", b"bad"),
        ("a.docx", b"bad"),
        ("a.pptx", b"bad"),
        ("a.xyz", b"other"),
        ("a.txt", b"a" * 21000000),
    ],
)
def test_bad_files(name, data):
    with pytest.raises(StudyError):
        FileLoader().extract(name, data)


@pytest.mark.parametrize("encoding", ["utf-8-sig", "utf-16", "cp1252"])
def test_encoding(encoding):
    assert FileLoader().extract("a.txt", "café".encode(encoding)) == "café"


def test_tables():
    doc = Document()
    doc.add_paragraph("Lesson")
    doc.add_table(rows=1, cols=1).cell(0, 0).text = "Photosynthesis"
    slides = Presentation()
    slides.slides.add_slide(slides.slide_layouts[6]).shapes.add_table(
        1, 1, 0, 0, 300000, 300000
    ).table.cell(0, 0).text = "Photosynthesis"
    for obj, ext in [(doc, "docx"), (slides, "pptx")]:
        data = BytesIO()
        obj.save(data)
        assert "Photosynthesis" in FileLoader().extract("a." + ext, data.getvalue())


def test_duplicates():
    a = Mock(getvalue=lambda: b"first")
    a.name = "a.txt"
    b = Mock(getvalue=lambda: b"second")
    b.name = "b.txt"
    assert FileLoader().load_multiple_files([a, a, b]) == "first\n\nsecond"


def test_chunks():
    store = VectorStore()
    assert store.search("energy") == []
    assert store.chunk_text("one two three four five", 3, 1) == [
        "one two three",
        "three four five",
    ]
    with pytest.raises(StudyError):
        store.chunk_text("words", 1, 1)
    with pytest.raises(StudyError):
        store.search(" ")
    assert excerpt("a" * 20000 + "end").endswith("end")
    assert "2025" in join_pages(["A\n2025\nB\npage 1 of 1"], True)


def test_memory_store():
    db = MemoryCollection()
    db.upsert(["a", "b"], ["one", "two"], [[1, 0], [0, 1]], [{}, {}])
    assert db.query([[1, 0]], 1)["documents"] == [["one"]]
    assert MemoryCollection().count() == 0


@pytest.mark.parametrize(
    "url",
    ["file:///a", "https://user@example.com", "http://example.com:3000", "nonsense"],
)
def test_bad_url(url):
    with pytest.raises(StudyError):
        parse_url(url)


def test_public():
    with pytest.raises(StudyError):
        public_ip("127.0.0.1", 80)
    assert youtube_id("https://youtu.be/aircAruvnKk") == "aircAruvnKk"
    with pytest.raises(StudyError):
        youtube_id("https://youtube.com/watch?v=short")
    assert youtube_id("https://notyoutube.com/watch?v=aircAruvnKk") == None


def test_no_captions(monkeypatch):
    monkeypatch.setattr("modules.web_sources.YouTubeTranscriptApi.list", lambda *a: [])
    with pytest.raises(StudyError):
        transcript("aircAruvnKk")


def test_timeout(monkeypatch):
    monkeypatch.setattr(
        "modules.web_sources.public_ip", Mock(side_effect=TimeoutError())
    )
    with pytest.raises(StudyError):
        website("https://example.com")
    with pytest.raises(StudyError):
        TTSManager().audio("")
    from gtts import gTTSError

    monkeypatch.setattr("modules.utils.gTTS", Mock(side_effect=gTTSError("offline")))
    with pytest.raises(StudyError):
        TTSManager().audio("words")


def test_timers(monkeypatch):
    t = QuizTimer(2)
    t.start()
    now = t.start_time
    monkeypatch.setattr("modules.utils.monotonic", lambda: now + 121)
    assert t.is_expired()
    pom = PomodoroTimer()
    pom.advance()
    assert pom.format_time() == "05:00"


def test_dashboard():
    app = AppTest.from_file("app.py", default_timeout=25).run()
    assert not app.exception
    app.radio[0].set_value("Paste notes").run()
    app.text_area[0].set_value("Study photosynthesis").run()
    assert len(app.tabs) == 5 and not app.exception
    for theme in ["Dark", "Custom", "Light"]:
        next(x for x in app.radio if x.label == "Appearance").set_value(theme).run()
        assert not app.exception and len(app.tabs) == 5
    next(b for b in app.button if b.label == "Get answer").click().run()
    assert app.warning and not app.exception


def test_transcript_selection(monkeypatch):
    tracks = []
    for code in ("en", "hi"):
        track = Mock(language_code=code, language=code)
        track.fetch.return_value = [Mock(text=code + " lesson")] * 1500
        tracks.append(track)
    monkeypatch.setattr(
        "modules.web_sources.YouTubeTranscriptApi.list", lambda *args: tracks
    )
    lang, content = transcript("aircAruvnKk", "hi")
    assert lang == "hi" and len(content) > 10000 and "hi lesson" in content


def test_html_reader(monkeypatch):
    from unittest.mock import MagicMock

    pool = MagicMock()
    monkeypatch.setattr(
        "modules.web_sources.urllib3.HTTPSConnectionPool", lambda *a, **k: pool
    )
    monkeypatch.setattr("modules.web_sources.public_ip", lambda *args: "93.184.216.34")
    response = pool.urlopen.return_value.__enter__.return_value
    response.status = 200
    response.headers = {"Content-Type": "text/html"}
    response.read.return_value = b"<body><nav>menu</nav><article>Roots <script>ignore</script><strong>absorb water</strong></article><footer>ignore</footer></body>"
    assert website("https://example.com") == "Roots absorb water"
    response.read.return_value = b"<body></body>"
    with pytest.raises(StudyError):
        website("https://example.com")


def test_quiz_guard(monkeypatch):
    app = AppTest.from_file("app.py", default_timeout=25).run()
    app.radio[0].set_value("Paste notes").run()
    app.text_area[0].set_value("Lesson 1").run()
    pipeline = app.session_state["pipeline"]
    data = [
        {
            "question": "Choose A",
            "options": ["A", "B", "C", "D"],
            "correct": 0,
            "explanation": "A is requested.",
        }
    ]
    monkeypatch.setattr(pipeline, "generate_quiz", lambda *args: data)
    next(x for x in app.button if x.label == "Generate quiz").click().run()
    assert next(x for x in app.button if x.label == "Check answer").disabled
    next(x for x in app.radio if x.label == "Choose one").set_value(0).run()
    next(x for x in app.button if x.label == "Check answer").click().run()
    assert app.session_state["results"]["answers"] == {0: 0}
    assert next(x for x in app.button if x.label == "Check answer").disabled
    app.text_area[0].set_value("Another lesson").run()
    assert not app.session_state["results"] and not app.exception
