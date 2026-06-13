# 小自习室 - 个人学习管理平台

> 一站式错题管理 · AI 智能辅导 · 自适应练习 · 英语学习

---

## 技术栈

| 层级 | 技术 | 说明 |
|------|------|------|
| 前端 | Vue 3 + Vite + Element Plus | 响应式管理后台 |
| 后端 | FastAPI + SQLAlchemy | 高性能 Python API |
| 数据库 | SQLite | 本地文件存储（`xiaozixi.db`） |
| AI | DeepSeek / 腾讯混元 / 通义千问 | 多模型支持 |
| 语音 | 腾讯云 ASR | 英语字幕自动生成 |
| 词典 | ECDICT | 英语单词查询（107MB 词库） |
| 视频处理 | FFmpeg | 字幕压制 |
| 桌面端 | Electron | 英语播放器独立客户端 |

---

## 项目结构

```
D:\xiaozixi\
├── backend/               # FastAPI 后端
│   ├── main.py           # 应用入口，注册所有路由
│   ├── models.py         # SQLAlchemy 数据模型
│   ├── ai_api.py         # AI 识别与问答 API
│   ├── ai_analyzer.py    # AI 学习报告分析
│   ├── ai_service.py     # AI 服务调度（多模型）
│   ├── wrong_questions_api.py  # 错题本 CRUD
│   ├── review_api.py     # 遗忘曲线复习
│   ├── word_api.py       # 英语词典 + ASR
│   ├── asr_service.py   # 腾讯云 ASR 字幕生成
│   ├── daily_tasks_api.py    # 每日任务
│   ├── learning_assistant_api.py  # AI 智能助手
│   ├── config.py         # 配置管理
│   └── xiaozixi.db      # SQLite 数据库文件
├── frontend/             # Vue 3 前端
│   ├── src/
│   │   ├── views/student/   # 学生端视图
│   │   ├── views/teacher/   # 教师端视图
│   │   ├── views/admin/      # 管理端视图
│   │   ├── components/       # 公共组件
│   │   └── api/             # API 调用封装
│   └── vite.config.js   # Vite 配置（代理 8000 → 5173）
├── EnglishPlayer/        # Electron 桌面英语播放器
├── docs/                 # 项目文档
├── scripts/              # 工具脚本
│   ├── start/           # 启动脚本
│   └── tests/           # 测试脚本
└── xiaozixi.db          # 数据库（与 backend/ 下相同）
```

---

## 三端功能概览

### 学生端 `/student`
- **首页仪表盘**：学习报告、薄弱点卡片、快捷入口
- **错题本** `/student/wrong-questions`：添加/编辑/删除/搜索错题，LaTeX 公式渲染，AI 分析结果展示
- **智能练习** `/student/practice`：自适应题目练习，难度递进，练习历史记录
- **遗忘曲线复习** `/student/reviews`：艾宾浩斯间隔复习（3→7→14→30天）
- **英语播放器** `/student/english-player`：视频播放 + 腾讯云 ASR 字幕 + ECDICT 查词
- **生词本** `/student/word-book`：收藏陌生单词，艾宾浩斯复习
- **作业** `/student/homeworks`：查看和完成作业
- **AI 智能助手** `/student/ai-assistant`：对话式 AI 辅导

### 教师端 `/teacher`
- 班级管理、作业布置、学情统计

### 管理端 `/admin`
- 学生管理、科目管理、知识点管理、题目管理、试卷管理、数据备份

---

## 端口说明

| 服务 | 端口 | 说明 |
|------|------|------|
| 前端开发服务器 | `5173` | Vite dev server |
| 后端 API | `8000` | FastAPI + Uvicorn |

前端 Vite 代理配置：所有 `/api/*` 请求转发到 `http://localhost:8000`。

---

## 快速启动

```bash
# 1. 启动后端
cd d:\xiaozixi\backend
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload

# 2. 启动前端（新终端）
cd d:\xiaozixi\frontend
npm install
npm run dev
# 访问 http://localhost:5173
```

详细说明见 `docs/INSTALL.md` 和 `docs/QUICKSTART.md`。

---

## AI 配置

支持三个 AI 提供商，默认 DeepSeek：

```bash
# .env 或环境变量
AI_PROVIDER=deepseek       # deepseek / qwen / hunyuan
AI_API_KEY=sk-xxxxxxxx     # API Key
AI_MODEL=deepseek-reasoner  # 模型名称（可选）
```

用户也可在「AI 智能助手」页面个人设置中配置自己的 API Key。

---

## 默认账号

| 角色 | 账号 | 密码 |
|------|------|------|
| 管理员 | `admin` | `admin123` |
| 教师 | `teacher1` | `teacher123` |
| 学生 | `student1` | `student123` |

---

## 许可证

私有项目，All rights reserved.
