"""Run explicitly to test provider access. Never display credentials."""

from modules.gemini_processor import GeminiProcessor
from modules.text_processing import StudyError

if __name__ == "__main__":
    for backend in ("groq", "gemini"):
        client = GeminiProcessor(backend)
        try:
            client.generate("Reply only with OK.")
            print(backend, "live response received")
        except StudyError as exc:
            print(backend, exc)
