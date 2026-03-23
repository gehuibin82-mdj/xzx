from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Security, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import func
from datetime import datetime, timedelta, date
from typing import List, Optional
from pydantic import BaseModel
from jose import JWTError, jwt
import os
import uuid
import shutil
import bcrypt
import secrets
import re
import json
import time

import models
import database
import cache
from cache import cache_response, invalidate_by_prefix
from config import settings
from logger import setup_logging, get_logger, log_login
from middleware import AccessLogMiddleware
import tasks  # 后台任务模块
import auth  # 认证模块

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

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """验证明文密码是否与哈希值匹配（兼容旧明文密码）"""
    if hashed_password.startswith("$2b$") or hashed_password.startswith("$2a$"):
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    return plain_password == hashed_password

def record_user_activity(db, user_id: int, activity_type: str):
    """
    记录用户活动（打卡）
    
    参数：
        db: 数据库会话
        user_id: 用户ID
        activity_type: 活动类型 (login, feynman, review, wrong_question)
    """
    try:
        # 这里可以添加实际的活动记录逻辑
        # 例如：创建活动记录、更新统计等
        # 目前仅作为占位函数，避免500错误
        pass
    except Exception as e:
        # 记录活动失败时不影响主业务流程
        print(f"记录用户活动失败: user_id={user_id}, activity={activity_type}, error={e}")

# ========== JWT 配置 ==========
# 统一使用 auth 模块的 JWT 配置，避免密钥不一致问题
from auth import JWT_SECRET_KEY, JWT_ALGORITHM, JWT_EXPIRE_HOURS, create_access_token

# 创建数据库表
models.Base.metadata.create_all(bind=database.engine)

# 图片上传目录（从配置读取）
UPLOAD_DIR = settings.UPLOAD_DIR

app = FastAPI(title="小自习室系统", version="1.0.0")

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
# 未配置时默认仅允许本地开发地址（不再全开放 *）
if settings.ALLOWED_ORIGINS:
    ALLOWED_ORIGINS = [o.strip() for o in settings.ALLOWED_ORIGINS.split(",") if o.strip()]
else:
    # 开发环境默认值：Vite 常用端口
    ALLOWED_ORIGINS = [
        "http://localhost:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5174",
    ]

# 强制添加当前前端地址（解决CORS问题）
additional_origins = ["http://localhost:5173", "http://127.0.0.1:5173"]
for origin in additional_origins:
    if origin not in ALLOWED_ORIGINS:
        ALLOWED_ORIGINS.append(origin)

# 打印CORS配置到日志
print(f"\n{'='*60}")
print(f"CORS配置 - 允许的域名:")
for origin in ALLOWED_ORIGINS:
    print(f"  - {origin}")
print(f"{'='*60}\n")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

# ========== 注册路由模块 ==========
import study_report
import recommendations
app.include_router(study_report.router)
app.include_router(recommendations.router)

# ========== Pydantic 模型 ==========

class UserCreate(BaseModel):
    username: str
    password: str
    real_name: Optional[str] = ""
    role: Optional[str] = "student"

class LoginRequest(BaseModel):
    username: str
    password: str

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

class KPUpdate(BaseModel):
    subject_id: Optional[int] = None
    title: Optional[str] = None
    content: Optional[str] = None
    difficulty: Optional[int] = None
    tags: Optional[str] = None
    sort_order: Optional[int] = None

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

class WQCreate(BaseModel):
    # user_id 已从 JWT Token 中提取，前端无需传递
    knowledge_point_id: Optional[int] = None  # 所属知识点ID（用于按科目分类）
    question: str
    image_url: Optional[str] = ""    # 题目图片路径
    my_answer: Optional[str] = ""
    correct_answer: Optional[str] = ""
    analysis: Optional[str] = ""

class WQUpdate(BaseModel):
    is_mastered: Optional[bool] = None
    question: Optional[str] = None
    my_answer: Optional[str] = None
    correct_answer: Optional[str] = None
    analysis: Optional[str] = None

# ========== 用户管理 ==========

