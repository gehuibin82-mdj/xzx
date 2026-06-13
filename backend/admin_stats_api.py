"""
管理员数据看板 & 学生详情增强 API 模块
路径前缀：/admin/stats/
功能：数据概览、活跃趋势、排行榜、科目覆盖、学生详情
"""
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func, distinct, Integer, Float
from typing import Optional
from datetime import datetime, timedelta, date

import models
from database import get_db
from auth import require_admin

router = APIRouter(prefix="/admin/stats", tags=["管理数据看板"])


# ==================== API 1：数据总览 ====================

@router.get("/overview")
def get_overview(
    db: Session = Depends(get_db),
    _: models.User = Depends(require_admin)
):
    """
    管理员数据总览
    - 总学生数、今日/本周/本月活跃数
    - 总学习时长、总答题数、费曼记录数、知识点总数
    """
    today = date.today()
    week_ago = today - timedelta(days=7)
    month_ago = today - timedelta(days=30)

    # 总学生数
    total_students = db.query(func.count(models.User.id)).filter(
        models.User.role == "student",
        models.User.is_active == True,
    ).scalar() or 0

    # 活跃用户数（使用 user_quiz_records 作为活跃指标，覆盖面最广）
    active_today = db.query(func.count(distinct(models.UserQuizRecord.user_id))).filter(
        func.date(models.UserQuizRecord.created_at) == today,
    ).scalar() or 0

    active_week = db.query(func.count(distinct(models.UserQuizRecord.user_id))).filter(
        func.date(models.UserQuizRecord.created_at) >= week_ago,
    ).scalar() or 0

    active_month = db.query(func.count(distinct(models.UserQuizRecord.user_id))).filter(
        func.date(models.UserQuizRecord.created_at) >= month_ago,
    ).scalar() or 0

    # 总学习时长（小时）— study_logs
    total_minutes = db.query(func.sum(models.StudyLog.duration_minutes)).scalar() or 0
    total_study_hours = round(total_minutes / 60, 1) if total_minutes else 0

    # 也加上 study_sessions 的时长
    total_seconds = db.query(func.sum(models.StudySession.duration_seconds)).scalar() or 0
    total_study_hours += round(total_seconds / 3600, 1) if total_seconds else 0

    # 总答题数
    total_questions = db.query(func.count(models.UserQuizRecord.id)).scalar() or 0

    # 费曼记录数
    total_feynman = db.query(func.count(models.FeynmanRecord.id)).scalar() or 0

    # 知识点总数
    total_kps = db.query(func.count(models.KnowledgePoint.id)).scalar() or 0

    return {
        "total_students": total_students,
        "active_today": active_today,
        "active_week": active_week,
        "active_month": active_month,
        "total_study_hours": total_study_hours,
        "total_questions_answered": total_questions,
        "total_feynman_records": total_feynman,
        "total_knowledge_points": total_kps,
    }


# ==================== API 2：活跃趋势 ====================

