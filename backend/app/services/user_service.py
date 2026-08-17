from __future__ import annotations

import re
from datetime import date
from typing import Optional

from pypinyin import Style, lazy_pinyin
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import BizError
from app.core.timeutil import format_cn
from app.core.security import (
    decrypt_id_card,
    encrypt_id_card,
    hash_password,
    id_card_hash,
    mask_id_card,
    validate_id_card,
    validate_phone,
    verify_password,
)
from app.models import Class, InterviewReport, InterviewSession, User
from app.schemas.common import UserOut


def normalize_target_positions(raw: list[str] | None, *, required: bool = False) -> list[str]:
    """校验并规范化目标岗位，允许 1～3 个。"""
    if raw is None:
        if required:
            raise BizError(40001, "请至少填写 1 个目标岗位")
        return []
    cleaned: list[str] = []
    seen: set[str] = set()
    for item in raw:
        name = (item or "").strip()
        if not name:
            continue
        if len(name) < 2 or len(name) > 64:
            raise BizError(40001, "每个目标岗位长度须在 2～64 字")
        key = name.lower()
        if key in seen:
            continue
        seen.add(key)
        cleaned.append(name)
    if len(cleaned) > 3:
        raise BizError(40001, "目标岗位最多选择 3 个")
    if required and not cleaned:
        raise BizError(40001, "请至少填写 1 个目标岗位")
    return cleaned


def get_user_target_positions(user: User) -> list[str]:
    raw = getattr(user, "target_positions", None)
    if isinstance(raw, list) and raw:
        return [str(x).strip() for x in raw if str(x).strip()]
    if user.target_position and user.target_position.strip():
        return [user.target_position.strip()]
    return []


def apply_target_positions(user: User, positions: list[str]) -> None:
    user.target_positions = positions
    user.target_position = positions[0] if positions else None


def to_user_out(user: User, show_masked: bool = True) -> UserOut:
    masked = None
    if show_masked and user.id_card_encrypted:
        try:
            masked = mask_id_card(decrypt_id_card(user.id_card_encrypted))
        except Exception:  # noqa: BLE001
            masked = "****"
    positions = get_user_target_positions(user)
    return UserOut(
        id=user.id,
        username=user.username,
        real_name=user.real_name,
        phone=user.phone,
        id_card_masked=masked,
        role=user.role,
        class_id=user.class_id,
        resume_id=user.resume_id,
        must_change_password=bool(user.must_change_password),
        target_position=positions[0] if positions else None,
        target_positions=positions,
        status=user.status,
    )


def authenticate(db: Session, username: str, password: str) -> User:
    user = db.scalar(select(User).where(User.username == username))
    if not user or not verify_password(password, user.password_hash):
        raise BizError(40101, "用户名或密码错误", 401)
    if user.status != 1:
        raise BizError(40301, "账号已禁用", 403)
    return user


def change_password(db: Session, user: User, old_password: str, new_password: str) -> None:
    if not verify_password(old_password, user.password_hash):
        raise BizError(40002, "原密码不正确")
    if old_password == new_password:
        raise BizError(40002, "新密码不能与原密码相同")
    if len(new_password) < 4:
        raise BizError(40001, "新密码长度至少 4 位")
    user.password_hash = hash_password(new_password)
    user.must_change_password = 0
    db.commit()


def ensure_admin(db: Session) -> None:
    """初始化管理员：xszxadmin / xszx"""
    exists = db.scalar(select(User).where(User.username == "xszxadmin"))
    if exists:
        return
    admin = User(
        username="xszxadmin",
        password_hash=hash_password("xszx"),
        real_name="系统管理员",
        role="admin",
        status=1,
        must_change_password=0,
    )
    db.add(admin)
    db.commit()


def create_teacher(db: Session, *, username: str, real_name: str, phone: Optional[str], creator_id: int) -> User:
    if db.scalar(select(User).where(User.username == username)):
        raise BizError(40901, "用户名已存在", 409)
    if phone:
        if not validate_phone(phone):
            raise BizError(40001, "手机号格式不正确")
        if db.scalar(select(User).where(User.phone == phone)):
            raise BizError(40901, "手机号已存在", 409)
    teacher = User(
        username=username,
        password_hash=hash_password("xszx"),
        real_name=real_name,
        phone=phone,
        role="teacher",
        status=1,
        must_change_password=1,
        created_by=creator_id,
    )
    db.add(teacher)
    db.commit()
    db.refresh(teacher)
    return teacher


