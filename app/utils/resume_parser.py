import io
from typing import Tuple


def extract_text_from_resume(filename: str, content: bytes) -> str:
    """
    Extract plain text from an uploaded resume (.txt, .md, or .pdf).

    Raises ValueError for unsupported file types or empty content.
    """
    if not content:
        raise ValueError("Uploaded resume file is empty.")

    lower_name = (filename or "").lower()
    if lower_name.endswith((".txt", ".md")):
        return content.decode("utf-8", errors="ignore").strip()

    if lower_name.endswith(".pdf"):
        text = _extract_pdf_text(content)
        if not text:
            raise ValueError("Could not extract readable text from the PDF.")
        return text

    raise ValueError("Unsupported file format. Please upload a .pdf, .txt, or .md file.")


def _extract_pdf_text(content: bytes) -> str:
    """Extract text from PDF bytes using PyMuPDF (fitz) or pypdf if available."""
    try:
        import fitz  # PyMuPDF

        with fitz.open(stream=content, filetype="pdf") as doc:
            pages = [page.get_text("text") for page in doc]
        return "\n".join(pages).strip()
    except ImportError:
        pass

    try:
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(content))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages).strip()
    except ImportError as exc:
        raise ValueError(
            "PDF parsing requires pymupdf or pypdf to be installed."
        ) from exc
