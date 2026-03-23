# 小自习室系统 - 后端 Dockerfile
# 构建命令: docker build -t xiaozixi-backend .
# 运行命令: docker run -d -p 8000:8000 --name xiaozixi-backend xiaozixi-backend

FROM python:3.11-slim

# 设置环境变量
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PRODUCTION=false

# 设置工作目录
WORKDIR /app

# ========== 安装系统依赖 ==========
RUN apt-get update && apt-get install -y \
    gcc \
    curl \
    && rm -rf /var/lib/apt/lists/*

# ========== 复制依赖文件 ==========
COPY backend/requirements.txt /app/requirements.txt

# 安装 Python 依赖
RUN pip install --no-cache-dir -r requirements.txt

# ========== 复制应用代码 ==========
COPY backend/ /app/

# ========== 创建必要目录 ==========
RUN mkdir -p /app/uploads /app/logs && chmod 755 /app

# ========== 暴露端口 ==========
EXPOSE 8000

# ========== 启动命令 ==========
# 开发模式（单进程 + 热重载）
# CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]

# 生产模式（多进程，更稳定）
CMD ["gunicorn", "main:app", "-w", "4", "-k", "uvicorn.workers.UvicornWorker", "-b", "0.0.0.0:8000", "--timeout", "120"]
