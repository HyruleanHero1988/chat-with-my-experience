from pathlib import Path
from typing import Iterable

from langchain_core.documents import Document
from pypdf import PdfReader


SUPPORTED_EXTENSIONS = {".txt", ".md", ".pdf"}


def _read_pdf(path: Path) -> str:
    reader = PdfReader(str(path))
    pages = [page.extract_text() or "" for page in reader.pages]
    return "\n".join(pages).strip()


def iter_local_documents(root: Path) -> Iterable[Document]:
    if not root.exists():
        raise FileNotFoundError(f"Local journal directory not found: {root}")

    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            continue

        text = _read_pdf(path) if path.suffix.lower() == ".pdf" else path.read_text(encoding="utf-8", errors="ignore")
        if not text.strip():
            continue

        yield Document(
            page_content=text,
            metadata={
                "source": str(path),
                "filename": path.name,
                "loader": "local",
            },
        )

