"""
API 频率限制中间件
基于内存的令牌桶算法实现（适用于单进程，多进程需用Redis）
"""
import time
from collections import defaultdict
from fastapi import Request, HTTPException
from starlette.middleware.base import BaseHTTPMiddleware


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, max_requests: int = 60, window_seconds: int = 60):
        super().__init__(app)
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._requests: dict = defaultdict(list)  # {client_key: [timestamp, ...]}

    def _get_client_key(self, request: Request) -> str:
        # 优先用用户ID（从JWT解析），否则用真实IP
        auth = request.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            try:
                from jose import jwt, JWTError
                from auth import JWT_SECRET_KEY, JWT_ALGORITHM
                payload = jwt.decode(auth.split(" ")[1], JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
                return f"user:{payload.get('sub', 'unknown')}"
            except JWTError:
                pass
        # 优先从代理头获取真实IP（Nginx等反向代理）
        forwarded_for = request.headers.get("X-Forwarded-For", "")
        if forwarded_for:
            real_ip = forwarded_for.split(",")[0].strip()
            return f"ip:{real_ip}"
        real_ip = request.headers.get("X-Real-IP", "")
        if real_ip:
            return f"ip:{real_ip}"
        # 回退到直连IP
        client_host = request.client.host if request.client else "unknown"
        return f"ip:{client_host}"

    async def dispatch(self, request: Request, call_next):
        # 跳过不需要限流的路径（仅限健康检查和文档）
        # 登录接口不限流豁免：auth.py 有独立锁定机制（5次/5分钟），全局限流作为第二层防御
        skip_paths = ["/docs", "/openapi.json", "/health", "/redoc"]
        if any(request.url.path == p for p in skip_paths):
            return await call_next(request)

        client_key = self._get_client_key(request)
        now = time.time()

        # 清理过期记录
        self._requests[client_key] = [
            t for t in self._requests[client_key]
            if now - t < self.window_seconds
        ]

        # 检查频率
        if len(self._requests[client_key]) >= self.max_requests:
            raise HTTPException(status_code=429, detail="请求过于频繁，请稍后再试")

        self._requests[client_key].append(now)
        return await call_next(request)
