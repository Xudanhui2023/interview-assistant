"""
CSV / Word 文件解析模块
将上传的文件解析为面试记录列表
"""
import csv
import io
from typing import Any

from docx import Document


# CSV 列名映射（支持中英文列头）
COLUMN_MAP = {
    "company": ["company", "公司", "公司名称"],
    "position": ["position", "岗位", "职位"],
    "question": ["question", "问题", "面试问题"],
    "answer": ["answer", "回答", "答案"],
    "date": ["date", "日期", "面试日期"],
    "category": ["category", "分类", "类别"],
    "tags": ["tags", "标签"],
}


def _normalize_header(header: str) -> str | None:
    """将 CSV 列头映射为标准字段名"""
    header = header.strip().lower()
    for field, aliases in COLUMN_MAP.items():
        if header in [a.lower() for a in aliases]:
            return field
    return None


def parse_csv(file_content: bytes, encoding: str = "utf-8-sig") -> list[dict[str, Any]]:
    """
    解析 CSV 文件内容
    要求至少包含 question 列，其他列可选
    """
    try:
        text = file_content.decode(encoding)
    except UnicodeDecodeError:
        text = file_content.decode("gbk")

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("CSV 文件缺少表头行")

    # 建立列头映射
    header_map: dict[str, str] = {}
    for col in reader.fieldnames:
        normalized = _normalize_header(col)
        if normalized:
            header_map[col] = normalized

    if "question" not in header_map.values():
        raise ValueError("CSV 文件必须包含 question（问题）列")

    records: list[dict[str, Any]] = []
    for row_num, row in enumerate(reader, start=2):
        record: dict[str, Any] = {}
        for col, field in header_map.items():
            record[field] = (row.get(col) or "").strip()

        if not record.get("question"):
            continue  # 跳过空问题行

        records.append(record)

    if not records:
        raise ValueError("CSV 文件中没有有效的面试记录")

    return records


def parse_word(file_content: bytes) -> list[dict[str, Any]]:
    """
    解析 Word 文档
    支持两种格式：
    1. 表格形式：每行一条记录，列头与 CSV 相同
    2. 问答形式：Q:/问: 开头为问题，A:/答: 开头为答案
    """
    doc = Document(io.BytesIO(file_content))
    records: list[dict[str, Any]] = []

    # 优先尝试表格解析
    if doc.tables:
        for table in doc.tables:
            records.extend(_parse_word_table(table))
        if records:
            return records

    # 回退到问答段落解析
    records = _parse_word_qa(doc)
    if not records:
        raise ValueError("Word 文档中未找到有效的面试记录（表格或 Q/A 格式）")

    return records


def _parse_word_table(table) -> list[dict[str, Any]]:
    """解析 Word 表格"""
    rows = table.rows
    if len(rows) < 2:
        return []

    # 第一行作为表头
    headers = [cell.text.strip() for cell in rows[0].cells]
    header_map: dict[int, str] = {}
    for idx, header in enumerate(headers):
        normalized = _normalize_header(header)
        if normalized:
            header_map[idx] = normalized

    if "question" not in header_map.values():
        return []

    records: list[dict[str, Any]] = []
    for row in rows[1:]:
        record: dict[str, Any] = {}
        for idx, field in header_map.items():
            if idx < len(row.cells):
                record[field] = row.cells[idx].text.strip()

        if record.get("question"):
            records.append(record)

    return records


def _parse_word_qa(doc: Document) -> list[dict[str, Any]]:
    """解析 Q/A 段落格式的 Word 文档"""
    records: list[dict[str, Any]] = []
    current: dict[str, Any] = {}
    current_field: str | None = None

    question_prefixes = ("q:", "q：", "问:", "问：", "问题:", "问题：")
    answer_prefixes = ("a:", "a：", "答:", "答：", "回答:", "回答：")

    for para in doc.paragraphs:
        text = para.text.strip()
        if not text:
            continue

        lower = text.lower()

        if any(lower.startswith(p) for p in question_prefixes):
            # 保存上一条记录
            if current.get("question"):
                records.append(current)
            current = {"question": _strip_prefix(text, question_prefixes)}
            current_field = "question"

        elif any(lower.startswith(p) for p in answer_prefixes):
            current["answer"] = _strip_prefix(text, answer_prefixes)
            current_field = "answer"

        elif current_field == "answer" and current.get("answer"):
            # 多段答案拼接
            current["answer"] += "\n" + text

        elif current_field == "question" and current.get("question") and "answer" not in current:
            current["question"] += "\n" + text

    if current.get("question"):
        records.append(current)

    return records


def _strip_prefix(text: str, prefixes: tuple[str, ...]) -> str:
    """去除段落前缀（Q:/问: 等）"""
    lower = text.lower()
    for prefix in prefixes:
        if lower.startswith(prefix):
            return text[len(prefix):].strip()
    return text
