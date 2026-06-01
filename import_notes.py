"""
批量导入本地面试笔记到 SQLite 数据库
支持 txt / md 文件的编号问答、问句行、Markdown 标题等格式
"""
import re
import sys
from pathlib import Path

# 确保能导入项目模块
sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.database import create_interview, get_all_interviews, init_db

SOURCE_DIR = Path(r"D:\徐丹慧文档\面试与简历")

# 跳过非面试笔记文件
SKIP_FILES = {"已投.txt", "自我介绍.txt"}

# 每个文件的默认分类与标签
FILE_META = {
    "面试问题.txt": {"category": "项目管理", "tags": "devops,项目管理,通用"},
    "面试总结.txt": {"category": "DevOps", "tags": "devops,k8s,docker,cicd"},
    "重点笔记.txt": {"category": "数据治理", "tags": "devops,EAST"},
    "devops技术点罗列.txt": {"category": "DevOps", "tags": "devops,k8s,docker,cicd"},
    "MES系统是什么.txt": {"category": "制造业", "tags": "devops,MES"},
    "dockerfile.txt": {"category": "DevOps", "tags": "docker,cicd,devops"},
    "dockerfile-pipiline.md": {"category": "DevOps", "tags": "docker,cicd,devops"},
    "linux-git-docker命令.md": {"category": "DevOps", "tags": "devops,docker,linux,git"},
    "CD方案（支持多环境多节点）.md": {"category": "DevOps", "tags": "k8s,cicd,devops"},
}


def read_text(path: Path) -> str:
    """读取文本文件，自动尝试 utf-8 / gbk 编码"""
    for enc in ("utf-8-sig", "utf-8", "gbk"):
        try:
            return path.read_text(encoding=enc)
        except UnicodeDecodeError:
            continue
    return path.read_text(encoding="utf-8", errors="ignore")


def normalize_question(text: str) -> str:
    """清理问题文本"""
    text = text.strip()
    text = re.sub(r"^[Qq问][:：]\s*", "", text)
    return text


def parse_numbered_blocks(text: str) -> list[dict]:
    """
    解析编号格式：1.xxx / 1、xxx / 1) xxx
    编号行作为问题，后续内容作为答案，直到下一个编号
    """
    lines = text.splitlines()
    records: list[dict] = []
    current_q: str | None = None
    current_a: list[str] = []

    num_pattern = re.compile(r"^(\d+)[\.、\)]\s*(.+)$")
    num_pattern_space = re.compile(r"^(\d+)\s+(\S.+)$")

    def flush():
        nonlocal current_q, current_a
        if current_q:
            answer = "\n".join(current_a).strip()
            records.append({"question": current_q, "answer": answer})
        current_q = None
        current_a = []

    for line in lines:
        stripped = line.strip()
        m = num_pattern.match(stripped) or num_pattern_space.match(stripped)
        if m and len(m.group(2).strip()) >= 2:
            flush()
            current_q = normalize_question(m.group(2))
        elif current_q is not None:
            current_a.append(line)

    flush()
    return [r for r in records if len(r["question"]) >= 2]


def parse_question_mark_lines(text: str) -> list[dict]:
    """
    解析以问号结尾的行作为问题
    答案为后续段落，直到下一个问句或 Markdown 二级标题
    """
    lines = text.splitlines()
    records: list[dict] = []
    current_q: str | None = None
    current_a: list[str] = []

    def is_question_line(s: str) -> bool:
        s = s.strip()
        if not s or s.startswith("#"):
            return False
        if s.endswith("？") or s.endswith("?"):
            return len(s) >= 4
        # 无问号但明显是面试题
        triggers = ("区别", "经历", "推广", "引入", "怎么办", "你会", "你认为", "请详细", "请描述")
        return any(t in s for t in triggers) and len(s) < 120

    def flush():
        nonlocal current_q, current_a
        if current_q:
            answer = "\n".join(current_a).strip()
            if answer or len(current_q) >= 6:
                records.append({"question": current_q, "answer": answer})
        current_q = None
        current_a = []

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("## ") or stripped.startswith("# "):
            flush()
            continue
        if is_question_line(stripped):
            flush()
            current_q = normalize_question(stripped)
        elif current_q is not None:
            current_a.append(line)

    flush()
    return records


