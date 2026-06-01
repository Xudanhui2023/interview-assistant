"""
将 Markdown 格式答案写入 Word 文档
支持代码块与表格的基本导出
"""
import re

from docx import Document
from docx.shared import Pt, RGBColor
from docx.oxml.ns import qn


def _clean_text(text: str) -> str:
    """移除 Word 不支持的非法控制字符"""
    return "".join(c for c in text if c in "\n\t" or ord(c) >= 32)


def _set_cell_shading(cell, color: str = "E5E7EB"):
    """设置表格单元格背景色"""
    try:
        shading = cell._element.get_or_add_tcPr()
        shd = shading.get_or_add_shd()
        shd.set(qn("w:fill"), color)
    except Exception:
        pass


def _add_code_block(doc: Document, code: str, lang: str = "") -> None:
    """添加代码块段落（等宽字体）"""
    code = _clean_text(code.rstrip())
    if lang:
        p = doc.add_paragraph(f"[{lang}]")
        p.runs[0].font.size = Pt(8)
        p.runs[0].font.color.rgb = RGBColor(107, 114, 128)

    for line in code.splitlines() or [""]:
        p = doc.add_paragraph(line)
        p.paragraph_format.left_indent = Pt(12)
        for run in p.runs:
            run.font.name = "Consolas"
            run.font.size = Pt(9)
            try:
                run._element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")
            except Exception:
                pass


def _parse_table_rows(table_text: str) -> list[list[str]]:
    """解析 Markdown 表格为二维数组"""
    lines = [ln.strip() for ln in table_text.strip().splitlines() if ln.strip()]
    rows: list[list[str]] = []
    for line in lines:
        if re.match(r"^\|?[\s\-:|]+\|?$", line):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        rows.append(cells)
    return rows


def _add_markdown_table(doc: Document, table_text: str) -> None:
    """将 Markdown 表格写入 Word"""
    rows = _parse_table_rows(table_text)
    if not rows:
        doc.add_paragraph(_clean_text(table_text))
        return

    cols = max(len(r) for r in rows)
    table = doc.add_table(rows=len(rows), cols=cols)
    table.style = "Table Grid"

    for ri, row_data in enumerate(rows):
        for ci in range(cols):
            cell = table.rows[ri].cells[ci]
            cell.text = row_data[ci] if ci < len(row_data) else ""
            if ri == 0:
                _set_cell_shading(cell)
                for p in cell.paragraphs:
                    for run in p.runs:
                        run.bold = True

    doc.add_paragraph("")


def _add_plain_paragraphs(doc: Document, text: str) -> None:
    """写入普通段落"""
    text = _clean_text(text).strip()
    if not text:
        return
    for para in re.split(r"\n\n+", text):
        if para.strip():
            doc.add_paragraph(para.strip())


def _add_text_with_tables(doc: Document, text: str) -> None:
    """处理普通文本中的 Markdown 表格"""
    lines = text.splitlines()
    buffer: list[str] = []
    table_buffer: list[str] = []

    def flush_text():
        nonlocal buffer
        if buffer:
            _add_plain_paragraphs(doc, "\n".join(buffer))
            buffer = []

    def flush_table():
        nonlocal table_buffer
        if table_buffer:
            _add_markdown_table(doc, "\n".join(table_buffer))
            table_buffer = []

    for line in lines:
        if "|" in line and line.strip().startswith("|"):
            flush_text()
            table_buffer.append(line)
        else:
            flush_table()
            buffer.append(line)

    flush_table()
    flush_text()


def add_markdown_to_doc(doc: Document, markdown: str) -> None:
    """
    将 Markdown 文本分段写入 Word
    支持：代码块 ```、Markdown 表格、普通段落
    """
    if not markdown:
        doc.add_paragraph("（未填写）")
        return

    markdown = _clean_text(markdown)
    pattern = re.compile(r"```(\w*)\s*\n(.*?)```", re.DOTALL)
    last_end = 0

    for match in pattern.finditer(markdown):
        before = markdown[last_end : match.start()]
        if before.strip():
            _add_text_with_tables(doc, before)

        lang = match.group(1).strip()
        code = match.group(2)
        _add_code_block(doc, code, lang)
        last_end = match.end()

    remaining = markdown[last_end:]
    if remaining.strip():
        _add_text_with_tables(doc, remaining)