@router.get("/activity-trend")
def get_activity_trend(
    period: str = Query("week", description="时间范围：week=近7天, month=近30天"),
    db: Session = Depends(get_db),
    _: models.User = Depends(require_admin)
):
    """
    活跃趋势（按日聚合）
    - daily_active_users：每日活跃人数（有答题/费曼/自习记录）
    - daily_study_hours：每日学习时长（study_sessions 累计秒→小时）
    - daily_questions：每日答题数
    """
    if period == "month":
        days = 30
    else:
        days = 7

    today = date.today()
    dates = [(today - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(days - 1, -1, -1)]

    # 每日活跃用户：user_quiz_records（覆盖面最广）
    daily_active = db.query(
        func.date(models.UserQuizRecord.created_at).label("day"),
        func.count(distinct(models.UserQuizRecord.user_id)).label("active"),
    ).filter(
        func.date(models.UserQuizRecord.created_at) >= (today - timedelta(days=days - 1)),
    ).group_by(
        func.date(models.UserQuizRecord.created_at)
    ).all()

    # 每日学习时长：study_sessions（秒→小时）
    daily_study = db.query(
        func.date(models.StudySession.start_time).label("day"),
        func.sum(models.StudySession.duration_seconds).label("seconds"),
    ).filter(
        func.date(models.StudySession.start_time) >= (today - timedelta(days=days - 1)),
    ).group_by(
        func.date(models.StudySession.start_time)
    ).all()

    # 每日答题数
    daily_questions = db.query(
        func.date(models.UserQuizRecord.created_at).label("day"),
        func.count(models.UserQuizRecord.id).label("count"),
    ).filter(
        func.date(models.UserQuizRecord.created_at) >= (today - timedelta(days=days - 1)),
    ).group_by(
        func.date(models.UserQuizRecord.created_at)
    ).all()

    # 组装为字典方便查找
    active_map = {str(r.day): r.active for r in daily_active}
    study_map = {str(r.day): r.seconds for r in daily_study}
    questions_map = {str(r.day): r.count for r in daily_questions}

    daily_active_users = [active_map.get(d, 0) for d in dates]
    daily_study_hours = [
        round((study_map.get(d, 0) or 0) / 3600, 1) for d in dates
    ]
    daily_questions_list = [questions_map.get(d, 0) for d in dates]

    return {
        "dates": dates,
        "daily_active_users": daily_active_users,
        "daily_study_hours": daily_study_hours,
        "daily_questions": daily_questions_list,
    }


# ==================== API 3：排行榜 ====================

@router.get("/leaderboard")
def get_leaderboard(
    type: str = Query("study_time", description="排行类型：study_time/questions/streak"),
    limit: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
    _: models.User = Depends(require_admin)
):
    """
    管理员排行榜
    - study_time：按学习总时长排名（study_logs + study_sessions）
    - questions：按答题总数排名
    - streak：按连续打卡天数排名（使用预计算 streak_days）
    """
    if type == "study_time":
        # study_logs 聚合（分钟→小时）
        log_hours = db.query(
            models.StudyLog.user_id,
            func.sum(models.StudyLog.duration_minutes).label("minutes"),
        ).group_by(models.StudyLog.user_id).subquery()

        # study_sessions 聚合（秒→小时）
        session_hours = db.query(
            models.StudySession.user_id,
            func.sum(models.StudySession.duration_seconds).label("seconds"),
        ).group_by(models.StudySession.user_id).subquery()

        rows = db.query(
            models.User.id,
            models.User.username,
            (
                func.coalesce(func.cast(log_hours.c.minutes, Float) / 60, 0)
                + func.coalesce(func.cast(session_hours.c.seconds, Float) / 3600, 0)
            ).label("value"),
        ).outerjoin(log_hours, log_hours.c.user_id == models.User.id
        ).outerjoin(session_hours, session_hours.c.user_id == models.User.id
        ).filter(
            models.User.role == "student",
            models.User.is_active == True,
        ).order_by(
            (
                func.coalesce(func.cast(log_hours.c.minutes, Float) / 60, 0)
                + func.coalesce(func.cast(session_hours.c.seconds, Float) / 3600, 0)
            ).desc()
        ).limit(limit).all()

    elif type == "questions":
        rows = db.query(
            models.User.id,
            models.User.username,
            func.count(models.UserQuizRecord.id).label("value"),
        ).join(
            models.UserQuizRecord, models.UserQuizRecord.user_id == models.User.id
        ).filter(
            models.User.role == "student",
            models.User.is_active == True,
        ).group_by(
            models.User.id,
            models.User.username,
        ).order_by(
            func.count(models.UserQuizRecord.id).desc()
        ).limit(limit).all()

    elif type == "streak":
        # 使用预计算的 streak_days 字段
        today_str = date.today().strftime("%Y-%m-%d")
        yesterday_str = (date.today() - timedelta(days=1)).strftime("%Y-%m-%d")

        # 子查询：每个用户最新的打卡记录
        latest_checkin = (
            db.query(
                models.CheckinRecord.user_id,
                func.max(models.CheckinRecord.checkin_date).label("latest_date"),
            )
            .group_by(models.CheckinRecord.user_id)
            .subquery()
        )

        rows = db.query(
            models.User.id,
            models.User.username,
            models.CheckinRecord.streak_days.label("value"),
        ).join(
            latest_checkin, latest_checkin.c.user_id == models.User.id
        ).join(
            models.CheckinRecord,
            (models.CheckinRecord.user_id == latest_checkin.c.user_id)
            & (models.CheckinRecord.checkin_date == latest_checkin.c.latest_date),
        ).filter(
            models.User.role == "student",
            models.User.is_active == True,
            latest_checkin.c.latest_date.in_([today_str, yesterday_str]),
            models.CheckinRecord.streak_days > 0,
        ).order_by(
            models.CheckinRecord.streak_days.desc()
        ).limit(limit).all()

    else:
        raise HTTPException(status_code=400, detail=f"不支持的排行类型: {type}")

    return {
        "type": type,
        "leaderboard": [
            {
                "user_id": r.id,
                "username": r.username,
                "value": round(float(r.value), 1) if r.value else 0,
                "avatar": None,
            }
            for r in rows
        ],
    }


# ==================== API 4：科目覆盖 ====================

@router.get("/subject-coverage")
def get_subject_coverage(
    db: Session = Depends(get_db),
    _: models.User = Depends(require_admin)
):
    """
    科目知识点覆盖统计
    - 每个科目：总知识点数、被学习过的知识点数、覆盖率
    """
    # 每个科目总知识点数
    kp_counts = db.query(
        models.Subject.id.label("subject_id"),
        models.Subject.name.label("subject_name"),
        func.count(models.KnowledgePoint.id).label("total_kps"),
    ).join(
        models.KnowledgePoint, models.KnowledgePoint.subject_id == models.Subject.id
    ).group_by(
        models.Subject.id,
        models.Subject.name,
    ).subquery()

    # 每个科目被学习过的知识点数（feynman_records DISTINCT）
    studied = db.query(
        models.Subject.id.label("subject_id"),
        func.count(distinct(models.FeynmanRecord.knowledge_point_id)).label("studied_kps"),
    ).join(
        models.KnowledgePoint, models.KnowledgePoint.id == models.FeynmanRecord.knowledge_point_id
    ).join(
        models.Subject, models.Subject.id == models.KnowledgePoint.subject_id
    ).group_by(
        models.Subject.id
    ).subquery()

    rows = db.query(
        kp_counts.c.subject_id,
        kp_counts.c.subject_name,
        kp_counts.c.total_kps,
        func.coalesce(studied.c.studied_kps, 0).label("studied_kps"),
    ).outerjoin(
        studied, studied.c.subject_id == kp_counts.c.subject_id
    ).order_by(
        kp_counts.c.subject_id
    ).all()

    return {
        "subjects": [
            {
                "id": r.subject_id,
                "name": r.subject_name,
                "total_kps": r.total_kps,
                "studied_kps": r.studied_kps,
                "coverage_rate": round(r.studied_kps / r.total_kps * 100, 1) if r.total_kps > 0 else 0,
            }
            for r in rows
        ]
    }


# ==================== API 5：学生详情 ====================

@router.get("/student/{user_id}")
def get_student_detail(
    user_id: int,
    db: Session = Depends(get_db),
    _: models.User = Depends(require_admin)
):
    """
    单个学生详细数据面板
    - 基础信息、学习时长、答题统计、掌握度
    - 近7天学习时间折线数据
    - 错题按科目分布
    - 知识点掌握分布
    """
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")

    today = date.today()

    # --- 学习时长 ---
    total_minutes = db.query(func.sum(models.StudyLog.duration_minutes)).filter(
        models.StudyLog.user_id == user_id
    ).scalar() or 0
    total_seconds = db.query(func.sum(models.StudySession.duration_seconds)).filter(
        models.StudySession.user_id == user_id
    ).scalar() or 0
    total_study_hours = round(total_minutes / 60 + total_seconds / 3600, 1)

    # --- 答题统计 ---
    quiz_row = db.query(
        func.count(models.UserQuizRecord.id).label("total"),
        func.sum(func.cast(models.UserQuizRecord.is_correct, Integer)).label("correct"),
    ).filter(
        models.UserQuizRecord.user_id == user_id
    ).first()
    total_questions = quiz_row.total or 0
    correct_count = int(quiz_row.correct or 0)
    quiz_accuracy = round(correct_count / total_questions * 100, 1) if total_questions > 0 else 0

    # --- 掌握度 ---
    mastered_kps = db.query(func.count(distinct(models.FeynmanRecord.knowledge_point_id))).filter(
        models.FeynmanRecord.user_id == user_id,
        models.FeynmanRecord.self_score >= 7,
    ).scalar() or 0

    learning_kps = db.query(func.count(distinct(models.FeynmanRecord.knowledge_point_id))).filter(
        models.FeynmanRecord.user_id == user_id,
        models.FeynmanRecord.self_score < 7,
    ).scalar() or 0

    # --- 错题数（未掌握） ---
    wrong_remaining = db.query(func.count(models.WrongQuestion.id)).filter(
        models.WrongQuestion.user_id == user_id,
        models.WrongQuestion.is_mastered == False,
    ).scalar() or 0

    # --- 连续打卡天数 ---
    latest_checkin = db.query(models.CheckinRecord).filter(
        models.CheckinRecord.user_id == user_id
    ).order_by(models.CheckinRecord.checkin_date.desc()).first()

    streak_days = 0
    if latest_checkin:
        today_str = today.strftime("%Y-%m-%d")
        yesterday_str = (today - timedelta(days=1)).strftime("%Y-%m-%d")
        if latest_checkin.checkin_date in (today_str, yesterday_str):
            streak_days = latest_checkin.streak_days or 1

    checkin_total = db.query(func.count(models.CheckinRecord.id)).filter(
        models.CheckinRecord.user_id == user_id
    ).scalar() or 0

    # --- 近7天学习时间（按日聚合，分钟） ---
    dates_7d = [(today - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(6, -1, -1)]

    # 从 study_sessions 聚合（秒→分钟）
    daily_sessions = db.query(
        func.date(models.StudySession.start_time).label("day"),
        func.sum(models.StudySession.duration_seconds).label("seconds"),
    ).filter(
        models.StudySession.user_id == user_id,
        func.date(models.StudySession.start_time) >= (today - timedelta(days=6)),
    ).group_by(
        func.date(models.StudySession.start_time)
    ).all()

    # 从 study_logs 聚合
    daily_logs = db.query(
        func.date(models.StudyLog.study_date).label("day"),
        func.sum(models.StudyLog.duration_minutes).label("minutes"),
    ).filter(
        models.StudyLog.user_id == user_id,
        func.date(models.StudyLog.study_date) >= (today - timedelta(days=6)),
    ).group_by(
        func.date(models.StudyLog.study_date)
    ).all()

    session_map = {str(r.day): (r.seconds or 0) / 60 for r in daily_sessions}
    log_map = {str(r.day): (r.minutes or 0) for r in daily_logs}

    recent_7days_study_minutes = [
        round(session_map.get(d, 0) + log_map.get(d, 0)) for d in dates_7d
    ]

    # --- 错题按科目分布 ---
    wrong_by_subject = db.query(
        models.Subject.name.label("subject_name"),
        func.count(models.WrongQuestion.id).label("wrong_count"),
    ).join(
        models.KnowledgePoint, models.KnowledgePoint.id == models.WrongQuestion.knowledge_point_id
    ).join(
        models.Subject, models.Subject.id == models.KnowledgePoint.subject_id
    ).filter(
        models.WrongQuestion.user_id == user_id,
        models.WrongQuestion.is_mastered == False,
        models.WrongQuestion.knowledge_point_id.isnot(None),
    ).group_by(
        models.Subject.name
    ).order_by(
        func.count(models.WrongQuestion.id).desc()
    ).limit(5).all()

    top_wrong_subjects = [
        {"subject_name": r.subject_name, "wrong_count": r.wrong_count}
        for r in wrong_by_subject
    ]

    # --- 知识点掌握分布 ---
    total_all_kps = db.query(func.count(models.KnowledgePoint.id)).scalar() or 0
    all_studied_kps = mastered_kps + learning_kps

    kp_mastery_distribution = {
        "mastered": mastered_kps,
        "learning": learning_kps,
        "not_started": max(0, total_all_kps - all_studied_kps),
    }

    return {
        "user_id": user.id,
        "username": user.username,
        "created_at": user.created_at.strftime("%Y-%m-%d %H:%M:%S") if user.created_at else "",
        "total_study_hours": total_study_hours,
        "total_questions": total_questions,
        "quiz_accuracy": quiz_accuracy,
        "mastered_kps": mastered_kps,
        "learning_kps": learning_kps,
        "wrong_remaining": wrong_remaining,
        "streak_days": streak_days,
        "checkin_total": checkin_total,
        "recent_7days_study_minutes": recent_7days_study_minutes,
        "top_wrong_subjects": top_wrong_subjects,
        "kp_mastery_distribution": kp_mastery_distribution,
    }


# ==================== API 6：学生费曼学习历史 ====================

import json as json_module

@router.get("/student/{user_id}/redo-history")
def get_student_redo_history(
    user_id: int,
    wrong_question_id: Optional[int] = Query(None, description="指定错题ID，不传则返回该学生所有历史"),
    limit: int = Query(50, ge=1, le=200, description="返回条数限制"),
    offset: int = Query(0, ge=0, description="分页偏移"),
    db: Session = Depends(get_db),
    _: models.User = Depends(require_admin)
):
    """
    查看学生的费曼学习历史记录
    
    - 每次讲解内容、重做答案、AI评判结果
    - 方便老师了解学生对每道题的掌握过程
    """
    try:
        # 检查用户是否存在
        user = db.query(models.User).filter(models.User.id == user_id).first()
        if not user:
            raise HTTPException(status_code=404, detail="用户不存在")
        
        # 检查表是否存在
        try:
            # 构建查询 - 使用 joinedload 预加载关联
            query = db.query(models.WrongQuestionRedoHistory).options(
                joinedload(models.WrongQuestionRedoHistory.wrong_question)
            ).filter(
                models.WrongQuestionRedoHistory.user_id == user_id
            )
        except Exception as e:
            # 如果表不存在或模型有问题，返回空列表
            print(f"[WARN] 查询 WrongQuestionRedoHistory 失败: {e}")
            return {
                "total": 0,
                "limit": limit,
                "offset": offset,
                "history": []
            }
        
        if wrong_question_id:
            query = query.filter(models.WrongQuestionRedoHistory.wrong_question_id == wrong_question_id)
        
        # 按时间倒序
        query = query.order_by(models.WrongQuestionRedoHistory.created_at.desc())
        
        # 总数
        total = query.count()
        
        # 分页
        records = query.offset(offset).limit(limit).all()
        
        # 组装结果
        history_list = []
        for r in records:
            # 解析 weakness_found JSON
            weakness_found = []
            if r.weakness_found:
                try:
                    weakness_found = json_module.loads(r.weakness_found) if isinstance(r.weakness_found, str) else r.weakness_found
                except:
                    weakness_found = []
            
            # 获取关联的错题信息
            wq_info = {}
            try:
                wq = r.wrong_question
                if wq:
                    # 安全截取字符串，处理特殊字符
                    question_text = wq.question or ""
                    if len(question_text) > 200:
                        question_text = question_text[:200] + "..."
                    wq_info = {
                        "question": question_text,
                        "correct_answer": wq.correct_answer or "",
                        "subject_name": wq.subject.name if wq.subject else "",
                        "knowledge_point_name": wq.knowledge_point.title if wq.knowledge_point else "",  # 使用 title 而非 name
                    }
            except Exception as e:
                print(f"[WARN] 获取错题信息失败: {e}")
                wq_info = {}
            
            history_list.append({
                "id": r.id,
                "wrong_question_id": r.wrong_question_id,
                "explanation": r.explanation or "",
                "redo_answer": r.redo_answer or "",
                "redo_answer_image_url": r.redo_answer_image_url or "",
                "is_correct": r.is_correct,
                "ai_analysis": r.ai_analysis or "",
                "weakness_found": weakness_found,
                "guidance": r.guidance or "",
                "encouragement": r.encouragement or "",
                "explanation_quality": r.explanation_quality or "",
                "explanation_feedback": r.explanation_feedback or "",
                "study_duration_seconds": r.study_duration_seconds or 0,
                "created_at": r.created_at.strftime("%Y-%m-%d %H:%M:%S") if r.created_at else "",
                "wrong_question": wq_info,
            })
        
        return {
            "total": total,
            "limit": limit,
            "offset": offset,
            "history": history_list,
        }
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"服务器内部错误: {str(e)}")
    
    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "history": history_list,
    }