def parse_markdown_sections(text: str, min_answer_len: int = 80) -> list[dict]:
    """
    将 Markdown 二级标题作为问题/主题，正文作为答案
    适用于技术文档类笔记
    """
    parts = re.split(r"(?m)^##\s+", text)
    records: list[dict] = []

    for part in parts[1:]:
        lines = part.splitlines()
        if not lines:
            continue
        title = lines[0].strip()
        body = "\n".join(lines[1:]).strip()
        if title and len(body) >= min_answer_len:
            records.append({"question": title, "answer": body})

    return records


def parse_short_lines_as_questions(text: str) -> list[dict]:
    """解析短行问题（无答案或答案在下一行）"""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    records: list[dict] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if len(line) <= 60 and not line.startswith(("#", "import ", "def ", "FROM ", "pipeline")):
            if line.endswith("？") or line.endswith("?") or "是什么" in line or "什么是" in line:
                answer = lines[i + 1] if i + 1 < len(lines) else ""
                records.append({"question": line, "answer": answer})
                i += 2
                continue
        i += 1
    return records


def parse_file(path: Path) -> list[dict]:
    """根据文件内容选择最合适的解析策略"""
    text = read_text(path)
    name = path.name
    records: list[dict] = []

    if name in ("面试问题.txt", "devops技术点罗列.txt"):
        records = parse_numbered_blocks(text)

    elif name == "面试总结.txt":
        numbered = parse_numbered_blocks(text)
        qmark = parse_question_mark_lines(text)
        # 合并去重，优先保留有答案的
        merged: dict[str, dict] = {}
        for r in numbered + qmark:
            q = r["question"]
            if q not in merged or len(r.get("answer", "")) > len(merged[q].get("answer", "")):
                merged[q] = r
        records = list(merged.values())

    elif name == "重点笔记.txt":
        records = [{"question": "EAST 项目与信保监管数据规范", "answer": text.strip()}]

    elif name == "MES系统是什么.txt":
        records = parse_short_lines_as_questions(text)

    elif name in ("dockerfile.txt", "dockerfile-pipiline.md"):
        records = [
            {
                "question": "如何编写 Java 应用的多阶段 Dockerfile？",
                "answer": _extract_dockerfile_section(text),
            },
            {
                "question": "Jenkins CI/CD Pipeline 包含哪些核心阶段？",
                "answer": _extract_pipeline_overview(text),
            },
        ]

    elif name == "linux-git-docker命令.md":
        records = _parse_command_reference(text)

    elif "CD方案" in name:
        records = parse_markdown_sections(text, min_answer_len=120)
        if not records:
            records = [{"question": "多环境多节点 CI/CD 部署方案", "answer": text[:8000]}]

    else:
        records = parse_numbered_blocks(text) or parse_question_mark_lines(text)
        if not records and len(text.strip()) > 20:
            records = [{"question": path.stem, "answer": text.strip()}]

    return [r for r in records if r.get("question")]


def _extract_dockerfile_section(text: str) -> str:
    """提取 Dockerfile 段落"""
    m = re.search(r"(# 第一阶段[\s\S]*?ENTRYPOINT[^\n]*)", text)
    return m.group(1).strip() if m else text[:3000]


def _extract_pipeline_overview(text: str) -> str:
    """提取 Pipeline 说明段落（不含完整 Jenkinsfile 代码块）"""
    start = text.find("核心阶段概览")
    end = text.find("pipeline {")
    if start != -1 and end != -1:
        return text[start:end].strip()
    if start != -1:
        return text[start:start + 4000].strip()
    return text[500:4500].strip()


