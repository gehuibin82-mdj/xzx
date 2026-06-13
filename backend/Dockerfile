# 小紫希自习平台 - 后端 Dockerfile（多阶段构建）
# 构建命令: docker build -t xiaozixi-backend .

# ========== 阶段1: 构建（含 Whisper 等大依赖） ==========
FROM python:3.11-slim AS builder

WORKDIR /build

# 安装系统依赖（编译所需的）
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    gcc \
    git \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# 先复制依赖文件，利用 Docker 层缓存
COPY requirements.txt .

# 安装 Python 依赖到独立目录
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt \
    -i https://pypi.tuna.tsinghua.edu.cn/simple

# ========== 阶段2: 运行 ==========
FROM python:3.11-slim

# 安装运行时系统依赖
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    libmagic1 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# 设置时区
ENV TZ=Asia/Shanghai
RUN ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone

# 创建非 root 用户
RUN groupadd -r appuser && useradd -r -g appuser -d /app -s /sbin/nologin appuser

WORKDIR /app

# 从构建阶段复制 Python 依赖
COPY --from=builder /install /usr/local

# 复制应用代码
COPY . .

# 创建必要目录并设置权限
RUN mkdir -p /app/uploads /app/backups /app/temp_uploads \
    && chown -R appuser:appuser /app

# 切换到非 root 用户
USER appuser

# 暴露端口
EXPOSE 8000

# 健康检查
HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# 使用 gunicorn 启动（生产环境）
CMD ["gunicorn", "main:app", "-c", "gunicorn.conf.py"]
