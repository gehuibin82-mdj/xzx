"""
每日任务 API 模块
路径前缀：/daily-tasks/
功能：生成和管理每日学习任务
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime, date, timedelta
import json

import database
import auth
import models

router = APIRouter(prefix="/daily-tasks", tags=["每日任务"])


# ========== 响应模型 ==========

class TaskOut(BaseModel):
    id: int
    task_type: str
    task_title: str
    task_detail: str
    estimated_minutes: int
    is_completed: bool
    sort_order: int


class TaskListOut(BaseModel):
    date: str
    tasks: List[TaskOut]
    total: int
    completed: int
    percentage: int


# ========== 工具函数 ==========

def _generate_tasks(db: Session, user_id: int, today_str: str) -> List[dict]:
    """根据用户数据生成今日任务列表"""
    tasks = []
    order = 0

    # 1. 检查今日是否已打卡
    today_checked = db.query(models.CheckinRecord).filter(
        models.CheckinRecord.user_id == user_id,
        models.CheckinRecord.checkin_date == today_str
    ).first() is not None

    if not today_checked:
        tasks.append({
            "task_type": "checkin",
            "task_title": "完成今日打卡",
            "task_detail": json.dumps({"action": "checkin"}),
            "estimated_minutes": 1,
            "sort_order": order
        })
        order += 1

    # 2. 查待复习知识点数量
    pending_reviews = db.query(models.ReviewSchedule).filter(
        models.ReviewSchedule.user_id == user_id,
        models.ReviewSchedule.is_completed == False,
        models.ReviewSchedule.next_review_date <= today_str
    ).all()

    if pending_reviews:
        count = len(pending_reviews)
        # 取前5个复习知识点名称
        kp_ids = [r.knowledge_point_id for r in pending_reviews[:5]]
        kp_titles = []
        for kp_id in kp_ids:
            kp = db.query(models.KnowledgePoint).filter(models.KnowledgePoint.id == kp_id).first()
            if kp:
                kp_titles.append(kp.title)
        
        tasks.append({
            "task_type": "review",
            "task_title": f"复习 {count} 个知识点",
            "task_detail": json.dumps({
                "action": "review",
                "count": count,
                "knowledge_point_ids": kp_ids,
                "titles": kp_titles
            }),
            "estimated_minutes": min(count * 5, 30),
            "sort_order": order
        })
        order += 1

    # 3. 查薄弱知识点（错题最多的知识点）
    # 统计每个知识点的未掌握错题数
    from sqlalchemy import func
    weak_kps = db.query(
        models.WrongQuestion.knowledge_point_id,
        func.count(models.WrongQuestion.id).label('wrong_count')
    ).filter(
        models.WrongQuestion.user_id == user_id,
        models.WrongQuestion.is_mastered == False,
        models.WrongQuestion.knowledge_point_id.isnot(None)
    ).group_by(
        models.WrongQuestion.knowledge_point_id
    ).order_by(
        func.count(models.WrongQuestion.id).desc()
    ).limit(3).all()

    if weak_kps:
        kp_ids = [w.knowledge_point_id for w in weak_kps]
        # 获取科目ID
        subject_id = None
        if kp_ids:
            first_kp = db.query(models.KnowledgePoint).filter(
                models.KnowledgePoint.id == kp_ids[0]
            ).first()
            if first_kp:
                subject_id = first_kp.subject_id
        
        tasks.append({
            "task_type": "practice",
            "task_title": f"做薄弱知识点练习题",
            "task_detail": json.dumps({
                "action": "practice_weak",
                "knowledge_point_ids": kp_ids,
                "subject_id": subject_id,
                "mode": "weak"
            }),
            "estimated_minutes": 15,
            "sort_order": order
        })
        order += 1

    # 4. 如果以上都没有，推荐学习新知识点
    if not tasks or len(tasks) == 1 and tasks[0]["task_type"] == "checkin":
        tasks.append({
            "task_type": "learn_new",
            "task_title": "学习新知识点",
            "task_detail": json.dumps({"action": "browse_knowledge"}),
            "estimated_minutes": 10,
            "sort_order": order
        })

    return tasks


# ========== 接口 ==========

@router.get("/today", response_model=TaskListOut)
def get_today_tasks(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """获取今日任务列表（自动生成如果不存在）"""
    today_str = date.today().strftime("%Y-%m-%d")

    # 查询已有任务
    existing = db.query(models.DailyTask).filter(
        models.DailyTask.user_id == current_user.id,
        models.DailyTask.task_date == today_str
    ).order_by(models.DailyTask.sort_order).all()

    if not existing:
        # 生成新任务
        new_tasks = _generate_tasks(db, current_user.id, today_str)

        for t in new_tasks:
            task = models.DailyTask(
                user_id=current_user.id,
                task_type=t["task_type"],
                task_title=t["task_title"],
                task_detail=t["task_detail"],
                estimated_minutes=t["estimated_minutes"],
                task_date=today_str,
                sort_order=t["sort_order"]
            )
            db.add(task)
        db.commit()

        # 重新查询
        existing = db.query(models.DailyTask).filter(
            models.DailyTask.user_id == current_user.id,
            models.DailyTask.task_date == today_str
        ).order_by(models.DailyTask.sort_order).all()

    total = len(existing)
    completed = sum(1 for t in existing if t.is_completed)
    percentage = int(completed / total * 100) if total > 0 else 0

    return TaskListOut(
        date=today_str,
        tasks=[
            TaskOut(
                id=t.id,
                task_type=t.task_type,
                task_title=t.task_title,
                task_detail=t.task_detail or "",
                estimated_minutes=t.estimated_minutes,
                is_completed=t.is_completed,
                sort_order=t.sort_order
            ) for t in existing
        ],
        total=total,
        completed=completed,
        percentage=percentage
    )


@router.post("/{task_id}/complete")
def complete_task(
    task_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """标记任务完成"""
    task = db.query(models.DailyTask).filter(
        models.DailyTask.id == task_id,
        models.DailyTask.user_id == current_user.id
    ).first()

    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    if task.is_completed:
        return {"message": "任务已完成", "task_id": task_id}

    task.is_completed = True
    task.completed_at = datetime.now()
    db.commit()

    # 计算进度
    today_str = date.today().strftime("%Y-%m-%d")
    all_tasks = db.query(models.DailyTask).filter(
        models.DailyTask.user_id == current_user.id,
        models.DailyTask.task_date == today_str
    ).all()
    total = len(all_tasks)
    completed = sum(1 for t in all_tasks if t.is_completed)
    percentage = int(completed / total * 100) if total > 0 else 0

    return {
        "message": "任务完成！",
        "task_id": task_id,
        "completed": completed,
        "total": total,
        "percentage": percentage
    }


@router.get("/progress")
def get_progress(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """获取今日任务进度"""
    today_str = date.today().strftime("%Y-%m-%d")

    all_tasks = db.query(models.DailyTask).filter(
        models.DailyTask.user_id == current_user.id,
        models.DailyTask.task_date == today_str
    ).all()

    total = len(all_tasks)
    completed = sum(1 for t in all_tasks if t.is_completed)
    percentage = int(completed / total * 100) if total > 0 else 0
    estimated_remaining = sum(
        t.estimated_minutes for t in all_tasks if not t.is_completed
    )

    return {
        "date": today_str,
        "total": total,
        "completed": completed,
        "percentage": percentage,
        "estimated_remaining_minutes": estimated_remaining
    }
