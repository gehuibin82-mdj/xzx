from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Security, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func, case
from datetime import datetime, timedelta, date
from typing import List, Optional
from pydantic import BaseModel
import os
import uuid
import shutil
import bcrypt
import secrets
import re
import json
import time
import random
import string
from pathlib import Path

import models
import database
import cache
from cache import cache_response, invalidate_by_prefix
from config import settings
from logger import setup_logging, get_logger, log_login
from middleware import AccessLogMiddleware
from constants import STAGE_LABELS, STAGE_SUBJECTS, EBBINGHAUS_INTERVAL_DAYS  # 统一常量

import tasks  # 后台任务模块
import auth  # 认证模块（含登录失败锁定机制）
from audit import log_audit, ACTIONS, router as audit_router
import ai_api  # AI辅助模块
import asr_service  # ASR字幕生成模块
import wordbook_service  # 生词本模块
import wrong_questions_api  # 错题管理模块
import wrong_question_report  # 错题本学习报告API
import ai_analyzer  # AI学习分析模块
import review_api  # 艾宾浩斯遗忘曲线复习API
import english_api  # 英语复读评分API
import player_api  # 本地英语播放器公开API（无需登录）
from review_utils import create_review_schedule
from achievement_api import trigger_achievement_check

# ========== 学习活动记录 ==========

def record_user_activity(db: Session, user_id: int, activity_type: str, duration_minutes: int = 0):
    """
    记录用户学习活动（打卡 + 累计学习时长）。

    - 创建 UserActivity 记录（用于打卡/活跃度统计）
    - 创建/更新当日 StudyLog（用于累计学习时长）
    - 更新 User.total_study_minutes（用于角色等级系统）
    """
    now = datetime.now()

    # 1. 创建 UserActivity（打卡记录）
    activity = models.UserActivity(
        user_id=user_id,
        activity_type=activity_type,
        activity_date=now
    )
    db.add(activity)

    # 2. 创建或更新当日 StudyLog（累计学习时长）
    if duration_minutes > 0:
        today = now.strftime("%Y-%m-%d")
        study_log = db.query(models.StudyLog).filter(
            models.StudyLog.user_id == user_id,
            models.StudyLog.study_date.like(f"{today}%")
        ).first()
        if study_log:
            study_log.duration_minutes += duration_minutes
            study_log.content = (study_log.content or "") + f"; {activity_type}"
        else:
            study_log = models.StudyLog(
                user_id=user_id,
                study_date=now,
                duration_minutes=duration_minutes,
                content=activity_type
            )
            db.add(study_log)

        # 3. 更新 User.total_study_minutes
        user = db.query(models.User).filter(models.User.id == user_id).first()
        if user:
            user.total_study_minutes = (user.total_study_minutes or 0) + duration_minutes

# ========== 密码工具函数 ==========

def validate_password_strength(password: str) -> tuple[bool, str]:
    """
    验证密码强度
    返回: (是否有效, 提示信息)
    要求: 8位以上、大小写字母、数字、特殊字符
    """
    if len(password) < 8:
        return False, "密码长度至少8位"
    
    if not re.search(r'[a-z]', password):
        return False, "密码必须包含小写字母"
    
    if not re.search(r'[A-Z]', password):
        return False, "密码必须包含大写字母"
    
    if not re.search(r'\d', password):
        return False, "密码必须包含数字"
    
    if not re.search(r'[@$!%*?&]', password):
        return False, "密码必须包含特殊字符 (@$!%*?&)"
    
    return True, "密码强度符合要求"

def hash_password(plain_password: str) -> str:
    """将明文密码哈希后返回字符串"""
    return bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

def verify_password(plain_password: str, hashed_password: str) -> tuple:
    """
    验证明文密码是否与哈希值匹配。

    返回: (is_valid: bool, needs_reset: bool)
    - is_valid: 密码是否匹配
    - needs_reset: 是否使用了旧明文密码（需要强制重置）
    """
    if hashed_password.startswith("$2b$") or hashed_password.startswith("$2a$"):
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8")), False
    # 旧明文密码兼容：检测到明文匹配时，标记需要强制重置密码
    if plain_password == hashed_password:
        import logging
        logging.getLogger(__name__).critical(
            f"严重安全警告：检测到明文密码！系统将在本次登录后强制要求修改密码。"
        )
        return True, True  # 密码正确，但需要强制重置
    return False, False



# ========== JWT 配置 ==========
# 统一使用 auth 模块的 JWT 配置，避免密钥不一致问题
from auth import JWT_SECRET_KEY, JWT_ALGORITHM, JWT_EXPIRE_HOURS, create_access_token

# 学段中文映射（已迁移到 constants.py，此处保留别名以兼容旧代码引用）
# _STAGE_LABELS 已移除，请使用 constants.STAGE_LABELS

# 创建数据库表
models.Base.metadata.create_all(bind=database.engine)

# 图片上传目录（从配置读取）
UPLOAD_DIR = settings.UPLOAD_DIR

app = FastAPI(
    title="小紫希自习平台 API",
    description="""
## 小紫希自习平台 — 后端 API 文档

> 中小学生在线学习平台 · FastAPI + SQLite + Redis
> 版本 1.0.0 · 更新时间：2026-03-27

### 📋 功能模块

| 模块 | 路径前缀 | 说明 | 权限 |
|------|---------|------|------|
| 用户认证 | /users/login | 登录、密码修改、Token续期 | 公开/登录 |
| 用户管理 | /users/ | 用户CRUD（管理员） | 管理员 |
| 科目管理 | /subjects/ | 科目CRUD、按阶段筛选 | 公开读/管理员写 |
| 知识点 | /knowledge-points/ | 知识点CRUD、搜索、导入导出 | 登录读/管理员写 |
| 费曼笔记 | /feynman-records/ | 四步学习法笔记管理 | 登录 |
| 复习计划 | /review-schedules/ | 艾宾浩斯遗忘曲线复习 | 登录 |
| 错题本 | /wrong-questions/ | 错题管理、掌握标记、重做 | 登录 |
| 课程表 | /schedule/ | 学生课程表管理 | 登录 |
| 题库管理 | /questions/ | 管理端题目CRUD、批量导入 | 管理员 |
| 作业系统 | /homeworks/ | 作业管理、自动批改 | 登录 |
| 智能推荐 | /recommendations/ | 薄弱知识点推荐 | 登录 |
| 管理看板 | /admin/stats/ | DAU/活跃度/知识点覆盖率 | 管理员 |
| 家长端 | /parent/ | 亲子绑定、提醒设置 | 家长 |
| 教师端 | /teacher/ | 班级管理、学习任务布置 | 教师 |
| 审计日志 | /audit/ | 管理员操作记录 | 管理员 |
| 文件上传 | /upload/ | 图片上传、存储配额 | 登录 |
| 数据备份 | /backup/ | 数据库备份/恢复 | 管理员 |

### 🔐 认证方式
- **JWT Bearer Token**：登录 `POST /users/login` 后获取 Token
- 请求头携带：`Authorization: Bearer <token>`
- Token 有效期 **7 天**，过期前 24 小时前端自动续期
- 续期接口：`POST /users/refresh-token`
- **管理员接口**需要 `role=admin` 权限
- **家长接口**需要 `role=parent` 权限
- **教师接口**需要 `role=teacher` 权限

### ⚠️ 限流规则
- 全局：每用户/IP 每分钟 **120 次**请求
- 登录接口：连续失败 **5 次**后锁定 **5 分钟**
- 密码要求：8位以上、大小写字母、数字、特殊字符

### 📊 用户角色
| 角色 | 说明 | 权限范围 |
|------|------|---------|
| student | 学生（默认） | 学习、练习、社区 |
| admin | 管理员 | 全部功能 + 用户管理 + 数据备份 |
| parent | 家长 | 绑定孩子账号、查看学习数据 |
| teacher | 教师 | 班级管理、布置学习任务 |

### 🗄️ 数据概览
- **知识点**：2000+ 条（覆盖小学/初中/高中多科目）
- **题库**：340+ 道（单选/多选/判断/填空）
- **数据库表**：17 张
- **API 路由**：80+ 个端点
    """,
    version="1.0.0",
    contact={"name": "小紫希自习平台", "description": "中小学生在线学习平台"},
    # 生产环境禁用 API 文档，防止接口暴露
    docs_url=None if settings.is_production() else "/docs",
    redoc_url=None if settings.is_production() else "/redoc",
    openapi_url=None if settings.is_production() else "/openapi.json",
)

# ========== 初始化日志系统 ==========
# 配置日志（在应用启动时调用）
setup_logging(settings.LOG_FILE)
logger = get_logger("xiaozixi")
logger.info("=" * 50)
logger.info("小自习室系统启动")
logger.info(f"日志文件: {settings.LOG_FILE}")
logger.info("=" * 50)

# ========== 注册访问日志中间件 ==========
app.add_middleware(AccessLogMiddleware)

# ========== API 频率限制中间件 ==========
from rate_limit import RateLimitMiddleware
app.add_middleware(RateLimitMiddleware, max_requests=120, window_seconds=60)

# ========== 注册错误处理器 ==========
import error_handlers
from error_handlers import register_error_handlers

# 注册全局错误处理器
register_error_handlers(app)

# 静态文件服务（上传的图片）
app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")

# ========== CORS 跨域配置 ==========
# 从 settings 读取允许的前端域名（逗号分隔）
# 示例：ALLOWED_ORIGINS=http://localhost:5173,https://your-domain.com
# 支持通配符：*.example.com 匹配所有子域名
# 未配置时默认仅允许本地开发地址（不再全开放 *）
if settings.ALLOWED_ORIGINS:
    raw_origins = list({o.strip() for o in settings.ALLOWED_ORIGINS.split(",") if o.strip()})
else:
    # 开发环境默认值：Vite 常用端口（使用 set 去重）
    raw_origins = list({
        "http://localhost:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5174",
        "https://localhost:5173",
        "https://localhost:5174",
        "https://127.0.0.1:5173",
        "https://127.0.0.1:5174",
    })

# 强制添加当前前端地址（解决CORS问题），使用 set 去重避免重复
additional_origins = {"http://localhost:5173", "http://127.0.0.1:5173", "https://localhost:5173", "https://127.0.0.1:5173"}
raw_origins = list(set(raw_origins) | additional_origins)

# 分离精确匹配和通配符模式（CORSMiddleware 不支持通配符列表）
EXACT_ORIGINS = [o for o in raw_origins if not o.startswith("*")]
WILDCARD_ORIGINS = [o for o in raw_origins if o.startswith("*.")]

# 将 *.example.com 转为正则 https?://.*\.example\.com
import re as _re
_wildcard_parts = []
for wc in WILDCARD_ORIGINS:
    # *.example.com → https?://.*\.example\.com
    domain = wc[2:]  # 去掉 "*."
    domain = _re.escape(domain)  # 转义特殊字符
    _wildcard_parts.append(fr"https?://.*\.{domain}")
allow_origin_regex = "|".join(_wildcard_parts) if _wildcard_parts else None

# 打印CORS配置到日志（避免 \n + f-string 组合触发 Windows multiprocessing OSError）
sep = "=" * 60
print(f"CORS配置 - 允许的域名:")
for origin in EXACT_ORIGINS:
    print(f"  - {origin}")
