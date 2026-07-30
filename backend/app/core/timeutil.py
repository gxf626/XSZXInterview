from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

CN_TZ = ZoneInfo("Asia/Shanghai")


def format_cn(dt: datetime | None) -> str | None:
    """将数据库中的 UTC naive 时间格式化为中国时区字符串。"""
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(CN_TZ).strftime("%Y-%m-%d %H:%M:%S")
