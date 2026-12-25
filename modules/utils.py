from datetime import date
from io import BytesIO
from time import monotonic

import streamlit as st
from gtts import gTTS, gTTSError

from .text_processing import StudyError


class TTSManager:
    def audio(self, text, lang="en"):
        if not text.strip():
            raise StudyError("No text to read.")
        data = BytesIO()
        try:
            gTTS(text=text[:2500], lang=lang, timeout=12).write_to_fp(data)
        except (gTTSError, ValueError, OSError) as exc:
            raise StudyError(
                "Speech service unavailable. You can still copy the text."
            ) from exc
        if not data.tell():
            raise StudyError("Speech service returned no audio.")
        return data.getvalue()

    def speak(self, text, lang="en"):
        st.audio(self.audio(text, lang), format="audio/mp3")


class QuizTimer:
    def __init__(self, duration_minutes):
        self.duration = duration_minutes * 60
        self.start_time = None

    def start(self):
        self.start_time = monotonic()

    def get_remaining_time(self):
        return (
            self.duration
            if self.start_time is None
            else max(0, self.duration - int(monotonic() - self.start_time))
        )

    def format_time(self):
        m, s = divmod(self.get_remaining_time(), 60)
        return f"{m:02}:{s:02}"

    def is_expired(self):
        return self.get_remaining_time() == 0


class PomodoroTimer(QuizTimer):
    def __init__(self, work_minutes=25, break_minutes=5):
        self.work = work_minutes
        self.rest = break_minutes
        self.focus = True
        super().__init__(work_minutes)

    def advance(self):
        self.focus = not self.focus
        self.duration = (self.work if self.focus else self.rest) * 60
        self.start()


def get_daily_quote():
    return [
        "Explain one idea in your own words.",
        "Try recalling a definition before you reread it.",
        "Turn today's hardest concept into a question.",
        "Compare two examples and name the difference.",
    ][date.today().toordinal() % 4]


def copy_to_clipboard(text):
    st.code(text, language=None, wrap_lines=True)
