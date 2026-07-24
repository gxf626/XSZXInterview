from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.core.database import Base
from app.models import Class, InterviewReport, InterviewSession, Resume, SessionAnswer, User  # noqa: F401

settings = get_settings()
engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    pool_recycle=3600,
)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


def _ensure_columns() -> None:
    """兼容已有库：补充后续新增字段。"""
    with engine.begin() as conn:
        rows = conn.execute(
            text(
                "SELECT COUNT(*) FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA=:db AND TABLE_NAME='interview_sessions' "
                "AND COLUMN_NAME='allow_resume'"
            ),
            {"db": settings.mysql_db},
        ).scalar()
        if not rows:
            conn.execute(
                text(
                    "ALTER TABLE interview_sessions "
                    "ADD COLUMN allow_resume TINYINT NOT NULL DEFAULT 1 "
                    "COMMENT '考核离开后禁止续答'"
                )
            )

        class_code = conn.execute(
            text(
                "SELECT COUNT(*) FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA=:db AND TABLE_NAME='classes' "
                "AND COLUMN_NAME='code'"
            ),
            {"db": settings.mysql_db},
        ).scalar()
        if not class_code:
            conn.execute(
                text(
                    "ALTER TABLE classes "
                    "ADD COLUMN code VARCHAR(32) NULL UNIQUE COMMENT '班级编号'"
                )
            )
        # 已有班级无编号时回填 C0001 形式
        conn.execute(
            text(
                "UPDATE classes SET code = CONCAT('C', LPAD(id, 4, '0')) "
                "WHERE code IS NULL OR code = ''"
            )
        )

        tp_col = conn.execute(
            text(
                "SELECT COUNT(*) FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA=:db AND TABLE_NAME='users' "
                "AND COLUMN_NAME='target_positions'"
            ),
            {"db": settings.mysql_db},
        ).scalar()
        if not tp_col:
            conn.execute(
                text(
                    "ALTER TABLE users "
                    "ADD COLUMN target_positions JSON NULL COMMENT '目标岗位列表(1-3)'"
                )
            )
        # 旧单字段迁移到列表
        conn.execute(
            text(
                "UPDATE users SET target_positions = JSON_ARRAY(target_position) "
                "WHERE (target_positions IS NULL OR JSON_LENGTH(target_positions) = 0) "
                "AND target_position IS NOT NULL AND target_position <> ''"
            )
        )


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    _ensure_columns()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
