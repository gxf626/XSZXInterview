# -*- coding: utf-8 -*-
from datetime import datetime
from pathlib import Path

from sqlalchemy import select

from app.core.security import decrypt_id_card
from app.db.session import SessionLocal
from app.models import Class, User

db = SessionLocal()
rows = db.scalars(select(User).order_by(User.role, User.id)).all()

lines = [
    "智能面试官系统 - 账号密码清单",
    "生成时间：" + datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    "",
    "说明：",
    "1. 以下密码为系统初始密码（或按规则可推导的初始密码）。",
    "2. 若用户已在系统中修改过密码，以下密码可能失效，以用户实际密码为准。",
    "3. 管理员/讲师初始密码：xszx",
    "4. 学员初始密码：身份证号后六位",
    "5. 本文件含敏感信息，请勿外传，使用后请妥善保管或删除。",
    "",
    "=" * 72,
]

role_map = {"admin": "管理员", "teacher": "讲师", "student": "学员"}

for u in rows:
    cls = db.get(Class, u.class_id) if u.class_id else None
    if u.role in ("admin", "teacher"):
        pwd = "xszx"
    elif u.role == "student" and u.id_card_encrypted:
        try:
            pwd = decrypt_id_card(u.id_card_encrypted)[-6:]
        except Exception:
            pwd = "(无法解密身份证)"
    else:
        pwd = "(无身份证，无法推导)"

    status = "正常" if u.status == 1 else "禁用"
    force = "是（登录后需改密）" if u.must_change_password else "否"

    lines.append("")
    lines.append(f"【{role_map.get(u.role, u.role)}】ID={u.id}")
    lines.append(f"  姓名：{u.real_name}")
    lines.append(f"  账号：{u.username}")
    lines.append(f"  密码：{pwd}")
    if u.phone:
        lines.append(f"  手机：{u.phone}")
    if cls:
        lines.append(f"  班级：{cls.name}（编号 {cls.code or '-'}）")
    lines.append(f"  状态：{status}")
    lines.append(f"  强制改密：{force}")

lines.append("")
lines.append("=" * 72)
lines.append(f"共 {len(rows)} 个账号")
db.close()

out = Path(__file__).resolve().parents[2] / "账号密码清单.txt"
# script under backend/scripts or backend - use workspace root
out = Path(r"f:\hh\XSZXInterview\账号密码清单.txt")
out.write_text("\n".join(lines), encoding="utf-8")
print(out)
print("count", len(rows))
