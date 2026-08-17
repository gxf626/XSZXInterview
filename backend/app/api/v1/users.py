from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, require_password_ok
from app.core.errors import BizError
from app.core.response import ok
from app.core.security import validate_phone
from app.db.session import get_db
from app.models import User
from app.schemas.common import UserMeUpdate
from app.services import interview_service, user_service

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return ok(user_service.to_user_out(user).model_dump())


@router.get("/me/interview-analytics")
def my_interview_analytics(
    limit: int = 10,
    user: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    """个人资料页：最近面试成绩折线 + 知识点掌握雷达。"""
    return ok(interview_service.get_student_interview_analytics(db, user, limit=limit))


@router.patch("/me")
def update_me(
    body: UserMeUpdate,
    user: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    if body.real_name is not None:
        user.real_name = body.real_name.strip()
    if body.phone is not None:
        phone = body.phone.strip()
        if not phone:
            user.phone = None
        else:
            if not validate_phone(phone):
                raise BizError(40001, "手机号格式不正确")
            exists = db.scalar(select(User).where(User.phone == phone, User.id != user.id))
            if exists:
                raise BizError(40901, "手机号已存在", 409)
            user.phone = phone
    if body.target_positions is not None:
        positions = user_service.normalize_target_positions(body.target_positions, required=True)
        user_service.apply_target_positions(user, positions)
    db.commit()
    db.refresh(user)
    return ok(user_service.to_user_out(user).model_dump())
