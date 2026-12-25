import pytest
from PIL import Image

from modules.ocr_audio import read_image
from modules.text_processing import StudyError


def test_unavailable(monkeypatch):
    monkeypatch.setenv("TESSERACT_CMD", "test")
    monkeypatch.setattr("modules.ocr_audio.pytesseract.get_languages", lambda: [])
    with pytest.raises(StudyError):
        read_image(Image.new("RGB", (100, 100)))
