"""
Homework system API module
Features: homework CRUD, publish, start homework, submit (auto-grade), view results, ranking
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from typing import Optional, List
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func
from datetime import datetime

import models
from database import get_db
from auth import get_current_user, require_teacher_or_admin
from audit import log_audit, ACTIONS

router = APIRouter(tags=["Homework System"])


# ==================== Pydantic Schemas ====================

class HomeworkQuestionItem(BaseModel):
    """Single question selected for homework"""
    question_id: int
    score: int = Field(5, ge=1, description="Score for this question")


class HomeworkCreate(BaseModel):
    title: str = Field(..., description="Homework title")
    description: str = Field("", description="Homework description")
    subject_id: Optional[int] = Field(None, description="Subject ID")
    duration_minutes: int = Field(30, ge=1, le=300, description="Duration in minutes")
    total_score: int = Field(100, ge=1, description="Total score")
    pass_score: int = Field(60, ge=0, description="Passing score")
    questions: List[HomeworkQuestionItem] = Field(..., description="Question list")
    deadline: Optional[str] = Field(None, description="Deadline (ISO format)")
    allow_resubmit: bool = Field(False, description="Allow resubmit")


class HomeworkUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    subject_id: Optional[int] = None
    duration_minutes: Optional[int] = Field(None, ge=1, le=300)
    total_score: Optional[int] = Field(None, ge=1)
    pass_score: Optional[int] = Field(None, ge=0)
    questions: Optional[List[HomeworkQuestionItem]] = None
    deadline: Optional[str] = None
    allow_resubmit: Optional[bool] = None


class HomeworkSubmitAnswer(BaseModel):
    """Submitted answer"""
    question_id: int
    user_answer: str = ""
    time_spent_seconds: int = 0


class HomeworkSubmitRequest(BaseModel):
    """Submit homework"""
    time_spent_seconds: int = Field(0, description="Total time spent (seconds)")
    answers: List[HomeworkSubmitAnswer] = Field(..., description="Answer list")


# ==================== Teacher/Admin endpoints ====================

@router.post("/homeworks/")
def create_homework(data: HomeworkCreate, db: Session = Depends(get_db), current_user=Depends(require_teacher_or_admin)):
    """Create homework (select questions, set duration and score)"""
    if not data.questions:
        raise HTTPException(status_code=400, detail="Homework requires at least one question")

    # Validate all questions exist
    question_ids = [q.question_id for q in data.questions]
    existing = db.query(models.Question).filter(
        models.Question.id.in_(question_ids),
        models.Question.is_active == True,
    ).all()
    if len(existing) != len(question_ids):
        raise HTTPException(status_code=400, detail="Some questions do not exist or are disabled")

    # Validate total score matches sum of question scores
    calculated_score = sum(q.score for q in data.questions)
    if calculated_score != data.total_score:
        raise HTTPException(
            status_code=400,
            detail=f"Sum of question scores ({calculated_score}) does not match total score ({data.total_score})"
        )

    # Parse deadline
    deadline_dt = None
    if data.deadline:
        try:
            deadline_dt = datetime.fromisoformat(data.deadline.replace("Z", "+00:00")).replace(tzinfo=None)
        except (ValueError, AttributeError):
            raise HTTPException(status_code=400, detail="Invalid deadline format, use ISO format")

    homework = models.Exam(
        title=data.title,
        description=data.description,
        creator_id=current_user.id,
        subject_id=data.subject_id,
        duration_minutes=data.duration_minutes,
        total_score=data.total_score,
        pass_score=data.pass_score,
        question_count=len(data.questions),
        deadline=deadline_dt,
        allow_resubmit=data.allow_resubmit,
    )
    db.add(homework)
    db.flush()

    for idx, item in enumerate(data.questions):
        eq = models.ExamQuestion(
            exam_id=homework.id,
            question_id=item.question_id,
            score=item.score,
            sort_order=idx,
        )
        db.add(eq)

    db.commit()
    db.refresh(homework)
    # Audit log
    log_audit(db, current_user.id, current_user.username, ACTIONS["HOMEWORK_CREATE"], "homework", homework.id,
              f"Create homework: {homework.title} ({len(data.questions)} questions, {data.duration_minutes}min)")
    return _homework_to_dict(homework, db)


@router.get("/homeworks/")
def list_homeworks(
    subject_id: Optional[int] = Query(None),
    is_published: Optional[bool] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Homework list (admin sees all, teacher sees own, student sees published)"""
    query = db.query(models.Exam).filter(models.Exam.is_active == True)

    if current_user.role == "student":
        query = query.filter(models.Exam.is_published == True)
    elif current_user.role == "teacher":
        # Teacher can see their own created homeworks and all published ones
        query = query.filter(
            (models.Exam.creator_id == current_user.id) | (models.Exam.is_published == True)
        )

    if subject_id is not None:
        query = query.filter(models.Exam.subject_id == subject_id)
    if is_published is not None:
        query = query.filter(models.Exam.is_published == is_published)

    total = query.count()
    homeworks = query.order_by(models.Exam.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [_homework_to_dict(h, db) for h in homeworks],
    }


