"""
认证模块：处理JWT认证和权限检查
独立模块，避免循环导入
"""

from fastapi import Depends, HTTPException, Security, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from jose import JWTError, jwt
from datetime import datetime, timedelta, timezone
from typing import Optional
import os
import time

# 加载 .env 文件（确保在 auth.py 中也能读到 .env，避免循环导入 database）
try:
    from dotenv import load_dotenv
    _env_path = os.path.join(os.path.dirname(__file__), ".env")
    load_dotenv(dotenv_path=_env_path)
except ImportError:
    _env_path = None

import models
import database
from config import settings

# JWT 配置（持久化：需在 .env 或环境变量中配置，防止重启后Token失效）
_no_key_configured = not settings.JWT_SECRET_KEY and not os.environ.get("JWT_SECRET_KEY")
if _no_key_configured:
    if settings.is_production():
        raise RuntimeError(
            "JWT_SECRET_KEY 未配置！生产环境必须设置 JWT_SECRET_KEY。\n"
            "请在 .env 文件或环境变量中添加: JWT_SECRET_KEY=<your-secret-key>\n"
            "生成方法: python -c \"import secrets; print(secrets.token_hex(32))\""
        )
    # 开发环境：使用固定的开发密钥（避免打印到控制台泄露到日志系统）
    JWT_SECRET_KEY = "dev-xiaozixi-not-for-production-use-only"
    print("[开发模式] JWT_SECRET_KEY 未配置，使用固定开发密钥（请勿用于生产环境）")
else:
    JWT_SECRET_KEY = settings.JWT_SECRET_KEY or os.environ.get("JWT_SECRET_KEY")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_HOURS = 168  # Token 有效期：7天（原来24小时太短，导致频繁过期登不上）
JWT_REFRESH_THRESHOLD_HOURS = 24  # 距离过期不足24小时时，允许自动续期

# ========== 登录失败锁定机制（内存存储，重启后清零） ==========

_login_attempts: dict = {}  # {username: {"count": int, "locked_until": float}}
MAX_LOGIN_ATTEMPTS = 5       # 连续失败阈值
LOGIN_LOCK_DURATION = 300    # 锁定时长：5分钟（秒）


def _cleanup_expired_login_attempts():
    """清理已过期的锁定记录"""
    now = time.time()
    expired = [k for k, v in _login_attempts.items()
               if v.get("locked_until") and v["locked_until"] <= now]
    for k in expired:
        del _login_attempts[k]


def check_login_locked(username: str):
    """
    检查用户是否被锁定。
    如果被锁定，抛出 HTTPException(status_code=429)。
    """
    info = _login_attempts.get(username)
    if info and info.get("locked_until") and info["locked_until"] > time.time():
        remaining = int(info["locked_until"] - time.time())
        raise HTTPException(
            status_code=429,
            detail="登录失败次数过多，请5分钟后再试",
            headers={"Retry-After": str(remaining)}
        )


def record_login_failure(username: str):
    """记录一次登录失败，达到阈值则锁定"""
    if username not in _login_attempts:
        _login_attempts[username] = {"count": 0, "locked_until": 0}
    _login_attempts[username]["count"] += 1
    if _login_attempts[username]["count"] >= MAX_LOGIN_ATTEMPTS:
        _login_attempts[username]["locked_until"] = time.time() + LOGIN_LOCK_DURATION


def clear_login_failures(username: str):
    """登录成功后清除该用户的失败记录"""
    _login_attempts.pop(username, None)


# 启动时清理过期记录
_cleanup_expired_login_attempts()

# ========== JWT / Auth 工具函数 ==========

_http_bearer = HTTPBearer()


def create_access_token(user_id: int, username: str, role: str) -> str:
    """生成 JWT Access Token"""
    expire = datetime.now(timezone.utc) + timedelta(hours=JWT_EXPIRE_HOURS)
    payload = {
        "sub": str(user_id),
        "username": username,
        "role": role,
        "exp": expire,
    }
    return jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Security(_http_bearer),
    db: Session = Depends(database.get_db)
) -> models.User:
    """FastAPI 依赖：从请求头 Authorization: Bearer <token> 中解析并验证 JWT，返回当前用户对象"""
    if credentials is None:
        raise HTTPException(status_code=401, detail="未提供认证 Token")
    token = credentials.credentials
    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
        user_id = int(payload.get("sub", 0))
    except JWTError as e:
        raise HTTPException(status_code=401, detail="Token 无效或已过期，请重新登录")
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user or not getattr(user, "is_active", True):
        raise HTTPException(status_code=401, detail="用户不存在或已被禁用")
    return user


def get_current_user_optional(
    request: Request,
    db: Session = Depends(database.get_db)
) -> Optional[models.User]:
    """FastAPI 依赖：从请求头 Authorization: Bearer <token> 中解析并验证 JWT，返回当前用户对象，无Token时返回None"""
    from fastapi import Request
    
    # 从请求头中获取token
    authorization = request.headers.get("Authorization")
    if not authorization or not authorization.startswith("Bearer "):
        return None
    
    token = authorization.split(" ")[1]
    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
        user_id = int(payload.get("sub", 0))
    except JWTError:
        return None
    
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user or not getattr(user, "is_active", True):
        return None
    
    return user


def require_admin(current_user: models.User = Depends(get_current_user)) -> models.User:
    """FastAPI 依赖：要求当前用户必须是管理员"""
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="权限不足，仅管理员可操作")
    return current_user


def require_teacher_or_admin(current_user: models.User = Depends(get_current_user)) -> models.User:
    """FastAPI 依赖：要求当前用户必须是教师或管理员"""
    if current_user.role not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="需要教师或管理员权限")
    return current_user


def require_role(*roles):
    """要求当前用户拥有指定角色之一，返回 FastAPI 依赖函数"""
    async def checker(current_user: models.User = Depends(get_current_user)):
        if current_user.role not in roles:
            raise HTTPException(status_code=403, detail="权限不足")
        return current_user
    return checker


# 常用角色检查快捷方式
require_parent = require_role("parent")
require_teacher = require_role("teacher")
require_student = require_role("student")


def refresh_token_if_needed(token: str) -> Optional[str]:
    """
    检查 Token 是否即将过期（不足 JWT_REFRESH_THRESHOLD_HOURS 小时），
    若是则签发新 Token，否则返回 None（不需要刷新）。
    
    用于响应拦截器自动续期，提升用户体验。
    """
    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
        exp = payload.get("exp")
        if exp is None:
            return None
        # 计算剩余有效时间（使用 timezone.utc，兼容 Python 3.12+）
        remaining_seconds = exp - datetime.now(timezone.utc).timestamp()
        threshold_seconds = JWT_REFRESH_THRESHOLD_HOURS * 3600
        if remaining_seconds < threshold_seconds:
            # 即将过期，签发新 Token
            user_id = int(payload.get("sub", 0))
            username = payload.get("username", "")
            role = payload.get("role", "student")
            return create_access_token(user_id, username, role)
        return None
    except JWTError:
        return None
