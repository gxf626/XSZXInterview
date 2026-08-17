from __future__ import annotations

from typing import Any, Optional

from app.services.model.client import extract_json, ollama_chat

# 固定四维，供雷达图与前后端对齐
DIMENSIONS = (
    "整体完整性",
    "岗位匹配度与针对性",
    "项目深度",
    "成果密度与量化程度",
)


def _normalize_dimension_scores(raw: Any) -> dict[str, float]:
    src = raw if isinstance(raw, dict) else {}
    out: dict[str, float] = {}
    for name in DIMENSIONS:
        val = src.get(name)
        if val is None:
            # 兼容旧键名或近似写法
            for k, v in src.items():
                if name in str(k) or str(k) in name:
                    val = v
                    break
        try:
            score = float(val) if val is not None else 60.0
        except (TypeError, ValueError):
            score = 60.0
        out[name] = max(0.0, min(100.0, score))
    return out


def _normalize_dimension_analysis(raw: Any, scores: dict[str, float]) -> dict[str, str]:
    src = raw if isinstance(raw, dict) else {}
    out: dict[str, str] = {}
    for name in DIMENSIONS:
        text = src.get(name)
        if text is None:
            for k, v in src.items():
                if name in str(k) or str(k) in name:
                    text = v
                    break
        fallback = f"该维度得分约 {scores.get(name, 0):.0f}，请对照模版继续完善。"
        out[name] = str(text or fallback).strip()
    return out


def review_resume(
    *,
    resume_text: str,
    resume_summary: str = "",
    tech_stack: list | None = None,
    projects: list | None = None,
    target_position: str = "",
    template_text: Optional[str] = None,
    template_title: Optional[str] = None,
    recent_interviews: list | None = None,
) -> dict[str, Any]:
    """对照优秀模版做四维分析（雷达分+意见）与优化建议；可结合近 5 次面试结果。"""
    system = "你是资深招聘顾问与简历教练。只输出合法 JSON，不要 Markdown 代码块或其它说明。"
    if template_text and template_text.strip():
        template_block = f"""
优秀简历模版标题：{template_title or "优秀简历模版"}
优秀简历模版内容（请对照其结构、量化表达、项目写法给出分析与可执行建议，勿照抄隐私信息）：
{template_text[:12000]}
"""
    else:
        template_block = "（当前无教师上传的优秀简历模版，请按通用优秀简历标准评价。）\n"

    interviews = recent_interviews or []
    if interviews:
        lines = []
        for i, it in enumerate(interviews[:5], 1):
            lines.append(
                f"{i}. 岗位={it.get('position') or '未知'}；模式={it.get('exam_mode') or '-'}；"
                f"总分={it.get('total_score') if it.get('total_score') is not None else '无'}；"
                f"总评={it.get('summary') or '无'}；建议={it.get('suggestions') or '无'}"
            )
        interview_block = "最近最多 5 次面试结果：\n" + "\n".join(lines)
    else:
        interview_block = "最近面试结果：暂无（学员尚未完成面试或暂无报告）。"

    prompt = f"""请对照参考标准，对学员简历做「分析」与「优化」两部分输出。不要给出简历总分。

目标岗位（如有）：{target_position or "未填写"}
简历摘要：{resume_summary or "无"}
技术栈：{tech_stack or []}
项目列表：{projects or []}

学员简历原文：
{resume_text[:16000]}

{template_block}

{interview_block}

【分析部分】仅从以下四个维度评价（每维 0～100，各自独立标准，用于雷达图；不要求也不输出总分）：
1. 整体完整性：模块是否齐全、结构是否完整清晰。
2. 岗位匹配度与针对性：内容是否对准目标岗位、关键词与经历是否对口。
3. 项目深度：项目是否写清背景/职责/做法/结果，是否具备可追问深度。
4. 成果密度与量化程度：是否有量化成果、影响范围与结果密度。

【优化部分】
- 仍按上述四维指出可落地改法，优先对照模版差距。
- 若有面试结果，结合薄弱点（低分维度、总评/建议）提出简历侧改进，避免与面试暴露问题脱节。
- 不得编造简历中不存在的公司、项目或技术。

输出 JSON：
{{
  "dimension_scores": {{
    "整体完整性": 78,
    "岗位匹配度与针对性": 72,
    "项目深度": 68,
    "成果密度与量化程度": 65
  }},
  "dimension_analysis": {{
    "整体完整性": "该维分析意见",
    "岗位匹配度与针对性": "该维分析意见",
    "项目深度": "该维分析意见",
    "成果密度与量化程度": "该维分析意见"
  }},
  "analysis_summary": "2～4 句分析总评（意见，非总分）",
  "suggestions": ["优化建议1", "优化建议2"],
  "interview_based_suggestions": ["结合面试的简历优化建议（无面试可为空数组）"]
}}
"""
    raw = ollama_chat(prompt, system=system)
    data = extract_json(raw)
    if not isinstance(data, dict):
        raise ValueError("简历分析结果格式错误")

    scores = _normalize_dimension_scores(data.get("dimension_scores"))
    analysis = _normalize_dimension_analysis(data.get("dimension_analysis"), scores)

    suggestions = data.get("suggestions") or []
    if not isinstance(suggestions, list):
        suggestions = [str(suggestions)]
    interview_sugs = data.get("interview_based_suggestions") or []
    if not isinstance(interview_sugs, list):
        interview_sugs = [str(interview_sugs)] if interview_sugs else []

    # 兼容旧字段 summary
    analysis_summary = str(data.get("analysis_summary") or data.get("summary") or "").strip()

    return {
        "dimension_scores": scores,
        "dimension_analysis": analysis,
        "analysis_summary": analysis_summary,
        "suggestions": [str(x).strip() for x in suggestions if str(x).strip()][:10],
        "interview_based_suggestions": [
            str(x).strip() for x in interview_sugs if str(x).strip()
        ][:8],
        "recent_interview_count": len(interviews[:5]),
        "template_used": bool(template_text and template_text.strip()),
        "template_title": template_title if template_text else None,
    }
