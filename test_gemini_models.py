from unittest.mock import Mock

import pytest
import requests

from modules.gemini_processor import GeminiProcessor
from modules.text_processing import StudyError


@pytest.mark.parametrize("backend", ["groq", "gemini"])
@pytest.mark.parametrize("status", [400, 401, 403, 404, 429, 503, 200])
def test_service_errors(monkeypatch, backend, status):
    monkeypatch.setattr(
        "modules.gemini_processor.setting",
        lambda name, default="": default or "test-only",
    )
    monkeypatch.setattr("modules.gemini_processor.sleep", lambda t: None)
    response = Mock(status_code=status)
    response.json.return_value = {}
    post = Mock(return_value=response)
    monkeypatch.setattr(requests, "post", post)
    with pytest.raises(StudyError) as caught:
        GeminiProcessor(backend).generate("hello")
    assert "test-only" not in str(caught.value)
    assert post.call_count == (2 if status == 503 else 1)


def test_key_missing(monkeypatch):
    monkeypatch.setattr("modules.gemini_processor.setting", lambda *args: "")
    with pytest.raises(StudyError, match="GROQ_API_KEY"):
        GeminiProcessor("groq").generate("hello")


def test_bad_quiz(monkeypatch):
    client = GeminiProcessor("gemini")
    monkeypatch.setattr(
        client, "generate", lambda *args: '{"items":[{"question":"incomplete"}]}'
    )
    with pytest.raises(StudyError):
        client.generate_quiz("test", 1)
    with pytest.raises(StudyError):
        client.generate_flashcards("", 1)
    with pytest.raises(StudyError):
        client.tutor_mode("", "sample")
