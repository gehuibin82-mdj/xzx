"""
课程表 API 模块
路径前缀：/schedule/
功能：个人课程安排 CRUD
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import Column, Integer, String, DateTime
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

import database
import auth
import models

router = APIRouter(prefix="/schedule", tags=["课程表"])

# ========== 数据模型 ==========

class ScheduleCreate(BaseModel):
    subject_name: str
    day_of_week: int          # 0=周一 … 6=周日
    start_time: str           # "08:00"
    end_time: str             # "09:00"
    color: Optional[str] = "#1a6b3a"

class ScheduleUpdate(BaseModel):
    subject_name: Optional[str] = None
    day_of_week: Optional[int] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    color: Optional[str] = None

# ========== 接口 ==========

@router.get("/")
def get_schedules(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """获取当前用户的所有课程安排"""
    items = db.query(models.Schedule).filter(
        models.Schedule.user_id == current_user.id
    ).order_by(models.Schedule.day_of_week, models.Schedule.start_time).all()

    return [{
        "id": s.id,
        "subject_name": s.subject_name,
        "day_of_week": s.day_of_week,
        "start_time": s.start_time,
        "end_time": s.end_time,
        "color": s.color or "#1a6b3a",
        "created_at": s.created_at.isoformat() if s.created_at else None
    } for s in items]


@router.post("/")
def create_schedule(
    req: ScheduleCreate,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """新增一条课程安排"""
    if req.day_of_week not in range(7):
        raise HTTPException(status_code=400, detail="day_of_week 必须为 0-6")

    item = models.Schedule(
        user_id=current_user.id,
        subject_name=req.subject_name,
        day_of_week=req.day_of_week,
        start_time=req.start_time,
        end_time=req.end_time,
        color=req.color or "#1a6b3a"
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return {"id": item.id, "message": "已添加"}


@router.put("/{schedule_id}")
def update_schedule(
    schedule_id: int,
    req: ScheduleUpdate,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """修改课程安排"""
    item = db.query(models.Schedule).filter(models.Schedule.id == schedule_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="课程不存在")
    if item.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="无权修改他人课程")

    if req.subject_name is not None:
        item.subject_name = req.subject_name
    if req.day_of_week is not None:
        item.day_of_week = req.day_of_week
    if req.start_time is not None:
        item.start_time = req.start_time
    if req.end_time is not None:
        item.end_time = req.end_time
    if req.color is not None:
        item.color = req.color

    db.commit()
    return {"id": item.id, "message": "已更新"}


@router.delete("/{schedule_id}")
def delete_schedule(
    schedule_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """删除课程安排"""
    item = db.query(models.Schedule).filter(models.Schedule.id == schedule_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="课程不存在")
    if item.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="无权删除他人课程")

    db.delete(item)
    db.commit()
    return {"message": "已删除"}
