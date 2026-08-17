from __future__ import annotations

import threading
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.errors import BizError
from app.core.timeutil import format_cn
from app.db.session import SessionLocal
from app.models import Class, ResumeTemplate, User
from app.services.model import template_summarize
from app.utils.file_text import extract_text_from_file
from app.utils.storage import save_resume_file


def template_to_dict(tpl: ResumeTemplate, *, include_body: bool = False) -> dict:
    data = {
        "id": tpl.id,
        "teacher_id": tpl.teacher_id,
        "class_id": tpl.class_id,
        "position": tpl.position,
        "title": tpl.title,
        "file_name": tpl.file_name,
        "file_type": tpl.file_type,
        "status": tpl.status,
        "is_active": bool(tpl.is_active),
        "key_points": tpl.key_points or [],
        "error_message": tpl.error_message,
        "has_text": bool(tpl.parsed_text and tpl.parsed_text.strip()),
        "created_at": format_cn(tpl.created_at),
        "updated_at": format_cn(tpl.updated_at),
    }
    if include_body:
        data["generic_template"] = tpl.parsed_text or ""
    return data


def _normalize_position(position: str) -> str:
    name = (position or "").strip()
    if len(name) < 2 or len(name) > 64:
        raise BizError(40001, "岗位名称长度须在 2～64 字")
    return name


def _activate_for_position(db: Session, tpl: ResumeTemplate, *, commit: bool = True) -> None:
    """同一讲师、同一岗位仅一份启用。"""
    q = update(ResumeTemplate).where(
        ResumeTemplate.teacher_id == tpl.teacher_id,
        ResumeTemplate.id != tpl.id,
        ResumeTemplate.position == tpl.position,
    )
    db.execute(q.values(is_active=0))
    tpl.is_active = 1
    if commit:
        db.commit()


def _existing_generic_for_position(db: Session, teacher_id: int, position: str, exclude_id: int) -> str | None:
    row = db.scalar(
        select(ResumeTemplate).where(
            ResumeTemplate.teacher_id == teacher_id,
            ResumeTemplate.position == position,
            ResumeTemplate.status == "completed",
            ResumeTemplate.id != exclude_id,
            ResumeTemplate.parsed_text.is_not(None),
        ).order_by(ResumeTemplate.is_active.desc(), ResumeTemplate.id.desc())
    )
    return row.parsed_text if row else None


def _build_template_bg(template_id: int) -> None:
    db = SessionLocal()
    try:
        tpl = db.get(ResumeTemplate, template_id)
        if not tpl:
            return
        try:
            text = extract_text_from_file(Path(tpl.file_path), tpl.file_type)
            if not text.strip():
                raise ValueError("未能从文件中提取到文本内容")
            tpl.source_text = text[:50000]
            position = tpl.position or "通用岗位"
            existing = _existing_generic_for_position(db, tpl.teacher_id, position, tpl.id)
            summarized = template_summarize.summarize_to_generic_template(
                resume_text=text,
                position=position,
                existing_generic=existing,
            )
            tpl.parsed_text = summarized["generic_template"]
            tpl.key_points = summarized.get("key_points") or []
            if not tpl.title or tpl.title in ("优秀简历模版", tpl.file_name):
                tpl.title = summarized.get("title") or f"{position}通用模版"
            tpl.status = "completed"
            tpl.error_message = None
            _activate_for_position(db, tpl, commit=False)
            # 同岗位旧模版标记停用（保留历史）
            db.execute(
                update(ResumeTemplate)
                .where(
                    ResumeTemplate.teacher_id == tpl.teacher_id,
                    ResumeTemplate.position == position,
                    ResumeTemplate.id != tpl.id,
                )
                .values(is_active=0)
            )
            db.commit()
        except Exception as exc:  # noqa: BLE001
            tpl.status = "failed"
            tpl.is_active = 0
            tpl.error_message = str(exc)[:500]
            db.commit()
    finally:
        db.close()


