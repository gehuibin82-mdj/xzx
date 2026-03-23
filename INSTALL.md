# 小自习室系统 - 安装部署指南

## 系统要求

- **操作系统**: Windows 10/11 (本指南针对Windows)
- **Node.js**: 16.x 或更高版本
- **Python**: 3.9 或更高版本
- **Redis**: 5.0 或更高版本

## 目录结构

```
D:\xiaozixi\
├── redis\              # Redis 服务器
├── backend\           # FastAPI 后端
└── frontend\          # Vue 3 前端
```

---

## 第一步：环境准备

### 1.1 安装 Node.js

访问 [Node.js 官网](https://nodejs.org/) 下载并安装 LTS 版本（推荐 18.x 或更高）。

安装完成后验证：
```cmd
node -v
npm -v
```

### 1.2 安装 Python

访问 [Python 官网](https://www.python.org/downloads/) 下载并安装 Python 3.9 或更高版本。

**注意**: 安装时勾选 "Add Python to PATH"

安装完成后验证：
```cmd
python --version
pip --version
```

### 1.3 安装 Redis

#### 方法一：直接下载（推荐）
1. 访问 [Redis for Windows](https://github.com/tporadowski/redis/releases) 下载 `redis-x64.zip`
2. 解压到 `D:\xiaozixi\redis`
3. 将 `redis.windows-service.conf` 复制为 `redis.conf`

#### 方法二：使用 Redis Windows 安装器
下载 [Redis-x64-5.0.14.msi](https://github.com/microsoftarchive/redis/releases) 安装

#### 方法三：使用 WSL（适用于开发者）
```cmd
wsl --install
# 然后在 Ubuntu 中: sudo apt install redis-server
```

验证 Redis 安装：
```cmd
cd D:\xiaozixi\redis
redis-cli.exe ping
# 应返回 PONG
```

---

## 第二步：后端部署

### 2.1 创建虚拟环境（推荐）

```cmd
cd D:\xiaozixi\backend
python -m venv venv
```

### 2.2 激活虚拟环境

```cmd
D:\xiaozixi\backend\venv\Scripts\activate
```

### 2.3 安装依赖

```cmd
pip install -r requirements.txt
```

如果需要运行测试，还需安装测试依赖：
```cmd
pip install pytest pytest-cov httpx
```

### 2.4 配置环境变量

复制配置模板文件：
```cmd
copy .env.example .env
```

编辑 `.env` 文件，配置以下内容：

```env
# JWT 配置（必填，请生成随机密钥）
JWT_SECRET_KEY=your-secret-key-here

# 允许的跨域来源（开发环境用 *，生产环境指定具体域名）
ALLOWED_ORIGINS=*

# 数据库配置
DATABASE_URL=sqlite

# Redis 配置
REDIS_URL=redis://localhost:6379/0

# 上传配置
UPLOAD_DIR=./uploads
MAX_UPLOAD_SIZE=10485760
MAX_USER_STORAGE=1073741824

# 服务配置
HOST=0.0.0.0
PORT=8000
```

生成 JWT 密钥：
```cmd
python -c "from jose import jwt; import secrets; print(secrets.token_hex(32))"
```

### 2.5 初始化数据库

```cmd
python init_db.py
```

### 2.6 启动后端服务

```cmd
# 方法1：直接运行
python main.py

# 方法2：使用 uvicorn（推荐，支持热重载）
uvicorn main:app --reload --port 8000

# 方法3：使用虚拟环境
D:\xiaozixi\backend\venv\Scripts\python main.py
```

后端启动成功后，访问：
- API 文档: http://localhost:8000/docs
- 健康检查: http://localhost:8000/health

---

## 第三步：前端部署

### 3.1 安装依赖

```cmd
cd D:\xiaozixi\frontend
npm install
```

### 3.2 配置 API 地址（如需要）

编辑 `src/api/index.js`，确认后端 API 地址：

```javascript
const baseURL = 'http://localhost:8000'
```

### 3.3 启动前端开发服务器

```cmd
npm run dev
```

前端启动成功后，访问 http://localhost:5173

### 3.4 生产环境构建

```cmd
npm run build
```

构建产物在 `dist` 目录，可部署到任意静态服务器。

---

## 第四步：一键启动（Windows）

双击运行 `启动小自习室系统.bat` 即可一键启动全部服务：

1. 自动启动 Redis
2. 自动启动后端服务
3. 自动启动前端服务
4. 自动打开浏览器访问

---

## 第五步：测试

### 5.1 运行后端测试

```cmd
cd D:\xiaozixi\backend
pytest tests/ -v
```

### 5.2 查看测试覆盖率

```cmd
pytest tests/ --cov=. --cov-report=html
# 报告生成在 htmlcov 目录
```

---

## 常见问题

### Q1: Redis 连接失败

**症状**: `ConnectionError: Error connecting to redis`

**解决**:
1. 确认 Redis 已启动：`redis-cli.exe ping` 返回 PONG
2. 检查防火墙是否阻止了 6379 端口
3. 确认 .env 中 REDIS_URL 配置正确

### Q2: 前端页面空白

**解决**:
1. 打开浏览器控制台 (F12) 查看错误
2. 确认后端服务已启动在 8000 端口
3. 检查 API 请求是否被阻止（CORS 问题）

### Q3: 端口被占用

**解决**:
```cmd
# 查找占用端口的进程
netstat -ano | findstr :8000
netstat -ano | findstr :5173

# 结束占用进程
taskkill /PID <进程ID> /F
```

### Q4: 数据库锁定

**症状**: `Database is locked`

**解决**:
1. 关闭所有正在访问数据库的连接
2. 删除 `test.db` 或 `xiaozixi.db` 文件后重新初始化

---

## 登录账号

系统默认创建以下账号：

| 角色 | 用户名 | 密码 |
|------|--------|------|
| 管理员 | admin | admin123 |
| 学生 | student | student123 |

---

## 技术栈

### 前端
- Vue 3
- Vue Router
- Pinia
- Axios
- Element Plus

### 后端
- FastAPI
- SQLAlchemy
- Pydantic
- Redis
- JWT

---

## 进一步配置

### 生产环境部署

1. 修改 `.env` 中的 `ALLOWED_ORIGINS` 为具体域名
2. 使用 HTTPS
3. 配置反向代理（Nginx）
4. 使用 PostgreSQL 替代 SQLite

### 日志查看

```cmd
python view_logs.py
```

或直接查看 `run.log` 文件。

---

## 数据导入导出 API

系统提供后台任务处理的数据导入导出功能：

### 知识点导入导出

```cmd
# 导出知识点 (JSON)
GET /knowledge-points/export?stage=primary

# 导出知识点 (CSV下载)
GET /knowledge-points/export?stage=primary&format=csv

# 导入知识点（小数据量 <=50条，同步处理）
POST /knowledge-points/import
Content-Type: application/json
[
  {"stage": "primary", "subject_name": "数学", "title": "加减法", "content": "...", "difficulty": 1}
]

# 导入知识点（大数据量 >50条，后台任务处理）
# 返回 task_id 用于查询进度
{
  "task_id": "xxx-xxx-xxx",
  "status": "processing",
  "mode": "async"
}

# 查询导入任务状态
GET /tasks/{task_id}
# 返回: {"task_id": "...", "status": "completed", "progress": 100, "result": {...}}
```

### 用户导入导出

```cmd
# 导出用户列表
GET /users/export?role=student&format=csv

# 导入用户（小数据量同步，大数据量后台任务）
POST /users/import
[
  {"username": "user1", "password": "pass123", "role": "student", "email": "a@b.com"}
]
```

### 任务状态说明

| status | 说明 |
|--------|------|
| pending | 任务等待中 |
| processing | 任务处理中 |
| completed | 任务完成 |
| failed | 任务失败 |
| not_found | 任务不存在 |

---

## 学习报告 API

### 生成学习报告

```cmd
# 获取周报
GET /study-reports/{user_id}?report_type=weekly

# 获取月报
GET /study-reports/{user_id}?report_type=monthly
```

**返回字段说明：**

| 字段 | 说明 |
|------|------|
| study_time | 学习时间统计 |
| knowledge_mastery | 知识点掌握情况 |
| wrong_questions | 错题统计和薄弱点 |
| review | 复习计划执行情况 |
| activities | 活动统计 |
| suggestions | 复习建议 |
| summary | 报告总结 |

### 获取学习概览

```cmd
# 获取简短的学习概览
GET /study-reports/{user_id}/summary

# 返回:
{
  "total_study_hours": 50.5,
  "mastered_kps": 25,
  "remaining_wrong_questions": 10,
  "completed_reviews": 100
}
```

---

## 智能推荐 API

### 1. 个性化知识点推荐

```cmd
# 获取推荐知识点
GET /recommendations/{user_id}?limit=10

# 可选参数：
# - limit: 返回数量 (1-50)
# - subject_id: 按科目筛选
```

**推荐算法：**
- 标签匹配度 (+30分)
- 科目匹配度 (+25分)
- 难度适配度 (+20分)
- 错题关联度 (+15分)
- 热门程度 (+10分)

**返回示例：**
```json
{
  "total": 50,
  "recommendations": [
    {
      "id": 1,
      "title": "二元一次方程",
      "relevance_score": 65.5,
      "reasons": ["同科目推荐", "标签: 数学", "难度适配"]
    }
  ]
}
```

### 2. 相似知识点推荐

```cmd
# 基于指定知识点推荐相似的
GET /recommendations/{user_id}/similar/{kp_id}?limit=5
```

### 3. 薄弱点推荐

```cmd
# 基于错题分析推荐需要加强的知识点
GET /recommendations/{user_id}/weak-points?limit=10
```

### 4. 待复习推荐

```cmd
# 基于遗忘曲线推荐需要复习的知识点
GET /recommendations/{user_id}/due-review
```

返回今天应该复习的和即将遗忘的知识点。

---

## 生产环境配置

### 1. 环境要求

```cmd
# 安装生产依赖
pip install gunicorn psutil pydantic-settings
```

### 2. 生产环境启动

```cmd
# 方式1：使用生产启动脚本
.\start_production.bat

# 方式2：使用 Gunicorn（推荐）
gunicorn -c gunicorn.conf.py main:app

# 方式3：使用 Uvicorn 多进程
uvicorn main:app --host 0.0.0.0 --port 8000 --workers 4
```

### 3. 生产环境配置

编辑 `.env` 文件：

```env
# 生产模式
PRODUCTION=true

# JWT 密钥（必须修改为强密钥）
JWT_SECRET_KEY=your-256-bit-secret-key-here

# 允许的域名
ALLOWED_ORIGINS=https://your-domain.com,https://www.your-domain.com
```

生成强密钥：
```cmd
python -c "import secrets; print(secrets.token_hex(32))"
```

### 4. 健康检查接口

```cmd
# 基础健康检查
GET /health

# 就绪检查（K8s Ready 探针）
GET /health/ready

# 存活检查（K8s Live 探针）
GET /health/live

# 系统指标
GET /metrics

# 服务器信息
GET /info
```

**健康检查返回示例：**
```json
{
  "status": "healthy",
  "timestamp": "2024-01-01T12:00:00",
  "version": "1.0.0",
  "services": {
    "database": {"status": "healthy"},
    "redis": {"status": "healthy"}
  }
}
```

### 5. Gunicorn 配置

启动时会自动生成 `gunicorn.conf.py` 配置文件：

```python
# 工作进程数 = CPU核心数 * 2 + 1
workers = 4

# 超时时间
timeout = 120

# 最大请求数（防止内存泄漏）
max_requests = 1000
```

### 6. 性能优化建议

1. **使用 Gunicorn + Uvicorn Worker**
   - 比纯 Uvicorn 更稳定
   - 自动处理 worker 进程

2. **启用 Redis 缓存**
   - 生产环境建议启用
   - 大幅提升查询性能

3. **配置 Nginx 反向代理**
   - 静态资源托管
   - SSL 终结
   - 请求限流

4. **使用 PostgreSQL**
   - 生产环境建议用 PostgreSQL 替代 SQLite
   - 支持并发访问

---

## Docker 容器化部署

### 1. 环境要求

- Docker Desktop for Windows/Mac
- Docker Compose

验证安装：
```cmd
docker --version
docker-compose --version
```

### 2. 快速启动

```cmd
# 进入项目目录
cd D:\xiaozixi

# 复制环境配置
copy .env.docker .env

# 启动所有服务
docker-compose up -d

# 查看运行状态
docker-compose ps
```

### 3. 服务地址

| 服务 | 地址 |
|------|------|
| 前端 | http://localhost:5173 |
| 后端 | http://localhost:8000 |
| Redis | localhost:6379 |

### 4. 常用命令

```cmd
# 启动服务
docker-compose up -d

# 停止服务
docker-compose down

# 查看日志
docker-compose logs -f

# 重启某个服务
docker-compose restart backend

# 重新构建镜像
docker-compose build --no-cache
```

### 5. 构建生产镜像

```cmd
# 构建后端镜像
docker build -t xiaozixi-backend .

# 构建前端镜像
docker build -t xiaozixi-frontend ./frontend
```

### 6. Docker 文件说明

| 文件 | 说明 |
|------|------|
| `Dockerfile` | 后端应用镜像 |
| `frontend/Dockerfile` | 前端应用镜像 |
| `frontend/nginx.conf` | Nginx 配置 |
| `docker-compose.yml` | 容器编排配置 |
| `.env.docker` | Docker 环境变量模板 |

---

## 费曼学习与遗忘曲线增强

### 费曼学习统计

```cmd
# 获取费曼学习详细统计
GET /learning/feynman/stats
```

返回：总笔记数、完成数、平均评分、各步骤统计、学习趋势

### 学习热力图

```cmd
# 获取90天学习热力图
GET /learning/feynman/heatmap?days=90
```

### 复习统计

```cmd
# 获取复习统计
GET /learning/review/stats
```

### 复习日历

```cmd
# 获取某月复习日历
GET /learning/review/calendar?year=2024&month=1
```

### 学习成就

```cmd
# 获取成就和进度
GET /learning/achievements
```

**成就类型：**
- 费曼成就：初学者、学而不厌、知识探索者、知识达人
- 复习成就：复习新手、坚持不懈、复习达人、记忆大师
- 连续学习：一周连续、月度学习者、学习标兵
- 错题成就：知错能改、错题清零

### 学习目标

```cmd
# 获取本月学习目标进度
GET /learning/goals
```
