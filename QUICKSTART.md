# 🚀 小自习室系统 - 快速启动指南

## 📋 前置条件

### 必需环境
- ✅ Python 3.8+ (建议 3.9+)
- ✅ Node.js 16+ (建议 18+)
- ✅ Redis 服务（项目自带或系统安装）

### 检查环境
```bash
python --version         # 检查 Python 版本
node --version          # 检查 Node.js 版本
redis-server --version  # 检查 Redis 版本（可选）
```

---

## 🎯 启动方法

### 方法一：一键启动（推荐）⭐

**双击运行：** `启动系统.bat`

这个脚本会自动：
1. 启动 Redis 服务
2. 启动后端服务
3. 启动前端服务
4. 自动打开浏览器

**启动后访问：** http://localhost:5173

---

### 方法二：分步启动

如果你需要手动控制每个服务的启动，可以依次运行：

#### 1️⃣ 启动 Redis 服务

**双击运行：** `启动Redis.bat`

或手动启动：
```bash
D:\xiaozixi\redis\redis-server.exe D:\xiaozixi\redis\redis.windows.conf
```

**启动成功标志：**
```
[1234] 18 Mar 2026 08:00:00.000 # Server started
[1234] 18 Mar 2026 08:00:00.000 # Ready to accept connections
```

---

#### 2️⃣ 启动后端服务

**双击运行：** `启动后端.bat`

或手动启动：
```bash
cd D:\xiaozixi\backend
python main.py
```

**启动成功标志：**
```
============================================================

CORS配置 - 允许的域名:
  - http://localhost:5173
  - http://127.0.0.1:5173
============================================================

生产配置已保存到: D:\xiaozixi\backend\gunicorn.conf.py

INFO:     Uvicorn running on http://0.0.0.0:8000
INFO:     Started server process [xxxx]
```

**后端地址：** http://localhost:8001
**API 文档：** http://localhost:8001/docs

---

#### 3️⃣ 启动前端服务

**双击运行：** `启动前端.bat`

或手动启动：
```bash
cd D:\xiaozixi\frontend
npm install  # 首次运行需要安装依赖
npm run dev
```

**启动成功标志：**
```
  VITE v5.x.x  ready in xxx ms

  ➜  Local:   http://localhost:5173/
  ➜  Network: use --host to expose
```

**前端地址：** http://localhost:5173

---

### 4️⃣ 访问系统

打开浏览器，访问: **http://localhost:5173**

#### 默认管理员账号
- 用户名: `admin`
- 密码: `Admin@123`

> ⚠️ **首次登录后请立即修改密码！**

---

## 📁 启动脚本说明

项目提供了4个启动脚本，位于 `D:\xiaozixi\` 目录：

| 脚本文件 | 功能 | 说明 |
|---------|------|------|
| `启动系统.bat` | 一键启动所有服务 | 推荐使用 ⭐ |
| `启动Redis.bat` | 仅启动 Redis 服务 | 需要单独控制 Redis 时使用 |
| `启动后端.bat` | 仅启动后端服务 | 需要单独控制后端时使用 |
| `启动前端.bat` | 仅启动前端服务 | 需要单独控制前端时使用 |

---

## 📝 初始化数据（首次运行）

如果需要导入测试数据，在启动后端后运行以下命令：

```bash
cd D:\xiaozixi\backend

# 1. 创建测试用户
python create_test_users.py

# 2. 导入小学数学知识点
python import_jiajianfa.py
python import_chengfa.py
python import_chufa_hunhe.py

# 3. 导入示例数据
python seed_data.py
```

**导入的数据包括：**
- 测试用户账号
- 小学数学知识点（加减乘除）
- 示例知识点和题目

---

## ⚠️ 常见问题

### ❌ 问题1：Redis 连接失败

**错误信息：**
```
Error 111 connecting to Redis: Connection refused
```

**解决方案：**
1. 确认 Redis 服务已启动
   - 检查任务管理器是否有 `redis-server.exe` 进程
   - 或双击运行 `启动Redis.bat`
2. 检查 Redis 配置文件
   - 位置：`D:\xiaozixi\redis\redis.windows.conf`
   - 确认端口配置（默认 6379）
3. 检查端口是否被占用
   ```bash
   netstat -ano | findstr "6379"
   ```

---

### ❌ 问题2：端口被占用

**错误信息：**
```
Address already in use
```

**解决方案：**

#### 后端端口 8001 被占用

修改 `D:\xiaozixi\backend\.env`:
```
PORT=8002  # 改为其他端口
```

然后同步修改前端配置 `D:\xiaozixi\frontend\src\api\index.js`:
```javascript
baseURL: 'http://localhost:8002'
```

#### 前端端口 5173 被占用

修改 `D:\xiaozixi\frontend\vite.config.js`:
```javascript
export default defineConfig({
  server: {
    port: 5174  // 改为其他端口
  }
})
```

---

### ❌ 问题3：依赖安装失败

#### 后端依赖

**错误信息：**
```
ModuleNotFoundError: No module named 'fastapi'
```

**解决方案：**
```bash
cd D:\xiaozixi\backend
pip install -r requirements.txt
```

如果使用虚拟环境：
```bash
cd D:\xiaozixi\backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

