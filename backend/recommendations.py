"""
智能推荐系统
基于学习历史推荐相关知识点
"""

from fastapi import APIRouter, Depends, Query
from typing import Optional, List, Dict, Any
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import func, and_
from collections import defaultdict

import models
import database
import auth

router = APIRouter(prefix="/recommendations", tags=["智能推荐"])


def calculate_relevance_score(
    target_kp: models.KnowledgePoint,
    learned_kps: List[models.KnowledgePoint],
    user_wrong_kps: List[int]  # 用户错题知识点ID列表
) -> float:
    """
    计算知识点与用户的相关性得分
    
    得分因素：
    1. 标签匹配度 (+30分)
    2. 科目匹配度 (+25分)
    3. 难度适配度 (+20分)
    4. 错题关联度 (+15分)
    5. 热门程度 (+10分)
    """
    score = 0.0
    
    if not target_kp or not learned_kps:
        return score
    
    # 目标知识点的标签
    target_tags = set(target_kp.tags.split(',')) if target_kp.tags else set()
    
    # ========== 1. 标签匹配度 ==========
    tag_match_count = 0
    for learned in learned_kps:
        learned_tags = set(learned.tags.split(',')) if learned.tags else set()
        intersection = target_tags & learned_tags
        if intersection:
            tag_match_count += len(intersection)
    score += min(tag_match_count * 10, 30)  # 最高30分
    
    # ========== 2. 科目匹配度 ==========
    learned_subjects = set(kp.subject_id for kp in learned_kps)
    if target_kp.subject_id in learned_subjects:
        score += 25
    
    # ========== 3. 难度适配度 ==========
    # 获取用户平均学习难度
    if learned_kps:
        avg_difficulty = sum(kp.difficulty for kp in learned_kps) / len(learned_kps)
        # 难度差值越小得分越高
        difficulty_diff = abs(target_kp.difficulty - avg_difficulty)
        if difficulty_diff <= 0.5:
            score += 20
        elif difficulty_diff <= 1:
            score += 15
        elif difficulty_diff <= 1.5:
            score += 10
        else:
            score += 5
    
    # ========== 4. 错题关联度 ==========
    # 如果该知识点与用户的错题相关，加分
    if target_kp.id in user_wrong_kps:
        score += 15
    
    # 注意：热门程度计算需要额外查询，这里简化处理
    # 实际生产环境可以预先计算并缓存
    learn_count = 0
    if learn_count > 10:
        score += 10
    elif learn_count > 5:
        score += 7
    elif learn_count > 0:
        score += 4
    
    return round(score, 1)


