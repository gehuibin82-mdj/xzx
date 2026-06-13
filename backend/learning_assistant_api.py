"""
学习助手 API - 个性化建议面板
Sprint 14 T14-02
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from datetime import datetime, timedelta
from pydantic import BaseModel
from typing import Optional

import models
import database
import auth

router = APIRouter(prefix="/learning-assistant", tags=["学习助手"])


class DismissRequest(BaseModel):
    suggestion_type: str
    target_id: int = 0


@router.get("/suggestions")
def get_suggestions(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """生成3-5条个性化学习建议"""
    uid = current_user.id
    suggestions = []

    # 获取已忽略的建议
    dismissed = db.query(models.AssistantSuggestionDismissed).filter(
        models.AssistantSuggestionDismissed.user_id == uid
    ).all()
    dismissed_set = set()
    for d in dismissed:
        dismissed_set.add(f"{d.suggestion_type}:{d.target_id}")

    # 1. 复习提醒：超过3天未复习的复习计划
    three_days_ago = datetime.now() - timedelta(days=3)
    overdue_reviews = db.query(models.ReviewSchedule).filter(
        models.ReviewSchedule.user_id == uid,
        models.ReviewSchedule.is_completed == False,
        models.ReviewSchedule.next_review_date < three_days_ago
    ).count()

    if overdue_reviews > 0 and "review:0" not in dismissed_set:
        suggestions.append({
            "type": "review",
            "target_id": 0,
            "icon": "book",
            "title": "复习提醒",
            "description": f"你有 {overdue_reviews} 个知识点超过3天未复习，遗忘曲线在等你！",
            "action": "去复习",
            "route": "/student/reviews"
        })

    # 2. 薄弱提醒：正确率<60%的知识点
    from sqlalchemy import case as sa_case
    weak_kps = db.query(
        models.KnowledgePoint.id,
        models.KnowledgePoint.title,
        sa_case(
            (func.count(models.UserQuizRecord.id) > 0,
             func.sum(
                 sa_case(
                     (models.UserQuizRecord.is_correct == True, 1),
                     else_=0
                 )
             ) * 100 / func.count(models.UserQuizRecord.id)
            ),
            else_=100
        ).label("accuracy"),
        func.count(models.UserQuizRecord.id).label("total")
    ).join(
        models.Question,
        models.Question.knowledge_point_id == models.KnowledgePoint.id
    ).join(
        models.UserQuizRecord,
        models.UserQuizRecord.question_id == models.Question.id
    ).filter(
        models.UserQuizRecord.user_id == uid
    ).group_by(
        models.KnowledgePoint.id,
        models.KnowledgePoint.title
    ).having(
        func.count(models.UserQuizRecord.id) >= 3
    ).all()

    weak_list = [w for w in weak_kps if w.accuracy < 60]
    for wk in weak_list[:2]:
        key = f"weak:{wk.id}"
        if key not in dismissed_set:
            suggestions.append({
                "type": "weak",
                "target_id": wk.id,
                "icon": "warning",
                "title": "薄弱知识点",
                "description": f"「{wk.title}」正确率仅 {int(wk.accuracy)}%（共{wk.total}题），建议加强练习",
                "action": "去看看",
                "route": f"/student/feynman?kp_id={wk.id}&kpTitle={wk.title}"
            })

    # 3. 成就激励：查询快解锁的成就（差1-2个条件的）
    achievements = db.query(models.Achievement).all()
    user_achievements = db.query(models.UserAchievement.achievement_id).filter(
        models.UserAchievement.user_id == uid
    ).all()
    unlocked_ids = {ua.achievement_id for ua in user_achievements}

    for ach in achievements:
        if ach.id in unlocked_ids:
            continue
        try:
            import json
            conditions = json.loads(ach.condition_json) if ach.condition_json else {}
            # 简单逻辑：检查用户学习数据与成就条件的差距
            if "feynman_count" in conditions:
                feynman_total = db.query(models.FeynmanRecord).filter(
                    models.FeynmanRecord.user_id == uid
                ).count()
                diff = conditions["feynman_count"] - feynman_total
                if 0 < diff <= 2:
                    key = f"achievement:{ach.id}"
                    if key not in dismissed_set:
                        suggestions.append({
                            "type": "achievement",
                            "target_id": ach.id,
                            "icon": "trophy",
                            "title": "成就即将解锁",
                            "description": f"再写 {diff} 篇费曼笔记即可解锁「{ach.name}」！",
                            "action": "去学习",
                            "route": "/student/feynman"
                        })
            elif "quiz_count" in conditions:
                quiz_total = db.query(models.UserQuizRecord).filter(
                    models.UserQuizRecord.user_id == uid
                ).count()
                diff = conditions["quiz_count"] - quiz_total
                if 0 < diff <= 5:
                    key = f"achievement:{ach.id}"
                    if key not in dismissed_set:
                        suggestions.append({
                            "type": "achievement",
                            "target_id": ach.id,
                            "icon": "trophy",
                            "title": "成就即将解锁",
                            "description": f"再做 {diff} 道题即可解锁「{ach.name}」！",
                            "action": "去练习",
                            "route": "/student/practice"
                        })
        except Exception:
            pass

    # 4. 打卡鼓励：如果今天未打卡
    today_str = datetime.now().strftime("%Y-%m-%d")
    today_checkin = db.query(models.CheckinRecord).filter(
        models.CheckinRecord.user_id == uid,
        models.CheckinRecord.checkin_date == today_str
    ).first()

    if not today_checkin and "checkin:0" not in dismissed_set:
        suggestions.append({
            "type": "checkin",
            "target_id": 0,
            "icon": "calendar",
            "title": "别忘了打卡",
            "description": "今天还没打卡哦，保持连续学习记录吧！",
            "action": "去打卡",
            "route": "/student/dashboard"
        })

    # 5. 学习建议：检查最近30分钟内是否有活跃的session
    thirty_min_ago = datetime.now() - timedelta(minutes=30)
    active_session = db.query(models.StudySession).filter(
        models.StudySession.user_id == uid,
        models.StudySession.start_time < thirty_min_ago,
        models.StudySession.end_time == None
    ).first()

    if active_session and "rest:0" not in dismissed_set:
        suggestions.append({
            "type": "rest",
            "target_id": 0,
            "icon": "coffee",
            "title": "该休息了",
            "description": "你已经连续学习超过30分钟了，站起来活动一下再继续吧！",
            "action": "知道了",
            "route": ""
        })

    # 限制最多5条
    return {"suggestions": suggestions[:5]}


@router.post("/suggestions/dismiss")
def dismiss_suggestion(
    req: DismissRequest,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """忽略某条建议"""
    # 检查是否已存在
    existing = db.query(models.AssistantSuggestionDismissed).filter(
        models.AssistantSuggestionDismissed.user_id == current_user.id,
        models.AssistantSuggestionDismissed.suggestion_type == req.suggestion_type,
        models.AssistantSuggestionDismissed.target_id == req.target_id
    ).first()

    if not existing:
        dismissed = models.AssistantSuggestionDismissed(
            user_id=current_user.id,
            suggestion_type=req.suggestion_type,
            target_id=req.target_id
        )
        db.add(dismissed)
        db.commit()

    return {"message": "已忽略"}
