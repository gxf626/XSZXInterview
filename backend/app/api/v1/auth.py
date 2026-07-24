from datetime import timedelta

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, require_password_ok
from app.core.errors import BizError
from app.core.response import ok
from app.core.security import create_access_token, create_refresh_token, decode_token
from app.db.session import get_db
from app.models import User
from app.schemas.common import (
    ChangePasswordRequest,
    LoginRequest,
    RefreshRequest,
    UserMeUpdate,
)
from app.services import user_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login")
def login(body: LoginRequest, db: Session = Depends(get_db)):
    user = user_service.authenticate(db, body.username.strip(), body.password)
    return ok(
        {
            "access_token": create_access_token(user.id, user.role),
            "refresh_token": create_refresh_token(user.id, user.role),
            "token_type": "bearer",
            "must_change_password": bool(user.must_change_password),
            "user": user_service.to_user_out(user).model_dump(),
        }
    )


@router.post("/refresh")
def refresh(body: RefreshRequest, db: Session = Depends(get_db)):
    try:
        payload = decode_token(body.refresh_token)
    except ValueError as exc:
        raise BizError(40101, "刷新令牌无效", 401) from exc
    if payload.get("type") != "refresh":
        raise BizError(40101, "刷新令牌无效", 401)
    user = db.get(User, int(payload["sub"]))
    if not user or user.status != 1:
        raise BizError(40101, "刷新令牌无效", 401)
    return ok(
        {
            "access_token": create_access_token(user.id, user.role),
            "refresh_token": create_refresh_token(user.id, user.role),
            "token_type": "bearer",
        }
    )


@router.post("/change-password")
def change_password(
    body: ChangePasswordRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user_service.change_password(db, user, body.old_password, body.new_password)
    return ok(message="密码修改成功")
