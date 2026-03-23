"""
学习统计与成就系统
费曼学习统计、学习成就、学习目标管理
"""

from fastapi import APIRouter, Depends, Query
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta, date
from sqlalchemy.orm import Session
from sqlalchemy import func, and_
from pydantic import BaseModel

import models
import database

router = APIRouter(prefix="/learning", tags=["学习统计与成就"])


# ========== 费曼学习统计 ==========

@router.get("/feynman/stats")
def get_feynman_stats(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(lambda: None)
):
    """
    获取费曼学习详细统计
    
    返回：
    - 总笔记数
    - 完成的笔记数
    - 平均自评分
    - 各步骤统计
    - 最近7天学习趋势
    """
    user_id = current_user.id if current_user else 0
    
    # 总记录数
    total_records = db.query(models.FeynmanRecord).filter(
        models.FeynmanRecord.user_id == user_id
    ).count()
    
    # 完成的记录数（4步都完成）
    completed_records = db.query(models.FeynmanRecord).filter(
        models.FeynmanRecord.user_id == user_id,
        models.FeynmanRecord.step >= 4
    ).count()
    
    # 各步骤统计
    step_stats = {}
    for step in range(1, 5):
        count = db.query(models.FeynmanRecord).filter(
            models.FeynmanRecord.user_id == user_id,
            models.FeynmanRecord.step == step
        ).count()
        step_stats[f"step_{step}"] = count
    
    # 平均自评分
    avg_score = db.query(func.avg(models.FeynmanRecord.self_score)).filter(
        models.FeynmanRecord.user_id == user_id,
        models.FeynmanRecord.self_score > 0
    ).scalar()
    
    # 最近7天学习趋势
    trend = []
    for i in range(6, -1, -1):
        day = datetime.now().date() - timedelta(days=i)
        next_day = day + timedelta(days=1)
        
        count = db.query(models.FeynmanRecord).filter(
            models.FeynmanRecord.user_id == user_id,
            models.FeynmanRecord.created_at >= day,
            models.FeynmanRecord.created_at < next_day
        ).count()
        
        trend.append({
            "date": day.strftime("%Y-%m-%d"),
            "count": count
        })
    
    # 薄弱点统计（自评分低于7的）
    weak_count = db.query(models.FeynmanRecord).filter(
        models.FeynmanRecord.user_id == user_id,
        models.FeynmanRecord.self_score > 0,
        models.FeynmanRecord.self_score < 7
    ).count()
    
    return {
        "total_records": total_records,
        "completed_records": completed_records,
        "in_progress": total_records - completed_records,
        "avg_score": round(avg_score, 1) if avg_score else 0,
        "step_stats": step_stats,
        "weak_points": weak_count,
        "trend": trend,
        "completion_rate": round(completed_records / total_records * 100, 1) if total_records > 0 else 0
    }


@router.get("/feynman/heatmap")
def get_feynman_heatmap(
    days: int = Query(90, ge=30, le=365),
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(lambda: None)
):
    """
    获取学习热力图数据
    
    用于展示每日学习活跃度
    """
    user_id = current_user.id if current_user else 0
    start_date = datetime.now().date() - timedelta(days=days)
    
    # 按日期统计
    results = db.query(
        func.date(models.FeynmanRecord.created_at).label('date'),
        func.count(models.FeynmanRecord.id).label('count')
    ).filter(
        models.FeynmanRecord.user_id == user_id,
        models.FeynmanRecord.created_at >= start_date
    ).group_by(
        func.date(models.FeynmanRecord.created_at)
    ).all()
    
    # 转换为字典
    heatmap_data = {str(r.date): r.count for r in results}
    
    return {
        "start_date": start_date.strftime("%Y-%m-%d"),
        "heatmap": heatmap_data,
        "total_days": len(results),
        "max_count": max(results, key=lambda x: x.count).count if results else 0
    }


# ========== 复习统计 ==========

