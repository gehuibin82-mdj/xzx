"""
题库练习 API 模块（重写版 - 对接数据库）
路径前缀：/quiz
功能：随机出题、批量提交、答题统计、练习历史
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional, List
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func, case
from sqlalchemy import case as sa_case
import uuid
import random
from datetime import datetime, timedelta

import models
from database import get_db
from auth import get_current_user
from cache import invalidate_by_prefix

router = APIRouter(prefix="/quiz", tags=["题库练习"])


# ==================== Pydantic 请求模型 ====================

class QuizStartRequest(BaseModel):
    subject_id: int
    knowledge_point_ids: Optional[List[int]] = None
    question_type: Optional[str] = None  # single_choice/multi_choice/true_false/fill_blank
    difficulty: Optional[int] = None  # 1-5
    count: int = 10
    mode: str = "random"  # random/weak/review/wrong
    practice_mode: str = "normal"  # normal/thinking（讲解模式）
    adaptive: bool = False  # Sprint 14: 是否启用自适应难度


class AnswerItem(BaseModel):
    question_id: int
    user_answer: str
    time_spent_seconds: Optional[int] = 0
    thinking: Optional[str] = None  # 讲解模式的思路记录


class QuizSubmitRequest(BaseModel):
    quiz_session_id: str
    answers: List[AnswerItem]
    adaptive: bool = False  # Sprint 14: 是否启用自适应难度


# ==================== 辅助函数 ====================

def _get_correct_answer(question) -> str:
    """获取题目的正确答案字符串（支持所有题型）"""
    if question.question_type == "fill_blank":
        return question.fill_answer or ""

    # 选择题/判断题：从选项中提取正确答案
    correct_keys = [o.option_key for o in question.options if o.is_correct]
    correct_keys.sort()

    if question.question_type == "multi_choice":
        return ",".join(correct_keys)
    else:
        # single_choice / true_false：只有一个正确选项
        return correct_keys[0] if correct_keys else ""


def _judge_answer(question, user_answer: str) -> bool:
    """
    判断用户答案是否正确（按题型分别处理）

    - single_choice：user_answer 大写 === 正确选项的 option_key
    - multi_choice：正确选项排序后的字符串 === 用户答案排序后的字符串
    - true_false：user_answer in ("true", "正确", "对") === 题目的正确选项文本
    - fill_blank：user_answer.strip() === question.fill_answer.strip()（忽略大小写）
    """
    if question.question_type == "single_choice":
        correct_keys = [o.option_key for o in question.options if o.is_correct]
        correct = correct_keys[0].upper() if correct_keys else ""
        return user_answer.strip().upper() == correct

    elif question.question_type == "multi_choice":
        correct_keys = sorted([o.option_key.upper() for o in question.options if o.is_correct])
        user_keys = sorted([k.strip().upper() for k in user_answer.split(",") if k.strip()])
        return correct_keys == user_keys

    elif question.question_type == "true_false":
        # 判断题：正确选项的 option_text 可能是多种形式
        correct_option = None
        for o in question.options:
            if o.is_correct:
                correct_option = o
                break
        if not correct_option:
            return False

        correct_text = correct_option.option_text.strip()
        # 判断"正确"类
        true_values = {"正确", "对", "true", "是"}
        false_values = {"错误", "错", "false", "否"}

        correct_is_true = correct_text in true_values
        user_is_true = user_answer.strip() in true_values
        correct_is_false = correct_text in false_values
        user_is_false = user_answer.strip() in false_values

        if correct_is_true:
            return user_is_true
        elif correct_is_false:
            return user_is_false
        else:
            # 回退：直接比较用户答案与正确选项文本
            return user_answer.strip() == correct_text

    elif question.question_type == "fill_blank":
        correct = question.fill_answer or ""
        return user_answer.strip().lower() == correct.strip().lower()

    return False


def _add_wrong_question(db: Session, user_id: int, question, user_answer: str):
    """
    答错时自动创建错题记录
    检查是否已存在同一用户+同一题目的未掌握错题，避免重复
    """
    # 先检查是否已存在
    existing = db.query(models.WrongQuestion).filter(
        models.WrongQuestion.user_id == user_id,
        models.WrongQuestion.question == question.question_text,
        models.WrongQuestion.status == "unmastered"
    ).first()
    if existing:
        return  # 已存在未掌握的错题，不重复创建

    correct_answer = _get_correct_answer(question)

    # 验证 knowledge_point_id 是否存在，避免 FOREIGN KEY 约束失败
    kp_id = question.knowledge_point_id
    if kp_id:
        kp_exists = db.query(models.KnowledgePoint.id).filter(
            models.KnowledgePoint.id == kp_id
        ).first()
        if not kp_exists:
            kp_id = None  # 知识点已被删除，设为 null

    # 验证 subject_id 是否存在
    subj_id = question.subject_id
    if subj_id:
        subj_exists = db.query(models.Subject.id).filter(
            models.Subject.id == subj_id
        ).first()
        if not subj_exists:
            subj_id = None

    wq = models.WrongQuestion(
        user_id=user_id,
        subject_id=subj_id,
        knowledge_point_id=kp_id,
        question=question.question_text,
        image_url=question.image_url or "",
        my_answer=user_answer,
        correct_answer=correct_answer,
        analysis=question.explanation or "",
        status="unmastered"
    )
    db.add(wq)

    # A3: 如果错题关联了知识点且知识点存在，自动创建复习计划（1天后）
    if question.knowledge_point_id:
        # 验证知识点是否存在（避免 FOREIGN KEY 约束失败）
        kp_exists = db.query(models.KnowledgePoint.id).filter(
            models.KnowledgePoint.id == question.knowledge_point_id
        ).first()
        if kp_exists:
            review_exists = db.query(models.ReviewSchedule).filter(
                models.ReviewSchedule.user_id == user_id,
                models.ReviewSchedule.knowledge_point_id == question.knowledge_point_id,
                models.ReviewSchedule.is_completed.is_(False)
            ).first()
            if not review_exists:
                # 创建简单复习计划：1天后
                schedule = models.ReviewSchedule(
                    user_id=user_id,
                    knowledge_point_id=question.knowledge_point_id,
                    next_review_date=datetime.now() + timedelta(days=1),
                    review_count=0
                )
                db.add(schedule)


# ==================== 接口实现 ====================

@router.post("/start")
def start_quiz(
    req: QuizStartRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """开始练习 - 根据筛选条件从题库抽取题目"""
    # Sprint 14: 自适应难度 - 获取/创建用户难度等级
    adaptive_level = None
    challenge_mode = False  # 挑战题模式：连续答对5次
    if req.adaptive:
        udl = db.query(models.UserDifficultyLevel).filter(
            models.UserDifficultyLevel.user_id == current_user.id,
            models.UserDifficultyLevel.subject_id == req.subject_id
        ).first()
        if not udl:
            udl = models.UserDifficultyLevel(
                user_id=current_user.id,
                subject_id=req.subject_id,
                difficulty_level=3,
                consecutive_correct=0,
                consecutive_wrong=0
            )
            db.add(udl)
            db.flush()
        adaptive_level = udl.difficulty_level
        # 挑战题模式：连续答对>=5时，插入一道高一级题目
        if udl.consecutive_correct >= 5:
            challenge_mode = True

    # 基础查询
    query = db.query(models.Question).options(
        joinedload(models.Question.options)
    ).filter(
        models.Question.is_active == True,
        models.Question.subject_id == req.subject_id
    )

    # 可选筛选条件
    if req.knowledge_point_ids:
        query = query.filter(models.Question.knowledge_point_id.in_(req.knowledge_point_ids))
    if req.question_type:
        query = query.filter(models.Question.question_type == req.question_type)

    # Sprint 14: 自适应难度出题逻辑
    if req.adaptive and adaptive_level:
        if challenge_mode:
            # 挑战模式：70%当前难度 + 20%高一级难度 + 10%随机
            challenge_level = min(adaptive_level + 1, 5)
            current_questions = query.filter(models.Question.difficulty == adaptive_level).all()
            challenge_questions = query.filter(models.Question.difficulty == challenge_level).all()
            all_difficulty_questions = query.filter(
                models.Question.difficulty.in_([adaptive_level, challenge_level])
            ).all()
            # 按比例抽取
            count_current = max(1, int(req.count * 0.7))
            count_challenge = max(1, int(req.count * 0.2))
            count_random = req.count - count_current - count_challenge
            selected_current = random.sample(current_questions, min(count_current, len(current_questions))) if current_questions else []
            selected_challenge = random.sample(challenge_questions, min(count_challenge, len(challenge_questions))) if challenge_questions else []
            # 随机从剩余题目中补
            remaining = [q for q in all_difficulty_questions if q not in selected_current and q not in selected_challenge]
            selected_random = random.sample(remaining, min(count_random, len(remaining))) if remaining else []
            all_questions = selected_current + selected_challenge + selected_random
            random.shuffle(all_questions)
        else:
            # 正常自适应：80%当前难度 + 20%相邻难度
            adjacent_levels = []
            if adaptive_level > 1:
                adjacent_levels.append(adaptive_level - 1)
            if adaptive_level < 5:
                adjacent_levels.append(adaptive_level + 1)

            current_questions = query.filter(models.Question.difficulty == adaptive_level).all()
            adjacent_questions = query.filter(
                models.Question.difficulty.in_(adjacent_levels)
            ).all() if adjacent_levels else []

            count_main = max(1, int(req.count * 0.8))
            count_adj = req.count - count_main

            selected_main = random.sample(current_questions, min(count_main, len(current_questions))) if current_questions else []
            # 从相邻难度中抽取
            selected_adj = random.sample(adjacent_questions, min(count_adj, len(adjacent_questions))) if adjacent_questions else []
            all_questions = selected_main + selected_adj
            random.shuffle(all_questions)
    elif req.difficulty:
        query = query.filter(models.Question.difficulty == req.difficulty)
        all_questions = query.all()
    else:
        all_questions = query.all()

    if not all_questions:
        raise HTTPException(status_code=404, detail="没有符合条件的题目")

    # 根据模式排序/优先出题
    if req.mode == "weak":
        # 优先出该用户答错率高的知识点的题
        # 查询该用户各知识点的答题正确率
        kp_accuracy = {}
        records = db.query(
            models.UserQuizRecord.question_id,
            models.UserQuizRecord.is_correct
        ).filter(
            models.UserQuizRecord.user_id == current_user.id,
            models.UserQuizRecord.question_id.in_([q.id for q in all_questions])
        ).all()

        # 按知识点统计错误率
        from collections import defaultdict
        kp_stats = defaultdict(lambda: {"total": 0, "wrong": 0})
        q_id_to_kp = {q.id: q.knowledge_point_id for q in all_questions}

        for record in records:
            kp_id = q_id_to_kp.get(record.question_id)
            if kp_id:
                kp_stats[kp_id]["total"] += 1
                if not record.is_correct:
                    kp_stats[kp_id]["wrong"] += 1

        # 计算每个知识点的错误率，按错误率排序题目
        def weak_score(q):
            kp_id = q.knowledge_point_id
            if not kp_id:
                return 0
            stats = kp_stats.get(kp_id, {"total": 0, "wrong": 0})
            if stats["total"] == 0:
                return 0  # 从未答过，不优先
            return stats["wrong"] / stats["total"]

        all_questions.sort(key=weak_score, reverse=True)

    elif req.mode == "review":
        # 优先出该用户有待复习计划的知识点的题
        review_kp_ids = db.query(
            models.ReviewSchedule.knowledge_point_id
        ).filter(
            models.ReviewSchedule.user_id == current_user.id,
            models.ReviewSchedule.is_completed.is_(False)
        ).all()
        review_kp_id_set = {r[0] for r in review_kp_ids}

        def review_score(q):
            return 1 if q.knowledge_point_id in review_kp_id_set else 0

        all_questions.sort(key=review_score, reverse=True)

    elif req.mode == "wrong":
        # 优先出该用户在错题本中未掌握的知识点的题
        wrong_kp_ids = db.query(
            models.WrongQuestion.knowledge_point_id
        ).filter(
            models.WrongQuestion.user_id == current_user.id,
            models.WrongQuestion.status == "unmastered",
            models.WrongQuestion.knowledge_point_id.isnot(None)
        ).all()
        wrong_kp_id_set = {r[0] for r in wrong_kp_ids}

        def wrong_score(q):
            return 1 if q.knowledge_point_id in wrong_kp_id_set else 0

        all_questions.sort(key=wrong_score, reverse=True)

    else:
        # random 模式：打乱顺序
        random.shuffle(all_questions)

    # 抽取题目
    count = min(req.count, len(all_questions))
    selected = all_questions[:count]
    quiz_session_id = uuid.uuid4().hex[:12]

    thinking_required = (req.practice_mode == "thinking")

    # 构建返回数据（不包含正确答案）
    questions_data = []
    for q in selected:
        question_data = {
            "id": q.id,
            "question_text": q.question_text,
            "question_type": q.question_type,
            "difficulty": q.difficulty,
            "image_url": q.image_url or "",
            "knowledge_point_id": q.knowledge_point_id,
            "options": [
                {
                    "option_key": o.option_key,
                    "option_text": o.option_text,
                    "sort_order": o.sort_order
                }
                for o in sorted(q.options, key=lambda x: x.sort_order)
            ],
            "thinking_required": thinking_required
        }
        # Sprint 14: 自适应难度标记
        if req.adaptive and adaptive_level:
            question_data["adaptive_difficulty"] = adaptive_level
        questions_data.append(question_data)

    result_data = {
        "quiz_session_id": quiz_session_id,
        "questions": questions_data,
        "total": count
    }
    # Sprint 14: 返回用户当前难度等级
    if req.adaptive and adaptive_level:
        result_data["user_difficulty"] = adaptive_level
        if challenge_mode:
            result_data["challenge_mode"] = True

    return result_data


@router.post("/submit")
def submit_quiz(
    req: QuizSubmitRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """批量提交答案 - 判断对错、写入记录、自动入错题本"""
    results = []
    correct_count = 0
    total_time = 0
    # Sprint 14: 追踪提交中每个答案是否正确，用于计算连续答对/答错
    answer_results = []

    for answer in req.answers:
        question = db.query(models.Question).options(
            joinedload(models.Question.options)
        ).filter(
            models.Question.id == answer.question_id
        ).first()

        if not question:
            # 题目不存在，跳过
            results.append({
                "question_id": answer.question_id,
                "is_correct": False,
                "user_answer": answer.user_answer,
                "correct_answer": "题目不存在",
                "explanation": ""
            })
            answer_results.append(False)
            continue

        # 判断对错
        is_correct = _judge_answer(question, answer.user_answer)
        correct_answer = _get_correct_answer(question)

        if is_correct:
            correct_count += 1

        total_time += answer.time_spent_seconds or 0
        answer_results.append(is_correct)

        # 写入答题记录
        record = models.UserQuizRecord(
            user_id=current_user.id,
            question_id=question.id,
            user_answer=answer.user_answer,
            is_correct=is_correct,
            time_spent_seconds=answer.time_spent_seconds or 0,
            quiz_session_id=req.quiz_session_id,
            thinking=answer.thinking
        )
        db.add(record)

        # 答错的题自动入错题本
        if not is_correct and question.knowledge_point_id:
            _add_wrong_question(db, current_user.id, question, answer.user_answer)

        results.append({
            "question_id": question.id,
            "is_correct": is_correct,
            "user_answer": answer.user_answer,
            "correct_answer": correct_answer,
            "explanation": question.explanation or ""
        })

    # Sprint 14: 自适应难度调整
    difficulty_adjusted = False
    new_level = None
    if req.adaptive:
        # 找到该科目对应的难度等级
        # 需要从题目中获取 subject_id
        first_question = db.query(models.Question).filter(
            models.Question.id == req.answers[0].question_id
        ).first() if req.answers else None
        if first_question:
            udl = db.query(models.UserDifficultyLevel).filter(
                models.UserDifficultyLevel.user_id == current_user.id,
                models.UserDifficultyLevel.subject_id == first_question.subject_id
            ).first()

            if udl:
                total = len(answer_results)
                accuracy = (sum(answer_results) / total * 100) if total > 0 else 0
                old_level = udl.difficulty_level

                # 计算连续答对/答错（本次 session 末尾的连续 streak 长度）
                current_consecutive_correct = 0
                current_consecutive_wrong = 0
                for result in answer_results:
                    if result:
                        current_consecutive_correct += 1
                        current_consecutive_wrong = 0
                    else:
                        current_consecutive_wrong += 1
                        current_consecutive_correct = 0

                # 累加而非覆盖：与数据库中已有的连续次数合并
                # 答对 → 延续 DB 中的正确 streak；答错 → 延续 DB 中的错误 streak
                if current_consecutive_correct > 0:
                    udl.consecutive_correct += current_consecutive_correct
                    udl.consecutive_wrong = 0
                else:
                    udl.consecutive_wrong += current_consecutive_wrong
                    udl.consecutive_correct = 0

                # 难度调整规则
                if accuracy >= 80 and current_consecutive_correct >= 3:
                    # 正确率>=80%且连续答对>=3：难度+1
                    if udl.difficulty_level < 5:
                        udl.difficulty_level += 1
                        difficulty_adjusted = True
                    udl.consecutive_correct = 0  # 升级后重置
                elif accuracy < 50 and current_consecutive_wrong >= 3:
                    # 正确率<50%且连续答错>=3：难度-1
                    if udl.difficulty_level > 1:
                        udl.difficulty_level -= 1
                        difficulty_adjusted = True
                    udl.consecutive_wrong = 0  # 降级后重置

                udl.updated_at = datetime.now()
                new_level = udl.difficulty_level

    # 提交数据库
    db.commit()

    # 清除相关缓存
    try:
        invalidate_by_prefix("quiz_stats")
        invalidate_by_prefix("study_stats")
        invalidate_by_prefix("wrong_questions")
    except Exception:
        pass

    total = len(results)
    accuracy = round((correct_count / total * 100), 1) if total > 0 else 0

    return_data = {
        "quiz_session_id": req.quiz_session_id,
        "results": results,
        "summary": {
            "total": total,
            "correct": correct_count,
            "wrong": total - correct_count,
            "accuracy": accuracy,
            "total_time_seconds": total_time
        }
    }

    # Sprint 14: 返回难度调整信息
    if req.adaptive:
        return_data["difficulty_adjusted"] = difficulty_adjusted
        if new_level is not None:
            return_data["new_level"] = new_level
        # 连续答错提示
        if not req.adaptive:
            pass
        else:
            # 检查是否有连续答错>=3的情况
            consecutive_wrong_count = 0
            for r in answer_results:
                if r:
                    consecutive_wrong_count = 0
                else:
                    consecutive_wrong_count += 1
            if consecutive_wrong_count >= 3:
                return_data["consecutive_wrong_hint"] = True

    return return_data


@router.get("/stats")
def get_quiz_stats(
    subject_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """答题统计 - 总体数据、按科目统计、薄弱知识点、连续答对、正确率趋势"""
    # 基础查询
    base_query = db.query(models.UserQuizRecord).filter(
        models.UserQuizRecord.user_id == current_user.id
    )

    if subject_id:
        # 需要通过 question 关联 subject_id
        base_query = base_query.join(
            models.Question,
            models.UserQuizRecord.question_id == models.Question.id
        ).filter(models.Question.subject_id == subject_id)

    # 总体统计
    total_records = base_query.all()
    total_questions = len(total_records)
    correct_count = sum(1 for r in total_records if r.is_correct)
    total_time = sum(r.time_spent_seconds or 0 for r in total_records)
    accuracy = round((correct_count / total_questions * 100), 1) if total_questions > 0 else 0

    # 按科目统计
    subject_stats_query = db.query(
        models.Question.subject_id,
        models.Subject.name,
        func.count(models.UserQuizRecord.id).label("total"),
        func.sum(sa_case(
            (models.UserQuizRecord.is_correct == True, 1),
            else_=0
        )).label("correct")
    ).join(
        models.Question,
        models.UserQuizRecord.question_id == models.Question.id
    ).join(
        models.Subject,
        models.Question.subject_id == models.Subject.id
    ).filter(
        models.UserQuizRecord.user_id == current_user.id
    )

    if subject_id:
        subject_stats_query = subject_stats_query.filter(models.Question.subject_id == subject_id)

    subject_stats = subject_stats_query.group_by(
        models.Question.subject_id, models.Subject.name
    ).all()

    by_subject = []
    for stat in subject_stats:
        sub_accuracy = round((stat.correct / stat.total * 100), 1) if stat.total > 0 else 0
        by_subject.append({
            "subject_id": stat.subject_id,
            "subject_name": stat.name,
            "total": stat.total,
            "correct": stat.correct,
            "accuracy": sub_accuracy
        })

    # 薄弱知识点（正确率最低的TOP5）
    kp_stats_query = db.query(
        models.Question.knowledge_point_id,
        models.KnowledgePoint.title,
        func.count(models.UserQuizRecord.id).label("total"),
        func.sum(sa_case(
            (models.UserQuizRecord.is_correct == True, 1),
            else_=0
        )).label("correct")
    ).join(
        models.Question,
        models.UserQuizRecord.question_id == models.Question.id
    ).join(
        models.KnowledgePoint,
        models.Question.knowledge_point_id == models.KnowledgePoint.id
    ).filter(
        models.UserQuizRecord.user_id == current_user.id,
        models.Question.knowledge_point_id.isnot(None)
    )

    if subject_id:
        kp_stats_query = kp_stats_query.filter(models.Question.subject_id == subject_id)

    kp_stats = kp_stats_query.group_by(
        models.Question.knowledge_point_id, models.KnowledgePoint.title
    ).having(func.count(models.UserQuizRecord.id) >= 2).all()  # 至少答过2题才有统计意义

    # 按正确率排序，取前5
    kp_list = []
    for stat in kp_stats:
        kp_accuracy = round((stat.correct / stat.total * 100), 1) if stat.total > 0 else 0
        kp_list.append({
            "knowledge_point_id": stat.knowledge_point_id,
            "title": stat.title,
            "total": stat.total,
            "correct": stat.correct,
            "accuracy": kp_accuracy
        })
    kp_list.sort(key=lambda x: x["accuracy"])
    weak_knowledge_points = kp_list[:5]

    # 连续答对（streak）：从最近的记录往回数，连续正确的最大值
    streak = 0
    recent_records = db.query(models.UserQuizRecord).filter(
        models.UserQuizRecord.user_id == current_user.id
    ).order_by(models.UserQuizRecord.created_at.desc()).limit(100).all()

    for record in recent_records:
        if record.is_correct:
            streak += 1
        else:
            break

    # 近期正确率趋势（最近7天）
    trend_data = []
    for i in range(6, -1, -1):
        day = datetime.now() - timedelta(days=i)
        day_str = day.strftime("%Y-%m-%d")

        day_query = db.query(models.UserQuizRecord).filter(
            models.UserQuizRecord.user_id == current_user.id,
            models.UserQuizRecord.created_at.like(f"{day_str}%")
        )
        if subject_id:
            day_query = day_query.join(
                models.Question,
                models.UserQuizRecord.question_id == models.Question.id
            ).filter(models.Question.subject_id == subject_id)

        day_records = day_query.all()
        day_total = len(day_records)
        day_correct = sum(1 for r in day_records if r.is_correct)

        if day_total > 0:
            day_accuracy = round((day_correct / day_total * 100), 1)
            trend_data.append({
                "date": day_str,
                "accuracy": day_accuracy,
                "count": day_total
            })

    return {
        "total_questions": total_questions,
        "correct_count": correct_count,
        "total_time_seconds": total_time,
        "accuracy": accuracy,
        "by_subject": by_subject,
        "weak_knowledge_points": weak_knowledge_points,
        "streak": streak,
        "recent_accuracy_trend": trend_data
    }


@router.get("/history")
def get_quiz_history(
    page: int = 1,
    page_size: int = 10,
    subject_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """练习历史 - 按会话分页返回"""
    # 获取所有不同的 session
    session_query = db.query(
        models.UserQuizRecord.quiz_session_id,
        func.count(models.UserQuizRecord.id).label("total"),
        func.sum(sa_case(
            (models.UserQuizRecord.is_correct == True, 1),
            else_=0
        )).label("correct"),
        func.sum(models.UserQuizRecord.time_spent_seconds).label("total_time"),
        func.min(models.UserQuizRecord.created_at).label("created_at")
    ).filter(
        models.UserQuizRecord.user_id == current_user.id,
        models.UserQuizRecord.quiz_session_id != ""
    )

    if subject_id:
        session_query = session_query.join(
            models.Question,
            models.UserQuizRecord.question_id == models.Question.id
        ).filter(models.Question.subject_id == subject_id)

    session_query = session_query.group_by(
        models.UserQuizRecord.quiz_session_id
    ).order_by(
        func.min(models.UserQuizRecord.created_at).desc()
    )

    # 总数
    total = session_query.count()

    # 分页
    offset = (page - 1) * page_size
    sessions = session_query.offset(offset).limit(page_size).all()

    # 为每个 session 查找科目名称（取该 session 中第一道题的科目）
    items = []
    for session in sessions:
        # 查找该 session 第一道题的科目
        first_record = db.query(models.UserQuizRecord).filter(
            models.UserQuizRecord.quiz_session_id == session.quiz_session_id,
            models.UserQuizRecord.user_id == current_user.id
        ).first()

        subject_name = ""
        sub_id = None
        if first_record:
            question = db.query(models.Question).filter(
                models.Question.id == first_record.question_id
            ).first()
            if question:
                sub_id = question.subject_id
                subject_obj = db.query(models.Subject).filter(
                    models.Subject.id == sub_id
                ).first()
                if subject_obj:
                    subject_name = subject_obj.name

        sess_total = session.total or 0
        sess_correct = session.correct or 0
        sess_accuracy = round((sess_correct / sess_total * 100), 1) if sess_total > 0 else 0

        items.append({
            "quiz_session_id": session.quiz_session_id,
            "subject_id": sub_id,
            "subject_name": subject_name,
            "total": sess_total,
            "correct": sess_correct,
            "accuracy": sess_accuracy,
            "total_time_seconds": session.total_time or 0,
            "created_at": session.created_at.isoformat() if session.created_at else None
        })

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": items
    }


@router.get("/difficulty/{subject_id}")
def get_difficulty_level(
    subject_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Sprint 14: 获取用户在某科目的当前难度等级"""
    udl = db.query(models.UserDifficultyLevel).filter(
        models.UserDifficultyLevel.user_id == current_user.id,
        models.UserDifficultyLevel.subject_id == subject_id
    ).first()

    if not udl:
        return {
            "subject_id": subject_id,
            "difficulty_level": 3,
            "consecutive_correct": 0,
            "consecutive_wrong": 0,
            "is_new": True
        }

    return {
        "subject_id": udl.subject_id,
        "difficulty_level": udl.difficulty_level,
        "consecutive_correct": udl.consecutive_correct,
        "consecutive_wrong": udl.consecutive_wrong,
        "is_new": False,
        "updated_at": udl.updated_at.isoformat() if udl.updated_at else None
    }

