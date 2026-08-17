from fastapi import APIRouter, Depends, File, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import require_password_ok, require_roles
from app.core.errors import BizError
from app.core.response import ok
from app.db.session import get_db
from app.models import Resume, User
from app.services import resume_service, resume_template_service

router = APIRouter(prefix="/resume", tags=["resume"])


class ResumeReviewRequest(BaseModel):
    position: str | None = Field(default=None, max_length=64, description="对照分析的岗位")


@router.post("/upload")
async def upload_resume(
    file: UploadFile = File(...),
    user: User = Depends(require_roles("student")),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    resume = await resume_service.upload_and_parse_async(db, user, file)
    return ok(resume_service.resume_to_dict(resume))


@router.get("/parse-status/{resume_id}")
def parse_status(
    resume_id: int,
    user: User = Depends(require_roles("student")),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    resume = db.get(Resume, resume_id)
    if not resume or resume.user_id != user.id:
        raise BizError(40401, "简历不存在", 404)
    return ok(resume_service.resume_to_dict(resume))


@router.get("/current")
def current_resume(
    user: User = Depends(require_roles("student")),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    # 简历页展示最新一份（含解析中）；开面仍由服务端校验 completed
    resume = resume_service.get_latest_resume(db, user)
    return ok(resume_service.resume_to_dict(resume) if resume else None)


@router.get("/position-templates")
def list_position_templates(
    user: User = Depends(require_roles("student")),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    """学员可选的岗位通用模版列表（来自本班讲师）。"""
    items = resume_template_service.list_active_position_templates_for_student(db, user)
    return ok([resume_template_service.template_to_dict(t) for t in items])


@router.post("/review")
def start_review(
    body: ResumeReviewRequest | None = None,
    user: User = Depends(require_roles("student")),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    """对当前简历发起 AI 分析与优化；传 position 时对照该岗位通用模版，并结合近 5 次面试。"""
    position = body.position if body else None
    resume = resume_service.start_resume_review(db, user, position=position)
    return ok(resume_service.resume_to_dict(resume))


@router.post("/{resume_id}/review")
def start_review_by_id(
    resume_id: int,
    body: ResumeReviewRequest | None = None,
    user: User = Depends(require_roles("student")),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    position = body.position if body else None
    resume = resume_service.start_resume_review(db, user, resume_id=resume_id, position=position)
    return ok(resume_service.resume_to_dict(resume))


@router.delete("/{resume_id}")
def delete_resume(
    resume_id: int,
    user: User = Depends(require_roles("student")),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    resume_service.deactivate_resume(db, user, resume_id)
    return ok(message="已停用")