def name_initials(real_name: str) -> str:
    """姓名转大写拼音首字母，如 郭旭锋 -> GXF。"""
    name = (real_name or "").strip()
    if not name:
        return "X"
    parts = lazy_pinyin(name, style=Style.FIRST_LETTER)
    letters = "".join(re.findall(r"[a-zA-Z]", "".join(parts))).upper()
    if letters:
        return letters
    ascii_letters = "".join(re.findall(r"[a-zA-Z]", name)).upper()
    return ascii_letters or "X"


def build_student_username(
    db: Session,
    class_name: str,
    real_name: str,
    *,
    exclude_user_id: Optional[int] = None,
) -> str:
    """账号 = 班级名称 + 姓名拼音首字母，冲突时追加数字。"""
    prefix = re.sub(r"[\s　]+", "", (class_name or "").strip())
    # 保留中文、字母、数字、下划线；去掉其他符号
    prefix = re.sub(r"[^\u4e00-\u9fff0-9A-Za-z_]", "", prefix)
    initials = name_initials(real_name)
    base = f"{prefix}{initials}"[:28] or f"STU{initials}"[:28] or "STU"
    candidate = base
    idx = 2
    while True:
        q = select(User).where(User.username == candidate)
        if exclude_user_id is not None:
            q = q.where(User.id != exclude_user_id)
        if not db.scalar(q):
            return candidate
        suffix = str(idx)
        candidate = f"{base[: 32 - len(suffix)]}{suffix}"
        idx += 1
        if idx > 9999:
            raise BizError(40901, "无法生成唯一账号")


def migrate_student_usernames(db: Session) -> int:
    """按「班级名称+姓名首字母」规则重写已有学员账号。"""
    students = db.scalars(select(User).where(User.role == "student")).all()
    changed = 0
    for student in students:
        if not student.class_id:
            continue
        clazz = db.get(Class, student.class_id)
        if not clazz:
            continue
        try:
            new_username = build_student_username(
                db,
                clazz.name,
                student.real_name,
                exclude_user_id=student.id,
            )
        except BizError:
            continue
        if student.username != new_username:
            student.username = new_username
            changed += 1
    if changed:
        db.commit()
    return changed


def create_student(
    db: Session,
    *,
    class_id: int,
    real_name: str,
    id_card: str,
    phone: Optional[str] = None,
    target_position: Optional[str] = None,
    target_positions: Optional[list[str]] = None,
    creator: User,
) -> User:
    clazz = db.get(Class, class_id)
    if not clazz:
        raise BizError(40401, "班级不存在", 404)
    if clazz.status != 1:
        raise BizError(40002, "班级已结训，无法添加学员")
    if creator.role == "teacher" and clazz.teacher_id != creator.id:
        raise BizError(40301, "无权限操作该班级", 403)
    real_name = real_name.strip()
    if not real_name:
        raise BizError(40001, "姓名不能为空")
    id_card = id_card.strip().upper()
    if not validate_id_card(id_card):
        raise BizError(40001, "身份证号格式不正确")
    phone_val: Optional[str] = None
    if phone and phone.strip():
        phone_val = phone.strip()
        if not validate_phone(phone_val):
            raise BizError(40001, "手机号格式不正确")
        if db.scalar(select(User).where(User.phone == phone_val)):
            raise BizError(40901, "手机号已存在", 409)
    card_hash = id_card_hash(id_card)
    if db.scalar(select(User).where(User.id_card_hash == card_hash)):
        raise BizError(40901, "身份证号已存在", 409)

    username = build_student_username(db, clazz.name, real_name)
    positions = normalize_target_positions(target_positions)
    if not positions and target_position and target_position.strip():
        positions = normalize_target_positions([target_position])
    student = User(
        username=username,
        password_hash=hash_password(id_card[-6:]),
        real_name=real_name,
        phone=phone_val,
        id_card_encrypted=encrypt_id_card(id_card),
        id_card_hash=card_hash,
        role="student",
        class_id=class_id,
        status=1,
        must_change_password=1,
        created_by=creator.id,
    )
    apply_target_positions(student, positions)
    db.add(student)
    db.commit()
    db.refresh(student)
    return student


def reset_student_password(db: Session, student: User) -> None:
    if not student.id_card_encrypted:
        raise BizError(40002, "该学员无身份证信息，无法重置")
    id_card = decrypt_id_card(student.id_card_encrypted)
    student.password_hash = hash_password(id_card[-6:])
    student.must_change_password = 1
    db.commit()


