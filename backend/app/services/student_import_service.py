from __future__ import annotations

import io
from typing import Any

from openpyxl import Workbook, load_workbook
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import BizError
from app.models import Class, User
from app.services import user_service


TEMPLATE_HEADERS = ["序号", "姓名", "班级", "身份证号"]


def build_import_template_bytes() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "学员导入"
    ws.append(TEMPLATE_HEADERS)
    ws.append([1, "张三", "示例班级", "110101199001011234"])
    ws.append([2, "李四", "示例班级", "110101199002021234"])
    # 说明 sheet
    tip = wb.create_sheet("填写说明")
    tip.append(["说明"])
    tip.append(["1. 请勿修改表头：序号、姓名、班级、身份证号"])
    tip.append(["2. 班级请填写班级名称或班级编号，须与系统中一致"])
    tip.append(["3. 账号规则：班级名称 + 姓名拼音首字母；密码：身份证后六位"])
    tip.append(["4. 导入成功后请线下告知学员账号与初始密码，并要求首次登录改密"])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _cell_str(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _resolve_class(
    db: Session,
    *,
    creator: User,
    default_class: Class,
    class_text: str,
) -> Class:
    text = (class_text or "").strip()
    if not text:
        return default_class
    q = select(Class).where(Class.status == 1)
    if creator.role == "teacher":
        q = q.where(Class.teacher_id == creator.id)
    classes = db.scalars(q).all()
    for c in classes:
        if c.name == text or (c.code and c.code == text):
            return c
    raise BizError(40001, f"未找到班级：{text}")


def import_students_from_xlsx(
    db: Session,
    *,
    creator: User,
    default_class_id: int,
    file_bytes: bytes,
) -> dict:
    default_class = db.get(Class, default_class_id)
    if not default_class:
        raise BizError(40401, "班级不存在", 404)
    if default_class.status != 1:
        raise BizError(40002, "班级已结训，无法导入学员")
    if creator.role == "teacher" and default_class.teacher_id != creator.id:
        raise BizError(40301, "无权限操作该班级", 403)

    try:
        wb = load_workbook(io.BytesIO(file_bytes), data_only=True)
    except Exception as exc:  # noqa: BLE001
        raise BizError(40001, f"无法读取 Excel 文件：{exc}") from exc

    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        raise BizError(40001, "文件为空")

    header = [_cell_str(x) for x in rows[0]]
    # 允许表头顺序固定匹配
    if header[:4] != TEMPLATE_HEADERS:
        raise BizError(40001, "表头必须为：序号、姓名、班级、身份证号")

    success: list[dict] = []
    failed: list[dict] = []

    for i, row in enumerate(rows[1:], start=2):
        if not row or all(_cell_str(c) == "" for c in row):
            continue
        seq = _cell_str(row[0] if len(row) > 0 else "")
        real_name = _cell_str(row[1] if len(row) > 1 else "")
        class_text = _cell_str(row[2] if len(row) > 2 else "")
        id_card = _cell_str(row[3] if len(row) > 3 else "").upper()
        try:
            if not real_name:
                raise BizError(40001, "姓名不能为空")
            if not id_card:
                raise BizError(40001, "身份证号不能为空")
            target_class = _resolve_class(
                db, creator=creator, default_class=default_class, class_text=class_text
            )
            student = user_service.create_student(
                db,
                class_id=target_class.id,
                real_name=real_name,
                id_card=id_card,
                phone=None,
                target_position=None,
                creator=creator,
            )
            success.append(
                {
                    "row": i,
                    "seq": seq,
                    "real_name": student.real_name,
                    "username": student.username,
                    "class_id": student.class_id,
                    "class_name": target_class.name,
                }
            )
        except BizError as exc:
            failed.append({"row": i, "seq": seq, "real_name": real_name, "reason": exc.message})
        except Exception as exc:  # noqa: BLE001
            failed.append({"row": i, "seq": seq, "real_name": real_name, "reason": str(exc)})

    return {
        "success_count": len(success),
        "failed_count": len(failed),
        "success": success,
        "failed": failed,
    }
