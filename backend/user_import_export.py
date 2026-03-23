"""
用户导入导出模块
提供用户数据的批量导入导出功能，支持后台任务处理
"""

from fastapi import APIRouter, Depends, BackgroundTasks
from typing import List, Optional
from pydantic import BaseModel
import io
import csv

import models
import database
import auth
from cache import invalidate_by_prefix
from tasks import task_manager, run_import_users
import bcrypt

router = APIRouter(prefix="/users", tags=["用户管理"])


class UserImportItem(BaseModel):
    username: str
    password: str
    role: Optional[str] = "student"
    email: Optional[str] = ""
    nickname: Optional[str] = ""


@router.post("/import")
def import_users(
    items: List[UserImportItem],
    background_tasks: BackgroundTasks = None,
    db = Depends(database.get_db),
    _: models.User = Depends(auth.require_admin)
):
    """
    批量导入用户
    - 小数据量(<=50条): 同步处理
    - 大数据量(>50条): 后台任务处理
    """
    # 小数据量直接处理
    if len(items) <= 50:
        count = 0
        errors = []
        for item in items:
            existing = db.query(models.User).filter(models.User.username == item.username).first()
            if existing:
                errors.append(f"用户名已存在: {item.username}")
                continue
            hashed = bcrypt.hashpw(item.password.encode(), bcrypt.gensalt())
            user = models.User(
                username=item.username,
                password=hashed.decode(),
                role=item.role or "student",
                email=item.email or "",
                nickname=item.nickname or item.username
            )
            db.add(user)
            count += 1
        db.commit()
        invalidate_by_prefix("users")
        return {"imported": count, "errors": errors, "mode": "sync"}
    
    # 大数据量使用后台任务
    task_id = task_manager.create_task("user_import", total=len(items))
    items_data = [item.model_dump() for item in items]
    background_tasks.add_task(run_import_users, task_id, items_data, database.get_db)
    return {"task_id": task_id, "status": "processing", "message": f"正在后台导入 {len(items)} 个用户", "mode": "async"}


@router.get("/export")
def export_users(
    role: Optional[str] = None,
    format: str = "json",
    db = Depends(database.get_db),
    _: models.User = Depends(auth.require_admin)
):
    """导出用户列表，支持 JSON 或 CSV 格式"""
    query = db.query(models.User)
    if role:
        query = query.filter(models.User.role == role)
    users = query.order_by(models.User.id.asc()).all()
    
    result = [{
        "username": u.username,
        "role": u.role,
        "email": u.email or "",
        "nickname": u.nickname or "",
        "is_active": u.is_active,
        "created_at": u.created_at.isoformat() if u.created_at else ""
    } for u in users]
    
    if format == "csv":
        output = io.StringIO()
        if result:
            safe_fields = ["username", "role", "email", "nickname", "is_active", "created_at"]
            writer = csv.DictWriter(output, fieldnames=[k for k in safe_fields if k in result[0]])
            writer.writeheader()
            writer.writerows(result)
        output.seek(0)
        from fastapi.responses import StreamingResponse
        return StreamingResponse(
            io.BytesIO(output.getvalue().encode('utf-8-sig')),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=users.csv"}
        )
    
    return {"total": len(result), "data": result}
