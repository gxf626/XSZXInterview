from __future__ import annotations

import threading
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.errors import BizError
from app.core.timeutil import format_cn
from app.db.session import SessionLocal
from app.models import Class, InterviewReport, InterviewSession, Resume, User
from app.services import resume_template_service
from app.services.model import parse as parse_model
from app.services.model import review as review_model
from app.services.user_service import get_user_target_positions
from app.utils.file_text import extract_text_from_file
from app.utils.storage import save_resume_file


def resume_to_dict(resume: Resume, *, student: User | None = None) -> dict:
    review = resume.review_result if isinstance(resume.review_result, dict) else None
    data = {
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
        "review_status": resume.review_status or "idle",
        "review_result": review,
        "review_error": resume.review_error,
        "reviewed_at": format_cn(resume.reviewed_at),
        "teacher_opt_score": float(resume.teacher_opt_score)
        if resume.teacher_opt_score is not None
        else None,
        "teacher_opt_comment": resume.teacher_opt_comment,
        "created_at": format_cn(resume.created_at),
        "updated_at": format_cn(resume.updated_at),
    }
    if student is not None:
        data["student_id"] = student.id
        data["student_name"] = student.real_name
        data["student_username"] = student.username
        data["class_id"] = student.class_id
    return data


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
            resume.review_status = "idle"
            resume.review_result = None
            resume.review_error = None
            resume.reviewed_at = None
            resume.teacher_opt_score = None
            resume.teacher_opt_comment = None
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
        review_status="idle",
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


def get_recent_interview_summaries(db: Session, user_id: int, limit: int = 5) -> list[dict]:
    """取学员最近若干次已出报告的面试，供简历优化参考。"""
    rows = db.execute(
        select(InterviewSession, InterviewReport)
        .join(InterviewReport, InterviewReport.session_id == InterviewSession.id)
        .where(
            InterviewSession.user_id == user_id,
            InterviewReport.status == "completed",
        )
        .order_by(InterviewSession.id.desc())
        .limit(limit)
    ).all()
    items: list[dict] = []
    for session, report in rows:
        items.append(
            {
                "session_id": session.id,
                "position": session.position,
                "exam_mode": session.exam_mode,
                "total_score": float(report.total_score) if report.total_score is not None else None,
                "summary": report.summary or "",
                "suggestions": report.suggestions or "",
                "dimension_scores": report.dimension_scores or {},
            }
        )
    return items


def _review_resume_bg(resume_id: int, user_id: int, position: str | None = None) -> None:
    db = SessionLocal()
    try:
        resume = db.get(Resume, resume_id)
        user = db.get(User, user_id)
        if not resume or not user or resume.user_id != user.id:
            return
        if resume.status != "completed":
            resume.review_status = "failed"
            resume.review_error = "简历尚未解析成功"
            db.commit()
            return
        try:
            text = resume.parsed_text or ""
            if not text.strip() and resume.file_path:
                text = extract_text_from_file(Path(resume.file_path), resume.file_type)
            if not text.strip():
                raise ValueError("简历文本为空，无法分析")

            positions = get_user_target_positions(user)
            target = (position or "").strip() or (positions[0] if positions else (user.target_position or ""))
            tpl = None
            if target:
                tpl = resume_template_service.get_template_by_position_for_student(db, user, target)
            recent = get_recent_interview_summaries(db, user.id, limit=5)
            result = review_model.review_resume(
                resume_text=text,
                resume_summary=(resume.parsed_content or {}).get("summary") or "",
                tech_stack=resume.tech_stack or [],
                projects=resume.projects or [],
                target_position=target,
                template_text=tpl.parsed_text if tpl else None,
                template_title=(
                    f"{tpl.position} · {tpl.title}" if tpl and tpl.position else (tpl.title if tpl else None)
                ),
                recent_interviews=recent,
            )
            if tpl:
                result["template_id"] = tpl.id
                result["template_position"] = tpl.position
            result["review_position"] = target
            resume.review_result = result
            resume.review_status = "completed"
            resume.review_error = None
            resume.reviewed_at = datetime.now().replace(microsecond=0)
            resume.teacher_opt_score = None
            resume.teacher_opt_comment = None
            db.commit()
        except Exception as exc:  # noqa: BLE001
            resume.review_status = "failed"
            resume.review_error = str(exc)[:500]
            db.commit()
    finally:
        db.close()


def start_resume_review(
    db: Session,
    user: User,
    resume_id: int | None = None,
    *,
    position: str | None = None,
) -> Resume:
    """触发 AI 简历分析与优化（异步）。对照教师岗位通用模版，并结合近 5 次面试。"""
    if resume_id:
        resume = db.get(Resume, resume_id)
        if not resume or resume.user_id != user.id:
            raise BizError(40401, "简历不存在", 404)
    else:
        resume = get_latest_resume(db, user)
        if not resume:
            raise BizError(40401, "请先上传简历", 404)
    if resume.status != "completed":
        raise BizError(40002, "请先等待简历解析成功后再分析")
    if resume.review_status == "reviewing":
        return resume

    resume.review_status = "reviewing"
    resume.review_error = None
    db.commit()
    db.refresh(resume)
    threading.Thread(
        target=_review_resume_bg,
        args=(resume.id, user.id, position),
        daemon=True,
    ).start()
    return resume


def list_teacher_student_resumes(db: Session, teacher: User) -> list[dict]:
    """讲师名下所有班级学员的有效简历（解析成功且激活）。"""
    class_ids = list(db.scalars(select(Class.id).where(Class.teacher_id == teacher.id)).all())
    if not class_ids:
        return []
    students = db.scalars(
        select(User).where(
            User.role == "student",
            User.class_id.in_(class_ids),
            User.status == 1,
        )
    ).all()
    if not students:
        return []
    student_map = {s.id: s for s in students}
    resumes = db.scalars(
        select(Resume)
        .where(
            Resume.user_id.in_(list(student_map.keys())),
            Resume.is_active == 1,
            Resume.status == "completed",
        )
        .order_by(Resume.updated_at.desc())
    ).all()
    class_name_map = {
        c.id: c.name for c in db.scalars(select(Class).where(Class.id.in_(class_ids))).all()
    }
    items = []
    for r in resumes:
        student = student_map.get(r.user_id)
        if not student:
            continue
        item = resume_to_dict(r, student=student)
        item["class_name"] = class_name_map.get(student.class_id or 0) or "—"
        items.append(item)
    return items


def set_teacher_opt_score(
    db: Session,
    teacher: User,
    resume_id: int,
    *,
    score: float,
    comment: str | None = None,
) -> Resume:
    """讲师对某次简历优化结果评分。"""
    resume = db.get(Resume, resume_id)
    if not resume:
        raise BizError(40401, "简历不存在", 404)
    student = db.get(User, resume.user_id)
    if not student or student.role != "student" or not student.class_id:
        raise BizError(40401, "学员不存在", 404)
    clazz = db.get(Class, student.class_id)
    if not clazz or clazz.teacher_id != teacher.id:
        raise BizError(40301, "无权限", 403)
    if resume.review_status != "completed" or not resume.review_result:
        raise BizError(40002, "该简历尚无完成的优化结果，无法评分")
    if score < 0 or score > 100:
        raise BizError(40001, "评分需在 0～100 之间")
    resume.teacher_opt_score = Decimal(str(round(score, 2)))
    resume.teacher_opt_comment = (comment or "").strip()[:1000] or None
    db.commit()
    db.refresh(resume)
    return resume
