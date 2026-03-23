"""
学习报告生成模块
生成周报/月报，包含学习时间、知识点掌握情况、薄弱点分析
"""

from fastapi import APIRouter, Depends, Query, HTTPException
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import func
from collections import defaultdict

import models
import database
import auth

router = APIRouter(prefix="/study-reports", tags=["学习报告"])


def get_date_range(report_type: str) -> tuple[datetime, datetime]:
    """获取报告日期范围"""
    now = datetime.now()
    if report_type == "weekly":
        start = now - timedelta(days=7)
    else:  # monthly
        start = now - timedelta(days=30)
    return start, now


def check_permission(user_id: int, current_user: models.User):
    """验证当前用户权限"""
    if current_user and (current_user.role == "admin" or current_user.id == user_id):
        return current_user
    raise HTTPException(status_code=403, detail="无权查看该用户的学习报告")


@router.get("/{user_id}")
def generate_study_report(
    user_id: int,
    report_type: str = Query("weekly", pattern="^(weekly|monthly)$"),
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """
    生成学习报告
    
    参数:
    - user_id: 用户ID
    - report_type: 报告类型 (weekly/monthly)
    
    返回包含:
    - 学习时间统计
    - 知识点掌握情况
    - 薄弱点分析
    - 复习建议
    """
    # 权限检查
    if current_user and current_user.role != "admin" and current_user.id != user_id:
        return {"error": "无权查看他人的学习报告"}
    
    start_date, end_date = get_date_range(report_type)
    
    # ========== 1. 学习时间统计 ==========
    study_logs = db.query(models.StudyLog).filter(
        models.StudyLog.user_id == user_id,
        models.StudyLog.study_date >= start_date,
        models.StudyLog.study_date <= end_date
    ).all()
    
    total_minutes = sum(log.duration_minutes for log in study_logs)
    study_days = len(set(log.study_date.date() for log in study_logs))
    
    # 按日期统计
    daily_study = defaultdict(int)
    for log in study_logs:
        date_key = log.study_date.strftime("%Y-%m-%d")
        daily_study[date_key] += log.duration_minutes
    
    # ========== 2. 知识点掌握情况 ==========
    # 费曼学习记录统计
    feynman_records = db.query(models.FeynmanRecord).filter(
        models.FeynmanRecord.user_id == user_id,
        models.FeynmanRecord.created_at >= start_date,
        models.FeynmanRecord.created_at <= end_date
    ).all()
    
    feynman_by_kp = defaultdict(list)
    for record in feynman_records:
        feynman_by_kp[record.knowledge_point_id].append(record)
    
    # 知识点掌握统计
    kp_mastered = 0
    kp_learning = 0
    kp_details = []
    
    for kp_id, records in feynman_by_kp.items():
        kp = db.query(models.KnowledgePoint).filter(models.KnowledgePoint.id == kp_id).first()
        if not kp:
            continue
        
        # 计算平均自评分
        scores = [r.self_score for r in records if r.self_score]
        avg_score = sum(scores) / len(scores) if scores else 0
        
        # 掌握判断：自评分 >= 7 分
        is_mastered = avg_score >= 7
        if is_mastered:
            kp_mastered += 1
        else:
            kp_learning += 1
        
        kp_details.append({
            "id": kp.id,
            "title": kp.title,
            "subject": kp.subject.name if kp.subject else "",
            "record_count": len(records),
            "avg_score": round(avg_score, 1),
            "is_mastered": is_mastered
        })
    
    # 按科目统计
    subject_mastery = defaultdict(lambda: {"mastered": 0, "learning": 0})
    for kp in kp_details:
        subject = kp["subject"]
        if kp["is_mastered"]:
            subject_mastery[subject]["mastered"] += 1
        else:
            subject_mastery[subject]["learning"] += 1
    
    # ========== 3. 错题统计 ==========
    wrong_questions = db.query(models.WrongQuestion).filter(
        models.WrongQuestion.user_id == user_id,
        models.WrongQuestion.created_at >= start_date,
        models.WrongQuestion.created_at <= end_date
    ).all()
    
    total_wrong = len(wrong_questions)
    mastered_wrong = sum(1 for wq in wrong_questions if wq.is_mastered)
    
    # 错题按知识点分组
    wrong_by_kp = defaultdict(list)
    for wq in wrong_questions:
        if wq.knowledge_point_id:
            wrong_by_kp[wq.knowledge_point_id].append(wq)
    
    # 薄弱知识点（错题多且未掌握）
    weak_points = []
    for kp_id, wqs in wrong_by_kp.items():
        kp = db.query(models.KnowledgePoint).filter(models.KnowledgePoint.id == kp_id).first()
        if not kp:
            continue
        
        # 错题数量多或未掌握的
        if len(wqs) >= 2 or not all(wq.is_mastered for wq in wqs):
            weak_points.append({
                "id": kp.id,
                "title": kp.title,
                "subject": kp.subject.name if kp.subject else "",
                "wrong_count": len(wqs),
                "mastered": sum(1 for wq in wqs if wq.is_mastered),
                "difficulty": kp.difficulty
            })
    
    # 按错题数量排序
    weak_points.sort(key=lambda x: (-x["wrong_count"], -x["difficulty"]))
    weak_points = weak_points[:10]  # 取前10个
    
    # ========== 4. 复习计划执行情况 ==========
    review_schedules = db.query(models.ReviewSchedule).filter(
        models.ReviewSchedule.user_id == user_id,
        models.ReviewSchedule.next_review_date >= start_date,
        models.ReviewSchedule.next_review_date <= end_date
    ).all()
    
    total_reviews = len(review_schedules)
    completed_reviews = sum(1 for rs in review_schedules if rs.is_completed)
    completion_rate = round(completed_reviews / total_reviews * 100, 1) if total_reviews > 0 else 0
    
    # ========== 5. 活动统计 ==========
    activities = db.query(models.UserActivity).filter(
        models.UserActivity.user_id == user_id,
        models.UserActivity.created_at >= start_date,
        models.UserActivity.created_at <= end_date
    ).all()
    
    activity_counts = defaultdict(int)
    for activity in activities:
        activity_counts[activity.activity_type] += 1
    
    # 连续学习天数
    login_dates = set()
    for activity in activities:
        if activity.activity_type == "login":
            login_dates.add(activity.created_at.date())
    
    # 计算连续学习天数
    streak = 0
    check_date = datetime.now().date()
    while True:
        if check_date in login_dates:
            streak += 1
            check_date -= timedelta(days=1)
        else:
            break
    
    # ========== 6. 生成复习建议 ==========
    suggestions = []
    
    # 基于薄弱点
    if weak_points:
        suggestions.append({
            "type": "weak_points",
            "priority": "high",
            "content": f"重点复习 {len(weak_points)} 个薄弱知识点",
            "details": [wp["title"] for wp in weak_points[:3]]
        })
    
    # 基于复习完成率
    if completion_rate < 60:
        suggestions.append({
            "type": "review",
            "priority": "medium",
            "content": f"复习计划完成率仅 {completion_rate}%，建议按计划完成复习"
        })
    elif completion_rate >= 80:
        suggestions.append({
            "type": "review",
            "priority": "low",
            "content": f"复习计划完成率 {completion_rate}%，继续保持！"
        })
    
    # 基于学习时间
    if study_days > 0:
        avg_daily = total_minutes / study_days
        if avg_daily < 30:
            suggestions.append({
                "type": "study_time",
                "priority": "medium",
                "content": f"日均学习 {int(avg_daily)} 分钟，建议适当增加学习时间"
            })
        elif avg_daily >= 60:
            suggestions.append({
                "type": "study_time",
                "priority": "low",
                "content": f"日均学习 {int(avg_daily)} 分钟，学习态度积极！"
            })
    
    # 基于费曼学习
    if len(feynman_records) < 3:
        suggestions.append({
            "type": "feynman",
            "priority": "medium",
            "content": "建议多使用费曼学习法，加深知识理解"
        })
    
    # ========== 组装报告 ==========
    period_label = "周报" if report_type == "weekly" else "月报"
    
    return {
        "report_type": report_type,
        "period_label": period_label,
        "start_date": start_date.strftime("%Y-%m-%d"),
        "end_date": end_date.strftime("%Y-%m-%d"),
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        
        # 学习时间
        "study_time": {
            "total_minutes": total_minutes,
            "total_hours": round(total_minutes / 60, 1),
            "study_days": study_days,
            "avg_daily_minutes": round(total_minutes / study_days, 0) if study_days > 0 else 0,
            "daily_breakdown": dict(daily_study)
        },
        
        # 知识点掌握
        "knowledge_mastery": {
            "total_kps": kp_mastered + kp_learning,
            "mastered": kp_mastered,
            "learning": kp_learning,
            "mastery_rate": round(kp_mastered / (kp_mastered + kp_learning) * 100, 1) if (kp_mastered + kp_learning) > 0 else 0,
            "by_subject": dict(subject_mastery),
            "details": kp_details[:20]  # 最多20条
        },
        
        # 错题统计
        "wrong_questions": {
            "total": total_wrong,
            "mastered": mastered_wrong,
            "remaining": total_wrong - mastered_wrong,
            "weak_points": weak_points
        },
        
        # 复习计划
        "review": {
            "total": total_reviews,
            "completed": completed_reviews,
            "completion_rate": completion_rate
        },
        
        # 活动统计
        "activities": {
            "total": len(activities),
            "by_type": dict(activity_counts),
            "streak_days": streak
        },
        
        # 建议
        "suggestions": suggestions,
        
        # 总结
        "summary": f"{period_label}期间共学习 {total_minutes} 分钟，" \
                   f"掌握 {kp_mastered} 个知识点，" \
                   f"错题 {total_wrong - mastered_wrong} 道待复习，" \
                   f"连续学习 {streak} 天"
    }


@router.get("/{user_id}/summary")
def get_study_summary(
    user_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(lambda: None)
):
    """获取学习概览（简短版本）"""
    if current_user and current_user.role != "admin" and current_user.id != user_id:
        return {"error": "无权查看"}
    
    # 总学习时间（所有记录）
    total_minutes = db.query(func.sum(models.StudyLog.duration_minutes)).filter(
        models.StudyLog.user_id == user_id
    ).scalar() or 0
    
    # 知识点掌握数
    kp_mastered = db.query(models.FeynmanRecord.knowledge_point_id).filter(
        models.FeynmanRecord.user_id == user_id,
        models.FeynmanRecord.self_score >= 7
    ).distinct().count()
    
    # 错题数
    wrong_count = db.query(models.WrongQuestion).filter(
        models.WrongQuestion.user_id == user_id,
        models.WrongQuestion.is_mastered == False
    ).count()
    
    # 复习计划数
    review_count = db.query(models.ReviewSchedule).filter(
        models.ReviewSchedule.user_id == user_id,
        models.ReviewSchedule.is_completed == True
    ).count()
    
    return {
        "total_study_hours": round(total_minutes / 60, 1),
        "mastered_kps": kp_mastered,
        "remaining_wrong_questions": wrong_count,
        "completed_reviews": review_count
    }
