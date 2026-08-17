from typing import Any, Generic, Optional, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    code: int = 0
    message: str = "ok"
    data: Optional[T] = None


class PageResult(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=32)
    password: str = Field(min_length=1, max_length=64)


class ChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str = Field(min_length=4, max_length=64)


class RefreshRequest(BaseModel):
    refresh_token: str


class UserMeUpdate(BaseModel):
    real_name: Optional[str] = Field(default=None, max_length=64)
    phone: Optional[str] = Field(default=None, max_length=20)
    target_positions: Optional[list[str]] = None


class UserOut(BaseModel):
    id: int
    username: str
    real_name: str
    phone: Optional[str] = None
    id_card_masked: Optional[str] = None
    role: str
    class_id: Optional[int] = None
    resume_id: Optional[int] = None
    must_change_password: bool
    target_position: Optional[str] = None  # 兼容：取列表第一项
    target_positions: list[str] = []
    status: int

    class Config:
        from_attributes = True


class TokenData(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    must_change_password: bool
    user: UserOut


class CreateTeacherRequest(BaseModel):
    username: str = Field(min_length=3, max_length=32)
    real_name: str = Field(min_length=1, max_length=64)
    phone: Optional[str] = None


class AdminUserPatch(BaseModel):
    status: Optional[int] = None
    role: Optional[str] = None


class ClassCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    teacher_id: Optional[int] = None  # 管理员建班时必填；讲师端已禁用建班
    started_on: Optional[str] = None
    remark: Optional[str] = None


class ClassUpdate(BaseModel):
    name: Optional[str] = None
    teacher_id: Optional[int] = None  # 管理员改派讲师
    status: Optional[int] = None
    started_on: Optional[str] = None
    remark: Optional[str] = None


class ClassOut(BaseModel):
    id: int
    name: str
    teacher_id: int
    status: int
    started_on: Optional[str] = None
    remark: Optional[str] = None
    student_count: int = 0

    class Config:
        from_attributes = True


class StudentCreate(BaseModel):
    real_name: str = Field(min_length=1, max_length=64)
    id_card: str
    phone: Optional[str] = None
    target_position: Optional[str] = None  # 已废弃，保留兼容
    target_positions: Optional[list[str]] = None


class StudentPatch(BaseModel):
    status: Optional[int] = None
    class_id: Optional[int] = None
    reset_password: Optional[bool] = False


class InterviewCreate(BaseModel):
    exam_mode: str = "practice"
    interview_type: str = "mixed"
    position: str = Field(min_length=2, max_length=128)
    difficulty: int = 2
    question_count: int = 10
    duration_minutes: int = 30
    resume_id: Optional[int] = None


class AnswerSubmit(BaseModel):
    question_uuid: str
    answer: str = ""


class TeacherCommentRequest(BaseModel):
    teacher_comment: str = Field(min_length=1, max_length=2000)


class TeacherOptScoreRequest(BaseModel):
    score: float = Field(ge=0, le=100, description="对本次简历优化结果的评分 0～100")
    comment: Optional[str] = Field(default=None, max_length=1000)