@router.get("/wrong-question/{wrong_question_id}/redo-history")
def get_wrong_question_redo_history(
    wrong_question_id: int,
    db: Session = Depends(get_db),
    _: models.User = Depends(require_admin)
):
    """
    查看某道错题的完整学习历史
    
    - 该错题的所有重做记录
    - 学生每次的讲解、答案、AI反馈
    """
    try:
        # 检查错题是否存在
        wq = db.query(models.WrongQuestion).filter(models.WrongQuestion.id == wrong_question_id).first()
        if not wq:
            raise HTTPException(status_code=404, detail="错题不存在")
        
        # 查询历史记录
        try:
            records = db.query(models.WrongQuestionRedoHistory).options(
                joinedload(models.WrongQuestionRedoHistory.user)
            ).filter(
                models.WrongQuestionRedoHistory.wrong_question_id == wrong_question_id
            ).order_by(models.WrongQuestionRedoHistory.created_at.asc()).all()
        except Exception as e:
            print(f"[WARN] 查询历史记录失败: {e}")
            records = []
        
        history_list = []
        for r in records:
            weakness_found = []
            if r.weakness_found:
                try:
                    import json
                    weakness_found = json.loads(r.weakness_found) if isinstance(r.weakness_found, str) else r.weakness_found
                except:
                    weakness_found = []
            
            history_list.append({
                "id": r.id,
                "user_id": r.user_id,
                "username": r.user.username if r.user else "",
                "explanation": r.explanation or "",
                "redo_answer": r.redo_answer or "",
                "redo_answer_image_url": r.redo_answer_image_url or "",
                "is_correct": r.is_correct,
                "ai_analysis": r.ai_analysis or "",
                "weakness_found": weakness_found,
                "guidance": r.guidance or "",
                "encouragement": r.encouragement or "",
                "explanation_quality": r.explanation_quality or "",
                "explanation_feedback": r.explanation_feedback or "",
                "study_duration_seconds": r.study_duration_seconds or 0,
                "created_at": r.created_at.strftime("%Y-%m-%d %H:%M:%S") if r.created_at else "",
            })
        
        return {
            "wrong_question": {
                "id": wq.id,
                "question": wq.question or "",
                "correct_answer": wq.correct_answer or "",
                "my_answer": wq.my_answer or "",
                "analysis": wq.analysis or "",
                "subject_name": wq.subject.name if wq.subject else "",
                "knowledge_point_name": wq.knowledge_point.title if wq.knowledge_point else "",
                "is_mastered": wq.is_mastered,
                "redo_count": wq.redo_count or 0,
            },
            "history_count": len(history_list),
            "history": history_list,
        }
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"服务器内部错误: {str(e)}")