#### 前端依赖

**错误信息：**
```
npm ERR! code ENOENT
```

**解决方案：**
```bash
cd D:\xiaozixi\frontend
npm install
```

如果 `npm install` 很慢，使用国内镜像：
```bash
npm config set registry https://registry.npmmirror.com
npm install
```

---

### ❌ 问题4：启动脚本无反应

**检查项：**
1. 双击 `.bat` 文件后是否弹出新窗口？
2. 查看窗口中的错误信息
3. 确认已安装所需环境

**手动启动排查：**
1. 按 `Win + R`，输入 `cmd` 打开命令行
2. 手动执行启动脚本中的命令
3. 查看详细的错误信息

---

### ❌ 问题5：登录失败

**检查项：**
1. ✅ 后端服务已启动（http://localhost:8001）
2. ✅ 前端服务已启动（http://localhost:5173）
3. ✅ 用户名和密码正确
4. ✅ 浏览器控制台无网络错误

**重置管理员密码：**
```bash
cd D:\xiaozixi\backend
python -c "
import models, database, bcrypt
db = database.get_db()
admin = db.query(models.User).filter(models.User.username == 'admin').first()
if admin:
    admin.password = bcrypt.hashpw('Admin@123'.encode(), bcrypt.gensalt()).decode()
    db.commit()
    print('管理员密码已重置为: Admin@123')
else:
    print('未找到管理员账号')
"
```

---

## 🛠️ 开发模式

### 后端开发模式（自动重载）

```bash
cd D:\xiaozixi\backend
python -m venv venv  # 首次运行创建虚拟环境
venv\Scripts\activate
pip install -r requirements.txt
pip install uvicorn
uvicorn main:app --reload --host 0.0.0.0 --port 8001
```

### 前端开发模式

```bash
cd D:\xiaozixi\frontend
npm install
npm run dev
```

**优点：**
- 代码修改后自动重新编译
- 实时查看修改效果
- 更详细的错误信息

---

## 📚 更多资源

### 系统文档
- **API 文档：** http://localhost:8001/docs
- **快速启动：** `QUICKSTART.md`（本文件）
- **安装说明：** `INSTALL.md`

### 配置文件
- **后端配置：** `D:\xiaozixi\backend\config.py`
- **数据库配置：** `D:\xiaozixi\backend\database.py`
- **缓存配置：** `D:\xiaozixi\backend\cache.py`

### 日志文件
- **后端日志：** `D:\xiaozixi\backend\run.log`
- **查看日志：** 打开文件或使用文本编辑器

---

## 🎯 启动流程图

```
开始
  ↓
检查环境（Python、Node.js、Redis）
  ↓
启动Redis服务
  ↓
启动后端服务
  ↓
启动前端服务
  ↓
打开浏览器
  ↓
登录系统
  ↓
完成！
```

---

## 🔧 高级配置

### 修改端口号

如果默认端口被占用，可以修改：

1. **后端端口**：修改 `backend/.env` 中的 `PORT`
2. **前端端口**：修改 `frontend/vite.config.js` 中的 `server.port`
3. **Redis端口**：修改 `redis/redis.windows.conf` 中的 `port`

### 修改数据库

默认使用 SQLite，如需切换到 MySQL 或 PostgreSQL：

1. 修改 `backend/.env` 中的 `DATABASE_URL` 配置
2. 安装对应的数据库驱动
3. 重启后端服务

### 配置CORS

如果需要允许其他域名访问，修改 `backend/.env`:

```
ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173,https://your-domain.com
```

---

## 🆘 获取帮助

遇到问题时，请按以下步骤排查：

1. **检查服务状态**
   - Redis 是否运行？
   - 后端是否运行？
   - 前端是否运行？

2. **查看日志**
   - 后端启动窗口的错误信息
   - 浏览器控制台（F12）的错误
   - 后端日志文件：`backend/run.log`

3. **检查环境**
   - Python 版本是否 >= 3.8
   - Node.js 版本是否 >= 16
   - Redis 是否正常连接

4. **常见问题**
   - 参考上面的"常见问题"章节

---

## 📊 系统架构

```
┌─────────────┐
│   浏览器     │
└──────┬──────┘
       │ HTTP
       ↓
┌─────────────┐
│  前端服务    │  http://localhost:5173
│  (Vite)     │
└──────┬──────┘
       │ API
       ↓
┌─────────────┐
│  后端服务    │  http://localhost:8001
│  (FastAPI)  │
└──────┬──────┘
       │
       ├─────→ Redis (缓存)
       │
       └─────→ SQLite (数据库)
```

---

## ✅ 启动检查清单

启动系统前，请确认：

- [ ] 已安装 Python 3.8+
- [ ] 已安装 Node.js 16+
- [ ] Redis 服务已启动
- [ ] 后端服务已启动
- [ ] 前端服务已启动
- [ ] 浏览器可以访问 http://localhost:5173
- [ ] 可以使用 admin/Admin@123 登录

---

## 🎉 开始使用

**祝你使用愉快！**

如有问题，请参考本文档的"常见问题"章节或查看日志文件。

---

**版本：** 1.0.0  
**更新日期：** 2026-03-18
