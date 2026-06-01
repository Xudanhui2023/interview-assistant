"""
AI 复盘分析模块
调用 OpenAI API 分析面试回答质量，生成评分与改进建议
"""
import json
import re

from openai import OpenAI

from config import AI_MODEL, OPENAI_API_KEY, OPENAI_BASE_URL


def _get_client() -> OpenAI:
    """创建 OpenAI 客户端"""
    if not OPENAI_API_KEY:
        raise ValueError("未配置 OPENAI_API_KEY 环境变量，无法进行 AI 分析")

    kwargs = {"api_key": OPENAI_API_KEY}
    if OPENAI_BASE_URL:
        kwargs["base_url"] = OPENAI_BASE_URL
    return OpenAI(**kwargs)


def analyze_interview(
    question: str,
    answer: str,
    company: str = "",
    position: str = "",
    category: str = "",
) -> dict:
    """
    调用 OpenAI 模型分析单条面试问答
    返回包含 score（0-100）和 feedback（改进建议）的字典
    """
    client = _get_client()

    system_prompt = (
        "你是一位资深的技术面试教练，擅长分析候选人的面试回答。"
        "请从以下维度评估回答：准确性、完整性、深度、表达清晰度、实战案例。"
        "请以 JSON 格式返回，包含两个字段："
        "score（0-100 的整数评分）和 feedback（中文改进建议，200-400字）。"
    )

    context_parts = []
    if company:
        context_parts.append(f"公司：{company}")
    if position:
        context_parts.append(f"岗位：{position}")
    if category:
        context_parts.append(f"分类：{category}")
    context = "，".join(context_parts)

    user_prompt = f"{context}\n\n问题：{question}\n\n回答：{answer}"

    response = client.chat.completions.create(
        model=AI_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.7,
        max_tokens=1024,
        response_format={"type": "json_object"},
    )

    content = response.choices[0].message.content or ""
    return _parse_ai_response(content)


def _parse_ai_response(content: str) -> dict:
    """解析 AI 返回的 JSON 内容"""
    # 尝试直接解析
    try:
        data = json.loads(content)
        return {
            "score": float(data.get("score", 0)),
            "feedback": data.get("feedback", content),
        }
    except json.JSONDecodeError:
        pass

    # 尝试从 markdown 代码块中提取 JSON
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", content, re.DOTALL)
    if match:
        try:
            data = json.loads(match.group(1))
            return {
                "score": float(data.get("score", 0)),
                "feedback": data.get("feedback", content),
            }
        except json.JSONDecodeError:
            pass

    # 兜底：尝试提取分数
    score_match = re.search(r'"?score"?\s*[:：]\s*(\d+(?:\.\d+)?)', content)
    score = float(score_match.group(1)) if score_match else 60.0

    return {"score": score, "feedback": content}
