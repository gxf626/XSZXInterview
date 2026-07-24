from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.orm import Session

from app.core.deps import require_password_ok, require_roles
from app.core.errors import BizError
from app.core.response import ok
from app.db.session import get_db
from app.models import Resume, User
from app.services import resume_service

router = APIRouter(prefix="/resume", tags=["resume"])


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


@router.delete("/{resume_id}")
def delete_resume(
    resume_id: int,
    user: User = Depends(require_roles("student")),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    resume_service.deactivate_resume(db, user, resume_id)
    return ok(message="已停用")
