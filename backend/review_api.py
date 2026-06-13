"""
艾宾浩斯遗忘曲线复习系统 API

核心规则：
- 每日复习 = min(每日上限, 今日新增 + 到期错题)
- 优先级：今日新增 > 到期错题
- 默认工作日每科上限10，周末15（用户可自定义）
- 遗忘曲线间隔：3天 → 7天 → 14天 → 30天 → 完成
- 队列一旦生成，当天不再变化（幂等性，除非主动重新生成）
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy import or_
from datetime import datetime, timedelta
from typing import Optional
import models
import database
import auth
from constants import EBBINGHAUS_INTERVAL_DAYS, EBBINGHAUS_DAILY_LIMIT_WEEKDAY, EBBINGHAUS_DAILY_LIMIT_WEEKEND, SM2_MIN_EASINESS, SM2_DEFAULT_EASINESS, SM2_MASTERY_THRESHOLD

router = APIRouter(prefix="/review", tags=["艾宾浩斯复习"])


class ReviewActionRequest(BaseModel):
    wrong_question_id: int
    quality: int = 3  # SM-2 评分 0-4，默认3（比较轻松）

class ReviewSettingRequest(BaseModel):
    daily_limit: int  # 每科每日复习上限，0=使用默认值


def _is_weekend() -> bool:
    """判断今天是否周末（周六/周日）"""
    return datetime.now().weekday() >= 5  # 5=周六, 6=周日


def _today_str() -> str:
    """返回今天的日期字符串 YYYY-MM-DD"""
    return datetime.now().strftime("%Y-%m-%d")


def _get_user_limit(user: models.User) -> int:
    """获取用户每科每日复习上限"""
    if user.review_daily_limit and user.review_daily_limit > 0:
        return user.review_daily_limit
    return EBBINGHAUS_DAILY_LIMIT_WEEKEND if _is_weekend() else EBBINGHAUS_DAILY_LIMIT_WEEKDAY


@router.get("/settings")
def get_review_settings(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """获取用户复习设置"""
    user_limit = current_user.review_daily_limit or 0
    default_limit = EBBINGHAUS_DAILY_LIMIT_WEEKEND if _is_weekend() else EBBINGHAUS_DAILY_LIMIT_WEEKDAY
    effective_limit = user_limit if user_limit > 0 else default_limit

    return {
        "code": 200,
        "data": {
            "daily_limit": user_limit,        # 用户自定义值，0=使用默认
            "default_limit": default_limit,    # 今日默认值
            "effective_limit": effective_limit, # 实际生效值
            "is_weekend": _is_weekend(),
            "weekday_default": EBBINGHAUS_DAILY_LIMIT_WEEKDAY,
            "weekend_default": EBBINGHAUS_DAILY_LIMIT_WEEKEND
        }
    }


@router.post("/settings")
def update_review_settings(
    req: ReviewSettingRequest,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """更新用户复习设置（每科每日上限）"""
    if req.daily_limit < 0:
        raise HTTPException(status_code=400, detail="每日上限不能为负数")
    if req.daily_limit > 50:
        raise HTTPException(status_code=400, detail="每日上限不能超过50")

    current_user.review_daily_limit = req.daily_limit
    db.commit()

    effective = _get_user_limit(current_user)
    return {
        "code": 200,
        "message": "设置已更新",
        "data": {
            "daily_limit": req.daily_limit,
            "effective_limit": effective
        }
    }


@router.post("/regenerate-today")
def regenerate_today_review(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """
    重新生成今日复习队列（清除今日已有队列，按当前设置重新生成）

    使用场景：用户修改了每日上限后，点击"重新推荐"
    """
    user_id = current_user.id
    today = _today_str()

    # 删除今日已有的未完成复习记录（保留已完成的）
    deleted = db.query(models.DailyReview).filter(
        models.DailyReview.user_id == user_id,
        models.DailyReview.review_date == today,
        models.DailyReview.is_completed == False
    ).delete()

    db.commit()

    # 按当前设置重新生成
    result = _generate_today_review_logic(db, current_user)

    return {
        "code": 200,
        "message": f"已重新生成（清除{deleted}条未完成记录，新生成{result['data']['generated']}条）",
        "data": {
            **result["data"],
            "cleared": deleted
        }
    }


@router.post("/init-history")
def init_history_reviews(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """
    初始化历史错题的复习日期

    将所有 next_review_date 为 null 的未掌握错题设置为今天
    这样它们就会立即进入今日复习队列
    """
    user_id = current_user.id

    # 查找所有 next_review_date 为 null 的历史错题
    null_date_count = db.query(models.WrongQuestion).filter(
        models.WrongQuestion.user_id == user_id,
        models.WrongQuestion.review_complete == False,
        models.WrongQuestion.next_review_date == None
    ).count()

    if null_date_count > 0:
        # 批量更新：将这些错题的 next_review_date 设置为今天
        db.query(models.WrongQuestion).filter(
            models.WrongQuestion.user_id == user_id,
            models.WrongQuestion.review_complete == False,
            models.WrongQuestion.next_review_date == None
        ).update(
            {models.WrongQuestion.next_review_date: datetime.now()},
            synchronize_session=False
        )
        db.commit()

    return {
        "code": 200,
        "message": f"已初始化 {null_date_count} 道历史错题的复习日期",
        "data": {
            "initialized_count": null_date_count
        }
    }


def _generate_today_review_logic(db: Session, current_user: models.User) -> dict:
    user_id = current_user.id
    today = _today_str()
    limit_per_subject = _get_user_limit(current_user)
    today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    today_end = today_start + timedelta(days=1)

    # 1. 今日新增未掌握错题
    new_unmastered = db.query(models.WrongQuestion).filter(
        models.WrongQuestion.user_id == user_id,
        models.WrongQuestion.review_complete == False,
        models.WrongQuestion.created_at >= today_start,
        models.WrongQuestion.created_at < today_end
    ).all()

    # 2. 到期未掌握错题（排除今日新增）
    new_ids = {q.id for q in new_unmastered}
    due_query = db.query(models.WrongQuestion).filter(
        models.WrongQuestion.user_id == user_id,
        models.WrongQuestion.review_complete == False,
        or_(
            models.WrongQuestion.next_review_date == None,
            models.WrongQuestion.next_review_date < today_end
        ),
    )
    if new_ids:
        due_query = due_query.filter(~models.WrongQuestion.id.in_(new_ids))
    due_unmastered = due_query.order_by(models.WrongQuestion.next_review_date.asc()).all()

    # 按科目分组：新增优先，到期补足，每科最多limit_per_subject道
    subject_groups = {}
    for q in new_unmastered:
        sid = q.subject_id or 0
        subject_groups.setdefault(sid, {"new": [], "due": []})
        subject_groups[sid]["new"].append(q)
    for q in due_unmastered:
        sid = q.subject_id or 0
        subject_groups.setdefault(sid, {"new": [], "due": []})
        subject_groups[sid]["due"].append(q)

    inserted = 0
    subject_stats = {}

    for sid, group in subject_groups.items():
        # 新增优先，到期补足
        candidates = group["new"] + group["due"]
        to_add = candidates[:limit_per_subject]
        count = 0

        for q in to_add:
            exists = db.query(models.DailyReview).filter(
                models.DailyReview.user_id == user_id,
                models.DailyReview.wrong_question_id == q.id,
                models.DailyReview.review_date == today
            ).first()
            if not exists:
                db.add(models.DailyReview(
                    user_id=user_id, wrong_question_id=q.id,
                    subject_id=sid, review_date=today, is_completed=False
                ))
                count += 1
                inserted += 1

        new_count = sum(1 for q in to_add if q in group["new"])
        due_count = len(to_add) - new_count
        subject_stats[sid] = {
            "subject_id": sid, "total": count,
            "new": new_count, "due": due_count
        }

    db.commit()

    return {
        "code": 200,
        "message": f"今日复习队列已生成（每科上限={limit_per_subject}）",
        "data": {
            "generated": inserted,
            "limit_per_subject": limit_per_subject,
            "subject_stats": subject_stats
        }
    }


@router.post("/generate-today")
def generate_today_review(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """
    生成今日复习队列（幂等：若已生成则直接返回）

    逻辑：
    1. 若今日已生成 → 直接返回今日数据
    2. 获取用户自定义上限（0=使用默认工作日10/周末15）
    3. 查询"今日新增错题"
    4. 查询"到期错题"（按next_review_date排序）
    5. 按科目组装队列（新增优先 + 到期补足）
    6. 插入 daily_reviews
    """
    user_id = current_user.id
    today = _today_str()

    # 检查今天是否已生成过
    existing_count = db.query(models.DailyReview).filter(
        models.DailyReview.user_id == user_id,
        models.DailyReview.review_date == today
    ).count()

    if existing_count > 0:
        # 已生成，直接返回今日数据
        return _get_today_overview_data(db, user_id, today)

    return _generate_today_review_logic(db, current_user)


@router.get("/today/overview")
def get_today_overview(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """今日复习概览"""
    user_id = current_user.id
    today = _today_str()
    return _get_today_overview_data(db, user_id, today)


def _get_today_overview_data(db: Session, user_id: int, today: str) -> dict:
    """获取今日复习概览数据"""
    reviews = db.query(models.DailyReview).filter(
        models.DailyReview.user_id == user_id,
        models.DailyReview.review_date == today
    ).all()

    actual_total = len(reviews)
    completed = sum(1 for r in reviews if r.is_completed)

    # 按科目分组统计
    subject_stats = {}
    for r in reviews:
        sid = r.subject_id or 0
        if sid not in subject_stats:
            subject_stats[sid] = {"subject_id": sid, "total": 0, "completed": 0, "items": []}
        subject_stats[sid]["total"] += 1
        if r.is_completed:
            subject_stats[sid]["completed"] += 1
        subject_stats[sid]["items"].append({
            "review_id": r.id,
            "wrong_question_id": r.wrong_question_id,
            "is_completed": r.is_completed
        })

    # 获取科目名称
    for sid in subject_stats:
        if sid:
            sub = db.query(models.Subject).filter(models.Subject.id == sid).first()
            subject_stats[sid]["subject_name"] = sub.name if sub else "未分类"
        else:
            subject_stats[sid]["subject_name"] = "未分类"

    # 获取用户自定义上限
    user = db.query(models.User).filter(models.User.id == user_id).first()
    user_limit = user.review_daily_limit if user else 0
    effective_limit = _get_user_limit(user) if user else (EBBINGHAUS_DAILY_LIMIT_WEEKEND if _is_weekend() else EBBINGHAUS_DAILY_LIMIT_WEEKDAY)

    return {
        "code": 200,
        "data": {
            "total": actual_total,
            "completed": completed,     # 已完成数
            "actual_total": actual_total,  # 实际队列中的任务数
            "by_subject": list(subject_stats.values()),
            "is_weekend": _is_weekend(),
            "limit_per_subject": effective_limit,
            "user_daily_limit": user_limit
        }
    }


@router.get("/today")
def get_today_reviews(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """获取今日复习列表（按科目分组，新增优先排序）"""
    user_id = current_user.id
    today = _today_str()

    reviews = db.query(models.DailyReview).filter(
        models.DailyReview.user_id == user_id,
        models.DailyReview.review_date == today
    ).all()

    # 批量查询关联的错题和科目
    wq_ids = [r.wrong_question_id for r in reviews]
    subject_ids = list(set(r.subject_id for r in reviews if r.subject_id))

    # 批量查询错题
    wrong_questions_map = {}
    if wq_ids:
        wqs = db.query(models.WrongQuestion).filter(models.WrongQuestion.id.in_(wq_ids)).all()
        wrong_questions_map = {q.id: q for q in wqs}

    # 批量查询科目
    subjects_map = {}
    if subject_ids:
        subs = db.query(models.Subject).filter(models.Subject.id.in_(subject_ids)).all()
        subjects_map = {s.id: s.name for s in subs}

    # 构建结果（按科目分组）
    result_by_subject = {}
    for r in reviews:
        wq = wrong_questions_map.get(r.wrong_question_id)
        if not wq:
            continue

        sid = r.subject_id or 0
        subject_name = subjects_map.get(sid, "未分类")

        if sid not in result_by_subject:
            result_by_subject[sid] = {
                "subject_id": sid,
                "subject_name": subject_name,
                "items": []
            }

        # 判断是否今日新增
        today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        today_end = today_start + timedelta(days=1)
        is_new = (wq.created_at and today_start <= wq.created_at < today_end)

        result_by_subject[sid]["items"].append({
            "review_id": r.id,
            "wrong_question_id": wq.id,
            "question": wq.question or "",
            "image_url": wq.image_url or "",
            "my_answer": wq.my_answer or "",
            "correct_answer": wq.correct_answer or "",
            "analysis": wq.analysis or "",
            "review_count": wq.review_count,
            "is_completed": r.is_completed,
            "is_new": is_new,
            "knowledge_point_id": wq.knowledge_point_id,
            "easiness_factor": round(wq.easiness_factor or SM2_DEFAULT_EASINESS, 2),
            "consecutive_correct": wq.consecutive_correct or 0,
            "current_interval": wq.current_interval or 1,
        })

    # 获取用户每日上限
    user = db.query(models.User).filter(models.User.id == user_id).first()
    effective_limit = _get_user_limit(user) if user else (EBBINGHAUS_DAILY_LIMIT_WEEKEND if _is_weekend() else EBBINGHAUS_DAILY_LIMIT_WEEKDAY)

    # 每个科目内：新增优先，未完成优先
    for sid in result_by_subject:
        items = result_by_subject[sid]["items"]
        items.sort(key=lambda x: (x["is_completed"], not x["is_new"]))
        # total 使用实际队列数（不超过每日上限）
        result_by_subject[sid]["total"] = min(len(items), effective_limit)
        result_by_subject[sid]["completed"] = sum(1 for item in items if item["is_completed"])
        result_by_subject[sid]["new_count"] = sum(1 for item in items if item["is_new"])

    # 查询用户所有有错题的学科（不管有没有复习任务）
    all_user_subjects = db.query(models.WrongQuestion.subject_id).filter(
        models.WrongQuestion.user_id == user_id,
        models.WrongQuestion.subject_id != None
    ).distinct().all()
    all_subject_ids = [s[0] for s in all_user_subjects]

    # 获取这些学科的信息，补充到结果中（显示没有复习任务的学科）
    if all_subject_ids:
        all_subjects = db.query(models.Subject).filter(models.Subject.id.in_(all_subject_ids)).all()
        for sub in all_subjects:
            if sub.id not in result_by_subject:
                result_by_subject[sub.id] = {
                    "subject_id": sub.id,
                    "subject_name": sub.name,
                    "items": [],
                    "total": 0,  # 没有复习任务则显示0
                    "completed": 0,
                    "new_count": 0
                }

    return {
        "code": 200,
        "data": {
            "date": today,
            "subjects": list(result_by_subject.values()),
            "total": len(reviews),
            "completed": sum(1 for r in reviews if r.is_completed),
            "actual_total": len(reviews),
            "limit_per_subject": effective_limit
        }
    }


@router.post("/complete")
def complete_review(
    req: ReviewActionRequest,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """
    完成一次复习（SM-2 间隔重复算法）

    quality 评分：
    0 = 完全忘了
    1 = 有印象但错了
    2 = 想了一会儿才对
    3 = 比较轻松
    4 = 秒答
    """
    wrong_question_id = req.wrong_question_id
    quality = max(0, min(4, req.quality))
    user_id = current_user.id
    today = _today_str()
    today_dt = datetime.now()

    review = db.query(models.DailyReview).filter(
        models.DailyReview.user_id == user_id,
        models.DailyReview.wrong_question_id == wrong_question_id,
        models.DailyReview.review_date == today
    ).first()

    if not review:
        raise HTTPException(status_code=404, detail="今日复习记录不存在")

    if review.is_completed:
        return {"code": 200, "message": "该错题今日已完成复习", "data": {"already_completed": True}}

    wq = db.query(models.WrongQuestion).filter(
        models.WrongQuestion.id == wrong_question_id,
        models.WrongQuestion.user_id == user_id
    ).first()

    if not wq:
        raise HTTPException(status_code=404, detail="错题不存在")

    try:
        review.is_completed = True
        review.completed_at = today_dt

        wq.review_count += 1
        wq.last_review_date = today_dt

        # SM-2 算法核心
        ef = wq.easiness_factor or SM2_DEFAULT_EASINESS
        cc = wq.consecutive_correct or 0
        interval = wq.current_interval or 1

        if quality < 2:
            # 答错了：重置连续正确，间隔回到1天
            cc = 0
            interval = 1
            wq.is_mastered = False
            wq.status = "unmastered"
            wq.review_complete = False
        else:
            # 答对了：连续正确+1，计算新间隔
            cc += 1
            if cc == 1:
                interval = 1
            elif cc == 2:
                interval = 3
            else:
                interval = max(1, round(interval * ef))

        # 更新 easiness_factor
        ef = ef + (0.1 - (4 - quality) * (0.08 + (4 - quality) * 0.02))
        ef = max(SM2_MIN_EASINESS, ef)

        wq.easiness_factor = round(ef, 2)
        wq.consecutive_correct = cc
        wq.current_interval = interval

        # 判断是否掌握
        if cc >= SM2_MASTERY_THRESHOLD and quality >= 3:
            wq.review_complete = True
            wq.next_review_date = None
            wq.is_mastered = True
            wq.status = "mastered"
            next_review_str = f"已掌握！连续{cc}次答对"
        else:
            wq.next_review_date = today_dt + timedelta(days=interval)
            wq.is_mastered = False
            wq.status = "unmastered"
            wq.review_complete = False
            next_review_str = f"{interval}天后复习"

        db.commit()

        return {
            "code": 200,
            "message": "复习完成",
            "data": {
                "wrong_question_id": wrong_question_id,
                "quality": quality,
                "review_count": wq.review_count,
                "consecutive_correct": cc,
                "easiness_factor": round(ef, 2),
                "current_interval": interval,
                "review_complete": wq.review_complete,
                "is_mastered": wq.is_mastered,
                "next_review": next_review_str,
                "next_review_date": wq.next_review_date.isoformat() if wq.next_review_date else None
            }
        }
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"更新失败: {str(e)}")


@router.post("/fail")
def fail_review(
    req: ReviewActionRequest,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """
    "不会"回退机制（等同于 SM-2 quality=0）
    """
    req.quality = 0
    return complete_review(req, db, current_user)