for wc in WILDCARD_ORIGINS:
    print(f"  - {wc} (通配符)")
if allow_origin_regex:
    print(f"  正则: {allow_origin_regex}")
print(sep)

app.add_middleware(
    CORSMiddleware,
    allow_origins=EXACT_ORIGINS,
    allow_origin_regex=allow_origin_regex,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

# ========== 安全响应头中间件 ==========
from starlette.middleware.base import BaseHTTPMiddleware as _BaseMW

class SecurityHeadersMiddleware(_BaseMW):
    """添加安全响应头，防止点击劫持、MIME 嗅探等攻击"""
    async def dispatch(self, request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        # 生产环境启用 HSTS
        if settings.is_production():
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response

app.add_middleware(SecurityHeadersMiddleware)

# ========== 注册路由模块 ==========
# import ai_recommendations  # DeepSeek AI智能推荐 - 已删除
import word_api            # 英语单词查询 + 腾讯云ASR
import schedule_api
import quiz_api
import question_api
import admin_stats_api
# import parent_api  # 家长端功能已删除
import teacher_api
import homework_api
import daily_tasks_api
import learning_assistant_api
import ocr_api
app.include_router(schedule_api.router)
app.include_router(quiz_api.router)
app.include_router(question_api.router)
app.include_router(admin_stats_api.router)
# app.include_router(parent_api.router)  # 家长端功能已删除
app.include_router(teacher_api.router)
app.include_router(homework_api.router)
app.include_router(audit_router)
app.include_router(daily_tasks_api.router)
app.include_router(learning_assistant_api.router)
app.include_router(ocr_api.router)
app.include_router(ai_api.router)
# app.include_router(ai_recommendations.router)  # DeepSeek AI智能推荐路由 - 已删除，首页已有相同功能
app.include_router(word_api.router)             # 英语单词查询 + 腾讯云ASR
app.include_router(asr_service.router)          # ASR字幕生成 + 缓存查询
app.include_router(wordbook_service.router)      # 生词本CRUD
app.include_router(wrong_questions_api.router)
app.include_router(wrong_question_report.router)
app.include_router(ai_analyzer.router)
app.include_router(review_api.router)  # 艾宾浩斯遗忘曲线复习
app.include_router(english_api.router)  # 英语复读评分
app.include_router(player_api.router)  # 本地英语播放器（无需登录）

# ========== 健康检查端点（Docker / 负载均衡使用）==========

@app.get("/health")
def health_check():
    """健康检查端点（Docker健康检查和负载均衡使用）"""
    return {"status": "ok", "version": "1.0.0"}

# ========== Pydantic 模型 ==========

class UserCreate(BaseModel):
    username: str
    password: str
    real_name: Optional[str] = ""
    role: Optional[str] = "student"

class LoginRequest(BaseModel):
    username: str
    password: str

class RegisterRequest(BaseModel):
    username: str
    password: str
    email: Optional[str] = ""
    real_name: Optional[str] = ""

class TranslationModeRequest(BaseModel):
    translation_mode: str

class SubjectCreate(BaseModel):
    name: str
    stage: Optional[str] = "primary"    # primary / middle / high，修复：原来缺少此字段
    description: Optional[str] = ""

class KPCreate(BaseModel):
    subject_id: int
    title: str
    content: str
    difficulty: Optional[int] = 3
    tags: Optional[str] = ""
    grade: Optional[str] = ""
    semester: Optional[str] = ""
    file_url: Optional[str] = ""
    file_name: Optional[str] = ""
    file_type: Optional[str] = ""
    file_size: Optional[int] = 0
    description: Optional[str] = ""

class KPUpdate(BaseModel):
    subject_id: Optional[int] = None
    title: Optional[str] = None
    content: Optional[str] = None
    difficulty: Optional[int] = None
    tags: Optional[str] = None
    sort_order: Optional[int] = None
    grade: Optional[str] = None
    semester: Optional[str] = None
    file_url: Optional[str] = None
    file_name: Optional[str] = None
    file_type: Optional[str] = None
    file_size: Optional[int] = None
    description: Optional[str] = None

class KPSortItem(BaseModel):
    id: int
    sort_order: int

class KPSortRequest(BaseModel):
    items: List[KPSortItem]

class KPImportItem(BaseModel):
    stage: str          # primary / middle / high
    subject_name: str
    title: str
    content: str
    difficulty: Optional[int] = 3
    tags: Optional[str] = ""

class MaterialCreate(BaseModel):
    title: str
    subject_id: int
    description: Optional[str] = ""
    tags: Optional[str] = ""
    grade: Optional[str] = ""
    semester: Optional[str] = ""
    file_url: Optional[str] = ""
    file_name: Optional[str] = ""
    file_type: Optional[str] = ""
    file_size: Optional[int] = 0
    cover_url: Optional[str] = ""

class MaterialUpdate(BaseModel):
    title: Optional[str] = None
    subject_id: Optional[int] = None
    description: Optional[str] = None
    tags: Optional[str] = None
    grade: Optional[str] = None
    semester: Optional[str] = None
    file_url: Optional[str] = None
    file_name: Optional[str] = None
    file_type: Optional[str] = None
    file_size: Optional[int] = None
    cover_url: Optional[str] = None

class FeynmanCreate(BaseModel):
    # user_id 由后端从 JWT Token 自动提取
    knowledge_point_id: int
    step: Optional[int] = 1
    explanation: Optional[str] = ""
    weak_points: Optional[str] = ""

class FeynmanUpdate(BaseModel):
    step: Optional[int] = None
    explanation: Optional[str] = None
    weak_points: Optional[str] = None
    self_score: Optional[int] = None   # 1-10 自评分

# ========== 用户管理 ==========

@app.post("/users/login")
def login(req: LoginRequest, db: Session = Depends(database.get_db)):
    logger.info(f"用户尝试登录: {req.username}")
    
    # 检查是否被锁定（auth.py 中统一实现）
    auth.check_login_locked(req.username)
    
    user = db.query(models.User).filter(
        models.User.username == req.username
    ).first()
    if not user:
        auth.record_login_failure(req.username)
        logger.warning(f"登录失败 - 用户不存在: {req.username}")
        raise HTTPException(status_code=401, detail="用户名或密码错误")

    pwd_valid, needs_reset = verify_password(req.password, user.password)
    if not pwd_valid:
        auth.record_login_failure(req.username)
        attempts = auth._login_attempts.get(req.username, {}).get("count", 0)
        logger.warning(f"登录失败 - 用户名或密码错误: {req.username}（已失败{attempts}次）")
        raise HTTPException(status_code=401, detail="用户名或密码错误")

    user_status = getattr(user, 'status', 'active')
    if user_status == "pending":
        raise HTTPException(status_code=403, detail="账号待激活，请等待管理员审核")
    if user_status == "disabled":
        raise HTTPException(status_code=403, detail="账号已被禁用，请联系管理员")
    
    # 登录成功，清除失败计数
    auth.clear_login_failures(req.username)
    
    # 登录成功日志
    log_login(req.username, success=True)
    # 安全加固：明文密码用户自动升级为 bcrypt 哈希
    if needs_reset:
        user.password = hash_password(req.password)
        db.commit()
        logger.warning(f"用户 {req.username} 的明文密码已自动升级为 bcrypt 哈希")
    # 签发 JWT Token（取代原来的伪 token_{id}_{username} 格式）
    token = create_access_token(user.id, user.username, user.role)

    return {
        "token": token,
        "user": {
            "id": user.id,
            "username": user.username,
            "real_name": getattr(user, 'real_name', user.username),
            "role": user.role,
            "is_active": getattr(user, 'is_active', True),
            "status": getattr(user, 'status', 'active'),
            "translation_mode": getattr(user, 'translation_mode', 'cloud')
        }
    }

@app.get("/users/")
@cache_response(timeout=300, key_prefix="users")
def get_users(
    db: Session = Depends(database.get_db),
    _: models.User = Depends(auth.require_admin)
):
    users = db.query(models.User).all()
    return [{
        "id": u.id,
        "username": u.username,
        "real_name": getattr(u, 'real_name', u.username),
        "role": u.role,
        "is_active": getattr(u, 'is_active', True),
        "status": getattr(u, 'status', 'active'),
        "email": getattr(u, 'email', ''),
        "created_at": str(u.created_at) if u.created_at else ''
    } for u in users]

@app.post("/users/")
def create_user(
    req: UserCreate,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.require_admin)
):
    logger.info(f"管理员 {current_user.username} 尝试创建用户: {req.username}")
    
    existing = db.query(models.User).filter(models.User.username == req.username).first()
    if existing:
        logger.warning(f"创建用户失败 - 用户名已存在: {req.username}")
        raise HTTPException(status_code=400, detail="用户名已存在")
    
    # 验证密码强度
    is_valid, message = validate_password_strength(req.password)
    if not is_valid:
        raise HTTPException(status_code=400, detail=f"密码不符合要求: {message}")
    
    user = models.User(
        username=req.username,
        password=hash_password(req.password),  # 存储 bcrypt 哈希，而非明文
        role=req.role
    )
    # 尝试设置 real_name（如果模型支持）
    if hasattr(user, 'real_name'):
        user.real_name = req.real_name
    db.add(user)
    db.commit()
    db.refresh(user)
    
    # 清除用户列表缓存
    invalidate_by_prefix("users")
    
    # 审计日志
    log_audit(db, current_user.id, current_user.username, ACTIONS["USER_CREATE"], "user", user.id, f"创建用户: {user.username} (角色: {user.role})")
    
    logger.info(f"创建用户成功: {user.username} (ID: {user.id}, 角色: {user.role})")
    
    return {"id": user.id, "username": user.username, "role": user.role}

@app.delete("/users/{user_id}")
def delete_user(
    user_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.require_admin)
):
    logger.info(f"管理员 {current_user.username} 尝试停用用户 ID: {user_id}")
    
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        logger.warning(f"停用用户失败 - 用户不存在: ID {user_id}")
        raise HTTPException(status_code=404, detail="用户不存在")
    # 防止管理员删除自己
    if user.id == current_user.id:
        logger.warning(f"停用用户失败 - 管理员不能停用自己: {current_user.username}")
        raise HTTPException(status_code=400, detail="不能删除自己的账号")
    # 防止删除最后一个管理员，确保系统始终可登录
    if user.role == "admin":
        admin_count = db.query(models.User).filter(
            models.User.role == "admin",
            models.User.is_active == True
        ).count()
        if admin_count <= 1:
            logger.warning(f"停用用户失败 - 至少需要保留一个管理员")
            raise HTTPException(status_code=400, detail="系统至少需要保留一个管理员账号")
    # 软删除：停用账号而非物理删除，保留历史学习数据
    user.is_active = False
    db.commit()
    
    # 清除用户列表缓存
    invalidate_by_prefix("users")
    
    # 审计日志
    log_audit(db, current_user.id, current_user.username, ACTIONS["USER_DELETE"], "user", user.id, f"停用用户: {user.username}")
    
    return {"message": "账号已停用"}

