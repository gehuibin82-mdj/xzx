# 小自习室系统 - 前端 Dockerfile
# 构建命令: docker build -t xiaozixi-frontend ./frontend
# 运行命令: docker run -d -p 5173:80 --name xiaozixi-frontend xiaozixi-frontend

FROM node:22-alpine as builder

# 设置工作目录
WORKDIR /app

# 复制依赖文件
COPY frontend/package.json frontend/package-lock.json* ./

# 安装依赖
RUN npm ci --legacy-peer-deps

# 复制源码
COPY frontend/ ./

# 构建生产版本
RUN npm run build

# ========== Nginx 生产镜像 ==========
FROM nginx:alpine

# 复制构建产物
COPY --from=builder /app/dist /usr/share/nginx/html

# 复制 Nginx 配置
COPY frontend/nginx.conf /etc/nginx/conf.d/default.conf

# 暴露端口
EXPOSE 80

# 启动 Nginx
CMD ["nginx", "-g", "daemon off;"]
