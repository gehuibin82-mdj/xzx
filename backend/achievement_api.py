"""
成就系统 API 模块
路径前缀：/achievements/
功能：成就列表查询、成就解锁检测、自动成就触发
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from datetime import date, timedelta
import logging

import database
import auth
import models

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/achievements", tags=["成就系统"])

# ========== 内置成就定义 ==========

BUILT_IN_ACHIEVEMENTS = [
    {
        "code": "FIRST_FEYNMAN",
        "name": "费曼初学者",
        "description": "完成第一条费曼记录",
        "icon": "📝",
    },
    {
        "code": "FEYNMAN_10",
        "name": "费曼达人",
        "description": "累计完成10条费曼记录",
        "icon": "🧠",
    },
    {
        "code": "REVIEW_7",
        "name": "坚持复习",
        "description": "7天内完成过复习任务",
        "icon": "📅",
    },
    {
        "code": "CHECKIN_7",
        "name": "打卡一周",
        "description": "连续打卡7天",
        "icon": "🔥",
    },
    {
        "code": "CHECKIN_30",
        "name": "月度学霸",
        "description": "连续打卡30天",
        "icon": "🏆",
    },
    {
        "code": "WRONG_MASTER",
        "name": "错题终结者",
        "description": "解决50道错题",
        "icon": "⚡",
    },
]


def _ensure_achievements(db: Session):
    """确保内置成就已写入数据库"""
    for a in BUILT_IN_ACHIEVEMENTS:
        exists = db.query(models.Achievement).filter(
            models.Achievement.code == a["code"]
        ).first()
        if not exists:
            db.add(models.Achievement(
                code=a["code"],
                name=a["name"],
                description=a["description"],
                icon=a["icon"],
            ))
    db.commit()


def _check_and_unlock(db: Session, user_id: int):
    """检测并解锁用户已达成的成就"""
    _ensure_achievements(db)

    all_achievements = db.query(models.Achievement).all()
    unlocked_ids = {
        ua.achievement_id
        for ua in db.query(models.UserAchievement).filter(
            models.UserAchievement.user_id == user_id
        ).all()
    }

    newly_unlocked = []

    for ach in all_achievements:
        if ach.id in unlocked_ids:
            continue

        achieved = False

        if ach.code == "FIRST_FEYNMAN":
            cnt = db.query(models.FeynmanRecord).filter(
                models.FeynmanRecord.user_id == user_id
            ).count()
            achieved = cnt >= 1

        elif ach.code == "FEYNMAN_10":
            cnt = db.query(models.FeynmanRecord).filter(
                models.FeynmanRecord.user_id == user_id
            ).count()
            achieved = cnt >= 10

        elif ach.code == "REVIEW_7":
            # 过去7天有复习完成记录
            seven_days_ago = (date.today() - timedelta(days=7)).isoformat()
            cnt = db.query(models.ReviewSchedule).filter(
                models.ReviewSchedule.user_id == user_id,
                models.ReviewSchedule.is_completed == True,
            ).count()
            achieved = cnt >= 1

        elif ach.code in ("CHECKIN_7", "CHECKIN_30"):
            threshold = 7 if ach.code == "CHECKIN_7" else 30
            # 使用预计算的 streak_days 字段，避免逐日回查
            latest = db.query(models.CheckinRecord).filter(
                models.CheckinRecord.user_id == user_id
            ).order_by(models.CheckinRecord.checkin_date.desc()).first()
            if latest:
                today_str = date.today().strftime("%Y-%m-%d")
                yesterday_str = (date.today() - timedelta(days=1)).strftime("%Y-%m-%d")
                if latest.checkin_date in (today_str, yesterday_str):
                    streak = latest.streak_days or 1
                else:
                    streak = 0
            else:
                streak = 0
            achieved = streak >= threshold

        elif ach.code == "WRONG_MASTER":
            cnt = db.query(models.WrongQuestion).filter(
                models.WrongQuestion.user_id == user_id,
                models.WrongQuestion.is_mastered == True
            ).count()
            achieved = cnt >= 50

        if achieved:
            db.add(models.UserAchievement(
                user_id=user_id,
                achievement_id=ach.id
            ))
            newly_unlocked.append(ach.name)

    db.commit()
    return newly_unlocked


# ========== 接口 ==========

@router.get("/")
def get_achievements(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """获取所有成就及当前用户解锁状态"""
    _ensure_achievements(db)

    all_achievements = db.query(models.Achievement).all()
    unlocked_map = {
        ua.achievement_id: ua.unlocked_at
        for ua in db.query(models.UserAchievement).filter(
            models.UserAchievement.user_id == current_user.id
        ).all()
    }

    return [
        {
            "id": ach.id,
            "code": ach.code,
            "name": ach.name,
            "description": ach.description,
            "icon": ach.icon,
            "unlocked": ach.id in unlocked_map,
            "unlocked_at": (
                unlocked_map[ach.id].isoformat()
                if ach.id in unlocked_map else None
            )
        }
        for ach in all_achievements
    ]


@router.post("/check")
def check_achievements(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """检测并解锁当前用户已达成的成就"""
    newly_unlocked = _check_and_unlock(db, current_user.id)
    return {
        "newly_unlocked": newly_unlocked,
        "count": len(newly_unlocked),
        "message": f"解锁了 {len(newly_unlocked)} 个新成就！" if newly_unlocked else "暂无新成就解锁"
    }


def trigger_achievement_check(db: Session, user_id: int):
    """
    在关键操作完成后自动触发成就检测（供其他模块调用）。
    使用独立的数据库会话避免干扰主事务，失败不影响主操作。
    """
    try:
        _check_and_unlock(db, user_id)
    except Exception as e:
        logger.warning(f"自动成就检测失败（不影响主操作）: user_id={user_id}, error={e}")
