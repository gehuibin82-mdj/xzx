# 小自习室 - 快速上手指南

> 5 分钟启动并运行

---

## 第一步：确认环境

打开 PowerShell，依次运行：

```powershell
python --version     # 需要 Python 3.10+
node --version       # 需要 Node 18+
npm --version
```

> 缺少哪个？ → 官网下载安装：https://nodejs.org/zh-cn/ 和 https://www.python.org/downloads/windows/

---

## 第二步：安装依赖

```powershell
# 前端
cd d:\xiaozixi\frontend
npm install

# 后端
cd d:\xiaozixi\backend
pip install -r requirements.txt
```

---

## 第三步：配置 AI（必须）

打开 `d:\xiaozixi\.env`，填写 AI API Key：

```env
AI_API_KEY=sk-your-key-here
AI_PROVIDER=deepseek
```

> 没有 API Key？访问 https://platform.deepseek.com/ 注册获取。

---

## 第四步：启动

**终端 1 — 后端：**
```powershell
cd d:\xiaozixi\backend
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```
看到 `Application startup complete` 即成功。

**终端 2 — 前端：**
```powershell
cd d:\xiaozixi\frontend
npm run dev
```
看到 `ready in XXXX ms` 即成功。

---

## 第五步：打开浏览器

访问：http://localhost:5173

用以下账号登录：

| 角色 | 账号 | 密码 |
|------|------|------|
| 管理员 | `admin` | `admin123` |
| 教师 | `teacher1` | `teacher123` |
| 学生 | `student1` | `student123` |

---

## 快速测试（5 分钟）

登录学生账号后，按顺序验证：

1. ✅ 打开 **首页仪表盘**，看到学习报告卡片
2. ✅ 进入 **错题本**，点击「添加错题」上传一道题目
3. ✅ 进入 **智能练习**，做一道练习题
4. ✅ 进入 **英语播放器**，上传一个视频文件
5. ✅ 进入 **AI 智能助手**，发送一条问题测试 AI 回复

---

## 停止服务

```powershell
taskkill /F /IM python.exe    # 停止后端
taskkill /F /IM node.exe       # 停止前端
```

---

## 一键启动

双击运行 `d:\xiaozixi\scripts\start\一键启动全部.bat`，自动打开前后端。

---

## 遇到问题？

| 问题 | 解决方法 |
|------|----------|
| 页面空白 | 确认后端运行在 8000 端口 |
| AI 无反应 | 检查 `.env` 中 AI_API_KEY 是否正确 |
| 视频无法播放 | 确认 FFmpeg 已安装并添加到 PATH |
| 端口被占用 | 杀掉占用 8000/5173 端口的进程 |

详细排查见 `docs/INSTALL.md` 第六节「常见问题」。
