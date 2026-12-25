import os
import shutil
from functools import lru_cache
from pathlib import Path

import pytesseract
from PIL import ImageOps

from .text_processing import StudyError


@lru_cache(maxsize=1)
def engine():
    try:
        from rapidocr import RapidOCR
    except ImportError as exc:
        raise StudyError(
            "OCR needs Tesseract with English data or the optional RapidOCR package."
        ) from exc
    return RapidOCR()


def read_image(image):
    if image.width * image.height > 18000000:
        raise StudyError("Please reduce the image below 18 megapixels.")
    image = ImageOps.autocontrast(ImageOps.grayscale(ImageOps.exif_transpose(image)))
    image.thumbnail((2400, 2400))
    cmd = os.getenv("TESSERACT_CMD") or shutil.which("tesseract")
    if not cmd and os.name == "nt":
        candidate = (
            Path(os.getenv("ProgramFiles", "C:/Program Files"))
            / "Tesseract-OCR"
            / "tesseract.exe"
        )
        if candidate.is_file():
            cmd = str(candidate)
    if cmd:
        pytesseract.pytesseract.tesseract_cmd = cmd
        if "eng" not in pytesseract.get_languages():
            raise StudyError("Install English Tesseract data.")
        return pytesseract.image_to_string(image, lang="eng", timeout=25).strip()
    result = engine()(image.convert("RGB"))
    return "\n".join(result.txts or ())


class OCRAudioProcessor:
    def extract_text_from_image(self, file_path):
        from PIL import Image

        with Image.open(file_path) as image:
            return read_image(image)

    def text_to_speech(self, text):
        from .utils import TTSManager

        return TTSManager().speak(text)
