# 小自习室 - 安装部署文档

---

## 系统要求

- **操作系统**：Windows 10/11（推荐 Windows 11）
- **Node.js**：v18 及以上
- **Python**：3.10 及以上
- **磁盘空间**：500MB 以上

---

## 一、环境准备

### 1.1 安装 Node.js

下载地址：https://nodejs.org/zh-cn/

验证：
```powershell
node --version   # 应显示 v18+
npm --version
```

### 1.2 安装 Python

下载地址：https://www.python.org/downloads/windows/

安装时勾选 **Add Python to PATH**，验证：
```powershell
python --version   # 应显示 3.10+
pip --version
```

### 1.3 安装 FFmpeg（英语播放器字幕功能）

1. 从 https://www.gyan.dev/ffmpeg/builds/ 下载 `ffmpeg-release-essentials.zip`
2. 解压到 `D:\xiaozixi\ffmpeg`
3. 将 `D:\xiaozixi\ffmpeg\bin` 添加到系统 PATH
4. 验证：
```powershell
ffmpeg -version
```

---

## 二、项目安装

### 2.1 获取代码

```powershell
cd D:\
git clone <仓库地址> xiaozixi
cd xiaozixi
```

### 2.2 安装前端依赖

```powershell
cd d:\xiaozixi\frontend
npm install
```

### 2.3 安装后端依赖

```powershell
cd d:\xiaozixi\backend
pip install -r requirements.txt
```

> 注意：requirements.txt 中包含 `winrt-Windows.Media.Ocr`，仅支持 Windows 系统。

---

## 三、AI 服务配置

### 3.1 配置 API Key

在 `d:\xiaozixi\.env` 中添加：

```env
AI_PROVIDER=deepseek
AI_API_KEY=sk-xxxxxxxxxxxxxxxxxxxxxxxx
AI_MODEL=deepseek-reasoner
```

支持的提供商：
- `deepseek` — DeepSeek（默认，推荐）
- `qwen` — 阿里通义千问
- `hunyuan` — 腾讯混元

### 3.2 配置腾讯云 ASR（英语字幕）

腾讯云控制台开通「语音识别 ASR」，获取 SecretId、SecretKey，在 `.env` 中添加：

```env
TENCENT_SECRET_ID=AKIDxxxxxxxx
TENCENT_SECRET_KEY=xxxxxxxx
```

---

## 四、启动服务

### 4.1 启动后端

```powershell
cd d:\xiaozixi\backend
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

后端启动成功后访问：http://localhost:8000/docs（FastAPI Swagger 文档）

### 4.2 启动前端

```powershell
cd d:\xiaozixi\frontend
npm run dev
```

前端启动后访问：http://localhost:5173

### 4.3 一键启动（Windows）

```powershell
d:\xiaozixi\scripts\start\一键启动全部.bat
```

---

## 五、数据库

使用 SQLite，数据文件位于：

```
d:\xiaozixi\backend\xiaozixi.db
```

首次启动时 FastAPI 会自动创建所有表，无需手动初始化。

### 5.1 数据备份

```powershell
cd d:\xiaozixi\backend
python backup.py
```

备份文件保存在 `d:\xiaozixi\backups/` 目录。

---

## 六、常见问题

### Q: 前端页面空白或 500 错误

检查后端是否正常运行（端口 8000）。重启后端：
```powershell
# 杀掉当前 uvicorn 进程，然后重新启动
taskkill /F /IM python.exe
cd d:\xiaozixi\backend
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

### Q: AI 功能提示未配置

检查 `.env` 中 `AI_API_KEY` 是否正确填写，参考第四章配置。

### Q: 英语播放器字幕生成失败

1. 确认 FFmpeg 已安装并添加到 PATH（新终端生效）
2. 确认腾讯云 SecretId/SecretKey 已配置
3. 检查视频文件格式（支持 mp4/avi/mov）

### Q: Windows 组件存储损坏（无法安装 WSL2/Docker）

不影响本地开发部署，本项目无需 Docker 即可运行。

---

## 七、卸载

停止所有服务后，删除项目目录即可：

```powershell
taskkill /F /IM python.exe
taskkill /F /IM node.exe
Remove-Item -Recurse -Force D:\xiaozixi
```

数据库文件包含所有用户数据，如需保留请提前备份。
