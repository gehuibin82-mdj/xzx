"""
管理员操作审计日志模块
记录管理员的关键操作（创建/删除/修改用户、题库管理、系统配置等）

审计日志存储在 SQLite 数据库中（audit_logs 表）
"""
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

import models
import database
from auth import get_current_user, require_admin


# ========== Pydantic 模型 ==========

class AuditLogCreate(BaseModel):
    action: str  # 操作类型: user.create, user.delete, question.create, exam.publish 等
    target_type: str  # 目标类型: user, question, exam, config 等
    target_id: Optional[int] = None  # 目标ID
    detail: str = ""  # 操作详情
    ip_address: Optional[str] = None  # 客户端IP


# ========== 数据模型 ==========

class AuditLog(models.Base):
    """审计日志表"""
    __tablename__ = "audit_logs"
    
    id = models.Column(models.Integer, primary_key=True, index=True)
    user_id = models.Column(models.Integer, models.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    username = models.Column(models.String(50), default="")
    action = models.Column(models.String(100), nullable=False)  # 操作类型
    target_type = models.Column(models.String(50), default="")  # 目标类型
    target_id = models.Column(models.Integer, nullable=True)
    detail = models.Column(models.Text, default="")
    ip_address = models.Column(models.String(50), default="")
    created_at = models.Column(models.DateTime, default=datetime.now)
    
    __table_args__ = (
        models.Index('idx_audit_user', 'user_id'),
        models.Index('idx_audit_action', 'action'),
        models.Index('idx_audit_time', 'created_at'),
    )


# 确保 Base.metadata 已注册此表
# 注意：需要在 main.py 启动时调用一次 ensure_table()


def ensure_table():
    """确保审计日志表已创建"""
    AuditLog.__table__.create(database.engine, checkfirst=True)


# ========== 核心记录函数 ==========

def log_audit(
    db: Session,
    user_id: int,
    username: str,
    action: str,
    target_type: str = "",
    target_id: Optional[int] = None,
    detail: str = "",
    ip_address: str = ""
):
    """
    记录审计日志（被其他API模块调用）
    
    示例:
        from audit import log_audit
        log_audit(db, current_user.id, current_user.username, "user.create", "user", user.id, f"创建用户: {user.username}")
    """
    try:
        log = AuditLog(
            user_id=user_id,
            username=username,
            action=action,
            target_type=target_type,
            target_id=target_id,
            detail=detail[:500],  # 限制长度
            ip_address=ip_address[:50],
        )
        db.add(log)
        db.commit()
    except Exception as e:
        print(f"[审计日志] 记录失败: {e}")
        # 审计日志失败不影响主业务
        db.rollback()


# ========== API 路由 ==========

router = APIRouter(prefix="/audit", tags=["审计日志"])


@router.get("/logs")
def get_audit_logs(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    action: Optional[str] = None,
    target_type: Optional[str] = None,
    user_id: Optional[int] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    db: Session = Depends(database.get_db),
    _: models.User = Depends(require_admin)
):
    """查询审计日志（仅管理员）"""
    query = db.query(AuditLog)
    
    if action:
        query = query.filter(AuditLog.action == action)
    if target_type:
        query = query.filter(AuditLog.target_type == target_type)
    if user_id:
        query = query.filter(AuditLog.user_id == user_id)
    if start_date:
        try:
            sd = datetime.fromisoformat(start_date)
            query = query.filter(AuditLog.created_at >= sd)
        except ValueError:
            pass
    if end_date:
        try:
            ed = datetime.fromisoformat(end_date)
            query = query.filter(AuditLog.created_at <= ed)
        except ValueError:
            pass
    
    total = query.count()
    logs = query.order_by(AuditLog.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    
    return {
        "items": [
            {
                "id": log.id,
                "user_id": log.user_id,
                "username": log.username,
                "action": log.action,
                "target_type": log.target_type,
                "target_id": log.target_id,
                "detail": log.detail,
                "ip_address": log.ip_address,
                "created_at": log.created_at.isoformat() if log.created_at else None,
            }
            for log in logs
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


# 操作类型常量（供其他模块使用）
ACTIONS = {
    "USER_CREATE": "user.create",
    "USER_DELETE": "user.delete",
    "USER_ENABLE": "user.enable",
    "QUESTION_CREATE": "question.create",
    "QUESTION_UPDATE": "question.update",
    "QUESTION_DELETE": "question.delete",
    "QUESTION_BATCH_IMPORT": "question.batch_import",
    "EXAM_CREATE": "exam.create",
    "EXAM_PUBLISH": "exam.publish",
    "EXAM_DELETE": "exam.delete",
    "HOMEWORK_CREATE": "homework.create",
    "HOMEWORK_PUBLISH": "homework.publish",
    "HOMEWORK_DELETE": "homework.delete",
    "BACKUP_CREATE": "backup.create",
    "BACKUP_IMPORT": "backup.import",
    "BACKUP_DELETE": "backup.delete",
    "SUBJECT_CREATE": "subject.create",
    "SUBJECT_DELETE": "subject.delete",
    "KP_CREATE": "knowledge_point.create",
    "KP_UPDATE": "knowledge_point.update",
    "KP_DELETE": "knowledge_point.delete",
}