@router.get("/{user_id}")
def get_recommendations(
    user_id: int,
    limit: int = Query(10, ge=1, le=50),
    subject_id: Optional[int] = None,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """
    获取个性化知识点推荐
    
    算法说明：
    1. 获取用户已学习的知识点（通过费曼学习记录）
    2. 获取用户的错题关联知识点
    3. 计算每个未学习知识点与用户的相关性得分
    4. 按得分排序返回推荐列表
    
    参数:
    - user_id: 用户ID
    - limit: 返回数量，默认10
    - subject_id: 可选，按科目筛选
    
    返回:
    - recommendations: 推荐知识点列表
    - reason: 推荐原因
    """
    # 权限检查
    if current_user and current_user.role != "admin" and current_user.id != user_id:
        return {"error": "无权查看他人的推荐"}
    
    # ========== 1. 获取用户已学习的知识点 ==========
    learned_kp_ids = db.query(models.FeynmanRecord.knowledge_point_id).filter(
        models.FeynmanRecord.user_id == user_id
    ).distinct().all()
    learned_kp_ids = [k[0] for k in learned_kp_ids]
    
    learned_kps = db.query(models.KnowledgePoint).filter(
        models.KnowledgePoint.id.in_(learned_kp_ids)
    ).all() if learned_kp_ids else []
    
    # ========== 2. 获取用户的错题知识点 ==========
    wrong_kp_ids = db.query(models.WrongQuestion.knowledge_point_id).filter(
        models.WrongQuestion.user_id == user_id,
        models.WrongQuestion.knowledge_point_id.isnot(None)
    ).distinct().all()
    wrong_kp_ids = [k[0] for k in wrong_kp_ids]
    
    # ========== 3. 获取用户已掌握的知识点 ==========
    # 自评分 >= 7 视为已掌握
    mastered_kp_ids = db.query(models.FeynmanRecord.knowledge_point_id).filter(
        models.FeynmanRecord.user_id == user_id,
        models.FeynmanRecord.self_score >= 7
    ).distinct().all()
    mastered_kp_ids = [k[0] for k in mastered_kp_ids]
    
    # ========== 4. 获取可推荐的知识点 ==========
    # 排除已学习的知识点
    query = db.query(models.KnowledgePoint)
    
    if learned_kp_ids:
        query = query.filter(~models.KnowledgePoint.id.in_(learned_kp_ids))
    
    if subject_id:
        query = query.filter(models.KnowledgePoint.subject_id == subject_id)
    
    all_kps = query.all()
    
    # ========== 5. 计算相关性得分并排序 ==========
    recommendations = []
    for kp in all_kps:
        score = calculate_relevance_score(kp, learned_kps, wrong_kp_ids)
        
        if score > 0:  # 只推荐有相关性的
            # 生成推荐原因
            reasons = []
            if kp.subject_id in [l.subject_id for l in learned_kps]:
                reasons.append("同科目推荐")
            
            # 检查标签匹配
            target_tags = set(kp.tags.split(',')) if kp.tags else set()
            for learned in learned_kps[:5]:  # 最多检查前5个
                learned_tags = set(learned.tags.split(',')) if learned.tags else set()
                common = target_tags & learned_tags
                if common:
                    reasons.append(f"标签: {list(common)[0]}")
                    break
            
            # 检查难度适配
            if learned_kps:
                avg_diff = sum(k.difficulty for k in learned_kps) / len(learned_kps)
                if abs(kp.difficulty - avg_diff) <= 0.5:
                    reasons.append("难度适配")
            
            # 检查错题关联
            if kp.id in wrong_kp_ids:
                reasons.append("错题巩固")
            
            recommendations.append({
                "id": kp.id,
                "title": kp.title,
                "content": kp.content[:100] + "..." if len(kp.content) > 100 else kp.content,
                "difficulty": kp.difficulty,
                "tags": kp.tags or "",
                "subject": kp.subject.name if kp.subject else "",
                "relevance_score": score,
                "reasons": reasons[:3]  # 最多3个原因
            })
    
    # 按得分排序
    recommendations.sort(key=lambda x: -x["relevance_score"])
    
    # ========== 6. 构建返回结果 ==========
    return {
        "total": len(recommendations),
        "recommendations": recommendations[:limit],
        "user_stats": {
            "learned_count": len(learned_kps),
            "mastered_count": len(mastered_kp_ids),
            "wrong_count": len(wrong_kp_ids)
        }
    }


@router.get("/{user_id}/similar/{kp_id}")
def get_similar_knowledge_points(
    user_id: int,
    kp_id: int,
    limit: int = Query(5, ge=1, le=20),
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """
    基于指定知识点推荐相似知识点
    
    用于：
    - 学完某个知识点后推荐下一个
    - 错题相关知识点推荐
    """
    # 权限检查
    if current_user and current_user.role != "admin" and current_user.id != user_id:
        return {"error": "无权查看"}
    
    # 获取目标知识点
    target_kp = db.query(models.KnowledgePoint).filter(
        models.KnowledgePoint.id == kp_id
    ).first()
    
    if not target_kp:
        return {"error": "知识点不存在"}
    
    # 获取相似知识点（同科目、同标签、相似难度）
    query = db.query(models.KnowledgePoint).filter(
        models.KnowledgePoint.id != kp_id
    )
    
    # 优先：同科目 + 同标签
    similar_kps = []
    
    # 查找同标签的知识点
    if target_kp.tags:
        target_tags = set(target_kp.tags.split(','))
        all_kps = db.query(models.KnowledgePoint).filter(
            models.KnowledgePoint.id != kp_id
        ).all()
        
        for kp in all_kps:
            if kp.tags:
                kp_tags = set(kp.tags.split(','))
                common = target_tags & kp_tags
                if common:
                    score = len(common) * 10
                    if kp.subject_id == target_kp.subject_id:
                        score += 15
                    score += max(0, 10 - abs(kp.difficulty - target_kp.difficulty) * 5)
                    similar_kps.append((kp, score))
    
    # 如果没有找到足够的同标签，补充同科目
    if len(similar_kps) < limit:
        other_kps = db.query(models.KnowledgePoint).filter(
            models.KnowledgePoint.id != kp_id,
            models.KnowledgePoint.subject_id == target_kp.subject_id
        ).all()
        
        for kp in other_kps:
            if not any(k[0].id == kp.id for k in similar_kps):
                score = max(0, 10 - abs(kp.difficulty - target_kp.difficulty) * 5)
                similar_kps.append((kp, score))
    
    # 排序并返回
    similar_kps.sort(key=lambda x: -x[1])
    
    result = []
    for kp, score in similar_kps[:limit]:
        result.append({
            "id": kp.id,
            "title": kp.title,
            "content": kp.content[:80] + "..." if len(kp.content) > 80 else kp.content,
            "difficulty": kp.difficulty,
            "subject": kp.subject.name if kp.subject else "",
            "relevance_score": score
        })
    
    return {
        "source_kp": {
            "id": target_kp.id,
            "title": target_kp.title
        },
        "similar_count": len(result),
        "similar_kps": result
    }


@router.get("/{user_id}/weak-points")
def recommend_weak_points(
    user_id: int,
    limit: int = Query(10, ge=1, le=30),
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(lambda: None)
):
    """
    基于错题记录推荐需要加强的知识点
    
    返回用户错题较多或反复出错的知识点
    """
    # 权限检查
    if current_user and current_user.role != "admin" and current_user.id != user_id:
        return {"error": "无权查看"}
    
    # 统计每个知识点的错题数量
    wrong_stats = db.query(
        models.WrongQuestion.knowledge_point_id,
        func.count(models.WrongQuestion.id).label('wrong_count'),
        func.sum(
            models.WrongQuestion.is_mastered.cast(db.bind.dialect.type_descriptor(db.bind.dialect._bool_type_map['integer']))
        ).label('mastered_count')
    ).filter(
        models.WrongQuestion.user_id == user_id,
        models.WrongQuestion.knowledge_point_id.isnot(None)
    ).group_by(
        models.WrongQuestion.knowledge_point_id
    ).all()
    
    weak_points = []
    for kp_id, wrong_count, mastered_count in wrong_stats:
        kp = db.query(models.KnowledgePoint).filter(
            models.KnowledgePoint.id == kp_id
        ).first()
        
        if not kp:
            continue
        
        # 计算薄弱度得分：错题多且未完全掌握 = 高薄弱度
        mastery_rate = (mastered_count / wrong_count) if wrong_count > 0 else 0
        weak_score = wrong_count * (1 - mastery_rate) * 10
        
        if weak_score > 0:
            weak_points.append({
                "id": kp.id,
                "title": kp.title,
                "content": kp.content[:80] + "..." if len(kp.content) > 80 else kp.content,
                "difficulty": kp.difficulty,
                "subject": kp.subject.name if kp.subject else "",
                "wrong_count": wrong_count,
                "mastered_count": mastered_count or 0,
                "weak_score": round(weak_score, 1)
            })
    
    # 按薄弱度排序
    weak_points.sort(key=lambda x: -x["weak_score"])
    
    return {
        "total": len(weak_points),
        "weak_points": weak_points[:limit]
    }


@router.get("/{user_id}/due-review")
def recommend_due_review(
    user_id: int,
    limit: int = Query(10, ge=1, le=50),
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(lambda: None)
):
    """
    推荐需要复习的知识点（基于遗忘曲线）
    
    返回：
    - 今天应该复习的知识点
    - 即将遗忘的知识点
    """
    from datetime import datetime
    
    # 权限检查
    if current_user and current_user.role != "admin" and current_user.id != user_id:
        return {"error": "无权查看"}
    
    now = datetime.now()
    
    # 获取今天应该复习的
    due_today = db.query(models.ReviewSchedule).filter(
        models.ReviewSchedule.user_id == user_id,
        models.ReviewSchedule.next_review_date <= now,
        models.ReviewSchedule.is_completed == False
    ).all()
    
    # 获取近期需要复习的（3天内）
    soon = db.query(models.ReviewSchedule).filter(
        models.ReviewSchedule.user_id == user_id,
        models.ReviewSchedule.next_review_date > now,
        models.ReviewSchedule.next_review_date <= now + timedelta(days=3),
        models.ReviewSchedule.is_completed == False
    ).all()
    
    def build_review_item(rs):
        kp = db.query(models.KnowledgePoint).filter(
            models.KnowledgePoint.id == rs.knowledge_point_id
        ).first()
        
        if not kp:
            return None
        
        # 计算记忆强度衰减
        days_overdue = (now - rs.next_review_date).days if rs.next_review_date < now else 0
        
        return {
            "id": kp.id,
            "title": kp.title,
            "content": kp.content[:80] + "..." if len(kp.content) > 80 else kp.content,
            "difficulty": kp.difficulty,
            "subject": kp.subject.name if kp.subject else "",
            "next_review_date": rs.next_review_date.strftime("%Y-%m-%d %H:%M"),
            "review_count": rs.review_count,
            "memory_strength": round(rs.memory_strength, 2),
            "days_overdue": days_overdue
        }
    
    due_items = [item for item in (build_review_item(rs) for rs in due_today) if item]
    soon_items = [item for item in (build_review_item(rs) for rs in soon) if item]
    
    return {
        "due_today_count": len(due_items),
        "due_today": due_items[:limit],
        "due_soon_count": len(soon_items),
        "due_soon": soon_items[:limit]
    }


from datetime import timedelta
