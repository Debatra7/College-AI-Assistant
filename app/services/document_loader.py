from pathlib import Path

from docx import Document as DocxDocument
from pypdf import PdfReader


ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md", ".markdown"}
ALLOWED_CONTENT_TYPES = {
    "application/pdf", "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "text/plain", "text/markdown", "application/octet-stream",
}


def validate_upload(filename: str, content_type: str, size_bytes: int, max_size_mb: int) -> None:
    if Path(filename).suffix.lower() not in ALLOWED_EXTENSIONS:
        raise ValueError("Only PDF, DOCX, TXT, and Markdown files are supported")
    if content_type not in ALLOWED_CONTENT_TYPES:
        raise ValueError("Unsupported content type")
    if size_bytes > max_size_mb * 1024 * 1024:
        raise ValueError(f"File exceeds the {max_size_mb} MB limit")


def extract_text(path: str) -> list[tuple[int | None, str]]:
    suffix = Path(path).suffix.lower()
    if suffix == ".pdf":
        return [(index + 1, page.extract_text() or "") for index, page in enumerate(PdfReader(path).pages)]
    if suffix == ".docx":
        return [(None, "\n".join(paragraph.text for paragraph in DocxDocument(path).paragraphs))]
    return [(None, Path(path).read_text(encoding="utf-8"))]