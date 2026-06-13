"""
请求日志中间件
自动记录所有API请求的访问日志
"""
import time
import logging
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

from logger import get_logger

access_log = get_logger("xiaozixi.access")


class AccessLogMiddleware(BaseHTTPMiddleware):
    """
    访问日志中间件
    记录每个请求的方法、路径、状态码、耗时
    """
    
    # 排除的路径（不记录日志）
    EXCLUDE_PATHS = ["/docs", "/redoc", "/openapi.json", "/health"]
    
    def __init__(self, app: ASGIApp):
        super().__init__(app)
    
    async def dispatch(self, request: Request, call_next):
        # 排除不需要记录的路径
        if any(request.url.path.startswith(path) for path in self.EXCLUDE_PATHS):
            return await call_next(request)
        
        # 记录请求开始时间
        start_time = time.time()
        
        # 获取用户信息
        user = "anonymous"
        try:
            if hasattr(request.state, 'user') and request.state.user:
                user = getattr(request.state.user, "username", "unknown")
        except Exception:
            pass  # 测试环境可能没有 user 属性
        
        # 处理请求
        try:
            response = await call_next(request)
        except Exception as e:
            # 记录异常
            access_log.exception(
                f"请求异常: {request.method} {request.url.path} "
                f"user={user} error={type(e).__name__}"
            )
            raise
        
        # 计算耗时
        duration_ms = (time.time() - start_time) * 1000
        
        # 记录访问日志
        access_log.info(
            f"{request.method} {request.url.path} "
            f"status={response.status_code} "
            f"duration={duration_ms:.0f}ms "
            f"user={user}"
        )
        
        # 5xx 错误时记录响应体以便排查
        if response.status_code >= 500:
            body = b""
            async for chunk in response.body_iterator:
                body += chunk
            response_body = body.decode("utf-8", errors="replace")[:1000]
            access_log.error(
                f"服务器错误详情: {request.method} {request.url.path} "
                f"status={response.status_code} "
                f"body={response_body}"
            )
            # 重建响应（因为 body_iterator 已被消费）
            from starlette.responses import Response as StarletteResponse
            return StarletteResponse(
                content=body,
                status_code=response.status_code,
                headers=dict(response.headers),
                media_type=response.media_type,
            )
        
        return response


class ErrorLogMiddleware(BaseHTTPMiddleware):
    """
    错误日志中间件
    捕获并记录未处理的异常
    """
    
    def __init__(self, app: ASGIApp):
        super().__init__(app)
        self.error_log = logging.getLogger("xiaozixi.error")
    
    async def dispatch(self, request: Request, call_next):
        try:
            response = await call_next(request)
            
            # 记录 5xx 错误
            if response.status_code >= 500:
                self.error_log.error(
                    f"服务器错误: {request.method} {request.url.path} "
                    f"status={response.status_code}"
                )
            
            return response
        except Exception as e:
            # 记录未捕获的异常
            self.error_log.exception(
                f"未捕获异常: {request.method} {request.url.path} "
                f"error={type(e).__name__}: {str(e)}"
            )
            raise
