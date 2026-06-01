# 面试复盘助手 (Interview Replay Assistant)

基于 **Python Flask + SQLite + Tailwind CSS** 构建的 Web 应用，帮助用户记录面试问答、批量导入数据，并利用 **OpenAI API** 进行智能复盘分析。

## 功能特性

- **面试记录 CRUD** — 增删改查面试问题与答案
- **文件导入** — 支持 CSV / Word (.docx) 批量导入
- **AI 复盘分析** — 调用 OpenAI API 评估回答质量，生成改进建议
- **数据看板** — 统计面板、分类分布、标签云可视化
- **一键导出** — 将所有记录导出为 Word 文档
- **日期筛选** — 按面试日期范围搜索记录
- **手机访问** — 响应式布局，支持安卓浏览器 / 添加到主屏幕

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置环境变量

创建 `.env` 文件（或在系统中设置环境变量）：

```env
OPENAI_API_KEY=your_openai_api_key
AI_MODEL=gpt-4o
SECRET_KEY=your-secret-key
FLASK_DEBUG=true
```

> OpenAI API Key 可在 [OpenAI 平台](https://platform.openai.com/api-keys) 获取。

### 3. 启动应用

```bash
python app.py
```

访问 http://localhost:5000

## 在安卓手机上使用

本项目是 **Web 应用**，无需单独开发原生 App，手机即可使用：

### 方式一：同一 WiFi 访问电脑（推荐）

1. 电脑运行 `python app.py`（已监听 `0.0.0.0:5000`）
2. 在电脑上查看局域网 IP，例如 `192.168.31.241`
3. 手机连接同一 WiFi，浏览器打开：`http://192.168.31.241:5000`
4. Windows 防火墙若拦截，需允许 Python 通过专用/公用网络

### 方式二：添加到主屏幕（类似 App）

1. 用 Chrome 打开上述地址
2. 菜单 → **添加到主屏幕** / **安装应用**
3. 桌面会出现「面试助手」图标，全屏打开

### 方式三：独立原生 App（可选，需额外开发）

若需要离线使用或上架应用商店，可用以下方案二次开发：

| 方案 | 说明 |
|------|------|
| PWA | 当前已提供 `manifest.json`，可继续增强离线缓存 |
| Capacitor / WebView | 用原生壳包裹现有网页 |
| Flutter / React Native | 调用现有 REST API 重写客户端 |

当前 API 已就绪（`/api/interviews` 等），做原生 App 时可直接复用。

## 项目结构

```
interview-assistant/
├── app.py                    # Flask 主入口
├── requirements.txt          # 依赖清单
├── config.py                 # 配置文件
├── utils/
│   ├── database.py           # 数据库操作
│   ├── file_parser.py        # CSV/Word 解析
│   └── ai_analyzer.py        # AI 分析封装
├── static/
│   ├── css/style.css         # 自定义样式
│   └── js/app.js             # 前端交互
├── templates/
│   ├── base.html             # 布局模板
│   ├── index.html            # 记录列表页
│   ├── upload.html           # 文件导入页
│   └── dashboard.html        # 数据看板页
└── README.md
```

## 文件导入格式

### CSV

第一行为表头，至少包含 `question` 列（也支持中文列头）：

| company | position | question | answer | date | category | tags |
|---------|----------|----------|--------|------|----------|------|
| 字节跳动 | 后端工程师 | 解释 TCP 三次握手 | ... | 2026-05-20 | 网络 | TCP,网络 |

### Word

支持两种格式：

1. **表格形式** — 列头与 CSV 相同
2. **问答形式** — 以 `Q:`/`问:` 开头为问题，`A:`/`答:` 开头为答案

## API 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/` | 记录列表页 |
| POST | `/api/interviews` | 创建记录 |
| GET | `/api/interviews/<id>` | 获取单条记录 |
| PUT | `/api/interviews/<id>` | 更新记录 |
| DELETE | `/api/interviews/<id>` | 删除记录 |
| POST | `/api/upload` | 文件导入 |
| POST | `/api/analyze/<id>` | AI 复盘分析 |
| GET | `/api/export` | 导出 Word |

## 技术栈

- **后端**: Python 3.10+, Flask 3
- **数据库**: SQLite
- **AI**: OpenAI API (gpt-4o)
- **前端**: Tailwind CSS (CDN), 原生 JavaScript
- **文档处理**: python-docx

## License

MIT