def parse_date(value: Optional[str]) -> Optional[date]:
    if not value:
        return None
    return date.fromisoformat(value)


def class_student_stats(db: Session, class_id: int) -> dict:
    """班级学员列表 + 面试表现汇总（批量查询，避免 N+1）。"""
    students = db.scalars(
        select(User).where(User.class_id == class_id, User.role == "student").order_by(User.id.asc())
    ).all()
    empty_summary = {
        "student_count": len(students),
        "active_interview_students": 0,
        "total_sessions": 0,
        "avg_score": None,
        "completion_rate": None,
        "timeout_rate": None,
    }
    if not students:
        return {"summary": empty_summary, "students": []}

    user_ids = [s.id for s in students]
    sessions = db.scalars(
        select(InterviewSession).where(InterviewSession.user_id.in_(user_ids))
    ).all()
    session_ids = [s.id for s in sessions]
    report_map: dict[int, InterviewReport] = {}
    if session_ids:
        reports = db.scalars(
            select(InterviewReport).where(
                InterviewReport.session_id.in_(session_ids),
                InterviewReport.status == "completed",
            )
        ).all()
        report_map = {r.session_id: r for r in reports}

    # user_id -> sessions
    sessions_by_user: dict[int, list[InterviewSession]] = {uid: [] for uid in user_ids}
    for sess in sessions:
        sessions_by_user.setdefault(sess.user_id, []).append(sess)

    class_scores: list[float] = []
    class_completed = 0
    class_timeout = 0
    class_settled = 0
    active_users: set[int] = set()

    result: list[dict] = []
    for s in students:
        user_sessions = sessions_by_user.get(s.id, [])
        # 最近一场：按 created_at / id
        latest_sess = None
        if user_sessions:
            latest_sess = max(
                user_sessions,
                key=lambda x: (x.created_at is not None, x.created_at or x.id, x.id),
            )

        practice_count = 0
        exam_count = 0
        timeout_count = 0
        completed_count = 0
        scores: list[float] = []
        latest_score = None

        # 按 id 倒序便于取最近已评分
        ordered = sorted(user_sessions, key=lambda x: x.id, reverse=True)
        for sess in ordered:
            if sess.status in ("completed", "timeout"):
                if sess.exam_mode == "practice":
                    practice_count += 1
                elif sess.exam_mode == "exam":
                    exam_count += 1
            if sess.status == "timeout":
                timeout_count += 1
                class_timeout += 1
                class_settled += 1
            elif sess.status == "completed":
                completed_count += 1
                class_completed += 1
                class_settled += 1

            # 进入过作答/已结束即算活跃
            if sess.started_at is not None or sess.status in (
                "in_progress",
                "scoring",
                "completed",
                "timeout",
            ):
                active_users.add(s.id)

            rep = report_map.get(sess.id)
            if rep is not None and rep.total_score is not None:
                val = float(rep.total_score)
                scores.append(val)
                class_scores.append(val)
                if latest_score is None:
                    # ordered 已按 id desc，第一场有分的即最近已评分
                    latest_score = round(val, 1)

        scored_count = len(scores)
        avg_score = round(sum(scores) / scored_count, 1) if scored_count else None
        best_score = round(max(scores), 1) if scored_count else None

        result.append(
            {
                "id": s.id,
                "username": s.username,
                "real_name": s.real_name,
                "phone": s.phone,
                "status": s.status,
                "target_position": get_user_target_positions(s)[0] if get_user_target_positions(s) else None,
                "target_positions": get_user_target_positions(s),
                "practice_count": practice_count,
                "exam_count": exam_count,
                "scored_count": scored_count,
                "avg_score": avg_score,
                "latest_score": latest_score,
                "best_score": best_score,
                "timeout_count": timeout_count,
                "completed_count": completed_count,
                "latest_interview_at": format_cn(latest_sess.created_at) if latest_sess else None,
            }
        )

    summary = {
        "student_count": len(students),
        "active_interview_students": len(active_users),
        "total_sessions": len(sessions),
        "avg_score": round(sum(class_scores) / len(class_scores), 1) if class_scores else None,
        "completion_rate": round(class_completed * 100.0 / class_settled, 1) if class_settled else None,
        "timeout_rate": round(class_timeout * 100.0 / class_settled, 1) if class_settled else None,
    }
    return {"summary": summary, "students": result}
