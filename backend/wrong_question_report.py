"""
错题本学习报告API
实现4步费曼法学习报告统计
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_
from datetime import datetime, timedelta
from typing import Optional
import models
import database
import auth

router = APIRouter(prefix="/wrong-questions", tags=["错题本学习报告"])


def get_date_range(period: str, date_str: Optional[str] = None, start_date: Optional[str] = None, end_date: Optional[str] = None) -> tuple[datetime, datetime, list[str], str]:
    """
    根据period计算时间范围
    SQLite不能使用func.date()，用BETWEEN范围查询
    
    返回：(起始datetime, 结束datetime, 日期前缀列表, 日期范围描述)
    """
    if period == "custom":
        # 自定义时间范围（支持单日：start_date == end_date）
        if not start_date or not end_date:
            raise HTTPException(status_code=400, detail="自定义周期需要提供start_date和end_date参数")
        try:
            start = datetime.strptime(start_date, "%Y-%m-%d").replace(hour=0, minute=0, second=0, microsecond=0)
            end = datetime.strptime(end_date, "%Y-%m-%d").replace(hour=0, minute=0, second=0, microsecond=0)
        except ValueError:
            raise HTTPException(status_code=400, detail="日期格式错误，请使用 YYYY-MM-DD")
        
        # 计算天数差异（单日=0天，范围=相差天数）
        days_diff = (end - start).days
        # 生成日期前缀列表（最多90天，避免数据量过大）
        if days_diff > 90:
            raise HTTPException(status_code=400, detail="自定义时间范围不能超过90天")
        
        # 至少包含起始日期（days_diff=0时也要算1天）
        num_days = max(1, days_diff + 1)
        date_prefixes = [(start + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(num_days)]
        
        # 格式化日期范围描述
        if days_diff == 0:
            date_range = start.strftime("%Y-%m-%d")
        else:
            date_range = f"{start.strftime('%Y-%m-%d')} ~ {end.strftime('%Y-%m-%d')}"
        
        # 查询结束时间 = 结束日期次日零点（与 day/week/month 保持一致）
        end = end + timedelta(days=1)
        return start, end, date_prefixes, date_range
    
    if date_str:
        try:
            target_date = datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail="日期格式错误，请使用 YYYY-MM-DD")
    else:
        target_date = datetime.now()
    
    today = target_date.replace(hour=0, minute=0, second=0, microsecond=0)
    
    if period == "day":
        start = today
        end = today + timedelta(days=1)
        date_prefixes = [target_date.strftime("%Y-%m-%d")]
        date_range = target_date.strftime("%Y-%m-%d")
    elif period == "week":
        start = today - timedelta(days=6)
        end = today + timedelta(days=1)
        date_prefixes = [(today - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(7)]
        date_range = f"{start.strftime('%Y-%m-%d')} ~ {today.strftime('%Y-%m-%d')}"
    elif period == "month":
        start = today - timedelta(days=29)
        end = today + timedelta(days=1)
        date_prefixes = [(today - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(30)]
        date_range = f"{start.strftime('%Y-%m-%d')} ~ {today.strftime('%Y-%m-%d')}"
    else:
        raise HTTPException(status_code=400, detail="period必须是 day/week/month/custom 之一")
    
    return start, end, date_prefixes, date_range


@router.get("/report")
def get_wrong_question_report(
    period: str = "day",
    date: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """
    获取错题本4步费曼法学习报告
    
    参数：
    - period: 统计周期 (day/week/month/custom)
    - date: 指定日期，格式 YYYY-MM-DD（可选，默认当前）
    - start_date: 自定义起始日期（period=custom时必填）
    - end_date: 自定义结束日期（period=custom时必填）
    
    返回：
    - period: 统计周期
    - date_range: 日期范围
    - stats: 统计数据
    - knowledge_points: 按知识点分组的统计数据
    - ai_analysis: AI分析（预留）
    """
    try:
        start_time, end_time, date_prefixes, date_range = get_date_range(period, date, start_date, end_date)
        
        user_id = current_user.id
        
        # ========== 优化：使用BETWEEN范围查询，避免N+1问题 ==========
        # 构建日期范围条件
        date_condition = and_(
            models.WrongQuestion.created_at >= start_time,
            models.WrongQuestion.created_at < end_time
        )
        
        # 1. 一次性查询所有符合条件的错题（单次查询代替30次循环）
        wrong_questions = db.query(models.WrongQuestion).filter(
            models.WrongQuestion.user_id == user_id,
            date_condition
        ).all()
        wrong_questions_count = len(wrong_questions)
        
        # 收集错题ID和知识点ID用于后续查询
        wq_ids = [wq.id for wq in wrong_questions]
        kp_ids_in_wqs = {wq.knowledge_point_id for wq in wrong_questions if wq.knowledge_point_id}
        
        # ========== 2. 统计重做次数（内存计算，无需额外查询）==========
        redo_count = sum(wq.redo_count or 0 for wq in wrong_questions)
        
        # ========== 3. 一次性查询费曼记录（单次查询代替30次循环）==========
        feynman_date_condition = and_(
            models.FeynmanRecord.created_at >= start_time,
            models.FeynmanRecord.created_at < end_time
        )
        feynman_records = db.query(models.FeynmanRecord).filter(
            models.FeynmanRecord.user_id == user_id,
            feynman_date_condition
        ).all()
        feynman_count = len(feynman_records)
        
        # 收集费曼记录关联的知识点ID
        feynman_kp_ids = {fr.knowledge_point_id for fr in feynman_records if fr.knowledge_point_id}
        kp_ids_in_feynman = feynman_kp_ids - kp_ids_in_wqs  # 排除已收集的
        
        # ========== 4. 一次性查询学习记录（单次查询代替30次循环）==========
        study_date_condition = and_(
            models.StudyLog.study_date >= start_time,
            models.StudyLog.study_date < end_time
        )
        study_logs = db.query(models.StudyLog).filter(
            models.StudyLog.user_id == user_id,
            study_date_condition
        ).all()
        total_review_time = sum(log.duration_minutes or 0 for log in study_logs)
        
        # ========== 5. 收集AI评判详情（复用已查询的错题数据）==========
        ai_judgment_count = 0
        ai_judgments = []
        
        # 预加载知识点和科目数据（避免循环内查询）
        kp_map = {}
        subject_map = {}
        
        for wq in wrong_questions:
            if wq.redo_ai_analysis and wq.redo_ai_analysis.strip():
                ai_judgment_count += 1
                
                # 缓存知识点名称
                if wq.knowledge_point_id and wq.knowledge_point_id not in kp_map:
                    kp = db.query(models.KnowledgePoint.title).filter(
                        models.KnowledgePoint.id == wq.knowledge_point_id
                    ).first()
                    kp_map[wq.knowledge_point_id] = kp[0] if kp else ""
                
                # 缓存科目名称
                if wq.subject_id and wq.subject_id not in subject_map:
                    subj = db.query(models.Subject.name).filter(
                        models.Subject.id == wq.subject_id
                    ).first()
                    subject_map[wq.subject_id] = subj[0] if subj else ""
                
                # 解析AI评判JSON
                import json as json_module
                ai_analysis_text = ""
                weakness_found = []
                is_correct = None
                try:
                    ai_data = json_module.loads(wq.redo_ai_analysis)
                    if isinstance(ai_data, dict):
                        is_correct = ai_data.get('is_correct', None)
                        analysis_ai = ai_data.get('analysis', '')
                        encouragement = ai_data.get('encouragement', '')
                        explanation_quality = ai_data.get('explanation_quality', '')
                        weakness_found = ai_data.get('weakness_found', [])
                        
                        if is_correct is not None:
                            result_str = "✅ 重做正确" if is_correct else "❌ 重做仍有问题"
                            ai_analysis_text = f"{result_str}。{analysis_ai}"
                            if encouragement:
                                ai_analysis_text += f" {encouragement}"
                            if explanation_quality:
                                ai_analysis_text += f" 讲解质量：{explanation_quality}"
                            if weakness_found:
                                ai_analysis_text += f" 薄弱环节：{', '.join(weakness_found) if isinstance(weakness_found, list) else weakness_found}"
                        else:
                            ai_analysis_text = analysis_ai
                except (json_module.JSONDecodeError, TypeError):
                    ai_analysis_text = wq.redo_ai_analysis
                
                # 判断知识点是否已掌握
                is_mastered = wq.is_mastered or (isinstance(weakness_found, list) and len(weakness_found) == 0)
                
                # 提取日期
                created_date = wq.created_at.strftime('%Y-%m-%d') if wq.created_at else ""
                
                # 解析解题难点
                difficulty_list = []
                try:
                    difficulty_list = json_module.loads(wq.difficulty_points) if wq.difficulty_points else []
                except:
                    pass
                
                # 收集完整错题详情
                wrong_question_detail = {
                    "id": wq.id,
                    "subject": subject_map.get(wq.subject_id, ""),
                    "knowledge_point": kp_map.get(wq.knowledge_point_id, ""),
                    "created_date": created_date,
                    "question": wq.question or "",
                    "my_answer": wq.my_answer or "",
                    "correct_answer": wq.correct_answer or "",
                    "analysis": wq.analysis or "",
                    "difficulty_points": difficulty_list,
                    "is_mastered": is_mastered,
                    "is_correct": is_correct,
                    "ai_analysis": ai_analysis_text,
                    "weakness_found": weakness_found
                }
                
                # 添加到AI评判列表（完整数据供AI深度分析）
                ai_judgments.append(wrong_question_detail)
        
        # ========== 6. 统计掌握数（内存计算）==========
        mastered_count = sum(1 for wq in wrong_questions if wq.is_mastered)
        
        # ========== 7. 按知识点分组统计（优化：减少重复查询）==========
        # 合并所有相关知识点ID
        all_kp_ids = kp_ids_in_wqs | kp_ids_in_feynman
        
        # 预加载所有知识点及其科目信息（单次查询代替循环）
        kps_with_subjects = db.query(
            models.KnowledgePoint.id,
            models.KnowledgePoint.title,
            models.KnowledgePoint.subject_id
        ).filter(models.KnowledgePoint.id.in_(all_kp_ids)).all() if all_kp_ids else []
        
        kp_info_map = {kp.id: {"title": kp.title, "subject_id": kp.subject_id} for kp in kps_with_subjects}
        
        # 预加载科目名称（单次批量查询）
        subject_ids = {kp["subject_id"] for kp in kp_info_map.values() if kp["subject_id"]}
        subjects = db.query(models.Subject.id, models.Subject.name).filter(
            models.Subject.id.in_(subject_ids)
        ).all() if subject_ids else []
        subject_names = {s.id: s.name for s in subjects}
        
        # 统计每个知识点的费曼记录数（使用已查询的feynman_records）
        kp_feynman_count_map = {}
        for fr in feynman_records:
            if fr.knowledge_point_id:
                kp_feynman_count_map[fr.knowledge_point_id] = kp_feynman_count_map.get(fr.knowledge_point_id, 0) + 1
        
        # 构建知识点统计
        knowledge_points = []
        for kp_id in all_kp_ids:
            kp_info = kp_info_map.get(kp_id)
            if not kp_info:
                continue
            
            # 该知识点在当前时间范围内的错题
            kp_wrong = [wq for wq in wrong_questions if wq.knowledge_point_id == kp_id]
            kp_wrong_count = len(kp_wrong)
            
            # 该知识点的重做次数
            kp_redo_count = sum(wq.redo_count or 0 for wq in kp_wrong)
            
            # 该知识点的费曼笔记数（使用预统计的map）
            kp_feynman_count = kp_feynman_count_map.get(kp_id, 0)
            
            # 是否掌握
            kp_mastered = all(wq.is_mastered for wq in kp_wrong) if kp_wrong else False
            
            knowledge_points.append({
                "id": kp_id,
                "title": kp_info["title"],
                "subject_id": kp_info["subject_id"],
                "subject_name": subject_names.get(kp_info["subject_id"], ""),
                "wrong_count": kp_wrong_count,
                "redo_count": kp_redo_count,
                "feynman_count": kp_feynman_count,
                "mastered": kp_mastered
            })
        
        # 按错题数降序排序
        knowledge_points.sort(key=lambda x: x["wrong_count"], reverse=True)
        
        # ========== 构建返回结果 ==========
        return {
            "code": 200,
            "message": "获取学习报告成功",
            "data": {
                "period": period,
                "date_range": date_range,
                "stats": {
                    "wrong_questions_count": wrong_questions_count,
                    "redo_count": redo_count,
                    "feynman_count": feynman_count,
                    "ai_judgment_count": ai_judgment_count,
                    "mastered_count": mastered_count,
                    "total_review_time": total_review_time,
                    "ai_judgments": ai_judgments
                },
                "knowledge_points": knowledge_points,
                "ai_analysis": ""
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取学习报告失败: {str(e)}")
