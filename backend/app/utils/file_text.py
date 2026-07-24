from __future__ import annotations

from pathlib import Path

import fitz  # PyMuPDF
from docx import Document


def extract_text_from_file(file_path: Path, file_type: str) -> str:
    file_type = file_type.lower()
    if file_type == "txt":
        raw = file_path.read_bytes()
        for enc in ("utf-8", "gbk", "utf-16"):
            try:
                return raw.decode(enc)
            except UnicodeDecodeError:
                continue
        return raw.decode("utf-8", errors="ignore")
    if file_type == "pdf":
        doc = fitz.open(file_path)
        parts = [page.get_text() for page in doc]
        doc.close()
        return "\n".join(parts)
    if file_type == "docx":
        document = Document(str(file_path))
        return "\n".join(p.text for p in document.paragraphs)
    raise ValueError(f"不支持的文件类型：{file_type}")
