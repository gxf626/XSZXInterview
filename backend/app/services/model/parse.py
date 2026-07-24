from __future__ import annotations

from typing import Any

from app.services.model.client import extract_json, ollama_chat


def parse_resume(resume_text: str) -> dict[str, Any]:
    system = (
        "你是简历解析助手。只输出合法 JSON，不要输出 Markdown 代码块或其它说明文字。"
    )
    prompt = f"""请解析以下简历内容，提取结构化信息。
简历原文：
{resume_text[:18000]}

输出 JSON 格式：
{{
  "tech_stack": ["Java", "Spring Boot"],
  "projects": [{{"name": "项目名", "description": "描述", "tech": ["技术1"]}}],
  "education": "教育背景",
  "work_experience": "工作经历摘要",
  "summary": "一句话总结候选人特点"
}}
"""
    raw = ollama_chat(prompt, system=system)
    data = extract_json(raw)
    if not isinstance(data, dict):
        raise ValueError("简历解析结果格式错误")
    return {
        "tech_stack": data.get("tech_stack") or [],
        "projects": data.get("projects") or [],
        "education": data.get("education") or "",
        "work_experience": data.get("work_experience") or "",
        "summary": data.get("summary") or "",
    }
