from __future__ import annotations

from typing import Any, Optional

from app.services.model.client import extract_json, ollama_chat


def summarize_to_generic_template(
    *,
    resume_text: str,
    position: str,
    existing_generic: Optional[str] = None,
) -> dict[str, Any]:
    """
    将优秀简历原文总结为「岗位通用模版」：去隐私、提结构与写法标准。
    若已有同岗位通用模版，则融合更新。
    """
    system = (
        "你是资深招聘与简历培训专家。只输出合法 JSON，不要 Markdown 代码块或其它说明。"
    )
    existing_block = ""
    if existing_generic and existing_generic.strip():
        existing_block = f"""
已有同岗位通用模版（请融合更新，保留仍有价值的标准，吸收新简历中的优点）：
{existing_generic[:10000]}
"""

    prompt = f"""请根据下列「优秀简历样本」提炼一份【{position}】岗位的通用简历模版标准。

要求：
1. 删除姓名、手机、邮箱、身份证、具体公司全称、学校全称等隐私与可识别信息，用「某互联网公司」「某本科院校」等占位。
2. 输出应是该岗位简历的「结构与写法标准」，而不是某一个人的简历副本。
3. 突出：必备模块、项目描述写法（背景-职责-技术-量化结果）、技能栈组织方式、常见亮点与避坑。
4. 语言简洁、可对照打分。

目标岗位：{position}

优秀简历样本原文：
{resume_text[:16000]}

{existing_block}

输出 JSON：
{{
  "position": "{position}",
  "title": "短标题，如 Java后端优秀简历标准",
  "generic_template": "完整的岗位通用模版正文（分点/分节，供后续对照评分）",
  "key_points": ["该岗位简历关键检查点1", "检查点2", "检查点3"]
}}
"""
    raw = ollama_chat(prompt, system=system)
    data = extract_json(raw)
    if not isinstance(data, dict):
        raise ValueError("通用模版总结结果格式错误")
    generic = str(data.get("generic_template") or "").strip()
    if not generic:
        raise ValueError("未能生成通用模版正文")
    title = str(data.get("title") or f"{position}通用模版").strip()[:128]
    points = data.get("key_points") or []
    if not isinstance(points, list):
        points = [str(points)]
    return {
        "position": position,
        "title": title,
        "generic_template": generic[:40000],
        "key_points": [str(x).strip() for x in points if str(x).strip()][:12],
    }
