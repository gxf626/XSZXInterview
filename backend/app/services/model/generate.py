from __future__ import annotations

import uuid
from typing import Any

from app.core.config import get_settings
from app.services.model.client import extract_json, ollama_chat

DIFFICULTY_LABEL = {1: "简单", 2: "中等", 3: "困难"}


def _expected_mix(count: int) -> tuple[int, int]:
    """综合面：技术约 70%，人事约 30%，人事至少 1 道（题量≥2）。"""
    if count <= 1:
        return 1, 0
    if count < 4:
        hr = 1
        tech = count - hr
        return tech, hr
    tech = int(round(count * 0.7))
    hr = count - tech
    if hr < 1:
        hr = 1
        tech = count - 1
    return tech, hr


def _build_prompt(
    *,
    resume_summary: str,
    tech_stack: list,
    projects: list,
    position: str,
    interview_type: str,
    difficulty_label: str,
    question_count: int,
    tech_n: int | None = None,
    hr_n: int | None = None,
) -> str:
    base_ctx = f"""候选人简历摘要：{resume_summary}
候选人技术栈：{tech_stack}
候选人项目经验：{projects}
目标岗位：{position}
难度要求：{difficulty_label}
"""
    if interview_type == "hr":
        return f"""请生成 {question_count} 道【人事/综合素养】面试题（非技术原理题）。

{base_ctx}

严格要求：
1. 全部为人事题：考察沟通协作、抗压、学习成长、职业规划、价值观、团队冲突处理、岗位动机等。
2. 可以结合简历中的项目/经历作为「情境背景」提问（如：在某段经历里如何协作），但题干禁止考察具体技术实现、框架原理、代码、架构设计、性能优化等。
3. 禁止出现类似「请解释 XX 技术如何实现」「高并发如何保证」的技术深挖题。
4. 每道题 type 必须为 "hr"。
5. 每道题包含：content（题干）、type（必须 hr）、points（参考要点，偏行为与素养）。

输出 JSON 数组：
[{{"content":"题目","type":"hr","points":"参考要点"}}]
"""
    if interview_type == "tech":
        return f"""请生成 {question_count} 道【技术】面试题。

{base_ctx}

严格要求：
1. 全部为技术题：考察技术原理、项目深挖、系统设计、排障与实践。
2. 题目必须紧密结合简历技术栈与项目；信息不足时基于已有信息出题，勿编造简历中没有的公司名/项目名。
3. 每道题 type 必须为 "tech"。
4. 每道题包含：content（题干）、type（必须 tech）、points（参考要点）。

输出 JSON 数组：
[{{"content":"题目","type":"tech","points":"参考要点"}}]
"""
    # mixed
    tech_n = tech_n if tech_n is not None else 0
    hr_n = hr_n if hr_n is not None else 0
    return f"""请生成 {question_count} 道综合面试题：其中技术题 {tech_n} 道、人事题 {hr_n} 道。

{base_ctx}

严格要求：
1. 技术题（type=tech）：技术原理、项目深挖、系统设计等；结合简历技术栈与项目。
2. 人事题（type=hr）：沟通协作、抗压、职业规划、团队协作等软素质；可引用项目作情境，但禁止技术实现/框架原理类深挖。
3. 两类题目数量必须分别为 {tech_n} 和 {hr_n}，不要把技术题标成 hr，也不要把人事题标成 tech。
4. 每道题包含：content（题干）、type（tech|hr）、points（参考要点）。

输出 JSON 数组：
[{{"content":"题目","type":"tech","points":"参考要点"}}]
"""


def _parse_questions(raw: str) -> list[dict[str, Any]]:
    data = extract_json(raw)
    if isinstance(data, dict) and "questions" in data:
        data = data["questions"]
    if not isinstance(data, list):
        raise ValueError("出题结果不是数组")
    questions: list[dict[str, Any]] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        content = str(item.get("content") or "").strip()
        qtype = str(item.get("type") or "").strip().lower()
        points = str(item.get("points") or "").strip()
        if qtype not in ("tech", "hr"):
            qtype = "tech"
        if not content:
            continue
        questions.append(
            {
                "uuid": f"q-{uuid.uuid4().hex[:12]}",
                "content": content,
                "type": qtype,
                "points": points,
            }
        )
    return questions


