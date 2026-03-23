# ========== 打卡活动相关接口 ==========

import auth

# 记录用户活动（用于打卡）
def record_user_activity(db: Session, user_id: int, activity_type: str):
    """记录用户活动（用于打卡）"""
    from datetime import datetime
    today = datetime.now().date()

    # 检查今天是否已记录过该类型活动
    existing = db.query(models.UserActivity).filter(
        models.UserActivity.user_id == user_id,
        models.UserActivity.activity_type == activity_type,
        func.date(models.UserActivity.activity_date) == today
    ).first()

    if not existing:
        activity = models.UserActivity(
            user_id=user_id,
            activity_type=activity_type,
            activity_date=datetime.now()
        )
        db.add(activity)
        db.commit()
        return True
    return False

@app.post("/activities/record")
def record_activity(
    activity_type: str,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """手动打卡"""
    recorded = record_user_activity(db, current_user.id, activity_type)
    return {"message": "打卡成功" if recorded else "今日已打卡"}

@app.get("/activities/streak")
def get_streak_info(db: Session = Depends(database.get_db), current_user: models.User = Depends(auth.get_current_user)):
    """获取用户连续打卡信息"""
    user_id = current_user.id

    # 获取所有活动记录，按日期去重并排序
    activities = db.query(
        func.date(models.UserActivity.activity_date).label('activity_date')
    ).filter(
        models.UserActivity.user_id == user_id
    ).distinct().order_by(func.date(models.UserActivity.activity_date).desc()).all()
    """获取用户连续打卡信息"""
    user_id = current_user.id
    
    # 获取所有活动记录，按日期去重并排序
    activities = db.query(
        func.date(models.UserActivity.activity_date).label('activity_date')
    ).filter(
        models.UserActivity.user_id == user_id
    ).distinct().order_by(func.date(models.UserActivity.activity_date).desc()).all()
    
    if not activities:
        return {
            "current_streak": 0,
            "longest_streak": 0,
            "last_activity_date": None,
            "today_checkedin": False
        }
    
    # 转换为日期列表
    dates = [activity[0] for activity in activities]
    from datetime import datetime, timedelta
    today = datetime.now().date()
    
    # 计算当前连续天数
    current_streak = 0
    if dates[0] == today:
        current_streak = 1
        for i in range(1, len(dates)):
            expected_date = today - timedelta(days=i)
            if dates[i] == expected_date:
                current_streak += 1
            else:
                break
    elif dates[0] == today - timedelta(days=1):
        current_streak = 1
        for i in range(1, len(dates)):
            expected_date = today - timedelta(days=i + 1)
            if dates[i] == expected_date:
                current_streak += 1
            else:
                break
    
    # 计算最长连续天数
    longest_streak = 0
    temp_streak = 1
    
    for i in range(len(dates) - 1):
        if dates[i] - dates[i + 1] == timedelta(days=1):
            temp_streak += 1
        else:
            longest_streak = max(longest_streak, temp_streak)
            temp_streak = 1
    
    longest_streak = max(longest_streak, temp_streak)
    
    # 检查今日是否已打卡
    today_checkedin = dates[0] == today if dates else False
    
    return {
        "current_streak": current_streak,
        "longest_streak": longest_streak,
        "last_activity_date": dates[0].isoformat() if dates else None,
        "today_checkedin": today_checkedin
    }
