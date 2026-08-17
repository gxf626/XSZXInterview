from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import (
    JSON,
    BigInteger,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    real_name: Mapped[str] = mapped_column(String(64), nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(20), unique=True, nullable=True)
    id_card_encrypted: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    id_card_hash: Mapped[Optional[str]] = mapped_column(String(64), unique=True, nullable=True)
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    class_id: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("classes.id", use_alter=True, name="fk_users_class"), nullable=True
    )
    resume_id: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("resumes.id", use_alter=True, name="fk_users_resume"), nullable=True
    )
    status: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1)
    must_change_password: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    target_position: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)  # 兼容旧字段
    target_positions: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)  # 1～3 个目标岗位
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)

    clazz = relationship("Class", foreign_keys=[class_id], back_populates="students")
    resumes = relationship("Resume", back_populates="user", foreign_keys="Resume.user_id")


class Class(Base, TimestampMixin):
    __tablename__ = "classes"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    # 历史字段，业务已弃用，仅保留兼容旧库
    code: Mapped[Optional[str]] = mapped_column(String(32), unique=True, nullable=True)
    teacher_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", use_alter=True, name="fk_classes_teacher"), nullable=False
    )
    status: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1)
    started_on: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    remark: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    students = relationship("User", back_populates="clazz", foreign_keys="User.class_id")
    teacher = relationship("User", foreign_keys=[teacher_id])


class Resume(Base, TimestampMixin):
    __tablename__ = "resumes"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(512), nullable=False)
    file_type: Mapped[str] = mapped_column(String(16), nullable=False)
    parsed_content: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    parsed_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    tech_stack: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    projects: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    education: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    work_experience: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    is_active: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    error_message: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    # AI 简历分析与优化：idle / reviewing / completed / failed
    review_status: Mapped[Optional[str]] = mapped_column(String(16), nullable=True, default="idle")
    review_result: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    review_error: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    # 讲师对本次优化结果的评分
    teacher_opt_score: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2), nullable=True)
    teacher_opt_comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    user = relationship("User", back_populates="resumes", foreign_keys=[user_id])


class ResumeTemplate(Base, TimestampMixin):
    """教师上传优秀简历后，按岗位总结出的通用模版，供学员按岗位对照评分。"""

    __tablename__ = "resume_templates"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    teacher_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), nullable=False)
    # 兼容旧字段；新流程以 position 为主
    class_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("classes.id"), nullable=True)
    # 目标岗位，如「Java后端开发工程师」
    position: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    title: Mapped[str] = mapped_column(String(128), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(512), nullable=False)
    file_type: Mapped[str] = mapped_column(String(16), nullable=False)
    # 样本原文（脱敏前抽取文本，仅存档）
    source_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # 岗位通用模版正文（评分对照用）
    parsed_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    key_points: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    is_active: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    error_message: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)

    teacher = relationship("User", foreign_keys=[teacher_id])


class InterviewSession(Base, TimestampMixin):
    __tablename__ = "interview_sessions"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), nullable=False)
    class_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    resume_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("resumes.id"), nullable=False)
    exam_mode: Mapped[str] = mapped_column(String(16), nullable=False)
    interview_type: Mapped[str] = mapped_column(String(16), nullable=False)
    position: Mapped[str] = mapped_column(String(128), nullable=False)
    difficulty: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=2)
    question_count: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    input_mode: Mapped[str] = mapped_column(String(16), nullable=False, default="text")
    questions_generated: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    current_seq: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    deadline_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    # 考核中途离开后置 0，禁止续答；练习模式始终为 1
    allow_resume: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1)

    answers = relationship("SessionAnswer", back_populates="session", order_by="SessionAnswer.seq")
    report = relationship("InterviewReport", back_populates="session", uselist=False)


class SessionAnswer(Base, TimestampMixin):
    __tablename__ = "session_answers"
    __table_args__ = (
        UniqueConstraint("session_id", "seq", name="uk_session_seq"),
        UniqueConstraint("session_id", "question_uuid", name="uk_session_uuid"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("interview_sessions.id"), nullable=False)
    question_uuid: Mapped[str] = mapped_column(String(64), nullable=False)
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    question_content: Mapped[str] = mapped_column(Text, nullable=False)
    question_type: Mapped[str] = mapped_column(String(16), nullable=False)
    answer_points: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    user_answer: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    answered_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    score: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2), nullable=True)
    feedback: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    session = relationship("InterviewSession", back_populates="answers")


class InterviewReport(Base, TimestampMixin):
    __tablename__ = "interview_reports"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("interview_sessions.id"), unique=True, nullable=False)
    total_score: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2), nullable=True)
    dimension_scores: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    suggestions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    teacher_comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="scoring")

    session = relationship("InterviewSession", back_populates="report")