def _parse_command_reference(text: str) -> list[dict]:
    """按 Markdown/注释章节拆分命令速查手册"""
    records: list[dict] = []
    sections = re.split(r"(?m)^#\s*=+\s*$|^#\s+(={3,}|[-=]+)", text)
    # 按注释标题拆分
    chunks = re.split(r"(?m)^#\s+(={3,}\s*)?(.+?)\s*$", text)
    current_title = "DevOps 命令速查"
    current_lines: list[str] = []

    for line in text.splitlines():
        if line.startswith("# ==========") or re.match(r"^#\s*=+\s*$", line):
            if current_lines:
                body = "\n".join(current_lines).strip()
                if body:
                    records.append({"question": current_title, "answer": body})
            current_lines = []
            continue
        m = re.match(r"^#\s+\d+\.\s*(.+)$", line)
        if m:
            if current_lines:
                body = "\n".join(current_lines).strip()
                if body:
                    records.append({"question": current_title, "answer": body})
            current_title = m.group(1).strip()
            current_lines = []
        else:
            current_lines.append(line)

    if current_lines:
        body = "\n".join(current_lines).strip()
        if body:
            records.append({"question": current_title, "answer": body})

    return records or [{"question": "Linux/Docker/Git 命令速查", "answer": text[:6000]}]


def enrich_tags(question: str, answer: str, base_tags: str) -> str:
    """根据内容关键词补充标签"""
    content = (question + answer).lower()
    extra: set[str] = set(t.strip() for t in base_tags.split(",") if t.strip())
    keyword_tags = {
        "k8s": ("kubernetes", "k8s", "pod", "deployment", "ingress"),
        "docker": ("docker", "dockerfile", "docker-compose"),
        "cicd": ("jenkins", "pipeline", "ci/cd", "cicd", "流水线"),
        "linux": ("linux", "grep", "systemctl", "nginx"),
        "git": ("git ", "github", "gitlab"),
        "项目管理": ("项目经理", "敏捷", "瀑布", "风险"),
    }
    for tag, keywords in keyword_tags.items():
        if any(kw in content for kw in keywords):
            extra.add(tag)
    return ",".join(sorted(extra))


def import_folder(source_dir: Path) -> dict:
    """导入文件夹内所有 txt/md 文件"""
    init_db()
    existing_questions = {r["question"] for r in get_all_interviews()}
    stats = {"files": 0, "imported": 0, "skipped_dup": 0, "skipped_file": 0}

    files = sorted(source_dir.rglob("*"))
    targets = [f for f in files if f.suffix.lower() in {".txt", ".md"} and f.name not in SKIP_FILES]

    for path in targets:
        meta = FILE_META.get(path.name, {"category": "DevOps", "tags": "devops"})
        if "CD方案" in path.name:
            meta = FILE_META["CD方案（支持多环境多节点）.md"]

        records = parse_file(path)
        if not records:
            print(f"  [跳过] {path.name} - 未解析到有效记录")
            stats["skipped_file"] += 1
            continue

        stats["files"] += 1
        file_imported = 0

        for rec in records:
            q = rec["question"].strip()
            if not q or q in existing_questions:
                stats["skipped_dup"] += 1
                continue

            tags = enrich_tags(q, rec.get("answer", ""), meta["tags"])
            create_interview({
                "company": "",
                "position": "DevOps",
                "question": q,
                "answer": rec.get("answer", ""),
                "date": "",
                "category": meta["category"],
                "tags": tags,
            })
            existing_questions.add(q)
            file_imported += 1
            stats["imported"] += 1

        print(f"  [完成] {path.name} -> {file_imported} 条")

    return stats


if __name__ == "__main__":
    print(f"开始导入: {SOURCE_DIR}\n")
    result = import_folder(SOURCE_DIR)
    print(f"\n导入完成: {result['files']} 个文件, 新增 {result['imported']} 条, "
          f"重复跳过 {result['skipped_dup']} 条")