def _looks_like_tech_question(content: str) -> bool:
    """粗略识别误标为人事的技术题（用于校验，不替代模型判断）。"""
    keywords = (
        "fastapi",
        "websocket",
        "redis",
        "mysql",
        "kafka",
        "docker",
        "kubernetes",
        "并发",
        "内存泄漏",
        "架构",
        "算法",
        "源码",
        "接口设计",
        "性能优化",
        "分布式",
        "事务",
        "索引",
        "线程",
        "异步",
        "如何实现",
        "原理",
    )
    text = content.lower()
    hit = sum(1 for k in keywords if k in text)
    return hit >= 2


def generate_questions(
    *,
    resume_summary: str,
    tech_stack: list,
    projects: list,
    position: str,
    interview_type: str,
    difficulty: int,
    question_count: int,
) -> list[dict[str, Any]]:
    settings = get_settings()
    difficulty_label = DIFFICULTY_LABEL.get(difficulty, "中等")
    tech_n, hr_n = (0, 0)
    if interview_type == "mixed":
        tech_n, hr_n = _expected_mix(question_count)
    elif interview_type == "tech":
        tech_n, hr_n = question_count, 0
    else:
        tech_n, hr_n = 0, question_count

    system = "你是资深面试官。只输出合法 JSON 数组，不要 Markdown 代码块或其它说明。"
    prompt = _build_prompt(
        resume_summary=resume_summary,
        tech_stack=tech_stack,
        projects=projects,
        position=position,
        interview_type=interview_type,
        difficulty_label=difficulty_label,
        question_count=question_count,
        tech_n=tech_n,
        hr_n=hr_n,
    )

    last_err: Exception | None = None
    for _ in range(settings.model_gen_max_retries + 1):
        try:
            raw = ollama_chat(prompt, system=system)
            questions = _parse_questions(raw)
            if len(questions) < question_count:
                raise ValueError(f"题目数量不足：{len(questions)}/{question_count}")
            questions = questions[:question_count]

            if interview_type == "hr":
                # 人事面：不得保留技术深挖题；误生成则重试，不盲目改标
                for q in questions:
                    q["type"] = "hr"
                if any(_looks_like_tech_question(q["content"]) for q in questions):
                    raise ValueError("人事面生成了疑似技术题，需重试")
            elif interview_type == "tech":
                for q in questions:
                    q["type"] = "tech"
            else:
                questions = _adjust_mixed(questions, question_count, tech_n, hr_n)
            return questions
        except Exception as exc:  # noqa: BLE001
            last_err = exc
    raise RuntimeError(f"出题失败：{last_err}")


def _adjust_mixed(
    questions: list[dict[str, Any]],
    count: int,
    tech_n: int,
    hr_n: int,
) -> list[dict[str, Any]]:
    """按数量裁剪/补齐；禁止把技术题内容改标为人事（或反之）。"""
    tech = [q for q in questions if q["type"] == "tech"]
    hr = [q for q in questions if q["type"] == "hr"]

    # 人事题若内容明显是技术题，纠正回 tech
    fixed_hr = []
    for q in hr:
        if _looks_like_tech_question(q["content"]):
            q["type"] = "tech"
            tech.append(q)
        else:
            fixed_hr.append(q)
    hr = fixed_hr

    if len(tech) < tech_n or len(hr) < hr_n:
        raise ValueError(
            f"综合面题型数量不足：tech={len(tech)}/{tech_n}, hr={len(hr)}/{hr_n}"
        )

    result = (tech[:tech_n] + hr[:hr_n])[:count]
    return result
