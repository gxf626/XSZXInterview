from collections.abc import Callable
from typing import Optional

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.errors import BizError
from app.core.security import decode_token
from app.db.session import get_db
from app.models import User

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    cred: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not cred:
        raise BizError(40101, "未登录或令牌无效", 401)
    try:
        payload = decode_token(cred.credentials)
    except ValueError as exc:
        raise BizError(40101, "未登录或令牌无效", 401) from exc
    if payload.get("type") != "access":
        raise BizError(40101, "未登录或令牌无效", 401)
    user_id = int(payload["sub"])
    user = db.get(User, user_id)
    if not user or user.status != 1:
        raise BizError(40101, "未登录或令牌无效", 401)
    return user


def require_roles(*roles: str) -> Callable:
    def _dep(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise BizError(40301, "无权限", 403)
        return user

    return _dep


def require_password_ok(user: User = Depends(get_current_user)) -> User:
    if user.must_change_password:
        raise BizError(40302, "必须先修改密码", 403)
    return user
