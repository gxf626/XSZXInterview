from dataclasses import dataclass


@dataclass
class AppError(Exception):
    code: int
    message: str
    http_status: int = 400


class BizError(AppError):
    pass
