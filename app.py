"""
面试复盘助手 - Flask 主入口
提供面试记录 CRUD、文件导入、AI 复盘、数据看板与 Word 导出功能
"""
import io
import os
from datetime import datetime

from docx import Document
from docx.shared import Pt, RGBColor
from flask import (
    Flask,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)
from werkzeug.utils import secure_filename

from config import ALLOWED_EXTENSIONS, DEBUG, MAX_CONTENT_LENGTH, SECRET_KEY
from utils.ai_analyzer import analyze_interview
from utils.database import (
    create_interview,
    delete_interview,
    get_all_categories,
    get_all_companies,
    get_all_interviews,
    get_dashboard_stats,
    get_interview_by_id,
    init_db,
    update_ai_feedback,
    update_interview,
)
from utils.file_parser import parse_csv, parse_word
from utils.markdown_export import add_markdown_to_doc

# 加载 .env 文件（若存在）
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

app = Flask(__name__)
app.secret_key = SECRET_KEY
app.config["MAX_CONTENT_LENGTH"] = MAX_CONTENT_LENGTH


def allowed_file(filename: str) -> bool:
    """检查上传文件扩展名是否合法"""
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


@app.before_request
def ensure_db():
    """首次请求时初始化数据库"""
    if not hasattr(app, "_db_initialized"):
        init_db()
        app._db_initialized = True


# ── 页面路由 ──────────────────────────────────────────────


@app.route("/")
def index():
    """主列表页：展示所有面试记录"""
    search = request.args.get("search", "")
    category = request.args.get("category", "")
    company = request.args.get("company", "")
    date_from = request.args.get("date_from", "")
    date_to = request.args.get("date_to", "")
    interviews = get_all_interviews(
        search=search,
        category=category,
        company=company,
        date_from=date_from,
        date_to=date_to,
    )
    categories = get_all_categories()
    companies = get_all_companies()
    return render_template(
        "index.html",
        interviews=interviews,
        categories=categories,
        companies=companies,
        search=search,
        selected_category=category,
        selected_company=company,
        date_from=date_from,
        date_to=date_to,
    )


@app.route("/upload")
def upload_page():
    """文件导入页"""
    return render_template("upload.html")


@app.route("/dashboard")
def dashboard():
    """数据看板页"""
    stats = get_dashboard_stats()
    return render_template("dashboard.html", stats=stats)


# ── CRUD API ──────────────────────────────────────────────


@app.route("/api/interviews", methods=["POST"])
def api_create():
    """创建面试记录"""
    data = request.get_json()
    if not data or not data.get("question"):
        return jsonify({"error": "问题不能为空"}), 400
    new_id = create_interview(data)
    return jsonify({"id": new_id, "message": "创建成功"}), 201


@app.route("/api/interviews/<int:interview_id>", methods=["GET"])
def api_get(interview_id):
    """获取单条记录"""
    record = get_interview_by_id(interview_id)
    if not record:
        return jsonify({"error": "记录不存在"}), 404
    return jsonify(record)


@app.route("/api/interviews/<int:interview_id>", methods=["PUT"])
def api_update(interview_id):
    """更新面试记录"""
    data = request.get_json()
    if not data:
        return jsonify({"error": "无效请求"}), 400
    if not update_interview(interview_id, data):
        return jsonify({"error": "记录不存在"}), 404
    return jsonify({"message": "更新成功"})


@app.route("/api/interviews/<int:interview_id>", methods=["DELETE"])
def api_delete(interview_id):
    """删除面试记录"""
    if not delete_interview(interview_id):
        return jsonify({"error": "记录不存在"}), 404
    return jsonify({"message": "删除成功"})


# ── 文件导入 ──────────────────────────────────────────────


@app.route("/api/upload", methods=["POST"])
def api_upload():
    """处理 CSV / Word 文件上传并批量导入"""
    if "file" not in request.files:
        return jsonify({"error": "未选择文件"}), 400

    file = request.files["file"]
    if not file or file.filename == "":
        return jsonify({"error": "未选择文件"}), 400

    if not allowed_file(file.filename):
        return jsonify({"error": "仅支持 CSV 和 Word (.docx) 文件"}), 400

    content = file.read()
    ext = file.filename.rsplit(".", 1)[1].lower()

    try:
        if ext == "csv":
            records = parse_csv(content)
        else:
            records = parse_word(content)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        return jsonify({"error": f"文件解析失败：{e}"}), 400

    imported = 0
    for record in records:
        create_interview(record)
        imported += 1

    return jsonify({"message": f"成功导入 {imported} 条记录", "count": imported})


# ── AI 复盘 ──────────────────────────────────────────────


@app.route("/api/analyze/<int:interview_id>", methods=["POST"])
def api_analyze(interview_id):
    """对单条记录进行 AI 复盘分析"""
    record = get_interview_by_id(interview_id)
    if not record:
        return jsonify({"error": "记录不存在"}), 404

    if not record.get("answer"):
        return jsonify({"error": "请先填写回答再进行 AI 分析"}), 400

    try:
        result = analyze_interview(
            question=record["question"],
            answer=record["answer"],
            company=record.get("company", ""),
            position=record.get("position", ""),
            category=record.get("category", ""),
        )
        update_ai_feedback(interview_id, result["feedback"], result["score"])
        return jsonify(result)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        return jsonify({"error": f"AI 分析失败：{e}"}), 500


# ── Word 导出 ─────────────────────────────────────────────


@app.route("/api/export")
def api_export():
    """将所有面试记录导出为 Word 文档"""
    interviews = get_all_interviews()
    if not interviews:
        flash("暂无记录可导出", "warning")
        return redirect(url_for("index"))

    doc = Document()
    doc.add_heading("面试复盘记录", level=0)
    doc.add_paragraph(f"导出时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    doc.add_paragraph(f"共 {len(interviews)} 条记录")
    doc.add_paragraph("")

    for idx, item in enumerate(interviews, 1):
        # 标题
        heading = doc.add_heading(f"{idx}. {item['question']}", level=2)

        # 元信息
        meta_parts = []
        if item.get("company"):
            meta_parts.append(f"公司：{item['company']}")
        if item.get("position"):
            meta_parts.append(f"岗位：{item['position']}")
        if item.get("date"):
            meta_parts.append(f"日期：{item['date']}")
        if item.get("category"):
            meta_parts.append(f"分类：{item['category']}")
        if meta_parts:
            p = doc.add_paragraph(" | ".join(meta_parts))
            p.runs[0].font.size = Pt(9)
            p.runs[0].font.color.rgb = RGBColor(128, 128, 128)

        # 回答（支持 Markdown 代码块与表格）
        doc.add_heading("回答", level=3)
        add_markdown_to_doc(doc, item.get("answer") or "")

        # AI 反馈
        if item.get("ai_feedback"):
            doc.add_heading("AI 复盘建议", level=3)
            feedback_p = doc.add_paragraph(item["ai_feedback"])
            if item.get("score") is not None:
                score_p = doc.add_paragraph(f"评分：{item['score']} / 100")
                score_p.runs[0].bold = True

        doc.add_paragraph("─" * 40)

    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)

    filename = f"interview_records_{datetime.now().strftime('%Y%m%d_%H%M%S')}.docx"
    return send_file(
        buffer,
        as_attachment=True,
        download_name=filename,
        mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )


if __name__ == "__main__":
    init_db()
    app.run(debug=DEBUG, host="0.0.0.0", port=5000)
