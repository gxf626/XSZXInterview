from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.deps import require_password_ok, require_roles
from app.core.errors import BizError
from app.core.response import ok
from app.core.timeutil import format_cn
from app.db.session import get_db
from app.models import Class, InterviewReport, InterviewSession, User
from app.schemas.common import (
    ClassCreate,
    ClassUpdate,
    StudentCreate,
    StudentPatch,
    TeacherCommentRequest,
    TeacherOptScoreRequest,
)
from app.services import interview_service, resume_template_service, student_import_service, user_service

router = APIRouter(prefix="/teacher", tags=["teacher"])


def _teacher_or_admin(user: User = Depends(require_roles("teacher", "admin"))) -> User:
    return user


@router.get("/classes")
def list_classes(
    user: User = Depends(_teacher_or_admin),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    q = select(Class)
    if user.role == "teacher":
        q = q.where(Class.teacher_id == user.id)
    classes = db.scalars(q.order_by(Class.id.desc())).all()
    items = []
    for c in classes:
        count = db.scalar(
            select(func.count()).select_from(User).where(User.class_id == c.id, User.role == "student")
        ) or 0
        items.append(
            {
                "id": c.id,
                "name": c.name,
                "teacher_id": c.teacher_id,
                "status": c.status,
                "started_on": c.started_on.isoformat() if c.started_on else None,
                "remark": c.remark,
                "student_count": count,
            }
        )
    return ok(items)


@router.post("/classes")
def create_class(
    body: ClassCreate,
    user: User = Depends(_teacher_or_admin),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    # 建班与分配讲师统一由管理员完成
    raise BizError(40301, "建班请联系管理员操作", 403)


@router.patch("/classes/{class_id}")
def update_class(
    class_id: int,
    body: ClassUpdate,
    user: User = Depends(_teacher_or_admin),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    clazz = db.get(Class, class_id)
    if not clazz:
        raise BizError(40401, "班级不存在", 404)
    if user.role == "teacher" and clazz.teacher_id != user.id:
        raise BizError(40301, "无权限", 403)
    # 讲师仅可启停本班；改名/改派讲师由管理员操作
    if user.role == "teacher":
        if body.teacher_id is not None or body.name is not None:
            raise BizError(40301, "班级信息请联系管理员修改", 403)
        if body.status is not None:
            clazz.status = body.status
        if body.started_on is not None:
            clazz.started_on = user_service.parse_date(body.started_on)
        if body.remark is not None:
            clazz.remark = body.remark
        db.commit()
        db.refresh(clazz)
        return ok(
            {
                "id": clazz.id,
                "name": clazz.name,
                "teacher_id": clazz.teacher_id,
                "status": clazz.status,
                "started_on": clazz.started_on.isoformat() if clazz.started_on else None,
                "remark": clazz.remark,
            }
        )
    if body.name is not None:
        clazz.name = body.name.strip()
    if body.teacher_id is not None:
        teacher = db.get(User, body.teacher_id)
        if not teacher or teacher.role != "teacher":
            raise BizError(40001, "请选择有效讲师")
        clazz.teacher_id = body.teacher_id
    if body.status is not None:
        clazz.status = body.status
    if body.started_on is not None:
        clazz.started_on = user_service.parse_date(body.started_on)
    if body.remark is not None:
        clazz.remark = body.remark
    db.commit()
    db.refresh(clazz)
    return ok(
        {
            "id": clazz.id,
            "name": clazz.name,
            "teacher_id": clazz.teacher_id,
            "status": clazz.status,
            "started_on": clazz.started_on.isoformat() if clazz.started_on else None,
            "remark": clazz.remark,
        }
    )


@router.post("/classes/{class_id}/students")
def create_student(
    class_id: int,
    body: StudentCreate,
    user: User = Depends(_teacher_or_admin),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    student = user_service.create_student(
        db,
        class_id=class_id,
        real_name=body.real_name.strip(),
        phone=body.phone.strip() if body.phone else None,
        id_card=body.id_card.strip().upper(),
        target_position=body.target_position,
        target_positions=body.target_positions,
        creator=user,
    )
    return ok(user_service.to_user_out(student).model_dump())


@router.get("/students/import-template")
def download_import_template(
    user: User = Depends(_teacher_or_admin),
    _: User = Depends(require_password_ok),
):
    data = student_import_service.build_import_template_bytes()
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=student_import_template.xlsx"},
    )


@router.post("/classes/{class_id}/students/import")
async def import_students(
    class_id: int,
    file: UploadFile = File(...),
    user: User = Depends(_teacher_or_admin),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    filename = (file.filename or "").lower()
    if not filename.endswith((".xlsx", ".xlsm")):
        raise BizError(40001, "请上传 Excel（.xlsx）文件")
    content = await file.read()
    if not content:
        raise BizError(40001, "文件为空")
    result = student_import_service.import_students_from_xlsx(
        db,
        creator=user,
        default_class_id=class_id,
        file_bytes=content,
    )
    return ok(result)


@router.get("/classes/{class_id}/students")
def list_students(
    class_id: int,
    user: User = Depends(_teacher_or_admin),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    clazz = db.get(Class, class_id)
    if not clazz:
        raise BizError(40401, "班级不存在", 404)
    if user.role == "teacher" and clazz.teacher_id != user.id:
        raise BizError(40301, "无权限", 403)
    return ok(user_service.class_student_stats(db, class_id))


@router.patch("/students/{student_id}")
def patch_student(
    student_id: int,
    body: StudentPatch,
    user: User = Depends(_teacher_or_admin),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    student = db.get(User, student_id)
    if not student or student.role != "student":
        raise BizError(40401, "学员不存在", 404)
    if user.role == "teacher":
        if not student.class_id:
            raise BizError(40301, "无权限", 403)
        clazz = db.get(Class, student.class_id)
        if not clazz or clazz.teacher_id != user.id:
            raise BizError(40301, "无权限", 403)
    if body.status is not None:
        student.status = body.status
    if body.class_id is not None:
        new_class = db.get(Class, body.class_id)
        if not new_class:
            raise BizError(40401, "目标班级不存在", 404)
        if user.role == "teacher" and new_class.teacher_id != user.id:
            raise BizError(40301, "无权限调班到他班", 403)
        student.class_id = body.class_id
    if body.reset_password:
        user_service.reset_student_password(db, student)
    else:
        db.commit()
    db.refresh(student)
    return ok(user_service.to_user_out(student).model_dump())


@router.get("/students/{student_id}")
def student_detail(
    student_id: int,
    user: User = Depends(_teacher_or_admin),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    student = db.get(User, student_id)
    if not student or student.role != "student":
        raise BizError(40401, "学员不存在", 404)
    if user.role == "teacher":
        if not student.class_id:
            raise BizError(40301, "无权限", 403)
        clazz = db.get(Class, student.class_id)
        if not clazz or clazz.teacher_id != user.id:
            raise BizError(40301, "无权限", 403)
    return ok(user_service.to_user_out(student).model_dump())


@router.get("/students/{student_id}/interview-analytics")
def student_interview_analytics(
    student_id: int,
    limit: int = 10,
    user: User = Depends(_teacher_or_admin),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    """老师查看指定学员的面试数据分析（与学员个人资料页同源）。"""
    student = db.get(User, student_id)
    if not student or student.role != "student":
        raise BizError(40401, "学员不存在", 404)
    if user.role == "teacher":
        if not student.class_id:
            raise BizError(40301, "无权限", 403)
        clazz = db.get(Class, student.class_id)
        if not clazz or clazz.teacher_id != user.id:
            raise BizError(40301, "无权限", 403)
    return ok(interview_service.get_student_interview_analytics(db, student, limit=limit))


@router.get("/students/{student_id}/interviews")
def student_interviews(
    student_id: int,
    user: User = Depends(_teacher_or_admin),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    student = db.get(User, student_id)
    if not student or student.role != "student":
        raise BizError(40401, "学员不存在", 404)
    if user.role == "teacher":
        if not student.class_id:
            raise BizError(40301, "无权限", 403)
        clazz = db.get(Class, student.class_id)
        if not clazz or clazz.teacher_id != user.id:
            raise BizError(40301, "无权限", 403)
    rows = db.scalars(
        select(InterviewSession)
        .where(InterviewSession.user_id == student_id)
        .order_by(InterviewSession.id.desc())
    ).all()
    items = []
    for s in rows:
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
            }
        )
    return ok(items)


@router.get("/students/{student_id}/resume")
def student_resume(
    student_id: int,
    user: User = Depends(_teacher_or_admin),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    from app.services import resume_service

    student = db.get(User, student_id)
    if not student or student.role != "student":
        raise BizError(40401, "学员不存在", 404)
    if user.role == "teacher":
        if not student.class_id:
            raise BizError(40301, "无权限", 403)
        clazz = db.get(Class, student.class_id)
        if not clazz or clazz.teacher_id != user.id:
            raise BizError(40301, "无权限", 403)
    resume = resume_service.get_latest_resume(db, student)
    if not resume:
        return ok(None)
    return ok(resume_service.resume_to_dict(resume, student=student))


@router.get("/student-resumes")
def list_student_resumes(
    user: User = Depends(require_roles("teacher")),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    """查看名下所有学员的有效简历及分析/优化结果。"""
    from app.services import resume_service

    return ok(resume_service.list_teacher_student_resumes(db, user))


@router.patch("/resumes/{resume_id}/opt-score")
def score_resume_optimization(
    resume_id: int,
    body: TeacherOptScoreRequest,
    user: User = Depends(require_roles("teacher")),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    """对某次简历优化结果评分。"""
    from app.services import resume_service

    resume = resume_service.set_teacher_opt_score(
        db, user, resume_id, score=body.score, comment=body.comment
    )
    student = db.get(User, resume.user_id)
    return ok(resume_service.resume_to_dict(resume, student=student))


# ---------- 优秀简历模版（供学员对照分析） ----------


@router.get("/resume-templates")
def list_resume_templates(
    user: User = Depends(require_roles("teacher", "admin")),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    if user.role == "admin":
        # 管理员查看时需指定；此处返回空列表，避免越权扫全库
        return ok([])
    items = resume_template_service.list_templates(db, user)
    return ok([resume_template_service.template_to_dict(t) for t in items])


@router.post("/resume-templates")
async def upload_resume_template(
    file: UploadFile = File(...),
    position: str = Form(..., min_length=2, max_length=64),
    title: str = Form(""),
    class_id: int | None = Form(None),
    user: User = Depends(require_roles("teacher")),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    """上传优秀简历样本：系统按岗位总结为通用模版，供学员按岗位对照评分。"""
    tpl = await resume_template_service.upload_template(
        db, user, file, position=position, title=title, class_id=class_id
    )
    return ok(resume_template_service.template_to_dict(tpl))


@router.patch("/resume-templates/{template_id}/active")
def activate_resume_template(
    template_id: int,
    active: bool = True,
    user: User = Depends(require_roles("teacher")),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    tpl = resume_template_service.set_template_active(db, user, template_id, active)
    return ok(resume_template_service.template_to_dict(tpl))


@router.delete("/resume-templates/{template_id}")
def delete_resume_template(
    template_id: int,
    user: User = Depends(require_roles("teacher")),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    resume_template_service.delete_template(db, user, template_id)
    return ok(message="已删除")