@router.get("/review/stats")
def get_review_stats(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(lambda: None)
):
    """
    获取复习统计
    """
    user_id = current_user.id if current_user else 0
    
    # 复习计划总数
    total_schedules = db.query(models.ReviewSchedule).filter(
        models.ReviewSchedule.user_id == user_id
    ).count()
    
    # 已完成数
    completed = db.query(models.ReviewSchedule).filter(
        models.ReviewSchedule.user_id == user_id,
        models.ReviewSchedule.is_completed == True
    ).count()
    
    # 待复习数
    pending = db.query(models.ReviewSchedule).filter(
        models.ReviewSchedule.user_id == user_id,
        models.ReviewSchedule.is_completed == False
    ).count()
    
    # 今日应复习
    today = datetime.now().date()
    tomorrow = today + timedelta(days=1)
    today_review = db.query(models.ReviewSchedule).filter(
        models.ReviewSchedule.user_id == user_id,
        models.ReviewSchedule.next_review_date >= today,
        models.ReviewSchedule.next_review_date < tomorrow,
        models.ReviewSchedule.is_completed == False
    ).count()
    
    # 逾期复习
    overdue = db.query(models.ReviewSchedule).filter(
        models.ReviewSchedule.user_id == user_id,
        models.ReviewSchedule.next_review_date < today,
        models.ReviewSchedule.is_completed == False
    ).count()
    
    # 复习完成率
    completion_rate = round(completed / total_schedules * 100, 1) if total_schedules > 0 else 0
    
    # 最近7天复习趋势
    trend = []
    for i in range(6, -1, -1):
        day = datetime.now().date() - timedelta(days=i)
        next_day = day + timedelta(days=1)
        
        count = db.query(models.ReviewSchedule).filter(
            models.ReviewSchedule.user_id == user_id,
            models.ReviewSchedule.next_review_date >= day,
            models.ReviewSchedule.next_review_date < next_day,
            models.ReviewSchedule.is_completed == True
        ).count()
        
        trend.append({
            "date": day.strftime("%Y-%m-%d"),
            "count": count
        })
    
    return {
        "total_schedules": total_schedules,
        "completed": completed,
        "pending": pending,
        "today_review": today_review,
        "overdue": overdue,
        "completion_rate": completion_rate,
        "trend": trend
    }


# ========== 复习日历 ==========

@router.get("/review/calendar")
def get_review_calendar(
    year: int,
    month: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(lambda: None)
):
    """
    获取指定月份的复习日历
    
    返回每天的复习情况
    """
    user_id = current_user.id if current_user else 0
    
    # 获取当月第一天和最后一天
    first_day = date(year, month, 1)
    if month == 12:
        last_day = date(year + 1, 1, 1) - timedelta(days=1)
    else:
        last_day = date(year, month + 1, 1) - timedelta(days=1)
    
    # 获取当月所有复习记录
    schedules = db.query(models.ReviewSchedule).filter(
        models.ReviewSchedule.user_id == user_id,
        models.ReviewSchedule.next_review_date >= first_day,
        models.ReviewSchedule.next_review_date <= last_day + timedelta(days=1)
    ).all()
    
    # 按日期分组
    calendar_data = {}
    for s in schedules:
        day = s.next_review_date.date()
        day_key = day.strftime("%Y-%m-%d")
        
        if day_key not in calendar_data:
            calendar_data[day_key] = {
                "date": day_key,
                "total": 0,
                "completed": 0,
                "items": []
            }
        
        calendar_data[day_key]["total"] += 1
        if s.is_completed:
            calendar_data[day_key]["completed"] += 1
        
        # 获取知识点标题
        kp = db.query(models.KnowledgePoint).filter(
            models.KnowledgePoint.id == s.knowledge_point_id
        ).first()
        
        calendar_data[day_key]["items"].append({
            "id": s.id,
            "title": kp.title if kp else "未知",
            "completed": s.is_completed,
            "review_count": s.review_count
        })
    
    return {
        "year": year,
        "month": month,
        "calendar": calendar_data
    }


