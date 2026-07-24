from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1 import api_router
from app.core.config import get_settings
from app.core.errors import BizError
from app.db.session import init_db
from app.services.user_service import ensure_admin, migrate_student_usernames
from app.db.session import SessionLocal

settings = get_settings()

app = FastAPI(title="智能面试官系统", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    # 局域网调试：允许常见内网段访问前端页面
    allow_origin_regex=r"https?://("
    r"localhost|127\.0\.0\.1|"
    r"192\.168\.\d{1,3}\.\d{1,3}|"
    r"10\.\d{1,3}\.\d{1,3}\.\d{1,3}|"
    r"172\.(1[6-9]|2\d|3[0-1])\.\d{1,3}\.\d{1,3}"
    r")(:\d+)?$"
    if settings.app_debug
    else None,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(BizError)
async def biz_error_handler(_: Request, exc: BizError):
    return JSONResponse(
        status_code=exc.http_status,
        content={"code": exc.code, "message": exc.message, "data": None},
    )


@app.exception_handler(Exception)
async def unhandled_error_handler(_: Request, exc: Exception):
    if settings.app_debug:
        message = f"服务器内部错误：{exc}"
    else:
        message = "服务器内部错误"
    return JSONResponse(
        status_code=500,
        content={"code": 50001, "message": message, "data": None},
    )


@app.on_event("startup")
def on_startup():
    settings.resume_dir.mkdir(parents=True, exist_ok=True)
    init_db()
    db = SessionLocal()
    try:
        ensure_admin(db)
        migrate_student_usernames(db)
    finally:
        db.close()


@app.get("/api/v1/health")
def health():
    return {"code": 0, "message": "ok", "data": {"status": "up"}}


app.include_router(api_router)
