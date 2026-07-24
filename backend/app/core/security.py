from __future__ import annotations

import base64
import hashlib
import re
from datetime import datetime, timedelta, timezone
from typing import Any

from cryptography.fernet import Fernet
from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import get_settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def _fernet() -> Fernet:
    settings = get_settings()
    raw = settings.id_card_encrypt_key.encode("utf-8")
    key = base64.urlsafe_b64encode(hashlib.sha256(raw).digest())
    return Fernet(key)


def encrypt_id_card(id_card: str) -> str:
    return _fernet().encrypt(id_card.encode("utf-8")).decode("utf-8")


def decrypt_id_card(token: str) -> str:
    return _fernet().decrypt(token.encode("utf-8")).decode("utf-8")


def id_card_hash(id_card: str) -> str:
    settings = get_settings()
    salt = settings.id_card_encrypt_key
    return hashlib.sha256(f"{salt}:{id_card}".encode("utf-8")).hexdigest()


def mask_id_card(id_card: str) -> str:
    if not id_card or len(id_card) < 8:
        return "****"
    return f"{id_card[:3]}***********{id_card[-4:]}"


def validate_phone(phone: str) -> bool:
    return bool(re.fullmatch(r"1\d{10}", phone))


def validate_id_card(id_card: str) -> bool:
    return bool(re.fullmatch(r"\d{17}[\dXx]", id_card))


def create_token(data: dict[str, Any], expires_delta: timedelta) -> str:
    settings = get_settings()
    payload = data.copy()
    payload["exp"] = datetime.now(timezone.utc) + expires_delta
    return jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM)


def create_access_token(user_id: int, role: str) -> str:
    settings = get_settings()
    return create_token(
        {"sub": str(user_id), "role": role, "type": "access"},
        timedelta(minutes=settings.jwt_access_expire_minutes),
    )


def create_refresh_token(user_id: int, role: str) -> str:
    settings = get_settings()
    return create_token(
        {"sub": str(user_id), "role": role, "type": "refresh"},
        timedelta(days=settings.jwt_refresh_expire_days),
    )


def decode_token(token: str) -> dict[str, Any]:
    settings = get_settings()
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=[ALGORITHM])
    except JWTError as exc:
        raise ValueError("invalid token") from exc