# ========== 学习成就系统 ==========

ACHIEVEMENTS = {
    # 费曼学习成就
    "feynman_first": {
        "id": "feynman_first",
        "name": "初学者",
        "desc": "完成第一篇费曼笔记",
        "icon": "📝",
        "type": "feynman"
    },
    "feynman_10": {
        "id": "feynman_10",
        "name": "学而不厌",
        "desc": "完成10篇费曼笔记",
        "icon": "📚",
        "type": "feynman"
    },
    "feynman_50": {
        "id": "feynman_50",
        "name": "知识探索者",
        "desc": "完成50篇费曼笔记",
        "icon": "🔍",
        "type": "feynman"
    },
    "feynman_100": {
        "id": "feynman_100",
        "name": "知识达人",
        "desc": "完成100篇费曼笔记",
        "icon": "🏆",
        "type": "feynman"
    },
    
    # 复习成就
    "review_first": {
        "id": "review_first",
        "name": "复习新手",
        "desc": "完成第一次复习",
        "icon": "🔄",
        "type": "review"
    },
    "review_7days": {
        "id": "review_7days",
        "name": "坚持不懈",
        "desc": "连续7天完成复习",
        "icon": "💪",
        "type": "review"
    },
    "review_30days": {
        "id": "review_30days",
        "name": "复习达人",
        "desc": "连续30天完成复习",
        "icon": "🌟",
        "type": "review"
    },
    "review_100": {
        "id": "review_100",
        "name": "记忆大师",
        "desc": "完成100次复习",
        "icon": "🎓",
        "type": "review"
    },
    
    # 连续学习成就
    "streak_7": {
        "id": "streak_7",
        "name": "一周连续",
        "desc": "连续学习7天",
        "icon": "📅",
        "type": "streak"
    },
    "streak_30": {
        "id": "streak_30",
        "name": "月度学习者",
        "desc": "连续学习30天",
        "icon": "🏅",
        "type": "streak"
    },
    "streak_100": {
        "id": "streak_100",
        "name": "学习标兵",
        "desc": "连续学习100天",
        "icon": "🥇",
        "type": "streak"
    },
    
    # 错题成就
    "wrong_fixed": {
        "id": "wrong_fixed",
        "name": "知错能改",
        "desc": "掌握10道错题",
        "icon": "✅",
        "type": "wrong"
    },
    "wrong_master": {
        "id": "wrong_master",
        "name": "错题清零",
        "desc": "掌握所有错题",
        "icon": "🎯",
        "type": "wrong"
    }
}


