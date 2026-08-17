from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import require_password_ok, require_roles
from app.core.errors import BizError
from app.core.response import ok
from app.core.timeutil import format_cn
from app.db.session import get_db
from app.models import Class, InterviewReport, InterviewSession, User
from app.schemas.common import AnswerSubmit, InterviewCreate, TeacherCommentRequest
from app.services import interview_service

router = APIRouter(tags=["interviews"])


@router.post("/interviews")
def create_interview(
    body: InterviewCreate,
    user: User = Depends(require_roles("student")),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    session = interview_service.create_interview(
        db,
        user,
        exam_mode=body.exam_mode,
        interview_type=body.interview_type,
        position=body.position,
        difficulty=body.difficulty,
        question_count=body.question_count,
        duration_minutes=body.duration_minutes,
        resume_id=body.resume_id,
    )
    return ok(
        {
            "id": session.id,
            "status": session.status,
            "deadline_at": session.deadline_at.isoformat() if session.deadline_at else None,
            "question_count": session.question_count,
            "current": interview_service.question_view(session),
            "remaining_seconds": interview_service.remaining_seconds(session),
        }
    )


@router.get("/interviews")
def list_interviews(
    exam_mode: str | None = None,
    status: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: User = Depends(require_roles("student")),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    q = select(InterviewSession).where(InterviewSession.user_id == user.id)
    if exam_mode:
        q = q.where(InterviewSession.exam_mode == exam_mode)
    if status:
        q = q.where(InterviewSession.status == status)
    rows = db.scalars(q.order_by(InterviewSession.id.desc())).all()
    total = len(rows)
    start = (page - 1) * page_size
    page_rows = rows[start : start + page_size]
    items = []
    for s in page_rows:
        s = interview_service.ensure_not_timeout(db, s)
        report = db.scalar(select(InterviewReport).where(InterviewReport.session_id == s.id))
        items.append(
            {
                "id": s.id,
                "exam_mode": s.exam_mode,
                "interview_type": s.interview_type,
                "position": s.position,
                "status": s.status,
                "difficulty": s.difficulty,
                "question_count": s.question_count,
                "created_at": format_cn(s.created_at),
                "total_score": float(report.total_score) if report and report.total_score is not None else None,
                "report_status": report.status if report else None,
                "allow_resume": bool(getattr(s, "allow_resume", 1)),
                # 出题中/待开始可进入；练习进行中可续答；考核进行中不可续答
                "can_continue": s.status in ("generating", "ready")
                or (s.status == "in_progress" and s.exam_mode == "practice"),
            }
        )
    return ok({"items": items, "total": total, "page": page, "page_size": page_size})


@router.get("/interviews/{session_id}")
def interview_detail(
    session_id: int,
    user: User = Depends(require_roles("student", "teacher", "admin")),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    session = interview_service._get_owned_session(db, user, session_id)
    session = interview_service.ensure_not_timeout(db, session)
    return ok(
        {
            "id": session.id,
            "exam_mode": session.exam_mode,
            "interview_type": session.interview_type,
            "position": session.position,
            "difficulty": session.difficulty,
            "question_count": session.question_count,
            "duration_minutes": session.duration_minutes,
            "status": session.status,
            "current_seq": session.current_seq,
            "deadline_at": session.deadline_at.isoformat() if session.deadline_at else None,
            "remaining_seconds": interview_service.remaining_seconds(session),
            "started_at": session.started_at.isoformat() if session.started_at else None,
            "finished_at": session.finished_at.isoformat() if session.finished_at else None,
            "allow_resume": bool(getattr(session, "allow_resume", 1)),
        }
    )


@router.get("/interviews/{session_id}/current")
def current_question(
    session_id: int,
    user: User = Depends(require_roles("student")),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    session = interview_service._get_owned_session(db, user, session_id)
    session = interview_service.ensure_not_timeout(db, session)
    if session.status == "in_progress":
        interview_service.assert_can_continue(session)
    return ok(
        {
            "question": interview_service.question_view(session) if session.status == "in_progress" else None,
            "remaining_seconds": interview_service.remaining_seconds(session),
            "status": session.status,
            "exam_mode": session.exam_mode,
            "allow_resume": bool(getattr(session, "allow_resume", 1)),
        }
    )


@router.post("/interviews/{session_id}/start")
def start_interview(
    session_id: int,
    user: User = Depends(require_roles("student")),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    """出题完成后，用户点击开始作答再启动计时。"""
    session = interview_service.start_answering(db, user, session_id)
    return ok(
        {
            "id": session.id,
            "status": session.status,
            "deadline_at": session.deadline_at.isoformat() if session.deadline_at else None,
            "remaining_seconds": interview_service.remaining_seconds(session),
            "current": interview_service.question_view(session),
        }
    )


@router.post("/interviews/{session_id}/answers")
def submit_answer(
    session_id: int,
    body: AnswerSubmit,
    user: User = Depends(require_roles("student")),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    result = interview_service.submit_answer(db, user, session_id, body.question_uuid, body.answer)
    return ok(result)


@router.post("/interviews/{session_id}/prev")
def prev_question(
    session_id: int,
    body: AnswerSubmit,
    user: User = Depends(require_roles("student")),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    """返回上一题（会先保存当前题作答内容）。"""
    result = interview_service.prev_question(
        db, user, session_id, body.question_uuid, body.answer
    )
    return ok(result)


@router.post("/interviews/{session_id}/finish")
def finish_interview(
    session_id: int,
    user: User = Depends(require_roles("student")),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    session = interview_service.finish_by_user(db, user, session_id)
    return ok({"id": session.id, "status": session.status})


@router.post("/interviews/{session_id}/leave")
def leave_interview(
    session_id: int,
    user: User = Depends(require_roles("student")),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    """考核中途离开：自动交卷且禁止续答。练习模式无副作用。"""
    session = interview_service.leave_exam_session(db, user, session_id)
    return ok({"id": session.id, "status": session.status, "allow_resume": bool(session.allow_resume)})


@router.post("/interviews/{session_id}/rescore")
def rescore_interview(
    session_id: int,
    user: User = Depends(require_roles("student", "teacher", "admin")),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    return ok(interview_service.rescore_session(db, user, session_id))


@router.get("/interviews/{session_id}/report")
def get_report(
    session_id: int,
    user: User = Depends(require_roles("student", "teacher", "admin")),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    return ok(interview_service.get_report(db, user, session_id))


@router.patch("/reports/{report_id}/teacher-comment")
def teacher_comment(
    report_id: int,
    body: TeacherCommentRequest,
    user: User = Depends(require_roles("teacher", "admin")),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    report = db.get(InterviewReport, report_id)
    if not report:
        raise BizError(40401, "报告不存在", 404)
    session = db.get(InterviewSession, report.session_id)
    if not session:
        raise BizError(40401, "场次不存在", 404)
    if user.role == "teacher":
        student = db.get(User, session.user_id)
        if not student or not student.class_id:
            raise BizError(40301, "无权限", 403)
        clazz = db.get(Class, student.class_id)
        if not clazz or clazz.teacher_id != user.id:
            raise BizError(40301, "无权限", 403)
    report.teacher_comment = body.teacher_comment.strip()
    db.commit()
    return ok({"id": report.id, "teacher_comment": report.teacher_comment})
