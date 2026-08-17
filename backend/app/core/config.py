from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "local"
    app_debug: bool = True

    mysql_host: str = "127.0.0.1"
    mysql_port: int = 3306
    mysql_user: str = "root"
    mysql_password: str = "mysql"
    mysql_db: str = "interview"

    jwt_secret: str = "change-me"
    jwt_access_expire_minutes: int = 120
    jwt_refresh_expire_days: int = 7

    id_card_encrypt_key: str = "xszx-interview-idcard-key-32b!!"

    cors_origins: str = "http://localhost:5173"

    resume_storage_dir: str = "./data/resumes"
    max_resume_size_mb: int = 10
    supported_resume_types: str = "pdf,docx,txt"

    model_base_url: str = "http://xszxpythonai.top:11434"
    model_name: str = "qwen3.6:27b"
    model_timeout_seconds: int = 180
    model_max_concurrency: int = 2
    model_gen_max_retries: int = 2
    model_num_ctx: int = 8192
    model_temperature: float = 0.7

    # 题库混合出题：约 ratio 来自题库，其余由大模型补齐
    question_bank_enabled: bool = True
    question_bank_url: str = "http://xszxpythonai.top:5000/api/interview/questions"
    question_bank_username: str = "xszx@mianshiguan"
    question_bank_password: str = "123456"
    question_bank_timeout_seconds: int = 120
    question_bank_ratio: float = 0.6

    @property
    def database_url(self) -> str:
        return (
            f"mysql+pymysql://{self.mysql_user}:{self.mysql_password}"
            f"@{self.mysql_host}:{self.mysql_port}/{self.mysql_db}?charset=utf8mb4"
        )

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def resume_types(self) -> set[str]:
        return {t.strip().lower() for t in self.supported_resume_types.split(",") if t.strip()}

    @property
    def resume_dir(self) -> Path:
        path = Path(self.resume_storage_dir)
        if not path.is_absolute():
            path = BASE_DIR / path
        path.mkdir(parents=True, exist_ok=True)
        return path


@lru_cache
def get_settings() -> Settings:
    return Settings()