@router.get("/achievements")
def get_achievements(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(lambda: None)
):
    """
    获取用户成就和进度
    """
    user_id = current_user.id if current_user else 0
    
    # 统计各项数据
    feynman_count = db.query(models.FeynmanRecord).filter(
        models.FeynmanRecord.user_id == user_id,
        models.FeynmanRecord.step >= 4
    ).count()
    
    review_count = db.query(models.ReviewSchedule).filter(
        models.ReviewSchedule.user_id == user_id,
        models.ReviewSchedule.is_completed == True
    ).count()
    
    # 计算连续学习天数
    activities = db.query(models.UserActivity).filter(
        models.UserActivity.user_id == user_id,
        models.UserActivity.activity_type == "login"
    ).order_by(models.UserActivity.created_at.desc()).limit(100).all()
    
    streak = 0
    check_date = datetime.now().date()
    activity_dates = set(a.created_at.date() for a in activities)
    
    while True:
        if check_date in activity_dates:
            streak += 1
            check_date -= timedelta(days=1)
        else:
            break
    
    # 错题掌握数
    wrong_mastered = db.query(models.WrongQuestion).filter(
        models.WrongQuestion.user_id == user_id,
        models.WrongQuestion.is_mastered == True
    ).count()
    
    total_wrong = db.query(models.WrongQuestion).filter(
        models.WrongQuestion.user_id == user_id
    ).count()
    
    # 判断成就达成
    user_achievements = []
    
    # 费曼成就
    if feynman_count >= 1:
        user_achievements.append({**ACHIEVEMENTS["feynman_first"], "unlocked": True})
    if feynman_count >= 10:
        user_achievements.append({**ACHIEVEMENTS["feynman_10"], "unlocked": True})
    if feynman_count >= 50:
        user_achievements.append({**ACHIEVEMENTS["feynman_50"], "unlocked": True})
    if feynman_count >= 100:
        user_achievements.append({**ACHIEVEMENTS["feynman_100"], "unlocked": True})
    
    # 复习成就
    if review_count >= 1:
        user_achievements.append({**ACHIEVEMENTS["review_first"], "unlocked": True})
    if review_count >= 100:
        user_achievements.append({**ACHIEVEMENTS["review_100"], "unlocked": True})
    if streak >= 7:
        user_achievements.append({**ACHIEVEMENTS["streak_7"], "unlocked": True})
    if streak >= 30:
        user_achievements.append({**ACHIEVEMENTS["streak_30"], "unlocked": True})
    if streak >= 100:
        user_achievements.append({**ACHIEVEMENTS["streak_100"], "unlocked": True})
    
    # 错题成就
    if wrong_mastered >= 10:
        user_achievements.append({**ACHIEVEMENTS["wrong_fixed"], "unlocked": True})
    if total_wrong > 0 and wrong_mastered >= total_wrong:
        user_achievements.append({**ACHIEVEMENTS["wrong_master"], "unlocked": True})
    
    # 补充未解锁成就
    unlocked_ids = [a["id"] for a in user_achievements]
    for key, ach in ACHIEVEMENTS.items():
        if key not in unlocked_ids:
            user_achievements.append({**ach, "unlocked": False})
    
    return {
        "stats": {
            "feynman_count": feynman_count,
            "review_count": review_count,
            "streak_days": streak,
            "wrong_mastered": wrong_mastered,
            "total_wrong": total_wrong
        },
        "achievements": user_achievements,
        "total_achievements": len(ACHIEVEMENTS),
        "unlocked_count": len([a for a in user_achievements if a.get("unlocked", False)])
    }


# ========== 学习目标 ==========

class LearningGoal(BaseModel):
    pass


@router.get("/goals")
def get_learning_goals(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(lambda: None)
):
    """
    获取学习目标进度
    """
    user_id = current_user.id if current_user else 0
    
    # 统计本月数据
    now = datetime.now()
    month_start = now.replace(day=1, hour=0, minute=0, second=0)
    
    # 本月费曼笔记数
    month_feynman = db.query(models.FeynmanRecord).filter(
        models.FeynmanRecord.user_id == user_id,
        models.FeynmanRecord.created_at >= month_start
    ).count()
    
    # 本月复习次数
    month_review = db.query(models.ReviewSchedule).filter(
        models.FeynmanRecord.user_id == user_id,
        models.FeynmanRecord.is_completed == True,
        models.FeynmanRecord.created_at >= month_start
    ).count()
    
    # 目标（可以从数据库读取，也可以使用默认值）
    goals = {
        "monthly_feynman": {"target": 30, "current": month_feynman, "name": "本月费曼笔记"},
        "monthly_review": {"target": 50, "current": month_review, "name": "本月复习次数"},
        "daily_streak": {"target": 7, "current": 0, "name": "连续学习天数"}
    }
    
    # 计算进度百分比
    for key, goal in goals.items():
        goal["progress"] = min(100, round(goal["current"] / goal["target"] * 100, 1))
        goal["remaining"] = max(0, goal["target"] - goal["current"])
    
    return {
        "month": now.strftime("%Y年%m月"),
        "goals": goals
    }