@app.post("/users/login")
def login(req: LoginRequest, db: Session = Depends(database.get_db)):
    logger.info(f"用户尝试登录: {req.username}")
    
    user = db.query(models.User).filter(
        models.User.username == req.username
    ).first()
    if not user or not verify_password(req.password, user.password):
        logger.warning(f"登录失败 - 用户名或密码错误: {req.username}")
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    
    # 登录成功日志
    log_login(req.username, success=True)
    # 自动升级：若当前存储的是旧明文密码，登录成功后立即升级为 bcrypt 哈希
    if not (user.password.startswith("$2b$") or user.password.startswith("$2a$")):
        user.password = hash_password(req.password)
        db.commit()
    # 签发 JWT Token（取代原来的伪 token_{id}_{username} 格式）
    token = create_access_token(user.id, user.username, user.role)
    
    # 记录登录活动（打卡）
    record_user_activity(db, user.id, "login")
    
    return {
        "token": token,
        "user": {
            "id": user.id,
            "username": user.username,
            "real_name": getattr(user, 'real_name', user.username),
            "role": user.role,
            "is_active": getattr(user, 'is_active', True)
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
        "is_active": getattr(u, 'is_active', True)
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
    
    return {"message": "账号已停用"}

@app.post("/users/{user_id}/enable")
def enable_user(
    user_id: int,
    db: Session = Depends(database.get_db),
    _: models.User = Depends(auth.require_admin)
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
    
    return {"message": "账号已重新启用"}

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
    
    # 检查新密码是否与旧密码相同
    if req.old_password == req.new_password:
        raise HTTPException(status_code=400, detail="新密码不能与当前密码相同")
    
    # 更新密码
    current_user.password = hash_password(req.new_password)
    db.commit()
    
    return {"message": "密码修改成功"}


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

# 固定科目配置（不允许随意新增，只能用预设的）
STAGE_SUBJECTS = {
    "primary": ["语文", "数学", "英语", "道德与法治", "科学"],
    "middle":  ["语文", "数学", "英语", "物理", "化学", "生物", "历史", "地理", "道德与法治"],
    "high":    ["语文", "数学", "英语", "物理", "化学", "生物", "历史", "地理", "政治"]
}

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
    
    STAGE_LABEL = {"primary": "小学", "middle": "初中", "high": "高中"}
    STAGE_MAP = {"小学": "primary", "初中": "middle", "高中": "high"}  # 反向映射
    
    query = db.query(models.KnowledgePoint)
    if subject_id:
        query = query.filter(models.KnowledgePoint.subject_id == subject_id)
    elif stage:
        sub_ids = [s.id for s in db.query(models.Subject).filter(models.Subject.stage == stage).all()]
        query = query.filter(models.KnowledgePoint.subject_id.in_(sub_ids))
    
    points = query.order_by(
        models.KnowledgePoint.sort_order.asc().nullslast(),
        models.KnowledgePoint.id.asc()
    ).all()
    
    result = []
    for p in points:
        sub = db.query(models.Subject).filter(models.Subject.id == p.subject_id).first()
        stage_label = STAGE_LABEL.get(sub.stage if sub else "", "")
        result.append({
            "stage": stage_label,
            "stage_code": STAGE_MAP.get(stage_label, ""),  # 添加代码便于导入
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
        STAGE_MAP = {"primary": "小学", "middle": "初中", "high": "高中"}
        for item in items:
            sub = db.query(models.Subject).filter(
                models.Subject.stage == item.stage,
                models.Subject.name == item.subject_name
            ).first()
            if not sub:
                errors.append(f"科目不存在：{STAGE_MAP.get(item.stage, item.stage)}-{item.subject_name}")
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

@app.get("/knowledge-points/")
@cache_response(timeout=1800, key_prefix="knowledge_points")  # 30分钟缓存
def get_knowledge_points(
    subject_id: Optional[int] = None,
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
    points = query.order_by(
        models.KnowledgePoint.sort_order.asc().nullslast(),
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
                "sort_order": getattr(p, 'sort_order', None)
            })
    
    return result

@app.post("/knowledge-points/")
def create_knowledge_point(
    req: KPCreate,
    db: Session = Depends(database.get_db),
    _: models.User = Depends(auth.require_admin)
):
    kp = models.KnowledgePoint(
        subject_id=req.subject_id,
        title=req.title,
        content=req.content,
        difficulty=req.difficulty
    )
    db.add(kp)
    db.commit()
    db.refresh(kp)
    
    # 清除知识点缓存
    invalidate_by_prefix("knowledge_points")
    
    return {"id": kp.id, "title": kp.title, "content": kp.content, "difficulty": kp.difficulty}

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
        kp.subject_id = req.subject_id
    if req.tags is not None:
        kp.tags = req.tags
    if req.sort_order is not None:
        kp.sort_order = req.sort_order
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
        # 完成第4步时，创建复习计划（先保存self_score再传入，所以提前取req里的值）
        if req.step >= 4:
            record.is_mastered = True
            score = req.self_score if req.self_score is not None else getattr(record, 'self_score', 5) or 5
            _create_review_schedule(record.user_id, record.knowledge_point_id, db, self_score=score)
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

def _create_review_schedule(user_id: int, knowledge_point_id: int, db: Session, self_score: int = 7):
    """
    根据费曼自评分数动态生成首次复习间隔，然后按艾宾浩斯曲线叠加后续节点。

    首次间隔规则（与前端展示一致）：
      < 7 分  → 1天（掌握不佳，明天重学）
      7-8 分  → 1天（基本掌握，明天复习）
      9   分  → 3天（掌握较好）
      10  分  → 7天（完全掌握）

    后续节点：首次间隔确定后，后面叠加固定倍率延长：
      ×3 → ×2 → ×2 → ×2
    例：首次=1天 → 后续 3、6、12、24 天
        首次=3天 → 后续 9、18、36、72 天（取整，最大60天）
        首次=7天 → 后续 21、42（后两步上限60天）
    """
    # 先清理该知识点旧的未完成计划，避免重复堆积
    db.query(models.ReviewSchedule).filter(
        models.ReviewSchedule.user_id == user_id,
        models.ReviewSchedule.knowledge_point_id == knowledge_point_id,
        models.ReviewSchedule.is_completed == False
    ).delete(synchronize_session=False)

    # 根据分数确定首次间隔
    if self_score >= 10:
        first_interval = 7
    elif self_score >= 9:
        first_interval = 3
    else:
        # 7-8分 或 低于7分 都从第1天开始
        first_interval = 1

    # 生成5个复习节点
    # 后续间隔 = 上一次间隔 * 倍率（×3, ×2, ×2, ×2）
    multipliers = [1, 3, 2, 2, 2]
    interval = first_interval
    for i, mult in enumerate(multipliers):
        if i > 0:
            interval = min(interval * mult, 60)  # 最大60天封顶
        review_date = datetime.now() + timedelta(days=interval)
        schedule = models.ReviewSchedule(
            user_id=user_id,
            knowledge_point_id=knowledge_point_id,
            next_review_date=review_date,
            review_count=i,          # 标记是第几次节点（0=首次）
            is_completed=False
        )
        db.add(schedule)
    
    # 提交数据库事务，保存复习计划
    db.commit()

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
        models.KnowledgePoint.title
    ).join(
        models.KnowledgePoint,
        models.ReviewSchedule.knowledge_point_id == models.KnowledgePoint.id
    ).filter(
        models.ReviewSchedule.user_id == current_user.id,
        models.ReviewSchedule.is_completed == False
    ).all()
    
    result = []
    for s, kp_title in schedules:
        result.append({
            "id": s.id,
            "knowledge_point_id": s.knowledge_point_id,
            "knowledge_point_title": kp_title or "",
            "review_count": s.review_count,
            "next_review_date": s.next_review_date.isoformat() if s.next_review_date else None
        })
    return result

@app.get("/review-schedules/today")
def get_today_reviews(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """获取今日复习计划，user_id 从 JWT Token 提取"""
    today = datetime.now().date()
    tomorrow = today + timedelta(days=1)
    
    # 使用 JOIN 一次性查询，避免 N+1 问题
    schedules = db.query(
        models.ReviewSchedule,
        models.KnowledgePoint.title,
        models.KnowledgePoint.content
    ).join(
        models.KnowledgePoint,
        models.ReviewSchedule.knowledge_point_id == models.KnowledgePoint.id
    ).filter(
        models.ReviewSchedule.user_id == current_user.id,
        models.ReviewSchedule.next_review_date >= today,
        models.ReviewSchedule.next_review_date < tomorrow,
        models.ReviewSchedule.is_completed == False
    ).all()
    
    result = []
    for s, kp_title, kp_content in schedules:
        result.append({
            "id": s.id,
            "knowledge_point_id": s.knowledge_point_id,
            "knowledge_point_title": kp_title or "",
            "knowledge_point_content": kp_content or "",
            "review_count": s.review_count,
            "completed": False
        })
    return result

@app.post("/review-schedules/{schedule_id}/complete")
def complete_review(
    schedule_id: int,
    quality: int = 5,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """
    完成一次复习，根据掌握程度更新下次复习时间。

    quality 对应前端三个按钮：
      1 = 完全忘了  → 重置到明天（review_count 不增加）
      3 = 有点模糊  → 3天后再复习（review_count 不增加，给多一次巩固机会）
      5 = 记住了    → 按艾宾浩斯曲线正常延长，review_count +1

    延长间隔表（第N次"记住了"后）：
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

    if quality == 5:
        # 记住了：正常推进艾宾浩斯节点
        schedule.review_count += 1
        ebbinghaus_days = [3, 7, 15, 30, 60]
        if schedule.review_count >= len(ebbinghaus_days):
            schedule.is_completed = True
            next_date_str = "已完成"
        else:
            days = ebbinghaus_days[schedule.review_count - 1]
            schedule.next_review_date = datetime.now() + timedelta(days=days)
            next_date_str = f"{days}天后"
    elif quality == 3:
        # 有点模糊：3天后再来一次，不推进计数
        schedule.next_review_date = datetime.now() + timedelta(days=3)
        next_date_str = "3天后"
    else:
        # 完全忘了（quality=1）：明天重来，不推进计数
        schedule.next_review_date = datetime.now() + timedelta(days=1)
        next_date_str = "明天"

    db.commit()
    
    # 记录复习活动（打卡）
    record_user_activity(db, current_user.id, "review")
    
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
    ext = os.path.splitext(file.filename or "img.jpg")[1] or ".jpg"
    # 安全处理：移除危险的文件名字符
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

# ========== 错题管理 ==========

@app.get("/wrong-questions/")
# 【修复】已移除缓存装饰器：错题是用户私有数据，必须按 user_id 隔离，共用缓存会导致数据泄露
def get_wrong_questions(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """获取当前用户的错题列表，user_id 从 JWT Token 提取"""
    questions = db.query(models.WrongQuestion).filter(
        models.WrongQuestion.user_id == current_user.id
    ).all()

    result = []
    for q in questions:
        # 获取知识点和科目信息
        kp_title = ""
        subject_name = ""
        if q.knowledge_point_id:
            kp = db.query(models.KnowledgePoint).filter(
                models.KnowledgePoint.id == q.knowledge_point_id
            ).first()
            if kp:
                kp_title = kp.title
                sub = db.query(models.Subject).filter(
                    models.Subject.id == kp.subject_id
                ).first()
                if sub:
                    subject_name = sub.name

        result.append({
            "id": q.id,
            "knowledge_point_id": q.knowledge_point_id,
            "knowledge_point_title": kp_title,
            "subject_name": subject_name,
            "question": q.question or '',
            "image_url": q.image_url or '',
            "my_answer": q.my_answer or '',
            "correct_answer": q.correct_answer or '',
            "analysis": q.analysis or '',
            "is_mastered": q.is_mastered,
            "created_at": q.created_at.isoformat() if q.created_at else None
        })
    return result

@app.get("/admin/wrong-questions/{user_id}")
def get_student_wrong_questions(
    user_id: int,
    db: Session = Depends(database.get_db),
    _: models.User = Depends(auth.require_admin)
):
    """管理员查看指定学生的错题列表（包含科目/知识点信息）"""
    questions = db.query(models.WrongQuestion).filter(
        models.WrongQuestion.user_id == user_id
    ).order_by(models.WrongQuestion.created_at.desc()).all()

    result = []
    for q in questions:
        # 获取知识点和科目信息
        kp_title = ""
        subject_name = ""
        if q.knowledge_point_id:
            kp = db.query(models.KnowledgePoint).filter(
                models.KnowledgePoint.id == q.knowledge_point_id
            ).first()
            if kp:
                kp_title = kp.title
                sub = db.query(models.Subject).filter(
                    models.Subject.id == kp.subject_id
                ).first()
                if sub:
                    subject_name = sub.name

        result.append({
            "id": q.id,
            "knowledge_point_id": q.knowledge_point_id,
            "knowledge_point_title": kp_title,
            "subject_name": subject_name,
            "question": q.question or '',
            "image_url": q.image_url or '',
            "my_answer": q.my_answer or '',
            "correct_answer": q.correct_answer or '',
            "analysis": q.analysis or '',
            "is_mastered": q.is_mastered,
            "status": q.status,
            "created_at": q.created_at.isoformat() if q.created_at else None
        })
    return result

@app.post("/wrong-questions/")
def create_wrong_question(
    req: WQCreate,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """创建错题，user_id 强制使用 Token 中的值"""
    wq = models.WrongQuestion(
        user_id=current_user.id,   # 使用 Token 中的 user_id
        knowledge_point_id=req.knowledge_point_id,  # 支持按科目/知识点分类
        question=req.question,
        my_answer=req.my_answer or "",
        correct_answer=req.correct_answer or "",
        analysis=req.analysis or "",
        image_url=req.image_url or "",
        status="unmastered"
    )
    db.add(wq)
    db.commit()
    db.refresh(wq)
    
    # 记录错题活动（打卡）
    record_user_activity(db, current_user.id, "wrong_question")

    # 清除错题缓存和学习统计缓存（避免管理员看到旧的统计数据）
    invalidate_by_prefix("wrong_questions")
    invalidate_by_prefix("study_stats")

    return {"id": wq.id}

@app.put("/wrong-questions/{wq_id}")
def update_wrong_question(
    wq_id: int,
    req: WQUpdate,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """更新错题，支持修改题目内容、答案、解析等所有字段"""
    wq = db.query(models.WrongQuestion).filter(models.WrongQuestion.id == wq_id).first()
    if not wq:
        raise HTTPException(status_code=404, detail="错题不存在")
    # 所有权校验：只能修改自己的错题
    if wq.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="无权操作他人的错题")
    
    # 更新各字段（仅当请求中提供值时）
    if req.is_mastered is not None:
        wq.is_mastered = req.is_mastered
        wq.status = "mastered" if req.is_mastered else "unmastered"
    if req.question is not None:
        wq.question = req.question
    if req.my_answer is not None:
        wq.my_answer = req.my_answer
    if req.correct_answer is not None:
        wq.correct_answer = req.correct_answer
    if req.analysis is not None:
        wq.analysis = req.analysis
    
    db.commit()
    db.refresh(wq)

    # 清除错题缓存和学习统计缓存
    invalidate_by_prefix("wrong_questions")
    invalidate_by_prefix("study_stats")

    return {
        "message": "已更新",
        "id": wq.id,
        "question": wq.question,
        "my_answer": wq.my_answer,
        "correct_answer": wq.correct_answer,
        "analysis": wq.analysis,
        "is_mastered": wq.is_mastered
    }

@app.delete("/wrong-questions/{wq_id}")
def delete_wrong_question(
    wq_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    wq = db.query(models.WrongQuestion).filter(models.WrongQuestion.id == wq_id).first()
    if not wq:
        raise HTTPException(status_code=404, detail="错题不存在")
    # 所有权校验：只能删除自己的错题
    if wq.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="无权操作他人的错题")
    db.delete(wq)
    db.commit()

    # 清除错题缓存和学习统计缓存
    invalidate_by_prefix("wrong_questions")
    invalidate_by_prefix("study_stats")

    return {"message": "已删除"}

# ========== 学习统计 ==========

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
import backup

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
    
    backup_data = backup.create_backup(
        include_users=req.include_users,
        include_study_data=req.include_study_data
    )
    filepath = backup.save_backup_to_file(backup_data)
    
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
    
    return {"backups": backup.list_backups()}

@app.get("/backup/download/{filename}")
def download_backup(
    filename: str,
    current_user: models.User = Depends(auth.get_current_user)
):
    """下载备份文件（仅管理员）"""
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="仅管理员可下载备份")
    
    filepath = backup.BACKUP_DIR / filename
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
    
    # 读取上传的文件
    contents = await file.read()
    import json
    try:
        backup_data = json.loads(contents)
    except:
        raise HTTPException(status_code=400, detail="无效的备份文件格式")
    
    # 执行导入
    result = backup.import_backup(backup_data, mode=mode)
    
    return result

@app.delete("/backup/{filename}")
def delete_backup(
    filename: str,
    current_user: models.User = Depends(auth.get_current_user)
):
    """删除备份文件（仅管理员）"""
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="仅管理员可删除备份")
    
    filepath = backup.BACKUP_DIR / filename
    if not filepath.exists():
        raise HTTPException(status_code=404, detail="备份文件不存在")
    
    success = backup.delete_backup_file(str(filepath))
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
    
    filepath = backup.backup_sqlite_db()
    return {
        "message": "数据库备份成功",
        "filepath": filepath
    }

# ========== 启动服务器 ==========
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
