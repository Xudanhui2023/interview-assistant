"""
应用配置文件
通过环境变量管理敏感信息，避免硬编码 API Key
"""
import os
from pathlib import Path

# 项目根目录
BASE_DIR = Path(__file__).resolve().parent

# SQLite 数据库路径
DATABASE_PATH = BASE_DIR / "interviews.db"

# OpenAI API 配置
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
# 留空则使用 OpenAI 官方地址；如需代理或兼容接口可自定义
OPENAI_BASE_URL = os.environ.get("OPENAI_BASE_URL", "")
AI_MODEL = os.environ.get("AI_MODEL", "gpt-4o")

# Flask 配置
SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key-change-in-production")
DEBUG = os.environ.get("FLASK_DEBUG", "true").lower() == "true"

# 文件上传限制（16MB）
MAX_CONTENT_LENGTH = 16 * 1024 * 1024
ALLOWED_EXTENSIONS = {"csv", "docx", "doc"}