async def upload_template(
    db: Session,
    teacher: User,
    upload: UploadFile,
    *,
    position: str,
    title: str = "",
    class_id: int | None = None,
) -> ResumeTemplate:
    position = _normalize_position(position)
    title = (title or "").strip() or f"{position}通用模版"
    if class_id is not None:
        clazz = db.get(Class, class_id)
        if not clazz:
            raise BizError(40401, "班级不存在", 404)
        if teacher.role == "teacher" and clazz.teacher_id != teacher.id:
            raise BizError(40301, "无权限为该班级上传模版", 403)

    filename, path, suffix = await save_resume_file(upload)
    tpl = ResumeTemplate(
        teacher_id=teacher.id,
        class_id=class_id,
        position=position,
        title=title[:128],
        file_name=filename,
        file_path=path,
        file_type=suffix,
        status="parsing",
        is_active=0,
    )
    db.add(tpl)
    db.commit()
    db.refresh(tpl)
    threading.Thread(target=_build_template_bg, args=(tpl.id,), daemon=True).start()
    return tpl


def list_templates(db: Session, teacher: User) -> list[ResumeTemplate]:
    q = select(ResumeTemplate).where(ResumeTemplate.teacher_id == teacher.id).order_by(ResumeTemplate.id.desc())
    return list(db.scalars(q).all())


def list_active_position_templates_for_student(db: Session, student: User) -> list[ResumeTemplate]:
    """学员可见：本班讲师已启用且解析成功的岗位通用模版（每个岗位一份）。"""
    if not student.class_id:
        return []
    clazz = db.get(Class, student.class_id)
    if not clazz:
        return []
    rows = db.scalars(
        select(ResumeTemplate)
        .where(
            ResumeTemplate.teacher_id == clazz.teacher_id,
            ResumeTemplate.is_active == 1,
            ResumeTemplate.status == "completed",
            ResumeTemplate.position.is_not(None),
        )
        .order_by(ResumeTemplate.position.asc(), ResumeTemplate.id.desc())
    ).all()
    # 每个岗位只保留最新启用的一份
    seen: set[str] = set()
    result: list[ResumeTemplate] = []
    for r in rows:
        key = (r.position or "").strip().lower()
        if not key or key in seen:
            continue
        seen.add(key)
        result.append(r)
    return result


def get_template_by_position_for_student(
    db: Session, student: User, position: str
) -> ResumeTemplate | None:
    position = _normalize_position(position)
    if not student.class_id:
        return None
    clazz = db.get(Class, student.class_id)
    if not clazz:
        return None
    # 精确匹配优先
    tpl = db.scalar(
        select(ResumeTemplate).where(
            ResumeTemplate.teacher_id == clazz.teacher_id,
            ResumeTemplate.position == position,
            ResumeTemplate.is_active == 1,
            ResumeTemplate.status == "completed",
        )
    )
    if tpl:
        return tpl
    # 模糊包含匹配
    rows = list_active_position_templates_for_student(db, student)
    pos_l = position.lower()
    for r in rows:
        p = (r.position or "").lower()
        if pos_l in p or p in pos_l:
            return r
    return None


def set_template_active(db: Session, teacher: User, template_id: int, active: bool) -> ResumeTemplate:
    tpl = db.get(ResumeTemplate, template_id)
    if not tpl or tpl.teacher_id != teacher.id:
        raise BizError(40401, "模版不存在", 404)
    if active:
        if tpl.status != "completed" or not tpl.parsed_text:
            raise BizError(40002, "模版尚未生成成功，无法启用")
        if not tpl.position:
            raise BizError(40002, "模版缺少岗位信息，无法启用")
        _activate_for_position(db, tpl)
    else:
        tpl.is_active = 0
        db.commit()
    db.refresh(tpl)
    return tpl


def delete_template(db: Session, teacher: User, template_id: int) -> None:
    tpl = db.get(ResumeTemplate, template_id)
    if not tpl or tpl.teacher_id != teacher.id:
        raise BizError(40401, "模版不存在", 404)
    db.delete(tpl)
    db.commit()