@app.post("/users/{user_id}/enable")
def enable_user(
    user_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.require_admin)
):
    """重新启用已停用的账号（仅管理员）"""
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    if user.is_active:
        raise HTTPException(status_code=400, detail="该账号当前已是启用状态")
    user.is_active = True
    db.commit()
    
    # 清除用户列表缓存
    invalidate_by_prefix("users")
    
    # 审计日志
    log_audit(db, current_user.id, current_user.username, ACTIONS["USER_ENABLE"], "user", user.id, f"启用用户: {user.username}")
    
    return {"message": "账号已重新启用"}

@app.post("/users/register")
def register_user(req: RegisterRequest, db: Session = Depends(database.get_db)):
    logger.info(f"新用户注册: {req.username}")
    existing = db.query(models.User).filter(models.User.username == req.username).first()
    if existing:
        raise HTTPException(status_code=400, detail="用户名已存在")
    if len(req.username) < 3:
        raise HTTPException(status_code=400, detail="用户名至少3个字符")
    is_valid, message = validate_password_strength(req.password)
    if not is_valid:
        raise HTTPException(status_code=400, detail=f"密码不符合要求: {message}")
    if req.email:
        email_existing = db.query(models.User).filter(models.User.email == req.email).first()
        if email_existing:
            raise HTTPException(status_code=400, detail="该邮箱已被注册")
    user = models.User(
        username=req.username,
        password=hash_password(req.password),
        role="student",
        status="pending",
        email=req.email or "",
        real_name=req.real_name or ""
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    invalidate_by_prefix("users")
    logger.info(f"用户注册成功(待激活): {user.username} (ID: {user.id})")
    return {"id": user.id, "username": user.username, "status": "pending", "message": "注册成功，请等待管理员激活账号"}

@app.post("/users/{user_id}/activate")
def activate_user(
    user_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.require_admin)
):
    logger.info(f"管理员 {current_user.username} 激活用户 ID: {user_id}")
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    user_status = getattr(user, 'status', 'active')
    if user_status == "active":
        raise HTTPException(status_code=400, detail="该账号已是激活状态")
    user.status = "active"
    user.is_active = True
    db.commit()
    invalidate_by_prefix("users")
    log_audit(db, current_user.id, current_user.username, ACTIONS.get("USER_ENABLE", "USER_ACTIVATE"), "user", user.id, f"激活用户: {user.username}")
    return {"message": "账号已激活"}

@app.post("/users/{user_id}/disable")
def disable_user(
    user_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.require_admin)
):
    logger.info(f"管理员 {current_user.username} 禁用用户 ID: {user_id}")
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    if user.id == current_user.id:
        raise HTTPException(status_code=400, detail="不能禁用自己的账号")
    user_status = getattr(user, 'status', 'active')
    if user_status == "disabled":
        raise HTTPException(status_code=400, detail="该账号已是禁用状态")
    user.status = "disabled"
    user.is_active = False
    db.commit()
    invalidate_by_prefix("users")
    log_audit(db, current_user.id, current_user.username, ACTIONS.get("USER_DELETE", "USER_DISABLE"), "user", user.id, f"禁用用户: {user.username}")
    return {"message": "账号已禁用"}

@app.get("/users/pending")
def get_pending_users(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.require_admin)
):
    pending = db.query(models.User).filter(models.User.status == "pending").all()
    return [{
        "id": u.id,
        "username": u.username,
        "real_name": getattr(u, 'real_name', u.username),
        "email": getattr(u, 'email', ''),
        "created_at": str(u.created_at) if u.created_at else ''
    } for u in pending]

