"""
认证模块：处理JWT认证和权限检查
独立模块，避免循环导入
"""

from fastapi import Depends, HTTPException, Security
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from jose import JWTError, jwt
from datetime import datetime, timedelta
from typing import Optional
import secrets

import models
import database
from config import settings

# JWT 配置
JWT_SECRET_KEY = settings.JWT_SECRET_KEY or secrets.token_urlsafe(32)
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_HOURS = 168  # Token 有效期：7天（原来24小时太短，导致频繁过期登不上）
JWT_REFRESH_THRESHOLD_HOURS = 24  # 距离过期不足24小时时，允许自动续期

_http_bearer = HTTPBearer()


def create_access_token(user_id: int, username: str, role: str) -> str:
    """生成 JWT Access Token"""
    expire = datetime.utcnow() + timedelta(hours=JWT_EXPIRE_HOURS)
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
    except JWTError:
        raise HTTPException(status_code=401, detail="Token 无效或已过期，请重新登录")
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user or not getattr(user, "is_active", True):
        raise HTTPException(status_code=401, detail="用户不存在或已被禁用")
    return user


def require_admin(current_user: models.User = Depends(get_current_user)) -> models.User:
    """FastAPI 依赖：要求当前用户必须是管理员"""
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="权限不足，仅管理员可操作")
    return current_user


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
        # 计算剩余有效时间
        remaining_seconds = exp - datetime.utcnow().timestamp()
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
