"""复习计划工具函数

从 main.py 中提取的共享复习计划创建逻辑，
供错题管理(wrong_questions_api)和复习计划模块(main.py)共同使用。

复习策略：全部按遗忘曲线自动走，不依赖学生自评。
- 当天添加当天复习（immediate=True 时首次为今天）
- 后续节点固定间隔：1天 → 3天 → 7天 → 15天 → 30天
"""
from datetime import datetime, timedelta


def create_review_schedule(user_id: int, knowledge_point_id: int, db, immediate: bool = False):
    """
    根据遗忘曲线创建复习计划，不依赖学生自评。

    immediate=True 时，首次复习时间设为现在（当天添加当天复习）。
    否则首次复习为明天。

    固定间隔表：1天 → 3天 → 7天 → 15天 → 30天
    完成最后一个节点后标记为已完成。
    """
    import models  # 延迟导入避免循环依赖

    # 先清理该知识点旧的未完成计划，避免重复堆积
    db.query(models.ReviewSchedule).filter(
        models.ReviewSchedule.user_id == user_id,
        models.ReviewSchedule.knowledge_point_id == knowledge_point_id,
        models.ReviewSchedule.is_completed == False
    ).delete(synchronize_session=False)

    # 固定间隔表（天）
    ebbinghaus_days = [1, 3, 7, 15, 30]

    for i, days in enumerate(ebbinghaus_days):
        if i == 0 and immediate:
            # immediate 模式下首个节点：今天
            review_date = datetime.now()
        else:
            review_date = datetime.now() + timedelta(days=days)

        schedule = models.ReviewSchedule(
            user_id=user_id,
            knowledge_point_id=knowledge_point_id,
            next_review_date=review_date,
            review_count=i,
            is_completed=False
        )
        db.add(schedule)

    # 提交数据库事务，保存复习计划
    db.commit()
