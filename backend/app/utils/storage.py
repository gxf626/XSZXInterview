from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import UploadFile

from app.core.config import get_settings
from app.core.errors import BizError


async def save_resume_file(upload: UploadFile) -> tuple[str, str, str]:
    settings = get_settings()
    filename = upload.filename or "resume.txt"
    suffix = Path(filename).suffix.lower().lstrip(".")
    if suffix not in settings.resume_types:
        raise BizError(40001, f"不支持的文件类型，仅支持：{','.join(sorted(settings.resume_types))}")
    content = await upload.read()
    max_bytes = settings.max_resume_size_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise BizError(40001, f"文件大小不能超过 {settings.max_resume_size_mb}MB")
    stored_name = f"{uuid.uuid4().hex}.{suffix}"
    dest = settings.resume_dir / stored_name
    dest.write_bytes(content)
    return filename, str(dest), suffix
