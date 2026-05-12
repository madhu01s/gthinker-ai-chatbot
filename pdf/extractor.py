# pdf/extractor.py
import os
import PyPDF2
import docx
import pdfplumber
from pytesseract import image_to_string
from PIL import Image


def _extract_text_pdf_pdfplumber(path):
    pages = []
    with pdfplumber.open(path) as pdf:
        # Some PDFs are encrypted — pdfplumber exposes .is_encrypted on open attempt
        for page in pdf.pages:
            txt = page.extract_text()
            if txt and txt.strip():
                pages.append(txt)
            else:
                # fallback OCR: render page to image and run pytesseract
                try:
                    im = page.to_image(resolution=300).original
                    ocr = image_to_string(im)
                    if ocr and ocr.strip():
                        pages.append(ocr)
                except Exception:
                    # ignore OCR failures, continue
                    pass
    return "\n".join(pages)


def _extract_text_pdf_pypdf2(path):
    pages = []
    with open(path, "rb") as f:
        reader = PyPDF2.PdfReader(f)
        if getattr(reader, "is_encrypted", False):
            # PyPDF2 sometimes cannot read encrypted files unless decrypted
            raise Exception("PDF appears to be encrypted / password protected.")
        for page in reader.pages:
            try:
                txt = page.extract_text()
                if txt and txt.strip():
                    pages.append(txt)
            except Exception:
                continue
    return "\n".join(pages)


def _extract_text_docx(path):
    doc = docx.Document(path)
    paragraphs = [p.text for p in doc.paragraphs if p.text and p.text.strip()]
    return "\n".join(paragraphs)


def _extract_text_txt(path):
    # Try utf-8 then latin-1
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except UnicodeDecodeError:
        with open(path, "r", encoding="latin-1") as f:
            return f.read()


def extract_text_from_file(filepath: str, extension: str) -> str:
    """
    Main extraction function. extension should be 'pdf', 'docx' or 'txt'.
    Returns a string (possibly empty) or raises an Exception if extraction fails.
    """
    extension = extension.lower()
    if extension == "pdf":
        # try pdfplumber first (better OCR fallback), then pyPDF2 fallback
        try:
            text = _extract_text_pdf_pdfplumber(filepath)
            if text and text.strip():
                return text
        except Exception:
            pass

        # fallback to pypdf2 (some PDFs behave differently)
        try:
            text2 = _extract_text_pdf_pypdf2(filepath)
            if text2 and text2.strip():
                return text2
        except Exception as e:
            raise Exception(f"PDF extraction failed: {e}")

        # if both failed, return empty string (caller can treat as OCR-needed)
        return ""

    elif extension == "docx":
        return _extract_text_docx(filepath)

    else:
        # treat everything else as text
        return _extract_text_txt(filepath)
