from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from docx import Document
from lxml.etree import XMLSyntaxError
from PIL import Image
from pptx import Presentation
from pypdf import PdfReader
from pypdf.errors import PyPdfError

from .ocr_audio import read_image
from .text_processing import StudyError, join_pages


class FileLoader:
    def load_pdf(self, file, cleanup=False):
        reader = PdfReader(file)
        if reader.is_encrypted:
            raise StudyError("Unlock the PDF before uploading.")
        if len(reader.pages) > 150:
            raise StudyError("Split this PDF into sections of 150 pages or fewer.")
        pages = []
        scans = 0
        for i, page in enumerate(reader.pages):
            text = page.extract_text() or ""
            if not text.strip() and page.images.keys():
                scans += 1
                if scans > 12:
                    raise StudyError(
                        "Split scanned PDFs into groups of at most 12 pages."
                    )
                import pypdfium2 as pdfium

                with pdfium.PdfDocument(file.getvalue()) as pdf:
                    pg = pdf[i]
                    scale = min(2, 2400 / max(pg.get_size()))
                    bitmap = pg.render(scale=scale)
                    text = read_image(bitmap.to_pil())
                    bitmap.close()
                    pg.close()
            pages.append(text)
        return join_pages(pages, cleanup)

    @staticmethod
    def table(table):
        return "\n".join(
            " | ".join(cell.text for cell in row.cells) for row in table.rows
        )

    def load_docx(self, file):
        doc = Document(file)
        return "\n".join(
            el.text if hasattr(el, "text") else self.table(el)
            for el in doc.iter_inner_content()
        )

    def load_pptx(self, file):
        return "\n\n".join(
            "\n".join(
                self.table(shape.table)
                if shape.has_table
                else getattr(shape, "text", "")
                for shape in slide.shapes
            )
            for slide in Presentation(file).slides
        )

    def load_image(self, file):
        with Image.open(file) as image:
            return read_image(image)

    def load_txt(self, file):
        data = file.read()
        if data.startswith((b"\xff\xfe", b"\xfe\xff")):
            return data.decode("utf-16")
        if b"\x00" in data:
            raise StudyError("Save the text as UTF-8 or UTF-16 with a byte-order mark.")
        try:
            return data.decode("utf-8-sig")
        except UnicodeDecodeError:
            return data.decode("cp1252")

    def extract(self, name, data, cleanup=False):
        if not data:
            raise StudyError("The file is empty.")
        if len(data) > 20 * 1024**2:
            raise StudyError("Each file must be 20 MB or smaller.")
        ext = Path(name).suffix.lower()
        stream = BytesIO(data)
        try:
            if ext in (".docx", ".pptx"):
                with ZipFile(stream) as z:
                    if sum(item.file_size for item in z.infolist()) > 80000000:
                        raise StudyError("Office file expands beyond 80 MB.")
                stream.seek(0)
            if ext == ".pdf":
                text = self.load_pdf(stream, cleanup)
            elif ext == ".docx":
                text = self.load_docx(stream)
            elif ext == ".pptx":
                text = self.load_pptx(stream)
            elif ext == ".txt":
                text = self.load_txt(stream)
            elif ext in (".jpg", ".jpeg", ".png"):
                text = self.load_image(stream)
            else:
                raise StudyError("Unsupported file type.")
        except StudyError:
            raise
        except (
            OSError,
            ValueError,
            TypeError,
            KeyError,
            IndexError,
            RuntimeError,
            BadZipFile,
            PyPdfError,
            XMLSyntaxError,
            Image.DecompressionBombError,
            EOFError,
        ) as exc:
            raise StudyError(
                "Could not read this file. Check its format, encryption and OCR setup."
            ) from exc
        if not text.strip():
            raise StudyError("No readable text was found.")
        if len(text) > 1000000:
            raise StudyError("Split this file into smaller sections.")
        return text.strip()

    def load_multiple_files(self, files):
        unique = {}
        for f in files:
            data = f.getvalue()
            key = sha256(data).digest()
            if key not in unique:
                unique[key] = self.extract(f.name, data)
        return "\n\n".join(unique.values())
