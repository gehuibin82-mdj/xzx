# 小自习室系统 - 前端 Dockerfile（多阶段构建）
# 构建命令: docker build -t xiaozixi-frontend .
# 注意：构建时 context 是 frontend/ 目录（docker-compose.yml 中配置）

# ========== 阶段1: 构建 ==========
FROM node:20-alpine AS build

# 设置工作目录
WORKDIR /app

# 先复制依赖文件，利用 Docker 层缓存
COPY package.json package-lock.json* ./

# 安装依赖
RUN npm install --registry https://registry.npmmirror.com

# 复制源代码
COPY . .

# 构建生产包
RUN npm run build

# ========== 阶段2: 运行 ==========
FROM nginx:alpine

# 设置时区
RUN apk add --no-cache tzdata \
    && cp /usr/share/zoneinfo/Asia/Shanghai /etc/localtime \
    && echo "Asia/Shanghai" > /etc/timezone \
    && apk del tzdata

# 删除 nginx 默认配置
RUN rm /etc/nginx/conf.d/default.conf

# 复制自定义 nginx 配置
COPY nginx.conf /etc/nginx/conf.d/default.conf

# 从构建阶段复制产物
COPY --from=build /app/dist /usr/share/nginx/html

# 暴露端口
EXPOSE 80

# 启动 nginx
CMD ["nginx", "-g", "daemon off;"]
