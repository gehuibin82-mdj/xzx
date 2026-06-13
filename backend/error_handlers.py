"""
后端API错误处理标准化模块
提供统一的错误处理和响应格式
"""

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError
import logging
import traceback

logger = logging.getLogger("xiaozixi")

# ========== 自定义异常类 ==========

class BusinessException(HTTPException):
    """业务异常基类"""
    def __init__(self, detail: str, error_code: str = None):
        super().__init__(
            status_code=400,
            detail=detail
        )
        self.error_code = error_code

class AuthException(HTTPException):
    """认证异常"""
    def __init__(self, detail: str = "认证失败"):
        super().__init__(
            status_code=401,
            detail=detail
        )

class PermissionException(HTTPException):
    """权限异常"""
    def __init__(self, detail: str = "权限不足"):
        super().__init__(
            status_code=403,
            detail=detail
        )

class ResourceNotFoundException(HTTPException):
    """资源未找到异常"""
    def __init__(self, detail: str = "资源不存在"):
        super().__init__(
            status_code=404,
            detail=detail
        )

class ValidationException(HTTPException):
    """验证异常"""
    def __init__(self, detail: str = "参数验证失败"):
        super().__init__(
            status_code=422,
            detail=detail
        )

# ========== 错误响应格式 ==========

def create_error_response(
    status_code: int,
    message: str,
    error_code: str = None,
    details: dict = None
) -> dict:
    """
    创建标准化的错误响应
    
    Args:
        status_code: HTTP状态码
        message: 错误消息
        error_code: 业务错误码
        details: 详细错误信息
    
    Returns:
        标准化的错误响应字典
    """
    response = {
        "success": False,
        "error": {
            "code": error_code or str(status_code),
            "message": message
        }
    }
    
    if details:
        response["error"]["details"] = details
    
    return response

# ========== 全局异常处理器 ==========

