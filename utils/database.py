"""
数据库连接与 CRUD 操作
使用 SQLite 存储面试记录
"""
import sqlite3
from datetime import datetime
from typing import Any

from config import DATABASE_PATH


def get_connection() -> sqlite3.Connection:
    """获取数据库连接，启用 Row 工厂以便字典式访问"""
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """初始化数据库表结构"""
    conn = get_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS interviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company TEXT NOT NULL DEFAULT '',
            position TEXT NOT NULL DEFAULT '',
            question TEXT NOT NULL,
            answer TEXT NOT NULL DEFAULT '',
            date TEXT NOT NULL DEFAULT '',
            category TEXT NOT NULL DEFAULT '',
            tags TEXT NOT NULL DEFAULT '',
            ai_feedback TEXT NOT NULL DEFAULT '',
            score REAL,
            created_at TEXT NOT NULL DEFAULT ''
        )
    """)
    conn.commit()
    conn.close()


def row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    """将 sqlite3.Row 转为普通字典"""
    return dict(row) if row else {}


def get_all_interviews(
    search: str = "",
    category: str = "",
    company: str = "",
    date_from: str = "",
    date_to: str = "",
) -> list[dict[str, Any]]:
    """获取所有面试记录，支持搜索、分类、公司与日期范围筛选"""
    conn = get_connection()
    query = "SELECT * FROM interviews WHERE 1=1"
    params: list[str] = []

    if search:
        query += " AND (question LIKE ? OR answer LIKE ? OR company LIKE ?)"
        pattern = f"%{search}%"
        params.extend([pattern, pattern, pattern])

    if category:
        query += " AND category = ?"
        params.append(category)

    if company:
        query += " AND company = ?"
        params.append(company)

    # 按面试日期筛选；无 date 时回退到 created_at 的日期部分
    effective_date = "COALESCE(NULLIF(date, ''), substr(created_at, 1, 10))"
    if date_from:
        query += f" AND {effective_date} >= ?"
        params.append(date_from)
    if date_to:
        query += f" AND {effective_date} <= ?"
        params.append(date_to)

    query += " ORDER BY created_at DESC"
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return [row_to_dict(r) for r in rows]


def get_interview_by_id(interview_id: int) -> dict[str, Any] | None:
    """根据 ID 获取单条记录"""
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM interviews WHERE id = ?", (interview_id,)
    ).fetchone()
    conn.close()
    return row_to_dict(row) if row else None


def create_interview(data: dict[str, Any]) -> int:
    """创建新的面试记录，返回新记录 ID"""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = get_connection()
    cursor = conn.execute(
        """
        INSERT INTO interviews
            (company, position, question, answer, date, category, tags, ai_feedback, score, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            data.get("company", ""),
            data.get("position", ""),
            data.get("question", ""),
            data.get("answer", ""),
            data.get("date", datetime.now().strftime("%Y-%m-%d")),
            data.get("category", ""),
            data.get("tags", ""),
            data.get("ai_feedback", ""),
            data.get("score"),
            now,
        ),
    )
    conn.commit()
    new_id = cursor.lastrowid
    conn.close()
    return new_id


def update_interview(interview_id: int, data: dict[str, Any]) -> bool:
    """更新面试记录"""
    conn = get_connection()
    cursor = conn.execute(
        """
        UPDATE interviews SET
            company = ?, position = ?, question = ?, answer = ?,
            date = ?, category = ?, tags = ?, ai_feedback = ?, score = ?
        WHERE id = ?
        """,
        (
            data.get("company", ""),
            data.get("position", ""),
            data.get("question", ""),
            data.get("answer", ""),
            data.get("date", ""),
            data.get("category", ""),
            data.get("tags", ""),
            data.get("ai_feedback", ""),
            data.get("score"),
            interview_id,
        ),
    )
    conn.commit()
    affected = cursor.rowcount
    conn.close()
    return affected > 0


def delete_interview(interview_id: int) -> bool:
    """删除面试记录"""
    conn = get_connection()
    cursor = conn.execute("DELETE FROM interviews WHERE id = ?", (interview_id,))
    conn.commit()
    affected = cursor.rowcount
    conn.close()
    return affected > 0


def update_ai_feedback(interview_id: int, feedback: str, score: float) -> bool:
    """更新 AI 复盘反馈与评分"""
    conn = get_connection()
    cursor = conn.execute(
        "UPDATE interviews SET ai_feedback = ?, score = ? WHERE id = ?",
        (feedback, score, interview_id),
    )
    conn.commit()
    affected = cursor.rowcount
    conn.close()
    return affected > 0


def get_dashboard_stats() -> dict[str, Any]:
    """获取看板统计数据"""
    conn = get_connection()
    total = conn.execute("SELECT COUNT(*) FROM interviews").fetchone()[0]
    avg_score_row = conn.execute(
        "SELECT AVG(score) FROM interviews WHERE score IS NOT NULL"
    ).fetchone()
    avg_score = round(avg_score_row[0], 1) if avg_score_row[0] else 0

    # 按公司统计
    by_company = conn.execute(
        "SELECT company, COUNT(*) as count FROM interviews "
        "WHERE company != '' GROUP BY company ORDER BY count DESC LIMIT 10"
    ).fetchall()

    # 按分类统计
    by_category = conn.execute(
        "SELECT category, COUNT(*) as count FROM interviews "
        "WHERE category != '' GROUP BY category ORDER BY count DESC"
    ).fetchall()

    # 按月份统计
    by_month = conn.execute(
        "SELECT substr(date, 1, 7) as month, COUNT(*) as count FROM interviews "
        "WHERE date != '' GROUP BY month ORDER BY month DESC LIMIT 12"
    ).fetchall()

    # 收集所有标签
    tag_rows = conn.execute(
        "SELECT tags FROM interviews WHERE tags != ''"
    ).fetchall()

    conn.close()

    # 统计标签频次
    tag_counts: dict[str, int] = {}
    for row in tag_rows:
        for tag in row[0].split(","):
            tag = tag.strip()
            if tag:
                tag_counts[tag] = tag_counts.get(tag, 0) + 1

    return {
        "total": total,
        "avg_score": avg_score,
        "by_company": [dict(r) for r in by_company],
        "by_category": [dict(r) for r in by_category],
        "by_month": [dict(r) for r in by_month],
        "tag_counts": tag_counts,
    }


def get_all_categories() -> list[str]:
    """获取所有不重复的分类"""
    conn = get_connection()
    rows = conn.execute(
        "SELECT DISTINCT category FROM interviews WHERE category != '' ORDER BY category"
    ).fetchall()
    conn.close()
    return [r[0] for r in rows]


def get_all_companies() -> list[str]:
    """获取所有不重复的公司名"""
    conn = get_connection()
    rows = conn.execute(
        "SELECT DISTINCT company FROM interviews WHERE company != '' ORDER BY company"
    ).fetchall()
    conn.close()
    return [r[0] for r in rows]
