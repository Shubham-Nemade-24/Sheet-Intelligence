"""
Text extraction service for PDF, DOCX, TXT, and image files.
Supports OCR for scanned PDFs and images via pytesseract.
"""

import logging
from pathlib import Path
from pypdf import PdfReader
from docx import Document as DocxDocument

logger = logging.getLogger(__name__)

# Image extensions we support
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff", ".tif"}


def extract_text(file_path: str) -> str:
    """
    Extract text from a file based on its extension.

    Supports: .pdf, .docx, .txt, and image files (.png, .jpg, .jpeg, .webp, etc.)
    Returns the full extracted text as a string.
    """
    path = Path(file_path)
    ext = path.suffix.lower()

    if ext == ".pdf":
        return _extract_pdf(path)
    elif ext == ".docx":
        return _extract_docx(path)
    elif ext == ".txt":
        return _extract_txt(path)
    elif ext in IMAGE_EXTENSIONS:
        return _extract_image(path)
    else:
        raise ValueError(f"Unsupported file type: {ext}. Supported: .pdf, .docx, .txt, images")


def _extract_pdf(path: Path) -> str:
    """Extract text from all pages of a PDF. Falls back to OCR for scanned pages."""
    try:
        reader = PdfReader(str(path))
        pages = []
        ocr_pages = []

        for i, page in enumerate(reader.pages):
            text = page.extract_text()
            if text and text.strip():
                pages.append(text.strip())
            else:
                ocr_pages.append(i)

        # If some pages had no text layer, try OCR
        if ocr_pages and not pages:
            logger.info(f"PDF {path.name} appears scanned, attempting OCR on {len(ocr_pages)} pages...")
            ocr_text = _ocr_pdf(path)
            if ocr_text and ocr_text.strip():
                return ocr_text
            raise ValueError(
                f"No text could be extracted from {path.name}. "
                "The PDF may be image-based and OCR failed."
            )
        elif ocr_pages:
            # Some pages had text, some didn't — try OCR for the blank ones
            logger.info(f"PDF {path.name}: {len(ocr_pages)} pages had no text, attempting OCR supplement...")
            ocr_text = _ocr_pdf(path)
            if ocr_text:
                pages.append(f"\n[OCR extracted text]\n{ocr_text}")

        if not pages:
            raise ValueError(f"No text could be extracted from {path.name}.")

        full_text = "\n\n".join(pages)
        logger.info(f"Extracted {len(full_text)} chars from {path.name} ({len(reader.pages)} pages)")
        return full_text
    except Exception as e:
        if "No text could be extracted" in str(e):
            raise
        raise RuntimeError(f"Failed to read PDF {path.name}: {e}")


def _ocr_pdf(path: Path) -> str:
    """OCR a PDF by converting pages to images first."""
    try:
        from PIL import Image
        import pytesseract
        import tempfile
        import subprocess

        # Use pdf2image-like approach via PIL; for simpler approach, convert pages
        # Try using pdftoppm if available, otherwise fall back
        texts = []

        # Convert PDF pages to images using subprocess (pdftoppm)
        with tempfile.TemporaryDirectory() as tmpdir:
            try:
                subprocess.run(
                    ["pdftoppm", "-png", "-r", "300", str(path), f"{tmpdir}/page"],
                    check=True, capture_output=True, timeout=60
                )
                # Read generated page images
                page_images = sorted(Path(tmpdir).glob("page-*.png"))
                for img_path in page_images:
                    img = Image.open(str(img_path))
                    text = pytesseract.image_to_string(img, lang="eng")
                    if text and text.strip():
                        texts.append(text.strip())
            except (FileNotFoundError, subprocess.CalledProcessError):
                # pdftoppm not available, try direct PIL approach for single-page
                try:
                    img = Image.open(str(path))
                    text = pytesseract.image_to_string(img, lang="eng")
                    if text and text.strip():
                        texts.append(text.strip())
                except Exception:
                    logger.warning(f"Could not OCR PDF {path.name} — no pdftoppm and PIL failed")
                    return ""

        return "\n\n".join(texts)
    except ImportError:
        logger.warning("pytesseract or Pillow not installed — cannot OCR PDFs")
        return ""
    except Exception as e:
        logger.warning(f"OCR failed for PDF {path.name}: {e}")
        return ""


def _extract_image(path: Path) -> str:
    """Extract text from an image file using OCR (pytesseract)."""
    try:
        from PIL import Image
        import pytesseract

        img = Image.open(str(path))

        # Convert to RGB if necessary (e.g. RGBA, palette mode)
        if img.mode not in ("L", "RGB"):
            img = img.convert("RGB")

        text = pytesseract.image_to_string(img, lang="eng")

        if not text or not text.strip():
            raise ValueError(
                f"No text could be extracted from image {path.name}. "
                "The image may not contain readable text."
            )

        logger.info(f"OCR extracted {len(text)} chars from {path.name}")
        return text.strip()

    except ImportError:
        raise RuntimeError(
            "pytesseract and Pillow are required for image processing. "
            "Install them with: pip install pytesseract Pillow"
        )
    except ValueError:
        raise
    except Exception as e:
        raise RuntimeError(f"Failed to OCR image {path.name}: {e}")


def _extract_docx(path: Path) -> str:
    """Extract text from a Word document."""
    try:
        doc = DocxDocument(str(path))
        paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]

        # Also extract from tables
        for table in doc.tables:
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                if cells:
                    paragraphs.append(" | ".join(cells))

        if not paragraphs:
            raise ValueError(f"No text found in {path.name}")

        full_text = "\n".join(paragraphs)
        logger.info(f"Extracted {len(full_text)} chars from {path.name}")
        return full_text
    except Exception as e:
        if "No text found" in str(e):
            raise
        raise RuntimeError(f"Failed to read DOCX {path.name}: {e}")


def _extract_txt(path: Path) -> str:
    """Read a plain text file."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace").strip()
        if not text:
            raise ValueError(f"Empty text file: {path.name}")
        logger.info(f"Read {len(text)} chars from {path.name}")
        return text
    except UnicodeDecodeError:
        # Fallback to latin-1
        text = path.read_text(encoding="latin-1", errors="replace").strip()
        return text
