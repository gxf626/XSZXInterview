from __future__ import annotations

import json
import re
import threading
from typing import Any, Optional

import requests

from app.core.config import get_settings

_semaphore: Optional[threading.Semaphore] = None
_lock = threading.Lock()


def _get_semaphore() -> threading.Semaphore:
    global _semaphore
    with _lock:
        if _semaphore is None:
            _semaphore = threading.Semaphore(get_settings().model_max_concurrency)
        return _semaphore


def ollama_chat(prompt: str, system: Optional[str] = None) -> str:
    """调用本地 Ollama /api/chat，参考机构脚本。"""
    settings = get_settings()
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    payload = {
        "model": settings.model_name,
        "messages": messages,
        "stream": False,
        "options": {
            "num_ctx": settings.model_num_ctx,
            "temperature": settings.model_temperature,
        },
    }
    url = f"{settings.model_base_url.rstrip('/')}/api/chat"
    sem = _get_semaphore()
    acquired = sem.acquire(timeout=settings.model_timeout_seconds)
    if not acquired:
        raise RuntimeError("模型服务繁忙，请稍后重试")
    try:
        resp = requests.post(url, json=payload, timeout=settings.model_timeout_seconds)
        if resp.status_code != 200:
            raise RuntimeError(f"模型请求失败：{resp.status_code}, {resp.text[:300]}")
        data = resp.json()
        content = data.get("message", {}).get("content", "")
        if not content:
            raise RuntimeError("模型返回为空")
        return content
    finally:
        sem.release()


def extract_json(text: str) -> Any:
    text = text.strip()
    # 去掉常见的思考标签与代码块
    text = re.sub(r"<think>[\s\S]*?</think>", "", text, flags=re.IGNORECASE)
    text = re.sub(r"```json\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"```\s*", "", text)
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # 尝试截取第一个 JSON 对象/数组
    for pattern in (r"\{[\s\S]*\}", r"\[[\s\S]*\]"):
        m = re.search(pattern, text)
        if m:
            try:
                return json.loads(m.group(0))
            except json.JSONDecodeError:
                continue
    raise ValueError("无法从模型输出中解析 JSON")