@app.get("/users/translation-mode")
def get_translation_mode(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    mode = getattr(current_user, 'translation_mode', 'cloud')
    return {"translation_mode": mode}

@app.put("/users/translation-mode")
def set_translation_mode(
    req: TranslationModeRequest,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    if req.translation_mode not in ("local", "cloud"):
        raise HTTPException(status_code=400, detail="翻译模式只能是 local 或 cloud")
    current_user.translation_mode = req.translation_mode
    db.commit()
    return {"translation_mode": current_user.translation_mode}

class ChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str

@app.post("/users/change-password")
def change_password(
    req: ChangePasswordRequest,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """用户修改自己的密码"""
    # 验证旧密码
    if not verify_password(req.old_password, current_user.password):
        raise HTTPException(status_code=400, detail="当前密码错误")
    
    # 验证新密码强度
    is_valid, message = validate_password_strength(req.new_password)
    if not is_valid:
        raise HTTPException(status_code=400, detail=f"新密码不符合要求: {message}")
    
    # 检查新密码是否与旧密码相同（使用 bcrypt 验证，而非明文比较）
    if verify_password(req.new_password, current_user.password):
        raise HTTPException(status_code=400, detail="新密码不能与当前密码相同")
    
    # 更新密码
    current_user.password = hash_password(req.new_password)
    db.commit()
    
    return {"message": "密码修改成功"}


class ResetPasswordRequest(BaseModel):
    new_password: str

@app.post("/admin/users/{user_id}/reset-password")
def admin_reset_password(
    user_id: int,
    req: ResetPasswordRequest,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """管理员重置用户密码"""
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="仅管理员可重置密码")
    
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")

    # 验证新密码强度（与管理员/用户创建密码标准一致）
    is_valid, message = validate_password_strength(req.new_password)
    if not is_valid:
        raise HTTPException(status_code=400, detail=f"密码不符合要求: {message}")
    
    user.password = hash_password(req.new_password)
    db.commit()
    
    return {"message": f"用户 {user.username} 的密码已重置"}


# ========== 管理员：学生费曼学习历史 ==========
@app.get("/admin/stats/student/{user_id}/redo-history")
def get_student_redo_history(
    user_id: int,
    limit: int = 20,
    offset: int = 0,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """管理员查看学生的费曼学习记录"""
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="仅管理员可访问")
    
    # 查询该用户的费曼学习记录（按创建时间倒序）
    query = db.query(models.FeynmanRecord).filter(
        models.FeynmanRecord.user_id == user_id
    ).order_by(models.FeynmanRecord.created_at.desc())
    
    total = query.count()
    records = query.offset(offset).limit(limit).all()
    
    history = []
    for r in records:
        kp_name = ""
        if r.knowledge_point_id:
            kp = db.query(models.KnowledgePoint).filter(models.KnowledgePoint.id == r.knowledge_point_id).first()
            if kp:
                kp_name = kp.title
        
        history.append({
            "id": r.id,
            "knowledge_point_id": r.knowledge_point_id,
            "knowledge_point_name": kp_name,
            "step": r.step,
            "explanation": r.explanation[:200] + ("..." if len(r.explanation) > 200 else "") if r.explanation else "",
            "weak_points": r.weak_points or "",
            "self_score": r.self_score,
            "is_mastered": r.is_mastered,
            "is_correct": r.self_score >= 3,  # 3分及以上视为掌握/正确
            "created_at": r.created_at.isoformat() if r.created_at else "",
            "duration_seconds": None,  # FeynmanRecord 无时长字段
        })
    
    return {"history": history, "total": total}


@app.get("/users/me")
def get_current_user_info(
    current_user: models.User = Depends(auth.get_current_user)
):
    """获取当前登录用户的信息（个人中心使用）"""
    return {
        "id": current_user.id,
        "username": current_user.username,
        "real_name": getattr(current_user, 'real_name', current_user.username),
        "role": current_user.role,
        "is_active": getattr(current_user, 'is_active', True),
        "status": getattr(current_user, 'status', 'active'),
        "translation_mode": getattr(current_user, 'translation_mode', 'cloud'),
        "email": getattr(current_user, 'email', ''),
        "grade": getattr(current_user, 'grade', ''),
        "semester": getattr(current_user, 'semester', ''),
        "learning_preference": getattr(current_user, 'learning_preference', 'learn_first'),
        "onboarding_completed": getattr(current_user, 'onboarding_completed', False)
    }


class UserPreferencesUpdate(BaseModel):
    grade: Optional[str] = None
    semester: Optional[str] = None
    learning_preference: Optional[str] = None  # learn_first/practice_first/review_first


@app.put("/users/preferences")
def update_user_preferences(
    prefs: UserPreferencesUpdate,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """更新用户学习偏好（年级、学期、学习方式）"""
    if prefs.grade is not None:
        current_user.grade = prefs.grade
    if prefs.semester is not None:
        current_user.semester = prefs.semester
    if prefs.learning_preference is not None:
        current_user.learning_preference = prefs.learning_preference
    current_user.onboarding_completed = True
    db.commit()
    return {
        "message": "偏好已更新",
        "grade": current_user.grade,
        "semester": current_user.semester,
        "learning_preference": current_user.learning_preference,
        "onboarding_completed": True
    }


@app.get("/users/preferences")
def get_user_preferences(
    current_user: models.User = Depends(auth.get_current_user)
):
    """获取用户学习偏好"""
    return {
        "grade": getattr(current_user, 'grade', ''),
        "semester": getattr(current_user, 'semester', ''),
        "learning_preference": getattr(current_user, 'learning_preference', 'learn_first'),
        "onboarding_completed": getattr(current_user, 'onboarding_completed', False)
    }

@app.post("/users/refresh-token")
def refresh_token(
    current_user: models.User = Depends(auth.get_current_user)
):
    """
    刷新 JWT Token（自动续期）
    
    当前端检测到 Token 即将过期（不足24小时）时调用此接口，
    服务端重新签发一个有效期为7天的新 Token。
    
    无需旧密码，只需携带当前有效 Token 即可续期。
    """
    new_token = create_access_token(current_user.id, current_user.username, current_user.role)
    return {
        "token": new_token,
        "user": {
            "id": current_user.id,
            "username": current_user.username,
            "real_name": getattr(current_user, 'real_name', current_user.username),
            "role": current_user.role,
            "is_active": getattr(current_user, 'is_active', True)
        }
    }






# ========== 科目管理 ==========

# 固定科目配置（已迁移到 constants.py，此处使用统一常量）
# STAGE_SUBJECTS = constants.STAGE_SUBJECTS

@app.get("/subjects/")
@cache_response(timeout=3600, key_prefix="subjects")
def get_subjects(stage: Optional[str] = None, db: Session = Depends(database.get_db)):
    """获取科目列表，可按阶段筛选。返回数据包含 stage 字段。
    
    缓存策略：
    - 缓存时间：1 小时（科目变化不频繁）
    - 自动失效：创建/删除科目时清除缓存
    """
    query = db.query(models.Subject)
    if stage:
        query = query.filter(models.Subject.stage == stage)
    subjects = query.order_by(models.Subject.stage, models.Subject.id).all()
    return [{"id": s.id, "stage": s.stage, "name": s.name, "description": s.description} for s in subjects]

@app.get("/subjects/grouped")
@cache_response(timeout=3600, key_prefix="subjects_grouped")
def get_subjects_grouped(db: Session = Depends(database.get_db)):
    """按阶段分组返回所有科目，管理界面使用。
    
    缓存策略：1 小时
    """
    subjects = db.query(models.Subject).order_by(models.Subject.stage, models.Subject.id).all()
    result = {
        "primary": [],
        "middle": [],
        "high": []
    }
    for s in subjects:
        stage = s.stage if s.stage in result else "primary"
        result[stage].append({"id": s.id, "stage": s.stage, "name": s.name})
    return result

@app.post("/subjects/")
def create_subject(
    req: SubjectCreate,
    db: Session = Depends(database.get_db),
    _: models.User = Depends(auth.require_admin)
):
    sub = models.Subject(name=req.name, stage=req.stage, description=req.description)
    db.add(sub)
    db.commit()
    db.refresh(sub)
    
    # 清除科目缓存（新增科目会改变列表）
    invalidate_by_prefix("subjects")
    
    return {"id": sub.id, "stage": sub.stage, "name": sub.name, "description": sub.description}

@app.delete("/subjects/{subject_id}")
def delete_subject(
    subject_id: int,
    db: Session = Depends(database.get_db),
    _: models.User = Depends(auth.require_admin)
):
    sub = db.query(models.Subject).filter(models.Subject.id == subject_id).first()
    if not sub:
        raise HTTPException(status_code=404, detail="科目不存在")
    
    # 检查是否有关联的知识点
    kp_count = db.query(models.KnowledgePoint).filter(
        models.KnowledgePoint.subject_id == subject_id
    ).count()
    
    if kp_count > 0:
        raise HTTPException(
            status_code=400, 
            detail=f"该科目下还有 {kp_count} 个知识点，请先删除或转移知识点后再删除科目"
        )
    
    db.delete(sub)
    db.commit()
    
    # 清除科目和知识点缓存
    invalidate_by_prefix("subjects")
    invalidate_by_prefix("knowledge_points")
    
    return {"message": "删除成功"}

# ========== 知识点管理 ==========

@app.get("/knowledge-points/export")
def export_knowledge_points(
    subject_id: Optional[int] = None,
    stage: Optional[str] = None,
    format: Optional[str] = "json",  # json 或 csv
    db: Session = Depends(database.get_db)
):
    """
    导出知识点，支持按 subject_id 或 stage 筛选。
    
    参数:
    - subject_id: 按科目ID筛选
    - stage: 按学段筛选 (primary/middle/high)
    - format: 返回格式 (json/csv)，默认 json
    
    返回:
    - json: JSON 数组
    - csv: CSV 文件下载
    """
    import io
    import csv
    
    # 使用统一常量（从 constants.py 导入）
    # STAGE_LABEL 已替换为 constants.STAGE_LABELS
    # STAGE_MAP 已替换为 constants.STAGE_CODE_MAP

    from constants import STAGE_CODE_MAP

    # 预先查询所有科目，构建映射表，避免 N+1 查询
    subjects_map = {s.id: s for s in db.query(models.Subject).all()}

    query = db.query(models.KnowledgePoint)
    if subject_id:
        query = query.filter(models.KnowledgePoint.subject_id == subject_id)
    elif stage:
        sub_ids = [s.id for s in db.query(models.Subject).filter(models.Subject.stage == stage).all()]
        query = query.filter(models.KnowledgePoint.subject_id.in_(sub_ids))

    points = query.order_by(
        models.KnowledgePoint.sort_order.is_(None).asc(),  # MySQL兼容：NULL排最后
        models.KnowledgePoint.sort_order.asc(),
        models.KnowledgePoint.id.asc()
    ).all()

    result = []
    for p in points:
        sub = subjects_map.get(p.subject_id) if p.subject_id else None
        stage_label = STAGE_LABELS.get(sub.stage if sub else "", "")
        result.append({
            "stage": stage_label,
            "stage_code": STAGE_CODE_MAP.get(stage_label, ""),  # 添加代码便于导入
            "subject_name": sub.name if sub else "",
            "title": p.title,
            "content": p.content,
            "difficulty": p.difficulty,
            "tags": p.tags or ""
        })
    
    # CSV 格式导出
    if format == "csv":
        output = io.StringIO()
        if result:
            writer = csv.DictWriter(output, fieldnames=result[0].keys())
            writer.writeheader()
            writer.writerows(result)
        
        output.seek(0)
        return StreamingResponse(
            io.BytesIO(output.getvalue().encode('utf-8-sig')),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=knowledge_points.csv"}
        )
    
    # JSON 格式（默认）
    return {
        "total": len(result),
        "data": result
    }

@app.post("/knowledge-points/import")
def import_knowledge_points(
    items: List[KPImportItem],
    background_tasks: BackgroundTasks = None,
    db: Session = Depends(database.get_db),
    _: models.User = Depends(auth.require_admin)
):
    """
    批量导入知识点。
    - 小数据量（<=50条）：同步处理，立即返回结果
    - 大数据量（>50条）：自动使用后台任务处理，返回 task_id
    
    stage: primary / middle / high
    subject_name: 科目名称（必须是该阶段的预设科目之一）
    """
    # 小数据量直接处理
    if len(items) <= 50:
        count = 0
        errors = []
        # 使用统一常量
        for item in items:
            sub = db.query(models.Subject).filter(
                models.Subject.stage == item.stage,
                models.Subject.name == item.subject_name
            ).first()
            if not sub:
                errors.append(f"科目不存在：{STAGE_LABELS.get(item.stage, item.stage)}-{item.subject_name}")
                continue
            kp = models.KnowledgePoint(
                subject_id=sub.id,
                title=item.title,
                content=item.content,
                difficulty=item.difficulty or 3,
                tags=item.tags or ""
            )
            db.add(kp)
            count += 1
        db.commit()
        
        if count > 0:
            invalidate_by_prefix("knowledge_points")
        
        return {"imported": count, "errors": errors, "mode": "sync"}
    
    # 大数据量使用后台任务
    from tasks import task_manager, run_import_knowledge_points
    from database import engine
    
    task_id = task_manager.create_task("knowledge_import", total=len(items))
    
    # 将 items 转换为字典列表（因为 Pydantic 模型在线程中可能有问题）
    items_data = [item.model_dump() for item in items]
    
    # 使用后台任务处理
    background_tasks.add_task(
        run_import_knowledge_points,
        task_id,
        items_data,
        database.get_db  # 传递会话工厂
    )
    
    return {
        "task_id": task_id,
        "status": "processing",
        "message": f"正在后台导入 {len(items)} 条数据",
        "mode": "async"
    }


@app.get("/tasks/{task_id}")
def get_task_status(task_id: str):
    """
    查询任务状态和结果
    
    返回:
    - task_id: 任务ID
    - status: 任务状态 (pending/processing/completed/failed/not_found)
    - progress: 完成进度 (0-100)
    - current: 当前处理条数
    - total: 总条数
    - result: 任务结果 (完成后返回)
    - error: 错误信息 (失败时返回)
    """
    from tasks import task_manager
    return task_manager.get_task_status(task_id)

@app.get("/knowledge-points/search")
def search_knowledge_points(
    keyword: str,
    subject_id: Optional[int] = None,
    page: int = 1,
    page_size: int = 20,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """
    知识点搜索 API。
    
    模糊匹配 title 和 content 字段，title 匹配优先。
    支持 subject_id 科目筛选，分页返回。
    使用 joinedload 预加载 subject 关系获取 subject_name。
    """
    if not keyword or not keyword.strip():
        raise HTTPException(status_code=400, detail="搜索关键词不能为空")
    
    keyword = f"%{keyword.strip()}%"
    
    # 基础查询：title OR content 模糊匹配，joinedload 预加载 subject
    base_query = db.query(models.KnowledgePoint).options(
        joinedload(models.KnowledgePoint.subject)
    ).filter(
        (models.KnowledgePoint.title.ilike(keyword)) |
        (models.KnowledgePoint.content.ilike(keyword))
    )
    
    # 可选：科目筛选
    if subject_id:
        base_query = base_query.filter(models.KnowledgePoint.subject_id == subject_id)
    
    # 计算总数
    total = base_query.count()
    
    # 获取当前页数据，按匹配度排序：title 匹配优先于 content 匹配
    title_match_ids = [
        r.id for r in db.query(models.KnowledgePoint.id)
        .filter(models.KnowledgePoint.title.ilike(keyword))
    ]
    if subject_id:
        title_match_ids = [
            r.id for r in db.query(models.KnowledgePoint.id)
            .filter(
                models.KnowledgePoint.title.ilike(keyword),
                models.KnowledgePoint.subject_id == subject_id
            )
        ]
    
    # 使用 CASE 表达式排序：title 匹配的排前面
    order_case = case(
        (models.KnowledgePoint.id.in_(title_match_ids), 0),
        else_=1
    )
    
    items = base_query.order_by(order_case, models.KnowledgePoint.id).offset(
        (page - 1) * page_size
    ).limit(page_size).all()
    
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "id": kp.id,
                "title": kp.title,
                "content": kp.content,
                "subject_id": kp.subject_id,
                "subject_name": kp.subject.name if kp.subject else "",
                "difficulty": kp.difficulty,
                "sort_order": kp.sort_order
            }
            for kp in items
        ]
    }

@app.get("/knowledge-points/count-by-subject")
@cache_response(timeout=1800, key_prefix="kp_count_by_subject")
def get_kp_count_by_subject(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """批量返回每个科目的知识点数量。前端用于展示科目卡片上的知识点计数。"""
    results = db.query(
        models.KnowledgePoint.subject_id,
        func.count(models.KnowledgePoint.id).label('count')
    ).group_by(models.KnowledgePoint.subject_id).all()
    return {r.subject_id: r.count for r in results}

@app.get("/knowledge-points/")
@cache_response(timeout=1800, key_prefix="knowledge_points")  # 30分钟缓存
def get_knowledge_points(
    subject_id: Optional[int] = None,
    grade: Optional[str] = None,
    semester: Optional[str] = None,
    user_id: Optional[int] = None,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """
    获取知识点列表。
    当提供 user_id 时（学生查看），额外返回该用户对每个知识点的学习状态。
    
    性能优化：
    - 使用子查询替代N+1查询，将查询次数从 1+3n 降低到 1+3
    - 不提供user_id的公开列表会被缓存30分钟
    - 使用@cache_response装饰器自动处理缓存（Redis可用时）
    """
    # 权限校验：学生只能查自己的学习状态
    if user_id and current_user.role != "admin" and current_user.id != user_id:
        raise HTTPException(status_code=403, detail="无权查看他人的学习状态")
    
    query = db.query(models.KnowledgePoint)
    if subject_id:
        query = query.filter(models.KnowledgePoint.subject_id == subject_id)
    # Sprint 12: 年级/学期筛选
    if grade:
        query = query.filter(models.KnowledgePoint.grade == grade)
    if semester:
        query = query.filter(models.KnowledgePoint.semester == semester)
    points = query.order_by(
        models.KnowledgePoint.sort_order.is_(None).asc(),  # MySQL兼容：NULL排最后
        models.KnowledgePoint.sort_order.asc(),
        models.KnowledgePoint.id.asc()
    ).all()
    
    result = []
    
    # 边界情况：如果知识点列表为空，直接返回空结果
    if not points:
        return result
    
    # 如果提供了 user_id，使用子查询一次性获取所有学习状态数据（避免N+1查询）
    if user_id:
        # 子查询1：获取每个知识点的复习记录（是否已学 + 复习次数）
        review_subq = db.query(
            models.ReviewSchedule.knowledge_point_id,
            models.ReviewSchedule.review_count,
            models.ReviewSchedule.created_at
        ).filter(
            models.ReviewSchedule.user_id == user_id,
            models.ReviewSchedule.knowledge_point_id.in_([p.id for p in points])
        ).subquery()
        
        # 子查询2：获取每个知识点的费曼笔记数量
        feynman_subq = db.query(
            models.FeynmanRecord.knowledge_point_id,
            func.count(models.FeynmanRecord.id).label('feynman_count')
        ).filter(
            models.FeynmanRecord.user_id == user_id,
            models.FeynmanRecord.knowledge_point_id.in_([p.id for p in points])
        ).group_by(models.FeynmanRecord.knowledge_point_id).subquery()
        
        # 子查询3：获取每个知识点的错题数量
        wrong_subq = db.query(
            models.WrongQuestion.knowledge_point_id,
            func.count(models.WrongQuestion.id).label('wrong_count')
        ).filter(
            models.WrongQuestion.user_id == user_id,
            models.WrongQuestion.knowledge_point_id.in_([p.id for p in points])
        ).group_by(models.WrongQuestion.knowledge_point_id).subquery()
        
        # 执行子查询，一次性获取所有统计数据
        review_data = {row.knowledge_point_id: row for row in db.query(review_subq).all()}
        feynman_data = {row.knowledge_point_id: row.feynman_count for row in db.query(feynman_subq).all()}
        wrong_data = {row.knowledge_point_id: row.wrong_count for row in db.query(wrong_subq).all()}
        
        # 构建结果
        for p in points:
            kp_data = {
                "id": p.id,
                "subject_id": p.subject_id,
                "title": p.title,
                "content": p.content,
                "difficulty": p.difficulty,
                "tags": getattr(p, 'tags', '') or '',
                "sort_order": getattr(p, 'sort_order', None),
                "grade": getattr(p, 'grade', '') or '',
                "semester": getattr(p, 'semester', '') or '',
                "file_url": getattr(p, 'file_url', '') or '',
                "file_name": getattr(p, 'file_name', '') or '',
                "file_type": getattr(p, 'file_type', '') or '',
                "file_size": getattr(p, 'file_size', 0) or 0,
                "description": getattr(p, 'description', '') or '',
                "created_at": p.created_at.isoformat() if p.created_at else None,
                "is_learned": p.id in review_data,
                "review_count": review_data[p.id].review_count if p.id in review_data else 0,
                "has_feynman": p.id in feynman_data and feynman_data[p.id] > 0,
                "feynman_count": feynman_data.get(p.id, 0),
                "has_wrong": p.id in wrong_data and wrong_data[p.id] > 0,
                "wrong_count": wrong_data.get(p.id, 0),
                "last_review_date": review_data[p.id].created_at.isoformat() if p.id in review_data else None
            }
            result.append(kp_data)
    else:
        # 不提供 user_id 时，仅返回基础知识点数据
        for p in points:
            result.append({
                "id": p.id,
                "subject_id": p.subject_id,
                "title": p.title,
                "content": p.content,
                "difficulty": p.difficulty,
                "tags": getattr(p, 'tags', '') or '',
                "sort_order": getattr(p, 'sort_order', None),
                "grade": getattr(p, 'grade', '') or '',
                "semester": getattr(p, 'semester', '') or '',
                "file_url": getattr(p, 'file_url', '') or '',
                "file_name": getattr(p, 'file_name', '') or '',
                "file_type": getattr(p, 'file_type', '') or '',
                "file_size": getattr(p, 'file_size', 0) or 0,
                "description": getattr(p, 'description', '') or '',
                "created_at": p.created_at.isoformat() if p.created_at else None
            })
    
    return result

@app.post("/knowledge-points/")
def create_knowledge_point(
    req: KPCreate,
    db: Session = Depends(database.get_db),
    _: models.User = Depends(auth.require_admin)
):
    # 验证 subject_id 是否对应真实存在的科目
    subject = db.query(models.Subject).filter(models.Subject.id == req.subject_id).first()
    if not subject:
        raise HTTPException(status_code=400, detail=f"科目ID {req.subject_id} 不存在")
    kp = models.KnowledgePoint(
        subject_id=req.subject_id,
        title=req.title,
        content=req.content,
        difficulty=req.difficulty,
        tags=req.tags or "",
        grade=req.grade or "",
        semester=req.semester or "",
        file_url=req.file_url or "",
        file_name=req.file_name or "",
        file_type=req.file_type or "",
        file_size=req.file_size or 0,
        description=req.description or ""
    )
    db.add(kp)
    db.commit()
    db.refresh(kp)
    
    # 清除知识点缓存
    invalidate_by_prefix("knowledge_points")
    
    return {
        "id": kp.id, 
        "title": kp.title, 
        "content": kp.content, 
        "difficulty": kp.difficulty,
        "tags": kp.tags,
        "grade": kp.grade,
        "semester": kp.semester,
        "file_url": kp.file_url,
        "file_name": kp.file_name,
        "file_type": kp.file_type,
        "file_size": kp.file_size,
        "description": kp.description
    }

@app.put("/knowledge-points/{kp_id}")
def update_knowledge_point(
    kp_id: int,
    req: KPUpdate,
    db: Session = Depends(database.get_db),
    _: models.User = Depends(auth.require_admin)
):
    kp = db.query(models.KnowledgePoint).filter(models.KnowledgePoint.id == kp_id).first()
    if not kp:
        raise HTTPException(status_code=404, detail="知识点不存在")
    if req.title is not None:
        kp.title = req.title
    if req.content is not None:
        kp.content = req.content
    if req.difficulty is not None:
        kp.difficulty = req.difficulty
    if req.subject_id is not None:
        # 验证新的 subject_id 是否存在
        subject = db.query(models.Subject).filter(models.Subject.id == req.subject_id).first()
        if not subject:
            raise HTTPException(status_code=400, detail=f"科目ID {req.subject_id} 不存在")
        kp.subject_id = req.subject_id
    if req.tags is not None:
        kp.tags = req.tags
    if req.sort_order is not None:
        kp.sort_order = req.sort_order
    if req.grade is not None:
        kp.grade = req.grade
    if req.semester is not None:
        kp.semester = req.semester
    if req.file_url is not None:
        kp.file_url = req.file_url
    if req.file_name is not None:
        kp.file_name = req.file_name
    if req.file_type is not None:
        kp.file_type = req.file_type
    if req.file_size is not None:
        kp.file_size = req.file_size
    if req.description is not None:
        kp.description = req.description
    db.commit()
    
    # 清除知识点缓存
    invalidate_by_prefix("knowledge_points")
    
    return {"id": kp.id, "title": kp.title, "content": kp.content}

@app.post("/knowledge-points/reorder")
def reorder_knowledge_points(
    req: KPSortRequest,
    db: Session = Depends(database.get_db),
    _: models.User = Depends(auth.require_admin)
):
    """批量更新知识点排序"""
    updated = 0
    for item in req.items:
        kp = db.query(models.KnowledgePoint).filter(models.KnowledgePoint.id == item.id).first()
        if kp:
            kp.sort_order = item.sort_order
            updated += 1
    db.commit()
    
    # 清除知识点缓存
    invalidate_by_prefix("knowledge_points")
    
    return {"updated": updated}

@app.delete("/knowledge-points/{kp_id}")
def delete_knowledge_point(
    kp_id: int,
    db: Session = Depends(database.get_db),
    _: models.User = Depends(auth.require_admin)
):
    kp = db.query(models.KnowledgePoint).filter(models.KnowledgePoint.id == kp_id).first()
    if not kp:
        raise HTTPException(status_code=404, detail="知识点不存在")
    db.delete(kp)
    db.commit()
    
    # 清除知识点缓存
    invalidate_by_prefix("knowledge_points")
    
    return {"message": "删除成功"}

@app.post("/knowledge-points/batch-delete")
def batch_delete_knowledge_points(
    ids: List[int],
    db: Session = Depends(database.get_db),
    _: models.User = Depends(auth.require_admin)
):
    if not ids:
        raise HTTPException(status_code=400, detail="请提供要删除的ID列表")
    deleted = db.query(models.KnowledgePoint).filter(
        models.KnowledgePoint.id.in_(ids)
    ).delete(synchronize_session=False)
    db.commit()
    invalidate_by_prefix("knowledge_points")
    return {"deleted": deleted, "message": f"成功删除 {deleted} 条记录"}

@app.post("/knowledge-points/upload")
async def upload_knowledge_file(
    file: UploadFile = File(...),
    db: Session = Depends(database.get_db),
    _: models.User = Depends(auth.require_admin)
):
    """上传学习资料文件"""
    # 验证文件类型
    allowed_types = {
        'application/pdf': 'pdf',
        'application/msword': 'doc',
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document': 'docx',
        'application/vnd.ms-excel': 'xls',
        'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': 'xlsx',
        'application/vnd.ms-powerpoint': 'ppt',
        'application/vnd.openxmlformats-officedocument.presentationml.presentation': 'pptx',
        'image/jpeg': 'jpg',
        'image/png': 'png',
        'image/gif': 'gif',
        'text/plain': 'txt',
        'video/mp4': 'mp4'
    }
    
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=400, 
            detail=f"不支持的文件格式: {file.content_type}，允许的格式：{', '.join(allowed_types.keys())}"
        )
    
    # 限制文件大小（最大50MB）
    max_size = 50 * 1024 * 1024
    content = await file.read()
    if len(content) > max_size:
        raise HTTPException(status_code=400, detail="文件大小超过50MB限制")
    
    # 生成唯一文件名
    file_ext = allowed_types[file.content_type]
    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    random_str = ''.join(random.choices(string.ascii_lowercase + string.digits, k=8))
    filename = f"{timestamp}_{random_str}.{file_ext}"
    
    # 确保上传目录存在
    upload_dir = Path('uploads/knowledge')
    upload_dir.mkdir(parents=True, exist_ok=True)
    
    # 保存文件
    file_path = upload_dir / filename
    with open(file_path, 'wb') as f:
        f.write(content)
    
    # 返回文件信息
    return {
        "file_url": f"/uploads/knowledge/{filename}",
        "file_name": file.filename,
        "file_type": file_ext,
        "file_size": len(content),
        "message": "文件上传成功"
    }

# ========== 学习资料管理 ==========

@app.post("/learning-materials/upload")
async def upload_material_file(
    file: UploadFile = File(...),
    _: models.User = Depends(auth.require_admin)
):
    allowed_types = {
        'application/pdf': 'pdf',
        'application/msword': 'doc',
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document': 'docx',
        'application/vnd.ms-excel': 'xls',
        'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': 'xlsx',
        'application/vnd.ms-powerpoint': 'ppt',
        'application/vnd.openxmlformats-officedocument.presentationml.presentation': 'pptx',
        'image/jpeg': 'jpg',
        'image/png': 'png',
        'image/gif': 'gif',
        'text/plain': 'txt',
        'video/mp4': 'mp4'
    }
    if file.content_type not in allowed_types:
        raise HTTPException(status_code=400, detail=f"不支持的文件格式: {file.content_type}")
    
    max_size = 50 * 1024 * 1024
    content = await file.read()
    if len(content) > max_size:
        raise HTTPException(status_code=400, detail="文件大小超过50MB限制")
    
    file_ext = allowed_types[file.content_type]
    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    random_str = ''.join(random.choices(string.ascii_lowercase + string.digits, k=8))
    filename = f"{timestamp}_{random_str}.{file_ext}"
    
    upload_dir = Path('uploads/learning_materials')
    upload_dir.mkdir(parents=True, exist_ok=True)
    file_path = upload_dir / filename
    with open(file_path, 'wb') as f:
        f.write(content)
    
    return {
        "file_url": f"/uploads/learning_materials/{filename}",
        "file_name": file.filename,
        "file_type": file_ext,
        "file_size": len(content),
        "message": "文件上传成功"
    }

@app.get("/learning-materials/")
def list_learning_materials(
    search: Optional[str] = None,
    grade: Optional[str] = None,
    semester: Optional[str] = None,
    subject_id: Optional[int] = None,
    tags: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
    db: Session = Depends(database.get_db),
    _: models.User = Depends(auth.require_admin)
):
    query = db.query(models.LearningMaterial)
    if search:
        like = f"%{search}%"
        query = query.filter(
            models.LearningMaterial.title.ilike(like) |
            models.LearningMaterial.description.ilike(like) |
            models.LearningMaterial.tags.ilike(like)
        )
    if grade:
        query = query.filter(models.LearningMaterial.grade == grade)
    if semester:
        query = query.filter(models.LearningMaterial.semester == semester)
    if subject_id:
        query = query.filter(models.LearningMaterial.subject_id == subject_id)
    if tags:
        tag_list = [t.strip() for t in tags.split(',') if t.strip()]
        for tag in tag_list:
            query = query.filter(models.LearningMaterial.tags.ilike(f"%{tag}%"))
    
    total = query.count()
    items = query.order_by(models.LearningMaterial.created_at.desc()).offset(
        (page - 1) * page_size
    ).limit(page_size).all()
    
    return {
        "items": [
            {
                "id": m.id,
                "title": m.title,
                "description": m.description or "",
                "tags": m.tags or "",
                "grade": m.grade or "",
                "semester": m.semester or "",
                "subject_id": m.subject_id,
                "file_url": m.file_url or "",
                "file_name": m.file_name or "",
                "file_type": m.file_type or "",
                "file_size": m.file_size or 0,
                "cover_url": m.cover_url or "",
                "created_at": m.created_at.isoformat() if m.created_at else None
            }
            for m in items
        ],
        "total": total,
        "page": page,
        "page_size": page_size
    }

@app.post("/learning-materials/")
def create_learning_material(
    req: MaterialCreate,
    db: Session = Depends(database.get_db),
    _: models.User = Depends(auth.require_admin)
):
    subject = db.query(models.Subject).filter(models.Subject.id == req.subject_id).first()
    if not subject:
        raise HTTPException(status_code=400, detail=f"科目ID {req.subject_id} 不存在")
    
    m = models.LearningMaterial(
        subject_id=req.subject_id,
        title=req.title,
        description=req.description or "",
        tags=req.tags or "",
        grade=req.grade or "",
        semester=req.semester or "",
        file_url=req.file_url or "",
        file_name=req.file_name or "",
        file_type=req.file_type or "",
        file_size=req.file_size or 0,
        cover_url=req.cover_url or ""
    )
    db.add(m)
    db.commit()
    db.refresh(m)
    return {"id": m.id, "message": "添加成功"}

@app.put("/learning-materials/{material_id}")
def update_learning_material(
    material_id: int,
    req: MaterialUpdate,
    db: Session = Depends(database.get_db),
    _: models.User = Depends(auth.require_admin)
):
    m = db.query(models.LearningMaterial).filter(models.LearningMaterial.id == material_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="资料不存在")
    
    for field in ['title', 'description', 'tags', 'grade', 'semester', 'subject_id',
                   'file_url', 'file_name', 'file_type', 'file_size', 'cover_url']:
        val = getattr(req, field, None)
        if val is not None:
            setattr(m, field, val)
    
    if req.subject_id is not None:
        subject = db.query(models.Subject).filter(models.Subject.id == req.subject_id).first()
        if not subject:
            raise HTTPException(status_code=400, detail=f"科目ID {req.subject_id} 不存在")
    
    db.commit()
    return {"id": m.id, "message": "更新成功"}

@app.delete("/learning-materials/{material_id}")
def delete_learning_material(
    material_id: int,
    db: Session = Depends(database.get_db),
    _: models.User = Depends(auth.require_admin)
):
    m = db.query(models.LearningMaterial).filter(models.LearningMaterial.id == material_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="资料不存在")
    db.delete(m)
    db.commit()
    return {"message": "删除成功"}

@app.post("/learning-materials/batch-delete")
def batch_delete_learning_materials(
    ids: List[int],
    db: Session = Depends(database.get_db),
    _: models.User = Depends(auth.require_admin)
):
    if not ids:
        raise HTTPException(status_code=400, detail="请提供要删除的ID列表")
    deleted = db.query(models.LearningMaterial).filter(
        models.LearningMaterial.id.in_(ids)
    ).delete(synchronize_session=False)
    db.commit()
    return {"deleted": deleted, "message": f"成功删除 {deleted} 条记录"}

@app.get("/learning-materials/public/")
def list_learning_materials_public(
    grade: Optional[str] = None,
    subject_id: Optional[int] = None,
    db: Session = Depends(database.get_db),
    _: models.User = Depends(auth.get_current_user)
):
    query = db.query(models.LearningMaterial)
    if grade:
        query = query.filter(models.LearningMaterial.grade == grade)
    if subject_id:
        query = query.filter(models.LearningMaterial.subject_id == subject_id)

    items = query.order_by(models.LearningMaterial.created_at.desc()).all()
    return [
        {
            "id": m.id,
            "title": m.title,
            "description": m.description or "",
            "tags": m.tags or "",
            "grade": m.grade or "",
            "subject_id": m.subject_id,
            "file_url": m.file_url or "",
            "file_name": m.file_name or "",
            "file_type": m.file_type or "",
            "file_size": m.file_size or 0,
            "cover_url": m.cover_url or "",
            "created_at": m.created_at.isoformat() if m.created_at else None
            }
            for m in items
        ]

@app.get("/learning-materials/preview-text/")
def preview_learning_material_text(
    file_path: str,
    _: models.User = Depends(auth.get_current_user)
):
    import docx as _docx
    import openpyxl as _xl
    from pptx import Presentation

    rel = file_path.lstrip('/').lstrip('\\')
    full_path = Path(rel)
    if not full_path.is_absolute():
        full_path = Path(__file__).parent / rel
    if not full_path.exists() or not full_path.is_file():
        raise HTTPException(status_code=404, detail=f"文件不存在: {rel}")

    ext = full_path.suffix.lower()
    html_parts = []

    try:
        if ext in ('.docx', '.doc'):
            doc = _docx.Document(str(full_path))
            for p in doc.paragraphs:
                text = p.text.strip()
                if not text:
                    html_parts.append('<br>')
                    continue
                style = ''
                if p.style.name.startswith('Heading'):
                    level = p.style.name.replace('Heading ', '').strip()
                    size = { '1': '24px', '2': '20px', '3': '18px', '4': '16px' }.get(level, '16px')
                    style = f'font-size:{size};font-weight:bold;margin-top:12px;'
                html_parts.append(f'<p style="{style}">{text}</p>')
            for table in doc.tables:
                html_parts.append('<table style="border-collapse:collapse;width:100%;margin:10px 0">')
                for row in table.rows:
                    html_parts.append('<tr>')
                    for cell in row.cells:
                        html_parts.append(f'<td style="border:1px solid #ccc;padding:6px">{cell.text}</td>')
                    html_parts.append('</tr>')
                html_parts.append('</table>')

        elif ext in ('.pptx', '.ppt'):
            prs = Presentation(str(full_path))
            for i, slide in enumerate(prs.slides, 1):
                html_parts.append(f'<h3 style="color:#1a3a5c;margin-top:16px">幻灯片 {i}</h3>')
                for shape in slide.shapes:
                    if shape.has_text_frame:
                        for para in shape.text_frame.paragraphs:
                            t = para.text.strip()
                            if t:
                                html_parts.append(f'<p style="margin:2px 0">{t}</p>')

        elif ext in ('.xlsx', '.xls'):
            wb = _xl.load_workbook(str(full_path), read_only=True)
            for sname in wb.sheetnames:
                ws = wb[sname]
                html_parts.append(f'<h3 style="color:#1a3a5c;margin-top:12px">{sname}</h3>')
                html_parts.append('<table style="border-collapse:collapse;width:100%;margin:6px 0">')
                for row in ws.iter_rows(values_only=True, max_row=100):
                    html_parts.append('<tr>')
                    for cell in row:
                        val = str(cell) if cell is not None else ''
                        html_parts.append(f'<td style="border:1px solid #ccc;padding:4px">{val}</td>')
                    html_parts.append('</tr>')
                html_parts.append('</table>')
            wb.close()

        elif ext == '.txt':
            text = full_path.read_text(encoding='utf-8', errors='replace')
            for line in text.split('\n'):
                html_parts.append(f'<p>{line or "<br>"}</p>')

        else:
            raise HTTPException(status_code=400, detail=f"不支持预览的文件格式: {ext}")

        return {"html": ''.join(html_parts), "file_name": full_path.name}

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"文件解析失败: {str(e)}")

# ========== 费曼记录 ==========

@app.get("/feynman-records/")
# 【修复】已移除缓存装饰器：费曼笔记是用户私有数据，必须按 user_id 隔离，共用缓存会导致数据泄露
def get_feynman_records(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """获取当前登录用户的费曼记录，user_id 从 JWT Token 中提取，不信任客户端传参"""
    # 使用 JOIN 一次性查询，避免 N+1 问题
    records = db.query(
        models.FeynmanRecord,
        models.KnowledgePoint.title
    ).join(
        models.KnowledgePoint,
        models.FeynmanRecord.knowledge_point_id == models.KnowledgePoint.id,
        isouter=True  # 左外连接，允许knowledge_point_id为null的情况
    ).filter(
        models.FeynmanRecord.user_id == current_user.id
    ).all()
    
    result = []
    for r, kp_title in records:
        result.append({
            "id": r.id,
            "knowledge_point_id": r.knowledge_point_id,
            "knowledge_point_title": kp_title or "",
            "step": getattr(r, 'step', 1),
            "explanation": r.explanation,
            "weak_points": getattr(r, 'weak_points', ''),
            "self_score": getattr(r, 'self_score', None),
            "created_at": r.created_at.isoformat() if r.created_at else None
        })
    return result

@app.post("/feynman-records/")
def create_feynman_record(
    req: FeynmanCreate,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """创建/更新费曼记录，user_id 强制使用 Token 中的值，忽略客户端传入的 user_id"""
    # 同一用户对同一知识点只保留一条记录（有则更新，无则创建）
    existing = db.query(models.FeynmanRecord).filter(
        models.FeynmanRecord.user_id == current_user.id,
        models.FeynmanRecord.knowledge_point_id == req.knowledge_point_id
    ).first()
    if existing:
        # 已有记录，直接更新
        if hasattr(existing, 'step') and req.step is not None:
            existing.step = req.step
        if req.explanation:
            existing.explanation = req.explanation
        if req.weak_points and hasattr(existing, 'weak_points'):
            existing.weak_points = req.weak_points
        db.commit()
        db.refresh(existing)
        
        # 清除费曼记录缓存和学习统计缓存（避免管理员看到旧的统计数据）
        invalidate_by_prefix("feynman_records")
        invalidate_by_prefix("study_stats")

        return {"id": existing.id, "explanation": existing.explanation}
    else:
        record = models.FeynmanRecord(
            user_id=current_user.id,   # 使用 Token 中的 user_id
            knowledge_point_id=req.knowledge_point_id,
            explanation=req.explanation,
            self_score=5,
            is_mastered=False
        )
        if hasattr(record, 'step'):
            record.step = req.step
        if hasattr(record, 'weak_points'):
            record.weak_points = req.weak_points
        db.add(record)
        db.commit()
        db.refresh(record)

        # 记录费曼活动（打卡）
        record_user_activity(db, current_user.id, "feynman")

        # 自动触发成就检测
        trigger_achievement_check(db, current_user.id)

        # 清除费曼记录缓存和学习统计缓存（避免管理员看到旧的统计数据）
        invalidate_by_prefix("feynman_records")
        invalidate_by_prefix("study_stats")

        return {"id": record.id, "explanation": record.explanation}

@app.put("/feynman-records/{record_id}")
def update_feynman_record(
    record_id: int,
    req: FeynmanUpdate,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    record = db.query(models.FeynmanRecord).filter(models.FeynmanRecord.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="记录不存在")
    # 所有权校验：只能修改自己的记录
    if record.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="无权操作他人的记录")
    if req.step is not None and hasattr(record, 'step'):
        record.step = req.step
        # 完成第4步时，统一按遗忘曲线创建复习计划（当天即可复习）
        if req.step >= 4:
            _create_review_schedule(record.user_id, record.knowledge_point_id, db, immediate=True)
            # 自动触发成就检测（费曼相关成就）
            trigger_achievement_check(db, current_user.id)
    if req.explanation is not None:
        record.explanation = req.explanation
    if req.weak_points is not None and hasattr(record, 'weak_points'):
        record.weak_points = req.weak_points
    if req.self_score is not None:
        record.self_score = req.self_score
    db.commit()

    # 清除费曼记录缓存和学习统计缓存
    invalidate_by_prefix("feynman_records")
    invalidate_by_prefix("study_stats")

    return {"id": record.id}

@app.delete("/feynman-records/{record_id}")
def delete_feynman_record(
    record_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    record = db.query(models.FeynmanRecord).filter(models.FeynmanRecord.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="记录不存在")
    # 所有权校验：只能删除自己的记录
    if record.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="无权操作他人的记录")
    db.delete(record)
    db.commit()

    # 清除费曼记录缓存和学习统计缓存
    invalidate_by_prefix("feynman_records")
    invalidate_by_prefix("study_stats")

    return {"message": "已删除"}

# 复习计划创建逻辑已提取到 review_utils.py，此处为兼容别名
_create_review_schedule = create_review_schedule

# ========== 复习计划 ==========

@app.get("/review-schedules/")
# 【修复】已移除缓存装饰器：复习计划是用户私有数据，必须按 user_id 隔离，共用缓存会导致数据泄露
def get_all_review_schedules(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """获取当前用户所有复习计划（用于图表展示），user_id 从 JWT Token 提取"""
    # 使用 JOIN 一次性查询，避免 N+1 问题
    schedules = db.query(
        models.ReviewSchedule,
        models.KnowledgePoint.title,
        models.KnowledgePoint.subject_id
    ).join(
        models.KnowledgePoint,
        models.ReviewSchedule.knowledge_point_id == models.KnowledgePoint.id
    ).filter(
        models.ReviewSchedule.user_id == current_user.id,
        models.ReviewSchedule.is_completed == False
    ).all()
    
    # 预查科目名称映射
    subject_ids = set(s[2] for s in schedules if s[2])
    subjects_map = {}
    if subject_ids:
        subs = db.query(models.Subject.id, models.Subject.name).filter(
            models.Subject.id.in_(subject_ids)
        ).all()
        subjects_map = {s.id: s.name for s in subs}
    
    result = []
    for s, kp_title, kp_subject_id in schedules:
        result.append({
            "id": s.id,
            "knowledge_point_id": s.knowledge_point_id,
            "knowledge_point_title": kp_title or "",
            "subject_name": subjects_map.get(kp_subject_id, ""),
            "review_count": s.review_count,
            "next_review_date": s.next_review_date.isoformat() if s.next_review_date else None
        })
    return result

@app.get("/review-schedules/today")
def get_today_reviews(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """获取今日待复习计划（含已过期未完成的），user_id 从 JWT Token 提取"""
    today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    tomorrow = today_start + timedelta(days=1)
    
    # 使用 JOIN 一次性查询，避免 N+1 问题
    # 包括：今天到期 + 之前到期但未完成的复习计划
    schedules = db.query(
        models.ReviewSchedule,
        models.KnowledgePoint.title,
        models.KnowledgePoint.content,
        models.KnowledgePoint.subject_id
    ).join(
        models.KnowledgePoint,
        models.ReviewSchedule.knowledge_point_id == models.KnowledgePoint.id
    ).filter(
        models.ReviewSchedule.user_id == current_user.id,
        models.ReviewSchedule.next_review_date < tomorrow,
        models.ReviewSchedule.is_completed == False
    ).order_by(
        models.ReviewSchedule.next_review_date.asc()
    ).all()
    
    # 预查科目名称映射
    subject_ids = set(s[3] for s in schedules if s[3])
    subjects_map = {}
    if subject_ids:
        subs = db.query(models.Subject.id, models.Subject.name).filter(
            models.Subject.id.in_(subject_ids)
        ).all()
        subjects_map = {s.id: s.name for s in subs}
    
    result = []
    for s, kp_title, kp_content, kp_subject_id in schedules:
        is_overdue = s.next_review_date < today_start
        result.append({
            "id": s.id,
            "knowledge_point_id": s.knowledge_point_id,
            "knowledge_point_title": kp_title or "",
            "knowledge_point_content": kp_content or "",
            "subject_name": subjects_map.get(kp_subject_id, ""),
            "review_count": s.review_count,
            "completed": False,
            "is_overdue": is_overdue,
            "type": "knowledge_point"
        })
    
    # 追加到期的未掌握错题（type=wrong_question，按遗忘曲线调度）
    today_wqs = db.query(
        models.WrongQuestion.id,
        models.WrongQuestion.question,
        models.WrongQuestion.my_answer,
        models.WrongQuestion.correct_answer,
        models.WrongQuestion.analysis,
        models.WrongQuestion.image_url,
        models.WrongQuestion.my_answer_image_url,
        models.WrongQuestion.subject_id,
        models.WrongQuestion.knowledge_point_id,
        models.WrongQuestion.review_count
    ).filter(
        models.WrongQuestion.user_id == current_user.id,
        models.WrongQuestion.is_mastered == False,
        models.WrongQuestion.next_review_date != None,
        models.WrongQuestion.next_review_date < tomorrow
    ).order_by(
        models.WrongQuestion.next_review_date.asc()
    ).all()
    
    # 收集错题关联的科目名称和知识点标题（批量预查询）
    wq_subject_ids = set(wq[7] for wq in today_wqs if wq[7])
    wq_kp_ids = set(wq[8] for wq in today_wqs if wq[8])

    # 批量查询科目名称（避免循环内逐条查询）
    if wq_subject_ids - {k for k in subjects_map.keys() if isinstance(subjects_map[k], str)}:
        subs_for_wq = db.query(models.Subject.id, models.Subject.name).filter(
            models.Subject.id.in_(wq_subject_ids)
        ).all()
        for s in subs_for_wq:
            if s.id not in subjects_map or isinstance(subjects_map[s.id], str):
                subjects_map[s.id] = s.name

    # 批量查询知识点标题
    kp_titles = {}
    if wq_kp_ids:
        kps = db.query(models.KnowledgePoint.id, models.KnowledgePoint.title).filter(
            models.KnowledgePoint.id.in_(wq_kp_ids)
        ).all()
        kp_titles = {k.id: k.title for k in kps}
    
    for wq in today_wqs:
        wq_id, question, my_answer, correct_answer, analysis, image_url, my_answer_image_url, subject_id, kp_id, wq_review_count = wq
        result.append({
            "id": wq_id,
            "knowledge_point_id": kp_id or None,
            "knowledge_point_title": kp_titles.get(kp_id, "") if kp_id else "",
            "knowledge_point_content": "",
            "subject_name": subjects_map.get(subject_id, ""),
            "review_count": wq_review_count or 0,
            "completed": False,
            "is_overdue": False,
            "type": "wrong_question",
            "question": question or "",
            "my_answer": my_answer or "",
            "my_answer_image_url": my_answer_image_url or "",
            "correct_answer": correct_answer or "",
            "analysis": analysis or "",
            "image_url": image_url or ""
        })
    
    return result

@app.post("/review-schedules/{schedule_id}/complete")
def complete_review(
    schedule_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """
    完成一次复习，自动按遗忘曲线延长下次复习时间。
    不需要学生自评，统一按遗忘曲线推进。

    延长间隔表（第N次完成后）：
      第1次 → 3天
      第2次 → 7天
      第3次 → 15天
      第4次 → 30天
      第5次及以上 → 标记完成（已长期记忆）
    """
    schedule = db.query(models.ReviewSchedule).filter(models.ReviewSchedule.id == schedule_id).first()
    if not schedule:
        raise HTTPException(status_code=404, detail="复习计划不存在")
    # 所有权校验：只能完成自己的复习计划
    if schedule.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="无权操作他人的复习计划")

    # 统一按遗忘曲线推进（使用 constants.py 中的统一常量）
    schedule.review_count += 1
    if schedule.review_count >= len(EBBINGHAUS_INTERVAL_DAYS):
        schedule.is_completed = True
        next_date_str = "已完成"
    else:
        days = EBBINGHAUS_INTERVAL_DAYS[schedule.review_count - 1]
        schedule.next_review_date = datetime.now() + timedelta(days=days)
        next_date_str = f"{days}天后"

    db.commit()
    
    # 记录复习活动（打卡）
    record_user_activity(db, current_user.id, "review")
    
    # 自动触发成就检测
    trigger_achievement_check(db, current_user.id)
    
    # 清除复习计划和学习统计缓存
    invalidate_by_prefix("review_schedules")
    invalidate_by_prefix("study_stats")
    
    return {"message": "已更新", "next_review": next_date_str}

# ========== 图片上传 ==========

# 上传配置（从 settings 读取）
ALLOWED_IMAGE_TYPES = settings.ALLOWED_IMAGE_TYPES
MAX_UPLOAD_SIZE = settings.MAX_UPLOAD_SIZE
MAX_USER_STORAGE = settings.MAX_USER_STORAGE

def validate_file_type(file_path: str) -> bool:
    """
    验证文件真实类型（防止content_type伪造）
    
    注意：需要安装 python-magic
    pip install python-magic
    Windows: pip install python-magic-bin
    """
    try:
        import magic
        file_type = magic.from_file(file_path, mime=True)
        return file_type in ALLOWED_IMAGE_TYPES
    except ImportError:
        # 如果未安装magic库，回退到信任content_type
        return True

def check_user_storage_limit(user_id: int) -> tuple[bool, int]:
    """
    检查用户上传空间是否超限
    
    返回: (是否允许上传, 已使用空间字节数)
    """
    user_dir = os.path.join(UPLOAD_DIR, str(user_id))
    if not os.path.exists(user_dir):
        return True, 0
    
    total_size = 0
    try:
        for filename in os.listdir(user_dir):
            file_path = os.path.join(user_dir, filename)
            if os.path.isfile(file_path):
                total_size += os.path.getsize(file_path)
    except Exception as e:
        print(f"检查用户存储空间时出错: {e}")
        # 出错时允许上传（不阻断功能）
        return True, 0
    
    return total_size < MAX_USER_STORAGE, total_size

@app.post("/upload/image")
async def upload_image(
    file: UploadFile = File(...),
    current_user: models.User = Depends(auth.get_current_user)
):
    """
    上传图片，返回可访问的 URL（需登录，仅限自己账号的 Token）
    
    安全特性：
    1. 验证文件类型（MIME类型）
    2. 验证文件真实类型（防止伪造）
    3. 限制单文件大小（10MB）
    4. 限制用户总存储空间（100MB）
    5. 按用户ID隔离存储目录
    """
    # 1. 验证content_type
    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(status_code=400, detail="只支持 JPG/PNG/GIF/WEBP 格式")
    
    # 2. 读取文件内容（限制10MB）
    contents = await file.read()
    if len(contents) > MAX_UPLOAD_SIZE:
        raise HTTPException(status_code=400, detail=f"图片不能超过 {MAX_UPLOAD_SIZE // (1024*1024)}MB")
    
    # 3. 检查用户存储空间限制
    can_upload, used_space = check_user_storage_limit(current_user.id)
    if not can_upload:
        used_mb = used_space / (1024 * 1024)
        max_mb = MAX_USER_STORAGE / (1024 * 1024)
        raise HTTPException(
            status_code=400, 
            detail=f"存储空间不足！已使用 {used_mb:.1f}MB / {max_mb:.1f}MB"
        )
    
    # 4. 生成文件名和保存路径
    # 安全处理：先清理文件名中的路径分隔符和危险字符，再取扩展名
    safe_filename = os.path.basename(file.filename or "img.jpg")
    ext = os.path.splitext(safe_filename)[1] or ".jpg"
    ext = ext.lower()
    if ext not in ['.jpg', '.jpeg', '.png', '.gif', '.webp']:
        ext = ".jpg"  # 默认扩展名
    
    # 按用户 ID 分子目录，隔离不同用户上传的文件
    user_upload_dir = os.path.join(UPLOAD_DIR, str(current_user.id))
    os.makedirs(user_upload_dir, exist_ok=True)
    filename = f"{uuid.uuid4().hex}{ext}"
    save_path = os.path.join(user_upload_dir, filename)
    
    # 5. 保存文件
    with open(save_path, "wb") as f:
        f.write(contents)
    
    # 6. 验证文件真实类型（防止content_type伪造）
    if not validate_file_type(save_path):
        # 删除非法文件
        try:
            os.remove(save_path)
        except:
            pass
        raise HTTPException(status_code=400, detail="文件类型验证失败，可能不是有效的图片文件")
    
    return {"url": f"/uploads/{current_user.id}/{filename}"}

@app.get("/upload/storage")
def get_storage_info(
    current_user: models.User = Depends(auth.get_current_user)
):
    """
    获取用户存储空间使用信息
    
    返回：
    - used_space: 已使用空间（字节）
    - max_space: 最大空间（字节）
    - used_percent: 使用百分比
    - file_count: 文件数量
    """
    can_upload, used_space = check_user_storage_limit(current_user.id)
    user_dir = os.path.join(UPLOAD_DIR, str(current_user.id))
    
    file_count = 0
    if os.path.exists(user_dir):
        try:
            file_count = len([f for f in os.listdir(user_dir) if os.path.isfile(os.path.join(user_dir, f))])
        except:
            pass
    
    used_mb = used_space / (1024 * 1024)
    max_mb = MAX_USER_STORAGE / (1024 * 1024)
    used_percent = (used_space / MAX_USER_STORAGE) * 100 if MAX_USER_STORAGE > 0 else 0
    
    return {
        "used_space": used_space,
        "max_space": MAX_USER_STORAGE,
        "used_mb": round(used_mb, 2),
        "max_mb": round(max_mb, 2),
        "used_percent": round(used_percent, 2),
        "file_count": file_count,
        "can_upload": can_upload
    }



@app.get("/study-stats/{user_id}")
# 【修复】不再缓存学习统计数据，确保添加/修改/删除费曼笔记、错题、复习计划后，统计立即更新
# 原 @cache_response(timeout=300, key_prefix="study_stats") 已移除
def get_study_stats(
    user_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """获取学习统计。学生只能查自己的，管理员可查任意用户"""
    # 权限校验：学生只能查自己
    if current_user.role != "admin" and current_user.id != user_id:
        raise HTTPException(status_code=403, detail="无权查看他人的学习数据")
    total_feynman = db.query(models.FeynmanRecord).filter(models.FeynmanRecord.user_id == user_id).count()
    total_reviews = db.query(models.ReviewSchedule).filter(
        models.ReviewSchedule.user_id == user_id,
        models.ReviewSchedule.is_completed == True
    ).count()
    total_wrong = db.query(models.WrongQuestion).filter(models.WrongQuestion.user_id == user_id).count()
    # 修复语义：total_knowledge 应为用户已学习的知识点数（有复习记录的），而非系统总知识点数
    total_knowledge = db.query(models.ReviewSchedule.knowledge_point_id).filter(
        models.ReviewSchedule.user_id == user_id
    ).distinct().count()
    return {
        "total_feynman": total_feynman,
        "total_reviews": total_reviews,
        "total_wrong": total_wrong,
        "total_knowledge": total_knowledge
    }


# ========== 数据备份与恢复 ==========
try:
    import backup as backup_mod
except ModuleNotFoundError:
    backup_mod = None

class BackupRequest(BaseModel):
    include_users: bool = True
    include_study_data: bool = True

@app.post("/backup/create")
def create_backup(
    req: BackupRequest,
    current_user: models.User = Depends(auth.get_current_user)
):
    """创建数据备份（仅管理员）"""
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="仅管理员可执行备份")
    
    if not backup_mod:
        raise HTTPException(status_code=503, detail="备份模块未安装")
    backup_data = backup_mod.create_backup(
        include_users=req.include_users,
        include_study_data=req.include_study_data
    )
    filepath = backup_mod.save_backup_to_file(backup_data)
    
    return {
        "message": "备份创建成功",
        "filepath": filepath,
        "stats": backup_data["stats"]
    }

@app.get("/backup/list")
def list_backups(current_user: models.User = Depends(auth.get_current_user)):
    """列出所有备份文件（仅管理员）"""
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="仅管理员可查看备份列表")
    if not backup_mod:
        raise HTTPException(status_code=503, detail="备份模块未安装")
    
    return {"backups": backup_mod.list_backups()}

@app.get("/backup/download/{filename}")
def download_backup(
    filename: str,
    current_user: models.User = Depends(auth.get_current_user)
):
    """下载备份文件（仅管理员）"""
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="仅管理员可下载备份")
    if not backup_mod:
        raise HTTPException(status_code=503, detail="备份模块未安装")
    
    filepath = backup_mod.BACKUP_DIR / filename
    if not filepath.exists():
        raise HTTPException(status_code=404, detail="备份文件不存在")
    
    import io
    with open(filepath, "rb") as f:
        file_data = f.read()
    
    from fastapi.responses import StreamingResponse
    return StreamingResponse(
        io.BytesIO(file_data),
        media_type="application/json",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

@app.post("/backup/import")
async def import_backup(
    file: UploadFile = File(...),
    mode: str = "merge",
    current_user: models.User = Depends(auth.get_current_user)
):
    """从备份文件恢复数据（仅管理员）"""
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="仅管理员可导入数据")
    
    # 安全校验：mode 参数白名单
    allowed_modes = {"merge", "replace", "overwrite"}
    if mode not in allowed_modes:
        raise HTTPException(status_code=400, detail=f"无效的导入模式，仅支持: {', '.join(sorted(allowed_modes))}")
    
    # 读取上传的文件
    contents = await file.read()
    import json
    try:
        backup_data = json.loads(contents)
    except:
        raise HTTPException(status_code=400, detail="无效的备份文件格式")
    
    # 执行导入
    result = backup_mod.import_backup(backup_data, mode=mode)
    
    return result

@app.delete("/backup/{filename}")
def delete_backup(
    filename: str,
    current_user: models.User = Depends(auth.get_current_user)
):
    """删除备份文件（仅管理员）"""
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="仅管理员可删除备份")
    if not backup_mod:
        raise HTTPException(status_code=503, detail="备份模块未安装")
    
    # 安全：防止路径遍历，只取 basename 并验证路径在备份目录内
    safe_filename = os.path.basename(filename)
    if safe_filename != filename or '..' in filename:
        raise HTTPException(status_code=400, detail="非法文件名")
    filepath = backup_mod.BACKUP_DIR / safe_filename
    if not os.path.realpath(str(filepath)).startswith(os.path.realpath(str(backup_mod.BACKUP_DIR))):
        raise HTTPException(status_code=400, detail="非法路径")
    if not filepath.exists():
        raise HTTPException(status_code=404, detail="备份文件不存在")
    
    success = backup_mod.delete_backup_file(str(filepath))
    if success:
        return {"message": "备份文件已删除"}
    else:
        raise HTTPException(status_code=500, detail="删除失败")

@app.post("/backup/sqlite")
def backup_sqlite(
    current_user: models.User = Depends(auth.get_current_user)
):
    """直接备份 SQLite 数据库文件（仅管理员）"""
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="仅管理员可执行备份")
    if not backup_mod:
        raise HTTPException(status_code=503, detail="备份模块未安装")
    
    filepath = backup_mod.backup_sqlite_db()
    return {
        "message": "数据库备份成功",
        "filepath": filepath
    }

# ========== 启动服务器 ==========

import threading


def _preload_opus_model():
    try:
        from opus_translation import opus_translation_service
        opus_translation_service._ensure_model_loaded()
    except Exception as e:
        print(f"[预加载] NLLB-200模型加载失败: {e}", flush=True)


@app.on_event("startup")
def startup_event():
    t = threading.Thread(target=_preload_opus_model, daemon=True)
    t.start()


if __name__ == "__main__":
    import uvicorn

    # 直接启动服务器（开发/生产环境都使用 uvicorn）
    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=True,  # 开发模式支持热重载
        log_level="info"
    )
