from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.deps import require_password_ok, require_roles
from app.core.errors import BizError
from app.core.response import ok
from app.db.session import get_db
from app.models import Class, User
from app.schemas.common import AdminUserPatch, ClassCreate, ClassUpdate, CreateTeacherRequest
from app.services import user_service

router = APIRouter(prefix="/admin", tags=["admin"])


def _teacher_name(db: Session, teacher_id: int) -> str | None:
    t = db.get(User, teacher_id)
    return t.real_name if t else None


def _validate_teacher(db: Session, teacher_id: int) -> User:
    teacher = db.get(User, teacher_id)
    if not teacher or teacher.role != "teacher":
        raise BizError(40001, "请选择有效讲师")
    if teacher.status != 1:
        raise BizError(40002, "该讲师账号已禁用")
    return teacher


@router.post("/teachers")
def create_teacher(
    body: CreateTeacherRequest,
    admin: User = Depends(require_roles("admin")),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    teacher = user_service.create_teacher(
        db,
        username=body.username.strip(),
        real_name=body.real_name.strip(),
        phone=body.phone.strip() if body.phone else None,
        creator_id=admin.id,
    )
    return ok(user_service.to_user_out(teacher).model_dump())


@router.get("/users")
def list_users(
    role: str | None = None,
    status: int | None = None,
    keyword: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    admin: User = Depends(require_roles("admin")),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    q = select(User)
    if role:
        q = q.where(User.role == role)
    if status is not None:
        q = q.where(User.status == status)
    if keyword:
        like = f"%{keyword}%"
        q = q.where((User.username.like(like)) | (User.real_name.like(like)) | (User.phone.like(like)))
    rows = db.scalars(q.order_by(User.id.desc())).all()
    total = len(rows)
    start = (page - 1) * page_size
    items = [user_service.to_user_out(u).model_dump() for u in rows[start : start + page_size]]
    return ok({"items": items, "total": total, "page": page, "page_size": page_size})


@router.patch("/users/{user_id}")
def patch_user(
    user_id: int,
    body: AdminUserPatch,
    admin: User = Depends(require_roles("admin")),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    user = db.get(User, user_id)
    if not user:
        raise BizError(40401, "用户不存在", 404)
    if body.status is not None:
        user.status = body.status
    if body.role is not None:
        if body.role not in ("student", "teacher", "admin"):
            raise BizError(40001, "角色无效")
        user.role = body.role
    db.commit()
    db.refresh(user)
    return ok(user_service.to_user_out(user).model_dump())


@router.get("/classes")
def list_classes(
    admin: User = Depends(require_roles("admin")),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    classes = db.scalars(select(Class).order_by(Class.id.desc())).all()
    items = []
    for c in classes:
        count = (
            db.scalar(
                select(func.count()).select_from(User).where(User.class_id == c.id, User.role == "student")
            )
            or 0
        )
        code = c.code or user_service.ensure_class_code(db, c)
        items.append(
            {
                "id": c.id,
                "name": c.name,
                "code": code,
                "teacher_id": c.teacher_id,
                "teacher_name": _teacher_name(db, c.teacher_id),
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
    admin: User = Depends(require_roles("admin")),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    if not body.teacher_id:
        raise BizError(40001, "请指定负责讲师")
    _validate_teacher(db, body.teacher_id)
    if body.code and body.code.strip():
        exists = db.scalar(select(Class).where(Class.code == body.code.strip()))
        if exists:
            raise BizError(40901, "班级编号已存在", 409)
    clazz = Class(
        name=body.name.strip(),
        code=(body.code.strip() if body.code else None),
        teacher_id=body.teacher_id,
        status=1,
        started_on=user_service.parse_date(body.started_on),
        remark=body.remark,
    )
    db.add(clazz)
    db.commit()
    db.refresh(clazz)
    if not clazz.code:
        user_service.ensure_class_code(db, clazz)
        db.refresh(clazz)
    return ok(
        {
            "id": clazz.id,
            "name": clazz.name,
            "code": clazz.code,
            "teacher_id": clazz.teacher_id,
            "teacher_name": _teacher_name(db, clazz.teacher_id),
            "status": clazz.status,
            "started_on": clazz.started_on.isoformat() if clazz.started_on else None,
            "remark": clazz.remark,
            "student_count": 0,
        }
    )


@router.patch("/classes/{class_id}")
def update_class(
    class_id: int,
    body: ClassUpdate,
    admin: User = Depends(require_roles("admin")),
    _: User = Depends(require_password_ok),
    db: Session = Depends(get_db),
):
    clazz = db.get(Class, class_id)
    if not clazz:
        raise BizError(40401, "班级不存在", 404)
    if body.name is not None:
        clazz.name = body.name.strip()
    if body.code is not None:
        code = body.code.strip()
        if code:
            exists = db.scalar(select(Class).where(Class.code == code, Class.id != clazz.id))
            if exists:
                raise BizError(40901, "班级编号已存在", 409)
            clazz.code = code
    if body.teacher_id is not None:
        _validate_teacher(db, body.teacher_id)
        clazz.teacher_id = body.teacher_id
    if body.status is not None:
        clazz.status = body.status
    if body.started_on is not None:
        clazz.started_on = user_service.parse_date(body.started_on)
    if body.remark is not None:
        clazz.remark = body.remark
    db.commit()
    db.refresh(clazz)
    count = (
        db.scalar(
            select(func.count()).select_from(User).where(User.class_id == clazz.id, User.role == "student")
        )
        or 0
    )
    return ok(
        {
            "id": clazz.id,
            "name": clazz.name,
            "code": clazz.code,
            "teacher_id": clazz.teacher_id,
            "teacher_name": _teacher_name(db, clazz.teacher_id),
            "status": clazz.status,
            "started_on": clazz.started_on.isoformat() if clazz.started_on else None,
            "remark": clazz.remark,
            "student_count": count,
        }
    )
