from __future__ import annotations

import threading
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.errors import BizError
from app.db.session import SessionLocal
from app.models import Resume, User
from app.services.model import parse as parse_model
from app.utils.file_text import extract_text_from_file
from app.utils.storage import save_resume_file


def resume_to_dict(resume: Resume) -> dict:
    return {
        "id": resume.id,
        "file_name": resume.file_name,
        "file_type": resume.file_type,
        "status": resume.status,
        "is_active": bool(resume.is_active),
        "tech_stack": resume.tech_stack or [],
        "projects": resume.projects or [],
        "education": resume.education,
        "work_experience": resume.work_experience,
        "summary": (resume.parsed_content or {}).get("summary") if resume.parsed_content else None,
        "error_message": resume.error_message,
        "created_at": resume.created_at.isoformat(sep=" ", timespec="seconds") if resume.created_at else None,
        "updated_at": resume.updated_at.isoformat(sep=" ", timespec="seconds") if resume.updated_at else None,
    }


def _parse_resume_bg(resume_id: int, user_id: int) -> None:
    db = SessionLocal()
    try:
        resume = db.get(Resume, resume_id)
        user = db.get(User, user_id)
        if not resume or not user:
            return
        try:
            text = extract_text_from_file(Path(resume.file_path), resume.file_type)
            if not text.strip():
                raise ValueError("未能从文件中提取到文本内容")
            parsed = parse_model.parse_resume(text)
            resume.parsed_content = parsed
            resume.tech_stack = parsed.get("tech_stack") or []
            resume.projects = parsed.get("projects") or []
            resume.education = parsed.get("education") or ""
            resume.work_experience = parsed.get("work_experience") or ""
            resume.parsed_text = (
                f"{parsed.get('summary', '')}\n"
                f"技术栈：{parsed.get('tech_stack')}\n"
                f"教育：{parsed.get('education')}\n"
                f"经历：{parsed.get('work_experience')}\n"
                f"项目：{parsed.get('projects')}"
            )
            resume.status = "completed"
            resume.is_active = 1
            resume.error_message = None
            user.resume_id = resume.id
            db.commit()
        except Exception as exc:  # noqa: BLE001
            resume.status = "failed"
            resume.error_message = str(exc)[:500]
            resume.is_active = 0
            db.commit()
    finally:
        db.close()


async def upload_and_parse_async(db: Session, user: User, upload: UploadFile) -> Resume:
    """上传后立即返回，解析在后台线程执行。"""
    filename, path, suffix = await save_resume_file(upload)

    db.execute(
        update(Resume).where(Resume.user_id == user.id, Resume.is_active == 1).values(is_active=0)
    )
    resume = Resume(
        user_id=user.id,
        file_name=filename,
        file_path=path,
        file_type=suffix,
        status="parsing",
        is_active=0,
    )
    db.add(resume)
    db.commit()
    db.refresh(resume)

    threading.Thread(
        target=_parse_resume_bg,
        args=(resume.id, user.id),
        daemon=True,
    ).start()
    return resume


def get_current_resume(db: Session, user: User) -> Resume | None:
    """面试开场用：仅返回解析成功的有效简历。"""
    if user.resume_id:
        resume = db.get(Resume, user.resume_id)
        if resume and resume.user_id == user.id and resume.is_active == 1 and resume.status == "completed":
            return resume
    return db.scalar(
        select(Resume).where(
            Resume.user_id == user.id,
            Resume.is_active == 1,
            Resume.status == "completed",
        )
    )


def get_latest_resume(db: Session, user: User) -> Resume | None:
    """简历页展示用：返回最新一份（含解析中/失败）。"""
    return db.scalar(
        select(Resume).where(Resume.user_id == user.id).order_by(Resume.id.desc())
    )


def deactivate_resume(db: Session, user: User, resume_id: int) -> None:
    resume = db.get(Resume, resume_id)
    if not resume or resume.user_id != user.id:
        raise BizError(40401, "简历不存在", 404)
    resume.is_active = 0
    if user.resume_id == resume.id:
        user.resume_id = None
    db.commit()