def register_error_handlers(app):
    """
    注册全局异常处理器
    
    Args:
        app: FastAPI应用实例
    """
    
    # 处理HTTP异常
    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        logger.warning(
            f"HTTP异常: {exc.status_code} - {exc.detail}\n"
            f"路径: {request.url.path}\n"
            f"方法: {request.method}\n"
            f"客户端: {request.client.host}"
        )
        
        return JSONResponse(
            status_code=exc.status_code,
            content=create_error_response(
                status_code=exc.status_code,
                message=exc.detail
            )
        )
    
    # 处理请求验证错误
    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        # 提取验证错误详情
        errors = []
        for error in exc.errors():
            field = ".".join(str(x) for x in error["loc"][1:]) if len(error["loc"]) > 1 else error["loc"][0]
            errors.append({
                "field": field,
                "message": error["msg"],
                "type": error["type"],
                "input": str(error.get("input", ""))[:200]  # 截断输入值
            })
        
        logger.warning(
            f"请求验证失败: {request.url.path}\n"
            f"错误详情: {errors}\n"
            f"请求体: {exc.body}"
        )
        
        # 打印到控制台确保可见
        import sys
        print(f"\n===== 422 VALIDATION ERROR =====", file=sys.stderr)
        print(f"Path: {request.url.path}", file=sys.stderr)
        print(f"Method: {request.method}", file=sys.stderr)
        print(f"Errors: {errors}", file=sys.stderr)
        print(f"Body: {str(exc.body)[:500]}", file=sys.stderr)
        print(f"================================\n", file=sys.stderr)
        
        return JSONResponse(
            status_code=422,
            content=create_error_response(
                status_code=422,
                message="请求参数验证失败",
                details={"errors": errors}
            )
        )
    
    # 处理Pydantic验证错误
    @app.exception_handler(ValidationError)
    async def pydantic_validation_handler(request: Request, exc: ValidationError):
        errors = []
        for error in exc.errors():
            field = ".".join(str(x) for x in error["loc"])
            errors.append({
                "field": field,
                "message": error["msg"],
                "type": error["type"]
            })
        
        logger.warning(f"Pydantic验证失败: {errors}")
        
        return JSONResponse(
            status_code=422,
            content=create_error_response(
                status_code=422,
                message="数据格式验证失败",
                details={"errors": errors}
            )
        )
    
    # 处理SQLAlchemy数据库错误
    @app.exception_handler(SQLAlchemyError)
    async def database_exception_handler(request: Request, exc: SQLAlchemyError):
        logger.error(
            f"数据库错误: {str(exc)}\n"
            f"路径: {request.url.path}\n"
            f"方法: {request.method}\n"
            f"追踪信息:\n{traceback.format_exc()}"
        )
        
        return JSONResponse(
            status_code=500,
            content=create_error_response(
                status_code=500,
                message="数据库操作失败，请稍后重试"
            )
        )
    
    # 处理业务异常
    @app.exception_handler(BusinessException)
    async def business_exception_handler(request: Request, exc: BusinessException):
        logger.info(f"业务异常: {exc.detail}")
        
        return JSONResponse(
            status_code=exc.status_code,
            content=create_error_response(
                status_code=exc.status_code,
                message=exc.detail,
                error_code=exc.error_code
            )
        )
    
    # 处理认证异常
    @app.exception_handler(AuthException)
    async def auth_exception_handler(request: Request, exc: AuthException):
        logger.warning(f"认证异常: {exc.detail} - 客户端: {request.client.host}")
        
        return JSONResponse(
            status_code=401,
            content=create_error_response(
                status_code=401,
                message=exc.detail
            )
        )
    
    # 处理权限异常
    @app.exception_handler(PermissionException)
    async def permission_exception_handler(request: Request, exc: PermissionException):
        logger.warning(
            f"权限异常: {exc.detail}\n"
            f"路径: {request.url.path}\n"
            f"客户端: {request.client.host}"
        )
        
        return JSONResponse(
            status_code=403,
            content=create_error_response(
                status_code=403,
                message=exc.detail
            )
        )
    
    # 处理资源未找到异常
    @app.exception_handler(ResourceNotFoundException)
    async def not_found_exception_handler(request: Request, exc: ResourceNotFoundException):
        logger.info(f"资源未找到: {exc.detail} - {request.url.path}")
        
        return JSONResponse(
            status_code=404,
            content=create_error_response(
                status_code=404,
                message=exc.detail
            )
        )
    
    # 兜底异常处理器
    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception):
        logger.error(
            f"未处理的异常: {str(exc)}\n"
            f"类型: {type(exc).__name__}\n"
            f"路径: {request.url.path}\n"
            f"方法: {request.method}\n"
            f"客户端: {request.client.host}\n"
            f"追踪信息:\n{traceback.format_exc()}"
        )
        
        return JSONResponse(
            status_code=500,
            content=create_error_response(
                status_code=500,
                message="服务器内部错误，请稍后重试"
            )
        )

# ========== 辅助函数 ==========

def log_request_info(request: Request, level: str = "info"):
    """
    记录请求信息
    
    Args:
        request: FastAPI请求对象
        level: 日志级别
    """
    logger_method = getattr(logger, level)
    logger_method(
        f"请求信息:\n"
        f"  路径: {request.url.path}\n"
        f"  方法: {request.method}\n"
        f"  客户端: {request.client.host}\n"
        f"  User-Agent: {request.headers.get('user-agent', 'Unknown')}"
    )

def log_response_info(response, level: str = "info"):
    """
    记录响应信息
    
    Args:
        response: FastAPI响应对象
        level: 日志级别
    """
    logger_method = getattr(logger, level)
    logger_method(
        f"响应信息:\n"
        f"  状态码: {response.status_code}\n"
        f"  内容长度: {len(response.body) if hasattr(response, 'body') else 'Unknown'}"
    )

# ========== 使用示例 ==========

if __name__ == "__main__":
    from fastapi import FastAPI
    
    app = FastAPI()
    
    # 注册错误处理器
    register_error_handlers(app)
    
    # 示例路由
    @app.get("/test-business-error")
    def test_business_error():
        raise BusinessException("业务逻辑错误示例", error_code="BUSINESS_ERROR")
    
    @app.get("/test-auth-error")
    def test_auth_error():
        raise AuthException("需要登录才能访问")
    
    @app.get("/test-permission-error")
    def test_permission_error():
        raise PermissionException("只有管理员可以访问")
    
    @app.get("/test-not-found")
    def test_not_found():
        raise ResourceNotFoundException("用户不存在")
