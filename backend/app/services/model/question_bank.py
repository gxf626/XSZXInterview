from __future__ import annotations

import logging
import re
from typing import Any

import requests

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def _dedupe_keep_order(items: list[str], limit: int) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        text = re.sub(r"\s+", " ", (item or "").strip())
        if not text or text in seen:
            continue
        seen.add(text)
        out.append(text)
        if len(out) >= limit:
            break
    return out


def normalize_tech_stack(tech_stack: list | None) -> list[str]:
    techs = [str(t).strip() for t in (tech_stack or []) if str(t).strip()]
    return _dedupe_keep_order(techs, 12) or ["通用"]


def extract_projects_keyword(projects: list | None, tech_stack: list | None = None) -> list[str]:
    """从项目经历中提取题库检索关键词。"""
    keywords: list[str] = []
    for p in projects or []:
        if isinstance(p, dict):
            for key in ("keywords", "tech_stack", "tech", "skills"):
                val = p.get(key)
                if isinstance(val, list):
                    keywords.extend(str(x).strip() for x in val if str(x).strip())
                elif isinstance(val, str) and val.strip():
                    keywords.extend(re.split(r"[,，、/;；|\s]+", val.strip()))
            for key in ("name", "title", "description", "desc", "summary", "highlight"):
                val = p.get(key)
                if isinstance(val, str) and val.strip():
                    # 项目名保留较短片段；描述里抓常见技术词交给整段截断
                    text = val.strip()
                    keywords.append(text[:24] if key in ("name", "title") else text[:18])
                elif isinstance(val, list):
                    keywords.extend(str(x).strip()[:24] for x in val if str(x).strip())
        elif isinstance(p, str) and p.strip():
            keywords.append(p.strip()[:24])

    keywords.extend(normalize_tech_stack(tech_stack))
    # 过滤过短/无意义项
    cleaned = [k for k in keywords if len(k) >= 2 and k not in ("通用", "无", "暂无")]
    return _dedupe_keep_order(cleaned, 8) or ["项目经验"]


def _normalize_bank_item(item: dict[str, Any]) -> dict[str, Any] | None:
    content = str(item.get("question") or item.get("content") or "").strip()
    if not content:
        return None
    qtype = str(item.get("type") or "tech").strip().lower()
    if qtype not in ("tech", "hr"):
        qtype = "tech"
    points = str(item.get("points") or item.get("answer") or "").strip()
    difficulty = item.get("difficulty")
    try:
        difficulty_i = int(difficulty) if difficulty is not None else None
    except (TypeError, ValueError):
        difficulty_i = None
    return {
        "content": content,
        "type": qtype,
        "points": points,
        "difficulty": difficulty_i,
        "source": "bank",
    }


def fetch_bank_questions(
    *,
    position: str,
    tech_stack: list | None,
    projects: list | None,
    count: int,
    difficulty: int,
) -> list[dict[str, Any]]:
    """
    调用新题库接口：
    POST /api/interview/questions
    body: username/password/position/tech_stack/projects_keyword/count/difficulty
    """
    settings = get_settings()
    if not settings.question_bank_enabled or count <= 0:
        return []

    url = settings.question_bank_url.rstrip("/")
    payload = {
        "username": settings.question_bank_username,
        "password": settings.question_bank_password,
        "position": (position or "").strip() or "软件开发工程师",
        "tech_stack": normalize_tech_stack(tech_stack),
        "projects_keyword": extract_projects_keyword(projects, tech_stack),
        "count": int(count),
        "difficulty": int(difficulty) if difficulty in (1, 2, 3) else 2,
    }

    try:
        resp = requests.post(
            url,
            json=payload,
            timeout=settings.question_bank_timeout_seconds,
            headers={
                "Accept": "application/json",
                "Content-Type": "application/json",
                "User-Agent": "XSZXInterview/1.0",
            },
        )
    except requests.RequestException as exc:
        raise RuntimeError(f"题库请求异常：{exc}") from exc

    if resp.status_code != 200:
        raise RuntimeError(f"题库请求失败：{resp.status_code} {resp.text[:300]}")

    try:
        body = resp.json()
    except ValueError as exc:
        raise RuntimeError("题库返回非 JSON") from exc

    if isinstance(body, dict) and body.get("code") not in (0, "0", None):
        raise RuntimeError(f"题库业务失败：{body.get('message') or body.get('msg') or body}")

    raw_list: Any = None
    if isinstance(body, dict):
        data = body.get("data")
        if isinstance(data, dict):
            raw_list = data.get("questions")
        elif isinstance(data, list):
            raw_list = data
        if raw_list is None:
            raw_list = body.get("questions")
    elif isinstance(body, list):
        raw_list = body

    if not isinstance(raw_list, list):
        raise RuntimeError("题库返回缺少 questions 列表")

    questions: list[dict[str, Any]] = []
    for item in raw_list:
        if not isinstance(item, dict):
            continue
        normalized = _normalize_bank_item(item)
        if normalized:
            questions.append(normalized)
        if len(questions) >= count:
            break

    if not questions:
        raise RuntimeError("题库未返回有效题目")
    return questions[:count]
