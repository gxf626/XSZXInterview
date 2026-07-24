from __future__ import annotations

from typing import Any

from app.services.model.client import extract_json, ollama_chat


def score_answer(
    *,
    resume_summary: str,
    tech_stack: list,
    position: str,
    question: str,
    points: str,
    answer: str,
    question_type: str,
) -> dict[str, Any]:
    dim_tech = "技术深度" if question_type == "tech" else "岗位匹配度"
    # 未作答 / 仅空白：应用层直接 0 分，不交给模型（避免模型给“安慰分”）
    if not (answer or "").strip():
        return {
            "score": 0.0,
            "dimensions": {
                dim_tech: 0,
                "表达清晰度": 0,
                "逻辑性": 0,
                "针对性": 0,
            },
            "comment": "本题未作答，记 0 分。",
            "suggestion": "请针对题目结合自身经历组织完整回答后再提交。",
        }

    system = "你是面试评分官。只输出合法 JSON，不要 Markdown 代码块或其它说明。"
    prompt = f"""候选人简历摘要：{resume_summary}
候选人技术栈：{tech_stack}
目标岗位：{position}
面试题：{question}
参考要点：{points}
学员答案：{answer}

评分要求：
1. 结合简历背景评估答案质量；严格按内容给分，没有实质内容不得给分。
2. 给出与简历项目挂钩的改进建议。
3. 多维度：{dim_tech}、表达清晰度、逻辑性、针对性。
4. score 为 0～100 的数字。

输出 JSON：
{{
  "score": 78,
  "dimensions": {{"{dim_tech}": 80, "表达清晰度": 75, "逻辑性": 82, "针对性": 75}},
  "comment": "总评",
  "suggestion": "改进建议"
}}
"""
    raw = ollama_chat(prompt, system=system)
    data = extract_json(raw)
    if not isinstance(data, dict):
        raise ValueError("评分结果格式错误")
    score = float(data.get("score") or 0)
    score = max(0.0, min(100.0, score))
    return {
        "score": score,
        "dimensions": data.get("dimensions") or {},
        "comment": str(data.get("comment") or ""),
        "suggestion": str(data.get("suggestion") or ""),
    }


def summarize_report(
    *,
    resume_summary: str,
    position: str,
    total_score: float,
    answer_briefs: list[dict[str, Any]],
) -> dict[str, str]:
    system = "你是面试报告撰写助手。只输出合法 JSON。"
    prompt = f"""候选人简历摘要：{resume_summary}
目标岗位：{position}
本场总分：{total_score}
逐题概况：{answer_briefs}

请输出总评与总体改进建议，JSON：
{{"summary":"总评","suggestions":"改进建议"}}
"""
    raw = ollama_chat(prompt, system=system)
    data = extract_json(raw)
    if not isinstance(data, dict):
        return {"summary": "本场面试已完成。", "suggestions": "请结合逐题点评继续准备。"}
    return {
        "summary": str(data.get("summary") or "本场面试已完成。"),
        "suggestions": str(data.get("suggestions") or "请结合逐题点评继续准备。"),
    }