@router.get("/homeworks/{homework_id}")
def get_homework(homework_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    """Homework details"""
    homework = db.query(models.Exam).filter(models.Exam.id == homework_id, models.Exam.is_active == True).first()
    if not homework:
        raise HTTPException(status_code=404, detail="Homework does not exist")
    if not homework.is_published and current_user.role == "student":
        raise HTTPException(status_code=403, detail="This homework has not been published yet")
    return _homework_to_dict(homework, db)


@router.put("/homeworks/{homework_id}")
def update_homework(homework_id: int, data: HomeworkUpdate, db: Session = Depends(get_db), current_user=Depends(require_teacher_or_admin)):
    """Edit homework (only unpublished homework can have questions edited)"""
    homework = db.query(models.Exam).filter(models.Exam.id == homework_id, models.Exam.is_active == True).first()
    if not homework:
        raise HTTPException(status_code=404, detail="Homework does not exist")

    # Teachers can only edit their own homeworks
    if current_user.role == "teacher" and homework.creator_id != current_user.id:
        raise HTTPException(status_code=403, detail="You can only edit your own homework")

    # Update basic fields
    update_fields = data.model_dump(exclude_unset=True, exclude={"questions"})
    for field, value in update_fields.items():
        if field == "deadline":
            if value:
                try:
                    setattr(homework, field, datetime.fromisoformat(value.replace("Z", "+00:00")).replace(tzinfo=None))
                except (ValueError, AttributeError):
                    raise HTTPException(status_code=400, detail="Invalid deadline format, use ISO format")
            else:
                setattr(homework, field, None)
        else:
            setattr(homework, field, value)

    # Update question list (only unpublished can modify)
    if data.questions is not None:
        if homework.is_published:
            raise HTTPException(status_code=400, detail="Published homework cannot have questions modified, please create new homework")

        if not data.questions:
            raise HTTPException(status_code=400, detail="Homework requires at least one question")

        question_ids = [q.question_id for q in data.questions]
        existing = db.query(models.Question).filter(
            models.Question.id.in_(question_ids),
            models.Question.is_active == True,
        ).all()
        if len(existing) != len(question_ids):
            raise HTTPException(status_code=400, detail="Some questions do not exist or are disabled")

        # Delete old question associations
        db.query(models.ExamQuestion).filter(models.ExamQuestion.exam_id == homework_id).delete()

        for idx, item in enumerate(data.questions):
            eq = models.ExamQuestion(
                exam_id=homework.id,
                question_id=item.question_id,
                score=item.score,
                sort_order=idx,
            )
            db.add(eq)

        homework.question_count = len(data.questions)

    homework.updated_at = datetime.now()
    db.commit()
    db.refresh(homework)
    return _homework_to_dict(homework, db)


@router.post("/homeworks/{homework_id}/publish")
def publish_homework(homework_id: int, db: Session = Depends(get_db), current_user=Depends(require_teacher_or_admin)):
    """Publish homework"""
    homework = db.query(models.Exam).filter(models.Exam.id == homework_id, models.Exam.is_active == True).first()
    if not homework:
        raise HTTPException(status_code=404, detail="Homework does not exist")
    if homework.is_published:
        raise HTTPException(status_code=400, detail="This homework has already been published")

    # Teachers can only publish their own homeworks
    if current_user.role == "teacher" and homework.creator_id != current_user.id:
        raise HTTPException(status_code=403, detail="You can only publish your own homework")

    if homework.question_count == 0:
        raise HTTPException(status_code=400, detail="Homework requires at least one question before publishing")

    homework.is_published = True
    homework.updated_at = datetime.now()
    db.commit()
    # Audit log
    log_audit(db, current_user.id, current_user.username, ACTIONS["HOMEWORK_PUBLISH"], "homework", homework_id,
              f"Publish homework: {homework.title}")
    return {"message": "Homework published", "homework_id": homework_id}


@router.delete("/homeworks/{homework_id}")
def delete_homework(homework_id: int, db: Session = Depends(get_db), current_user=Depends(require_teacher_or_admin)):
    """Delete homework (soft delete)"""
    homework = db.query(models.Exam).filter(models.Exam.id == homework_id, models.Exam.is_active == True).first()
    if not homework:
        raise HTTPException(status_code=404, detail="Homework does not exist")
    if homework.is_published:
        raise HTTPException(status_code=400, detail="Published homework cannot be deleted, please unpublish first")

    # Teachers can only delete their own homeworks
    if current_user.role == "teacher" and homework.creator_id != current_user.id:
        raise HTTPException(status_code=403, detail="You can only delete your own homework")

    homework.is_active = False
    db.commit()
    # Audit log
    log_audit(db, current_user.id, current_user.username, ACTIONS["HOMEWORK_DELETE"], "homework", homework_id,
              f"Delete homework: {homework.title}")
    return {"message": "Homework deleted", "homework_id": homework_id}


# ==================== Student endpoints ====================

@router.post("/homeworks/{homework_id}/start")
def start_homework(homework_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    """
    Student starts homework
    - Creates ExamRecord (unsubmitted state)
    - Returns homework questions (hides answers and explanations)
    - Prevents duplicate start (if not allow_resubmit)
    - If allow_resubmit and already submitted, allow re-do (return last result as reference)
    - Check deadline: if expired, cannot start
    """
    homework = db.query(models.Exam).filter(
        models.Exam.id == homework_id,
        models.Exam.is_active == True,
        models.Exam.is_published == True,
    ).first()
    if not homework:
        raise HTTPException(status_code=404, detail="Homework does not exist or has not been published")

    # Check deadline
    if homework.deadline and datetime.now() > homework.deadline:
        raise HTTPException(status_code=400, detail="Homework has passed the deadline and cannot be started")

    # Check for unsubmitted record
    existing_record = db.query(models.ExamRecord).filter(
        models.ExamRecord.exam_id == homework_id,
        models.ExamRecord.user_id == current_user.id,
        models.ExamRecord.is_submitted == False,
    ).first()
    if existing_record:
        raise HTTPException(status_code=400, detail="You have an unsubmitted homework record, please finish or abandon it first")

    # If allow_resubmit, check for last submitted record to return as reference
    last_submitted = None
    if homework.allow_resubmit:
        last_submitted = db.query(models.ExamRecord).filter(
            models.ExamRecord.exam_id == homework_id,
            models.ExamRecord.user_id == current_user.id,
            models.ExamRecord.is_submitted == True,
        ).order_by(models.ExamRecord.submitted_at.desc()).first()

    # Create homework record
    record = models.ExamRecord(
        exam_id=homework_id,
        user_id=current_user.id,
        total_score=homework.total_score,
        total_count=homework.question_count,
        started_at=datetime.now(),
    )
    db.add(record)
    db.flush()

    # Get homework questions (ordered by sort_order)
    exam_questions = db.query(models.ExamQuestion).filter(
        models.ExamQuestion.exam_id == homework_id,
    ).options(
        joinedload(models.ExamQuestion.question).joinedload(models.Question.options),
    ).order_by(models.ExamQuestion.sort_order).all()

    questions_out = []
    for eq in exam_questions:
        q = eq.question
        q_dict = {
            "question_id": q.id,
            "exam_question_id": eq.id,
            "question_type": q.question_type,
            "question_text": q.question_text,
            "difficulty": q.difficulty,
            "score": eq.score,
            "sort_order": eq.sort_order,
        }
        # Options (hide correct answer)
        if q.options:
            q_dict["options"] = [
                {"option_key": o.option_key, "option_text": o.option_text}
                for o in q.options
            ]
        questions_out.append(q_dict)

    db.commit()

    result = {
        "record_id": record.id,
        "homework": {
            "id": homework.id,
            "title": homework.title,
            "description": homework.description,
            "duration_minutes": homework.duration_minutes,
            "total_score": homework.total_score,
            "pass_score": homework.pass_score,
            "question_count": homework.question_count,
            "deadline": homework.deadline.isoformat() if homework.deadline else None,
            "allow_resubmit": homework.allow_resubmit,
        },
        "started_at": record.started_at.isoformat() if record.started_at else None,
        "questions": questions_out,
    }

    # Return last submitted record as reference if allow_resubmit
    if last_submitted:
        result["last_record"] = {
            "record_id": last_submitted.id,
            "score": last_submitted.score,
            "total_score": last_submitted.total_score,
            "correct_count": last_submitted.correct_count,
            "total_count": last_submitted.total_count,
            "is_passed": last_submitted.is_passed,
            "submitted_at": last_submitted.submitted_at.isoformat() if last_submitted.submitted_at else None,
        }

    return result


@router.post("/homeworks/{homework_id}/submit")
def submit_homework(homework_id: int, data: HomeworkSubmitRequest, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    """
    Submit homework (auto-grade)
    - Grade single/multi/true-false/fill-blank questions
    - Calculate total score, correct count
    - Determine pass/fail
    """
    # Get unsubmitted record
    record = db.query(models.ExamRecord).filter(
        models.ExamRecord.exam_id == homework_id,
        models.ExamRecord.user_id == current_user.id,
        models.ExamRecord.is_submitted == False,
    ).first()
    if not record:
        raise HTTPException(status_code=400, detail="No unsubmitted homework record found")

    homework = db.query(models.Exam).filter(models.Exam.id == homework_id).first()
    if not homework:
        raise HTTPException(status_code=404, detail="Homework does not exist")

    # Check deadline (allow some grace, but enforce if strictly past)
    # (Optional: could also block submit past deadline, but start already checks)

    # Get homework questions and scores
    exam_questions = db.query(models.ExamQuestion).filter(
        models.ExamQuestion.exam_id == homework_id,
    ).options(
        joinedload(models.ExamQuestion.question).joinedload(models.Question.options),
    ).order_by(models.ExamQuestion.sort_order).all()

    eq_map = {eq.question_id: eq for eq in exam_questions}
    answer_map = {a.question_id: a for a in data.answers}

    total_score = 0
    correct_count = 0

    for eq in exam_questions:
        q = eq.question
        ans = answer_map.get(q.question_id)
        user_answer = ans.user_answer.strip() if ans else ""
        time_spent = ans.time_spent_seconds if ans else 0

        # Grade
        is_correct, _ = _judge_homework_answer(q, user_answer)
        question_score = eq.score if is_correct else 0

        if is_correct:
            correct_count += 1
        total_score += question_score

        # Write answer record
        exam_answer = models.ExamAnswer(
            record_id=record.id,
            question_id=q.question_id,
            user_answer=user_answer,
            is_correct=is_correct,
            score=question_score,
            time_spent_seconds=time_spent,
        )
        db.add(exam_answer)

    # Update homework record
    record.score = total_score
    record.correct_count = correct_count
    record.total_count = len(exam_questions)
    record.time_spent_seconds = data.time_spent_seconds
    record.is_passed = total_score >= homework.pass_score
    record.is_submitted = True
    record.submitted_at = datetime.now()

    # Check if this is a re-submission (previous submitted records exist)
    previous_submissions = db.query(models.ExamRecord).filter(
        models.ExamRecord.exam_id == homework_id,
        models.ExamRecord.user_id == current_user.id,
        models.ExamRecord.is_submitted == True,
        models.ExamRecord.id != record.id,
    ).count()

    # Auto-mark wrong questions as mastered when re-completing with excellent score (>=90%)
    accuracy = correct_count / len(exam_questions) * 100 if exam_questions else 0
    is_excellent = accuracy >= 90

    if previous_submissions > 0 and is_excellent:
        _mark_wrong_questions_mastered_from_homework(db, current_user.id, exam_questions, answer_map)

    db.commit()

    # Auto-add wrong answers to wrong question book
    wrong_count = _add_wrong_questions_from_homework(db, current_user.id, exam_questions, answer_map)

    # Count auto-mastered questions (for response)
    mastered_count = 0
    if previous_submissions > 0 and is_excellent:
        mastered_count = _count_mastered_in_session(db, current_user.id, exam_questions)

    return {
        "record_id": record.id,
        "score": total_score,
        "total_score": homework.total_score,
        "correct_count": correct_count,
        "total_count": len(exam_questions),
        "accuracy": round(accuracy, 1),
        "is_passed": record.is_passed,
        "pass_score": homework.pass_score,
        "time_spent_seconds": data.time_spent_seconds,
        "wrong_added": wrong_count,
        "is_resubmission": previous_submissions > 0,
        "auto_mastered": mastered_count,
    }


@router.get("/homeworks/{homework_id}/result")
def get_homework_result(homework_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    """View homework result (with per-question details)"""
    record = db.query(models.ExamRecord).filter(
        models.ExamRecord.exam_id == homework_id,
        models.ExamRecord.user_id == current_user.id,
        models.ExamRecord.is_submitted == True,
    ).options(
        joinedload(models.ExamRecord.answers).joinedload(models.ExamAnswer.question).joinedload(models.Question.options),
    ).order_by(models.ExamRecord.submitted_at.desc()).first()

    if not record:
        raise HTTPException(status_code=404, detail="No submitted homework record found")

    homework = db.query(models.Exam).filter(models.Exam.id == homework_id).first()

    answers_out = []
    for ans in record.answers:
        q = ans.question
        a_dict = {
            "question_id": ans.question_id,
            "question_text": q.question_text if q else "",
            "question_type": q.question_type if q else "",
            "user_answer": ans.user_answer,
            "is_correct": ans.is_correct,
            "score": ans.score,
            "time_spent_seconds": ans.time_spent_seconds,
        }
        # Show correct answer and explanation
        if q:
            a_dict["explanation"] = q.explanation
            a_dict["difficulty"] = q.difficulty
            if q.question_type == "fill_blank":
                a_dict["correct_answer"] = q.fill_answer
            else:
                correct_keys = [o.option_key for o in q.options if o.is_correct] if q.options else []
                a_dict["correct_answer"] = ",".join(sorted(correct_keys))

            if q.options:
                a_dict["options"] = [
                    {"option_key": o.option_key, "option_text": o.option_text, "is_correct": o.is_correct}
                    for o in q.options
                ]
        answers_out.append(a_dict)

    return {
        "homework_id": homework_id,
        "homework_title": homework.title if homework else "",
        "record_id": record.id,
        "score": record.score,
        "total_score": record.total_score,
        "correct_count": record.correct_count,
        "total_count": record.total_count,
        "accuracy": round(record.correct_count / record.total_count * 100, 1) if record.total_count > 0 else 0,
        "is_passed": record.is_passed,
        "pass_score": homework.pass_score if homework else 60,
        "time_spent_seconds": record.time_spent_seconds,
        "started_at": record.started_at.isoformat() if record.started_at else None,
        "submitted_at": record.submitted_at.isoformat() if record.submitted_at else None,
        "answers": answers_out,
    }


@router.get("/my-homework-records")
def my_homework_records(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=50),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """My homework records"""
    query = db.query(models.ExamRecord).filter(
        models.ExamRecord.user_id == current_user.id,
        models.ExamRecord.is_submitted == True,
    ).options(joinedload(models.ExamRecord.exam))

    total = query.count()
    records = query.order_by(models.ExamRecord.submitted_at.desc()).offset((page - 1) * page_size).limit(page_size).all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "record_id": r.id,
                "homework_id": r.exam_id,
                "homework_title": r.exam.title if r.exam else "",
                "score": r.score,
                "total_score": r.total_score,
                "correct_count": r.correct_count,
                "total_count": r.total_count,
                "accuracy": round(r.correct_count / r.total_count * 100, 1) if r.total_count > 0 else 0,
                "is_passed": r.is_passed,
                "time_spent_seconds": r.time_spent_seconds,
                "submitted_at": r.submitted_at.isoformat() if r.submitted_at else None,
            }
            for r in records
        ],
    }


@router.get("/homeworks/{homework_id}/ranking")
def homework_ranking(
    homework_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Class ranking for homework"""
    homework = db.query(models.Exam).filter(models.Exam.id == homework_id, models.Exam.is_active == True).first()
    if not homework:
        raise HTTPException(status_code=404, detail="Homework does not exist")

    query = db.query(
        models.ExamRecord,
        models.User.username,
        models.User.real_name,
    ).join(
        models.User, models.ExamRecord.user_id == models.User.id
    ).filter(
        models.ExamRecord.exam_id == homework_id,
        models.ExamRecord.is_submitted == True,
    ).order_by(
        models.ExamRecord.score.desc(),
        models.ExamRecord.time_spent_seconds.asc(),
    )

    total = query.count()
    records = query.offset((page - 1) * page_size).limit(page_size).all()

    return {
        "homework_id": homework_id,
        "homework_title": homework.title,
        "total_records": total,
        "page": page,
        "page_size": page_size,
        "rankings": [
            {
                "rank": (page - 1) * page_size + idx + 1,
                "user_id": record.user_id,
                "username": username,
                "real_name": real_name or username,
                "score": record.score,
                "total_score": record.total_score,
                "accuracy": round(record.correct_count / record.total_count * 100, 1) if record.total_count > 0 else 0,
                "time_spent_seconds": record.time_spent_seconds,
                "is_passed": record.is_passed,
                "submitted_at": record.submitted_at.isoformat() if record.submitted_at else None,
            }
            for idx, (record, username, real_name) in enumerate(records)
        ],
    }


# ==================== Helper functions ====================

def _judge_homework_answer(question: models.Question, user_answer: str):
    """Grade by question type, returns (is_correct, correct_answer_str)"""
    q_type = question.question_type

    if q_type == "fill_blank":
        correct = (question.fill_answer or "").strip()
        user = user_answer.strip()
        possible = [a.strip() for a in correct.split("|")]
        is_correct = user.lower() in [a.lower() for a in possible]
        return is_correct, correct

    elif q_type == "true_false":
        user_key = user_answer.strip().upper()
        correct_keys = [o.option_key.upper() for o in question.options if o.is_correct]
        correct_str = correct_keys[0] if correct_keys else ""
        return user_key == correct_str, correct_str

    else:
        user_upper = user_answer.strip().upper()
        correct_keys = [o.option_key.upper() for o in question.options if o.is_correct]
        correct_str = ",".join(sorted(correct_keys))

        if user_upper == correct_str:
            return True, correct_str

        # Multi-select: compatible with "A,B" and "AB"
        if q_type == "multi_choice":
            normalized_user = sorted(user_upper.replace(",", ""))
            normalized_correct = sorted("".join(correct_keys))
            if normalized_user == normalized_correct:
                return True, correct_str

        return False, correct_str


def _add_wrong_questions_from_homework(db: Session, user_id: int, exam_questions: list, answer_map: dict) -> int:
    """Auto-add wrong answers from homework to wrong question book, returns count of new entries"""
    added = 0
    for eq in exam_questions:
        q = eq.question
        ans = answer_map.get(q.question_id)
        user_answer = ans.user_answer.strip() if ans else ""
        is_correct, _ = _judge_homework_answer(q, user_answer)

        if is_correct:
            continue

        # Get correct answer string
        if q.question_type == "fill_blank":
            correct_str = q.fill_answer
        else:
            correct_str = ",".join([o.option_key for o in q.options if o.is_correct])

        existing = db.query(models.WrongQuestion).filter(
            models.WrongQuestion.user_id == user_id,
            models.WrongQuestion.question == q.question_text,
            models.WrongQuestion.correct_answer == correct_str,
        ).first()
        if existing:
            continue

        wrong = models.WrongQuestion(
            user_id=user_id,
            knowledge_point_id=q.knowledge_point_id,
            question=q.question_text,
            my_answer=user_answer,
            correct_answer=correct_str,
            analysis=q.explanation,
            status="unmastered",
            is_mastered=False,
        )
        db.add(wrong)
        added += 1

    return added


def _mark_wrong_questions_mastered_from_homework(db: Session, user_id: int, exam_questions: list, answer_map: dict) -> int:
    """When re-completing homework with excellent score (>=90%), auto-mark related wrong questions as mastered.
    Also marks any correctly-answered questions' existing wrong entries as mastered."""
    mastered = 0
    for eq in exam_questions:
        q = eq.question
        ans = answer_map.get(q.question_id)
        user_answer = ans.user_answer.strip() if ans else ""
        is_correct, _ = _judge_homework_answer(q, user_answer)

        if not is_correct:
            continue

        if q.question_type == "fill_blank":
            correct_str = q.fill_answer
        else:
            correct_str = ",".join([o.option_key for o in q.options if o.is_correct])

        existing_wrong = db.query(models.WrongQuestion).filter(
            models.WrongQuestion.user_id == user_id,
            models.WrongQuestion.question == q.question_text,
            models.WrongQuestion.is_mastered == False,
        ).first()

        if existing_wrong:
            existing_wrong.is_mastered = True
            existing_wrong.status = "mastered"
            existing_wrong.redo_count = (existing_wrong.redo_count or 0) + 1
            existing_wrong.last_review_date = datetime.now()
            mastered += 1

    return mastered


def _count_mastered_in_session(db: Session, user_id: int, exam_questions: list) -> int:
    """Count how many wrong questions were auto-mastered in this submission"""
    count = 0
    for eq in exam_questions:
        q = eq.question
        mastered_entries = db.query(models.WrongQuestion).filter(
            models.WrongQuestion.user_id == user_id,
            models.WrongQuestion.question == q.question_text,
            models.WrongQuestion.is_mastered == True,
            models.WrongQuestion.status == "mastered",
        ).count()
        if mastered_entries > 0:
            count += 1
    return count


def _homework_to_dict(exam: models.Exam, db: Session = None) -> dict:
    """Convert Exam ORM object to dictionary"""
    result = {
        "id": exam.id,
        "title": exam.title,
        "description": exam.description,
        "creator_id": exam.creator_id,
        "subject_id": exam.subject_id,
        "subject_name": exam.subject.name if exam.subject else None,
        "duration_minutes": exam.duration_minutes,
        "total_score": exam.total_score,
        "pass_score": exam.pass_score,
        "question_count": exam.question_count,
        "is_published": exam.is_published,
        "is_active": exam.is_active,
        "deadline": exam.deadline.isoformat() if exam.deadline else None,
        "allow_resubmit": exam.allow_resubmit if hasattr(exam, 'allow_resubmit') else False,
        "created_at": exam.created_at.isoformat() if exam.created_at else None,
        "updated_at": exam.updated_at.isoformat() if exam.updated_at else None,
    }

    # Statistics
    if db:
        record_count = db.query(func.count(models.ExamRecord.id)).filter(
            models.ExamRecord.exam_id == exam.id,
            models.ExamRecord.is_submitted == True,
        ).scalar() or 0
        avg_score = db.query(func.avg(models.ExamRecord.score)).filter(
            models.ExamRecord.exam_id == exam.id,
            models.ExamRecord.is_submitted == True,
        ).scalar()
        result["record_count"] = record_count
        result["avg_score"] = round(float(avg_score), 1) if avg_score else None

    return result
