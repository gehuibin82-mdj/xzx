"""错题管理 API 模块

从 main.py 中拆分出的错题 CRUD 路由，
包含错题的增删改查、批量创建、重做、复习完成等功能。
"""
import json
import os
import uuid
from datetime import datetime, timedelta
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Form, File, UploadFile, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

import models
import database
import auth
from cache import invalidate_by_prefix
from review_utils import create_review_schedule

router = APIRouter()

STAGE_LABELS = {"primary": "小学", "middle": "初中", "high": "高中"}


# ========== Pydantic 模型 ==========

class WQCreate(BaseModel):
    """创建错题请求体"""
    # user_id 已从 JWT Token 中提取，前端无需传递
    subject_id: Optional[int] = None        # 科目ID（没选知识点时也能按科目分类）
    knowledge_point_id: Optional[int] = None  # 所属知识点ID（用于按科目分类）
    knowledge_point_ids: Optional[str] = "[]"  # 多知识点关联，JSON数组格式
    question: Optional[str] = ""    # 题目内容（支持纯图片题目，所以可选）
    image_url: Optional[str] = ""    # 题目图片路径
    image_description: Optional[str] = ""  # 题目配图描述（AI识别）
    my_answer: Optional[str] = ""
    my_answer_image_url: Optional[str] = ""  # 我的答案图片
    correct_answer: Optional[str] = ""
    correct_answer_image_url: Optional[str] = ""  # 正确答案图片
    analysis: Optional[str] = ""
    difficulty_points: Optional[str] = "[]"   # 解题难点，JSON数组格式
    mistake_points: Optional[str] = "[]"      # 易错点，JSON数组格式
    solution_hints: Optional[str] = "[]"      # 解题思路提示，JSON数组格式
    exam_tags: Optional[str] = "[]"           # 考点标签，JSON数组格式
    mistake_analysis: Optional[str] = ""       # 错误原因分析


class WQUpdate(BaseModel):
    """更新错题请求体"""
    is_mastered: Optional[bool] = None
    subject_id: Optional[int] = None
    knowledge_point_id: Optional[int] = None
    knowledge_point_ids: Optional[str] = None  # 多知识点关联，JSON数组格式
    question: Optional[str] = None
    image_url: Optional[str] = None            # 题目图片URL（支持多张逗号分隔）
    image_description: Optional[str] = None    # 题目配图描述（AI识别）
    my_answer: Optional[str] = None
    my_answer_image_url: Optional[str] = None
    correct_answer: Optional[str] = None
    correct_answer_image_url: Optional[str] = None  # 正确答案图片
    analysis: Optional[str] = None
    difficulty_points: Optional[str] = None    # 解题难点，JSON数组格式
    mistake_points: Optional[str] = None       # 易错点，JSON数组格式
    solution_hints: Optional[str] = None       # 解题思路提示，JSON数组格式
    exam_tags: Optional[str] = None            # 考点标签，JSON数组格式
    mistake_analysis: Optional[str] = None     # 错误原因分析


class KPQuickCreate(BaseModel):
    """学生端快速创建知识点（最少字段）"""
    subject_id: int
    title: str
    content: Optional[str] = ""  # 可选，默认用标题


# ========== 辅助函数 ==========

def _get_kp_titles(db: Session, kp_ids_str: str) -> list:
    """根据 JSON 数组格式的知识点ID列表，返回知识点标题列表"""
    try:
        kp_ids = json.loads(kp_ids_str) if kp_ids_str else []
    except (json.JSONDecodeError, TypeError):
        return []
    if not kp_ids:
        return []
    kps = db.query(models.KnowledgePoint).filter(models.KnowledgePoint.id.in_(kp_ids)).all()
    return [{"id": kp.id, "title": kp.title} for kp in kps]


def _get_subject_name(q):
    """获取错题的科目名（含学段前缀）"""
    # 优先从 subject_id 直接取科目名
    if q.subject:
        return f"{STAGE_LABELS.get(q.subject.stage, '')}{q.subject.name}"
    # 其次从 knowledge_point -> subject 取
    if q.knowledge_point and q.knowledge_point.subject:
        return f"{STAGE_LABELS.get(q.knowledge_point.subject.stage, '')}{q.knowledge_point.subject.name}"
    return ""


# ========== 路由 ==========

@router.post("/knowledge-points/quick-create")
def quick_create_knowledge_point(
    req: KPQuickCreate,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """学生端快速创建知识点，只需要科目和标题"""
    # 验证科目存在
    subject = db.query(models.Subject).filter(models.Subject.id == req.subject_id).first()
    if not subject:
        raise HTTPException(status_code=400, detail="科目不存在")
    # 检查是否已存在同名知识点
    existing = db.query(models.KnowledgePoint).filter(
        models.KnowledgePoint.subject_id == req.subject_id,
        models.KnowledgePoint.title == req.title.strip()
    ).first()
    if existing:
        return {"id": existing.id, "title": existing.title, "message": "知识点已存在，直接使用"}
    # 创建新知识点
    kp = models.KnowledgePoint(
        subject_id=req.subject_id,
        title=req.title.strip(),
        content=req.content or req.title.strip(),
        difficulty=3
    )
    db.add(kp)
    db.commit()
    db.refresh(kp)
    # 清除缓存
    invalidate_by_prefix("knowledge_points")
    return {"id": kp.id, "title": kp.title, "message": "知识点创建成功"}


@router.get("/wrong-questions/")
# 已移除缓存装饰器：错题是用户私有数据，必须按 user_id 隔离，共用缓存会导致数据泄露
def get_wrong_questions(
    sort: str = "created_desc",
    student_id: Optional[int] = None,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """获取错题列表。支持排序。
    - 普通学生：只能查自己的错题（user_id = current_user.id）
    - 管理员：可传 student_id 代查某学生的错题
    sort参数: created_desc(最新在前)/created_asc/subject/subject_desc/unmastered(未掌握优先)/mastered
    """
    # 确定查询的 user_id
    target_user_id = current_user.id
    if student_id and current_user.role == 'admin':
        target_user_id = student_id

    query = db.query(models.WrongQuestion).options(
        joinedload(models.WrongQuestion.knowledge_point).joinedload(models.KnowledgePoint.subject),
        joinedload(models.WrongQuestion.subject)
    ).filter(
        models.WrongQuestion.user_id == target_user_id
    )
    # 排序
    sort_map = {
        "created_desc": models.WrongQuestion.created_at.desc(),
        "created_asc": models.WrongQuestion.created_at.asc(),
        "unmastered": [models.WrongQuestion.is_mastered.asc(), models.WrongQuestion.created_at.desc()],
        "mastered": [models.WrongQuestion.is_mastered.desc(), models.WrongQuestion.created_at.desc()],
    }
    order_clause = sort_map.get(sort, sort_map["created_desc"])
    if isinstance(order_clause, list):
        for clause in order_clause:
            query = query.order_by(clause)
    else:
        query = query.order_by(order_clause)
    questions = query.all()

    return [
        {
            "id": q.id,
            "subject_id": q.subject_id,
            "subject_stage": q.subject.stage if q.subject else "",
            "knowledge_point_id": q.knowledge_point_id,
            "knowledge_point_ids": q.knowledge_point_ids or "[]",
            "knowledge_point_titles": _get_kp_titles(db, q.knowledge_point_ids) if q.knowledge_point_ids else [],
            "knowledge_point_title": q.knowledge_point.title if q.knowledge_point else "",
            "subject_name": _get_subject_name(q),
            "question": q.question or '',
            "image_url": q.image_url or '',
            "my_answer": q.my_answer or '',
            "my_answer_image_url": q.my_answer_image_url or '',
            "correct_answer": q.correct_answer or '',
            "correct_answer_image_url": q.correct_answer_image_url or '',
            "analysis": q.analysis or '',
            "difficulty_points": q.difficulty_points or "[]",
            "mistake_points": q.mistake_points or "[]",
            "solution_hints": q.solution_hints or "[]",
            "exam_tags": q.exam_tags or "[]",
            "is_mastered": q.is_mastered,
            "created_at": q.created_at.isoformat() if q.created_at else None,
            # 重做相关字段
            "redo_count": q.redo_count or 0,
            "redo_answer": q.redo_answer or '',
            "redo_answer_image_url": q.redo_answer_image_url or '',
            "redo_explanation": q.redo_explanation or '',
            "redo_at": q.redo_at.isoformat() if q.redo_at else None,
            "redo_ai_analysis": q.redo_ai_analysis or ''
        }
        for q in questions
    ]


@router.get("/admin/wrong-questions/{user_id}")
def get_student_wrong_questions(
    user_id: int,
    db: Session = Depends(database.get_db),
    _: models.User = Depends(auth.require_admin)
):
    """管理员查看指定学生的错题列表（优化：joinedload 预加载，2次SQL）"""
    questions = db.query(models.WrongQuestion).options(
        joinedload(models.WrongQuestion.knowledge_point).joinedload(models.KnowledgePoint.subject)
    ).filter(
        models.WrongQuestion.user_id == user_id
    ).order_by(models.WrongQuestion.created_at.desc()).all()

    return [
        {
            "id": q.id,
            "subject_id": q.subject_id,
            "knowledge_point_id": q.knowledge_point_id,
            "knowledge_point_ids": q.knowledge_point_ids or "[]",
            "knowledge_point_title": q.knowledge_point.title if q.knowledge_point else "",
            "knowledge_point_titles": _get_kp_titles(db, q.knowledge_point_ids) if q.knowledge_point_ids else [],
            "subject_name": f"{STAGE_LABELS.get(q.knowledge_point.subject.stage, '')}{q.knowledge_point.subject.name}" if q.knowledge_point and q.knowledge_point.subject else "",
            "question": q.question or '',
            "image_url": q.image_url or '',
            "my_answer": q.my_answer or '',
            "my_answer_image_url": q.my_answer_image_url or '',
            "correct_answer": q.correct_answer or '',
            "correct_answer_image_url": q.correct_answer_image_url or '',
            "analysis": q.analysis or '',
            "difficulty_points": q.difficulty_points or "[]",
            "mistake_points": q.mistake_points or "[]",
            "solution_hints": q.solution_hints or "[]",
            "exam_tags": q.exam_tags or "[]",
            "is_mastered": q.is_mastered,
            "status": q.status,
            "created_at": q.created_at.isoformat() if q.created_at else None,
            # 重做相关字段
            "redo_count": q.redo_count or 0,
            "redo_answer": q.redo_answer or '',
            "redo_answer_image_url": q.redo_answer_image_url or '',
            "redo_explanation": q.redo_explanation or '',
            "redo_at": q.redo_at.isoformat() if q.redo_at else None,
            "redo_ai_analysis": q.redo_ai_analysis or ''
        }
        for q in questions
    ]


@router.post("/wrong-questions/")
async def create_wrong_question(
    request: Request,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """创建错题。支持 FormData（文件上传）和 JSON 两种提交方式。
    - 普通学生：user_id 强制使用 Token 中的值
    - 管理员：可传 student_id 代指定学生创建
    """
    from config import settings

    content_type = request.headers.get("content-type", "")

    # 根据 Content-Type 解析请求体
    if "multipart/form-data" in content_type or "application/x-www-form-urlencoded" in content_type:
        form = await request.form()
        data = dict(form)
    else:
        # JSON 请求
        data = await request.json()

    # 提取字段（兼容两种格式）
    def _int(val, default=None):
        if val is None or val == "" or val == "None":
            return default
        try:
            return int(val)
        except (ValueError, TypeError):
            return default

    def _str(val, default=""):
        if val is None:
            return default
        return str(val)

    subject_id = _int(data.get("subject_id"))
    knowledge_point_id = _int(data.get("knowledge_point_id"))
    knowledge_point_ids = _str(data.get("knowledge_point_ids"), "[]")
    question = _str(data.get("question"), "")
    image_description = _str(data.get("image_description"), "")
    my_answer = _str(data.get("my_answer"), "")
    correct_answer = _str(data.get("correct_answer"), "")
    analysis = _str(data.get("analysis"), "")
    difficulty_points = _str(data.get("difficulty_points"), "[]")
    mistake_points = _str(data.get("mistake_points"), "[]")
    solution_hints = _str(data.get("solution_hints"), "[]")
    exam_tags = _str(data.get("exam_tags"), "[]")
    mistake_analysis = _str(data.get("mistake_analysis"), "")
    image_url = _str(data.get("image_url"), "")
    my_answer_image_url = _str(data.get("my_answer_image_url"), "")
    student_id = _int(data.get("student_id"))

    # 确定目标 user_id
    target_user_id = current_user.id
    if student_id and current_user.role == 'admin':
        target_user_id = student_id

    # 处理图片文件上传（仅 FormData 方式）
    saved_image_url = image_url
    saved_answer_image_url = my_answer_image_url

    upload_dir = os.path.join(settings.UPLOAD_DIR, str(target_user_id))
    os.makedirs(upload_dir, exist_ok=True)

    # 从 FormData 中提取文件
    if "multipart/form-data" in content_type:
        form = await request.form()
        # 题目图片文件
        image_files = form.getlist("image") if hasattr(form, "getlist") else []
        if not image_files:
            # 单文件情况
            img_file = form.get("image")
            if img_file and hasattr(img_file, 'filename') and img_file.filename:
                image_files = [img_file]
            else:
                image_files = []

        if image_files:
            url_parts = []
            for img_file in image_files:
                if hasattr(img_file, 'filename') and img_file.filename:
                    # 安全：验证文件类型
                    content_type = getattr(img_file, 'content_type', '') or ''
                    if content_type and content_type not in {"image/jpeg", "image/png", "image/gif", "image/webp"}:
                        continue  # 跳过非法类型
                    # 安全：只取 basename 防止路径遍历，限制扩展名
                    safe_ext = os.path.splitext(os.path.basename(img_file.filename))[1] or ".jpg"
                    safe_ext = safe_ext.lower()
                    if safe_ext not in ['.jpg', '.jpeg', '.png', '.gif', '.webp']:
                        safe_ext = ".jpg"
                    fname = f"{uuid.uuid4().hex}{safe_ext}"
                    save_path = os.path.join(upload_dir, fname)
                    contents = await img_file.read()
                    # 安全：限制单文件大小 20MB
                    if len(contents) > 20 * 1024 * 1024:
                        continue
                    with open(save_path, "wb") as f:
                        f.write(contents)
                    url_parts.append(f"/uploads/{target_user_id}/{fname}")
            if url_parts:
                saved_image_url = ",".join(url_parts)

        # 答案图片文件
        answer_files = form.getlist("my_answer_image") if hasattr(form, "getlist") else []
        if not answer_files:
            ans_file = form.get("my_answer_image")
            if ans_file and hasattr(ans_file, 'filename') and ans_file.filename:
                answer_files = [ans_file]
            else:
                answer_files = []

        if answer_files:
            url_parts = []
            for ans_file in answer_files:
                if hasattr(ans_file, 'filename') and ans_file.filename:
                    # 安全：验证文件类型
                    content_type = getattr(ans_file, 'content_type', '') or ''
                    if content_type and content_type not in {"image/jpeg", "image/png", "image/gif", "image/webp"}:
                        continue
                    # 安全：只取 basename 防止路径遍历，限制扩展名
                    safe_ext = os.path.splitext(os.path.basename(ans_file.filename))[1] or ".jpg"
                    safe_ext = safe_ext.lower()
                    if safe_ext not in ['.jpg', '.jpeg', '.png', '.gif', '.webp']:
                        safe_ext = ".jpg"
                    fname = f"{uuid.uuid4().hex}{safe_ext}"
                    save_path = os.path.join(upload_dir, fname)
                    contents = await ans_file.read()
                    # 安全：限制单文件大小 20MB
                    if len(contents) > 20 * 1024 * 1024:
                        continue
                    with open(save_path, "wb") as f:
                        f.write(contents)
                    url_parts.append(f"/uploads/{target_user_id}/{fname}")
            if url_parts:
                saved_answer_image_url = ",".join(url_parts)

    # 处理多知识点：如果传了 knowledge_point_ids，取第一个作为主知识点
    kp_ids = []
    try:
        kp_ids = json.loads(knowledge_point_ids) if knowledge_point_ids else []
    except (json.JSONDecodeError, TypeError):
        kp_ids = []

    primary_kp_id = knowledge_point_id
    if not primary_kp_id and kp_ids:
        primary_kp_id = kp_ids[0]

    wq = models.WrongQuestion(
        user_id=target_user_id,
        subject_id=subject_id,
        knowledge_point_id=primary_kp_id,
        knowledge_point_ids=knowledge_point_ids or "[]",
        question=question,
        my_answer=my_answer or "",
        my_answer_image_url=saved_answer_image_url,
        correct_answer=correct_answer or "",
        correct_answer_image_url="",
        analysis=analysis or "",
        difficulty_points=difficulty_points or "[]",
        mistake_points=mistake_points or "[]",
        solution_hints=solution_hints or "[]",
        image_url=saved_image_url,
        image_description=image_description or "",
        exam_tags=exam_tags or "[]",
        mistake_analysis=mistake_analysis or "",
        status="unmastered",
        next_review_date=datetime.now(),
        review_count=0
    )
    db.add(wq)
    db.commit()
    db.refresh(wq)

    # A3: 如果错题关联了知识点，自动创建复习计划（今天即可复习）
    if wq.knowledge_point_id:
        existing = db.query(models.ReviewSchedule).filter(
            models.ReviewSchedule.user_id == target_user_id,
            models.ReviewSchedule.knowledge_point_id == wq.knowledge_point_id,
            models.ReviewSchedule.is_completed == False
        ).first()
        if not existing:
            create_review_schedule(
                user_id=target_user_id,
                knowledge_point_id=wq.knowledge_point_id,
                db=db,
                immediate=True  # 当天添加当天复习
            )


    # 清除错题缓存和学习统计缓存（避免管理员看到旧的统计数据）
    invalidate_by_prefix("wrong_questions")
    invalidate_by_prefix("study_stats")

    return {"id": wq.id}


@router.put("/wrong-questions/{wq_id}")
async def update_wrong_question(
    wq_id: int,
    request: Request,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """更新错题，支持修改题目内容、答案、解析等所有字段。支持 JSON 和 FormData（文件上传）。"""
    from config import settings

    wq = db.query(models.WrongQuestion).filter(models.WrongQuestion.id == wq_id).first()
    if not wq:
        raise HTTPException(status_code=404, detail="错题不存在")
    if wq.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="无权操作他人的错题")

    content_type = request.headers.get("content-type", "")
    data = {}

    def _int(val, default=None):
        if val is None or val == "" or val == "None":
            return default
        try:
            return int(val)
        except (ValueError, TypeError):
            return default

    def _str(val, default=""):
        if val is None:
            return default
        return str(val)

    if "multipart/form-data" in content_type or "application/x-www-form-urlencoded" in content_type:
        form = await request.form()
        data = dict(form)
    else:
        data = await request.json()

    subject_id = _int(data.get("subject_id"))
    knowledge_point_id = _int(data.get("knowledge_point_id"))
    knowledge_point_ids = data.get("knowledge_point_ids")
    question = data.get("question")
    image_description = data.get("image_description")
    my_answer = data.get("my_answer")
    correct_answer = data.get("correct_answer")
    analysis = data.get("analysis")
    difficulty_points = data.get("difficulty_points")
    mistake_points = data.get("mistake_points")
    solution_hints = data.get("solution_hints")
    exam_tags = data.get("exam_tags")
    mistake_analysis = data.get("mistake_analysis")
    image_url_val = data.get("image_url")
    my_answer_image_url_val = data.get("my_answer_image_url")
    is_mastered_val = data.get("is_mastered")
    # bool 解析
    if isinstance(is_mastered_val, str):
        is_mastered_val = is_mastered_val.lower() in ("true", "1", "yes")

    # 处理图片文件上传
    upload_dir = os.path.join(settings.UPLOAD_DIR, str(current_user.id))
    os.makedirs(upload_dir, exist_ok=True)

    if "multipart/form-data" in content_type:
        form = await request.form()
        # 题目图片
        image_files = form.getlist("image") if hasattr(form, "getlist") else []
        if not image_files:
            img_file = form.get("image")
            if img_file and hasattr(img_file, 'filename') and img_file.filename:
                image_files = [img_file]
        if image_files:
            url_parts = []
            for img_file in image_files:
                if hasattr(img_file, 'filename') and img_file.filename:
                    ct = getattr(img_file, 'content_type', '') or ''
                    if ct and ct not in {"image/jpeg", "image/png", "image/gif", "image/webp"}:
                        continue
                    safe_ext = os.path.splitext(os.path.basename(img_file.filename))[1] or ".jpg"
                    if safe_ext.lower() not in ['.jpg', '.jpeg', '.png', '.gif', '.webp']:
                        safe_ext = ".jpg"
                    fname = f"{uuid.uuid4().hex}{safe_ext}"
                    save_path = os.path.join(upload_dir, fname)
                    contents = await img_file.read()
                    if len(contents) > 20 * 1024 * 1024:
                        continue
                    with open(save_path, "wb") as f:
                        f.write(contents)
                    url_parts.append(f"/uploads/{current_user.id}/{fname}")
            if url_parts:
                wq.image_url = ",".join(url_parts)

        # 答案图片
        answer_files = form.getlist("my_answer_image") if hasattr(form, "getlist") else []
        if not answer_files:
            ans_file = form.get("my_answer_image")
            if ans_file and hasattr(ans_file, 'filename') and ans_file.filename:
                answer_files = [ans_file]
        if answer_files:
            url_parts = []
            for ans_file in answer_files:
                if hasattr(ans_file, 'filename') and ans_file.filename:
                    ct = getattr(ans_file, 'content_type', '') or ''
                    if ct and ct not in {"image/jpeg", "image/png", "image/gif", "image/webp"}:
                        continue
                    safe_ext = os.path.splitext(os.path.basename(ans_file.filename))[1] or ".jpg"
                    if safe_ext.lower() not in ['.jpg', '.jpeg', '.png', '.gif', '.webp']:
                        safe_ext = ".jpg"
                    fname = f"{uuid.uuid4().hex}{safe_ext}"
                    save_path = os.path.join(upload_dir, fname)
                    contents = await ans_file.read()
                    if len(contents) > 20 * 1024 * 1024:
                        continue
                    with open(save_path, "wb") as f:
                        f.write(contents)
                    url_parts.append(f"/uploads/{current_user.id}/{fname}")
            if url_parts:
                wq.my_answer_image_url = ",".join(url_parts)

    # 更新各字段（仅当请求中提供值时）
    if is_mastered_val is not None:
        wq.is_mastered = is_mastered_val
        wq.status = "mastered" if is_mastered_val else "unmastered"
        db.flush()
        if is_mastered_val and wq.knowledge_point_id:
            unmastered_count = db.query(models.WrongQuestion).filter(
                models.WrongQuestion.user_id == current_user.id,
                models.WrongQuestion.knowledge_point_id == wq.knowledge_point_id,
                models.WrongQuestion.is_mastered == False
            ).count()
            if unmastered_count == 0:
                db.query(models.ReviewSchedule).filter(
                    models.ReviewSchedule.user_id == current_user.id,
                    models.ReviewSchedule.knowledge_point_id == wq.knowledge_point_id,
                    models.ReviewSchedule.is_completed == False
                ).update({"is_completed": True})
    if subject_id is not None:
        wq.subject_id = subject_id
    if knowledge_point_id is not None:
        wq.knowledge_point_id = knowledge_point_id
    if knowledge_point_ids is not None:
        wq.knowledge_point_ids = knowledge_point_ids
        if knowledge_point_id is None:
            try:
                kp_ids = json.loads(knowledge_point_ids)
                if kp_ids:
                    wq.knowledge_point_id = kp_ids[0]
            except (json.JSONDecodeError, TypeError):
                pass
    if image_url_val is not None:
        wq.image_url = image_url_val
    if image_description is not None:
        wq.image_description = image_description
    if question is not None:
        wq.question = question
    if my_answer is not None:
        wq.my_answer = my_answer
    if my_answer_image_url_val is not None:
        wq.my_answer_image_url = my_answer_image_url_val
    if correct_answer is not None:
        wq.correct_answer = correct_answer
    if analysis is not None:
        wq.analysis = analysis
    if difficulty_points is not None:
        wq.difficulty_points = difficulty_points
    if mistake_points is not None:
        wq.mistake_points = mistake_points
    if solution_hints is not None:
        wq.solution_hints = solution_hints
    if exam_tags is not None:
        wq.exam_tags = exam_tags
    if mistake_analysis is not None:
        wq.mistake_analysis = mistake_analysis

    db.commit()
    db.refresh(wq)

    invalidate_by_prefix("wrong_questions")
    invalidate_by_prefix("study_stats")

    return {
        "message": "已更新",
        "id": wq.id,
        "question": wq.question,
        "my_answer": wq.my_answer,
        "correct_answer": wq.correct_answer,
        "analysis": wq.analysis,
        "is_mastered": wq.is_mastered
    }


@router.post("/wrong-questions/{wq_id}/redo-correct")
def redo_correct(
    wq_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """
    错题掌握状态切换：
    - 如果当前未掌握 → 标记为已掌握，创建遗忘曲线复习计划
    - 如果当前已掌握 → 取消掌握
    """
    # 1. 查找错题
    wq = db.query(models.WrongQuestion).filter(models.WrongQuestion.id == wq_id).first()
    if not wq:
        raise HTTPException(status_code=404, detail="错题不存在")
    if wq.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="无权操作他人的错题")

    # 2. 切换掌握状态
    unmastered = False
    if wq.is_mastered:
        # 当前已掌握 → 取消掌握
        wq.is_mastered = False
        wq.status = "unmastered"
        unmastered = True
    else:
        # 当前未掌握 → 标记为已掌握
        wq.is_mastered = True
        wq.status = "mastered"

        # 3. 如果有关联知识点，创建遗忘曲线复习计划
        if wq.knowledge_point_id:
            create_review_schedule(
                user_id=current_user.id,
                knowledge_point_id=wq.knowledge_point_id,
                db=db
            )

    db.commit()

    # 4. 清缓存
    invalidate_by_prefix("wrong_questions")
    invalidate_by_prefix("study_stats")

    return {
        "message": "已取消掌握" if unmastered else "已标记为掌握，并加入遗忘曲线复习计划",
        "id": wq.id,
        "is_mastered": not unmastered
    }


class WQRedoSubmit(BaseModel):
    """提交错题重做答案"""
    redo_answer: str = Field(default="", description="学生本次重做的答案（可能为空，如只有图片答案）")
    redo_answer_image_url: Optional[str] = Field(default="", description="重做答案图片")
    explanation: Optional[str] = Field(default="", description="学生口头讲解/解题思路说明（费曼输出）")
    study_duration_seconds: Optional[int] = Field(default=0, description="本次学习耗时（秒）")


@router.post("/wrong-questions/{wq_id}/redo-submit")
async def redo_submit(
    wq_id: int,
    req: WQRedoSubmit,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """
    提交错题重做答案（费曼学习法 - 输出验证环节）

    流程：
    1. 保存学生重做答案和讲解内容
    2. 触发AI分析（对比新答案 vs 正确答案）
    3. 根据AI分析结果，自动加入遗忘曲线复习计划
    4. 保存完整的学习历史记录（用于教师/管理员查看）
    """
    from ai_service import ai_service

    # 1. 查找错题
    wq = db.query(models.WrongQuestion).filter(models.WrongQuestion.id == wq_id).first()
    if not wq:
        raise HTTPException(status_code=404, detail="错题不存在")
    if wq.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="无权操作他人的错题")

    # 2. 保存重做答案到错题记录（保留最新一次）
    wq.redo_answer = req.redo_answer
    wq.redo_answer_image_url = req.redo_answer_image_url or ""
    wq.redo_explanation = req.explanation or ""
    wq.redo_count = (wq.redo_count or 0) + 1
    wq.redo_at = datetime.now()
    db.commit()  # ★ 先提交重做答案，释放数据库锁，避免 AI 分析期间阻塞其他写操作

    # 3. 触发AI分析（如果配置了AI）
    ai_result = {
        "success": False,
        "is_correct": False,
        "analysis": "",
        "weakness_found": [],
        "guidance": "",
        "encouragement": "",
        "explanation_quality": "",
        "explanation_feedback": ""
    }

    if ai_service.is_configured(current_user):
        try:
            # 获取科目名
            subject_name = ""
            if wq.subject:
                subject_name = wq.subject.name
            elif wq.knowledge_point and wq.knowledge_point.subject:
                subject_name = wq.knowledge_point.subject.name

            # 获取知识点标题列表
            kp_titles = []
            if wq.knowledge_point:
                kp_titles.append(wq.knowledge_point.title)
            if wq.knowledge_point_ids:
                try:
                    kp_ids = json.loads(wq.knowledge_point_ids)
                    extra_kps = db.query(models.KnowledgePoint.title).filter(
                        models.KnowledgePoint.id.in_(kp_ids)
                    ).all()
                    for kp in extra_kps:
                        if kp.title not in kp_titles:
                            kp_titles.append(kp.title)
                except (json.JSONDecodeError, TypeError):
                    pass

            def _parse_json_array(val):
                if not val:
                    return []
                try:
                    result = json.loads(val)
                    return result if isinstance(result, list) else []
                except (json.JSONDecodeError, TypeError):
                    return []

            result = await ai_service.analyze_redo(
                question_text=wq.question or "",
                correct_answer=wq.correct_answer or "",
                student_redo_answer=req.redo_answer,
                original_wrong_answer=wq.my_answer or "",
                subject=subject_name,
                knowledge_points=kp_titles,
                solution_hints=_parse_json_array(wq.solution_hints),
                difficulty_points=_parse_json_array(wq.difficulty_points),
                mistake_points=_parse_json_array(wq.mistake_points),
                analysis=wq.analysis or "",
                student_explanation=req.explanation or "",
                user=current_user
            )
            ai_result = {
                "success": True,
                "is_correct": result["is_correct"],
                "analysis": result["analysis"],
                "weakness_found": result["weakness_found"],
                "guidance": result["guidance"],
                "encouragement": result["encouragement"],
                "explanation_quality": result.get("explanation_quality", ""),
                "explanation_feedback": result.get("explanation_feedback", "")
            }

            # 4. 根据AI分析结果更新错题状态
            # ★ AI分析耗时较长，commit后需重新查询以获取最新对象
            wq = db.query(models.WrongQuestion).filter(models.WrongQuestion.id == wq_id).first()
            if result["is_correct"]:
                wq.is_mastered = True
                wq.status = "mastered"
            else:
                wq.is_mastered = False
                wq.status = "unmastered"

            # 5. 保存AI分析结果
            wq.redo_ai_analysis = json.dumps({
                "is_correct": result["is_correct"],
                "analysis": result["analysis"],
                "weakness_found": result["weakness_found"],
                "guidance": result["guidance"],
                "encouragement": result["encouragement"],
                "explanation_quality": result.get("explanation_quality", ""),
                "explanation_feedback": result.get("explanation_feedback", "")
            }, ensure_ascii=False)

        except Exception as e:
            import traceback
            print(f"[AI分析错题重做失败] {e}")
            traceback.print_exc()
    else:
        # 没有AI配置，直接按答案是否与正确答案一致判断
        if wq.correct_answer and req.redo_answer.strip() == wq.correct_answer.strip():
            wq.is_mastered = True
            wq.status = "mastered"
            ai_result["is_correct"] = True
            ai_result["analysis"] = "答案正确！"
            ai_result["encouragement"] = "答对了，继续加油！"
        else:
            # 答错了：取消掌握状态，让题目重新进入复习队列
            wq.is_mastered = False
            wq.status = "unmastered"
            ai_result["is_correct"] = False

    db.flush()

    # 6. 无论对错，都加入遗忘曲线复习计划
    if wq.knowledge_point_id:
        existing = db.query(models.ReviewSchedule).filter(
            models.ReviewSchedule.user_id == current_user.id,
            models.ReviewSchedule.knowledge_point_id == wq.knowledge_point_id,
            models.ReviewSchedule.is_completed == False
        ).first()
        if not existing:
            create_review_schedule(
                user_id=current_user.id,
                knowledge_point_id=wq.knowledge_point_id,
                db=db,
                immediate=(not ai_result["is_correct"])  # 答错的今天安排复习
            )

    # 7. 保存学习历史记录（用于教师/管理员查看）
    try:
        history_record = models.WrongQuestionRedoHistory(
            wrong_question_id=wq.id,
            user_id=current_user.id,
            explanation=req.explanation or "",
            redo_answer=req.redo_answer,
            redo_answer_image_url=req.redo_answer_image_url or "",
            is_correct=ai_result["is_correct"],
            ai_analysis=ai_result["analysis"] or "",
            weakness_found=json.dumps(ai_result.get("weakness_found", []), ensure_ascii=False),
            guidance=ai_result.get("guidance", ""),
            encouragement=ai_result.get("encouragement", ""),
            explanation_quality=ai_result.get("explanation_quality", ""),
            explanation_feedback=ai_result.get("explanation_feedback", ""),
            study_duration_seconds=req.study_duration_seconds or 0
        )
        db.add(history_record)
    except Exception as e:
        # 历史记录保存失败不影响主流程
        print(f"[警告] 保存学习历史记录失败: {e}")

    # 8. 记录学习时长（StudyLog + User.total_study_minutes）
    if req.study_duration_seconds and req.study_duration_seconds > 0:
        try:
            duration_min = max(1, round(req.study_duration_seconds / 60))
            today = datetime.now().strftime("%Y-%m-%d")
            study_log = db.query(models.StudyLog).filter(
                models.StudyLog.user_id == current_user.id,
                models.StudyLog.study_date.like(f"{today}%")
            ).first()
            if study_log:
                study_log.duration_minutes += duration_min
            else:
                db.add(models.StudyLog(
                    user_id=current_user.id,
                    study_date=datetime.now(),
                    duration_minutes=duration_min,
                    content="wrong_question_redo"
                ))
            # 更新 User.total_study_minutes
            user = db.query(models.User).filter(models.User.id == current_user.id).first()
            if user:
                user.total_study_minutes = (user.total_study_minutes or 0) + duration_min
        except Exception as e:
            print(f"[警告] 学习时长记录失败: {e}")

    db.commit()

    # 清缓存
    invalidate_by_prefix("wrong_questions")
    invalidate_by_prefix("study_stats")

    # 构建返回的ai_analysis，确保即使AI分析失败也有基本结构
    if ai_result["success"]:
        final_ai_analysis = ai_result
    else:
        # 没有AI配置或AI分析失败时，提供一个基本分析
        is_manually_correct = bool(wq.correct_answer and req.redo_answer.strip() == wq.correct_answer.strip())
        final_ai_analysis = {
            "success": False,
            "is_correct": is_manually_correct,
            "analysis": "答对了！继续加油！" if is_manually_correct else "答案有误，请查看正确答案对比分析。",
            "weakness_found": [],
            "guidance": "建议复习相关知识点，确保真正理解。",
            "encouragement": "每次练习都是进步，继续努力！",
            "explanation_quality": "",
            "explanation_feedback": ""
        }
    
    return {
        "success": True,
        "id": wq.id,
        "is_correct": ai_result["is_correct"],
        "is_mastered": wq.is_mastered,
        "ai_analysis": final_ai_analysis,
        "message": "答对了！已加入复习计划" if ai_result["is_correct"] else "还需要加油，已安排复习"
    }


@router.post("/wrong-questions/{wq_id}/review-complete")
def complete_wrong_question_review(
    wq_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """
    错题复习完成（在今日复习页面使用），自动按遗忘曲线推进。
    不需要学生自评，统一按遗忘曲线延长复习间隔。
    """
    wq = db.query(models.WrongQuestion).filter(models.WrongQuestion.id == wq_id).first()
    if not wq:
        raise HTTPException(status_code=404, detail="错题不存在")
    if wq.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="无权操作他人的错题")

    # 统一按遗忘曲线推进：完成复习后按固定间隔安排下一次
    wq.review_count += 1
    if wq.review_count >= 5:
        # 复习5次后标记掌握
        wq.is_mastered = True
        wq.status = "mastered"
        wq.next_review_date = None
        next_str = "已掌握"
    else:
        ebbinghaus_days = [3, 7, 15, 30]
        days = ebbinghaus_days[min(wq.review_count - 1, len(ebbinghaus_days) - 1)]
        wq.next_review_date = datetime.now() + timedelta(days=days)
        next_str = f"{days}天后复习"

    # 检查该知识点所有错题是否都掌握了
    if wq.is_mastered and wq.knowledge_point_id:
        unmastered_count = db.query(models.WrongQuestion).filter(
            models.WrongQuestion.user_id == current_user.id,
            models.WrongQuestion.knowledge_point_id == wq.knowledge_point_id,
            models.WrongQuestion.is_mastered == False
        ).count()
        if unmastered_count == 0:
            db.query(models.ReviewSchedule).filter(
                models.ReviewSchedule.user_id == current_user.id,
                models.ReviewSchedule.knowledge_point_id == wq.knowledge_point_id,
                models.ReviewSchedule.is_completed == False
            ).update({"is_completed": True})

    db.commit()

    # 清缓存
    invalidate_by_prefix("wrong_questions")
    invalidate_by_prefix("study_stats")

    return {"message": "已更新", "next_review": next_str}


@router.delete("/wrong-questions/{wq_id}")
def delete_wrong_question(
    wq_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """删除错题"""
    wq = db.query(models.WrongQuestion).filter(models.WrongQuestion.id == wq_id).first()
    if not wq:
        raise HTTPException(status_code=404, detail="错题不存在")
    # 所有权校验：只能删除自己的错题
    if wq.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="无权操作他人的错题")
    db.delete(wq)
    db.commit()

    # 清除错题缓存和学习统计缓存
    invalidate_by_prefix("wrong_questions")
    invalidate_by_prefix("study_stats")

    return {"message": "已删除"}


@router.post("/wrong-questions/batch")
def batch_create_wrong_questions(
    items: List[WQCreate],
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """批量创建错题，最多一次50条"""
    if len(items) > 50:
        raise HTTPException(status_code=400, detail="单次最多导入50条错题")

    created_ids = []
    for req in items:
        kp_ids = []
        try:
            kp_ids = json.loads(req.knowledge_point_ids) if req.knowledge_point_ids else []
        except (json.JSONDecodeError, TypeError):
            kp_ids = []

        primary_kp_id = req.knowledge_point_id
        if not primary_kp_id and kp_ids:
            primary_kp_id = kp_ids[0]

        wq = models.WrongQuestion(
            user_id=current_user.id,
            subject_id=req.subject_id,
            knowledge_point_id=primary_kp_id,
            knowledge_point_ids=req.knowledge_point_ids or "[]",
            question=req.question,
            my_answer=req.my_answer or "",
            my_answer_image_url=req.my_answer_image_url or "",
            correct_answer=req.correct_answer or "",
            correct_answer_image_url=req.correct_answer_image_url or "",
            analysis=req.analysis or "",
            image_url=req.image_url or "",
            image_description=req.image_description or "",
            exam_tags=req.exam_tags or "[]",
            status="unmastered",
            next_review_date=datetime.now(),
            review_count=0
        )
        db.add(wq)
        created_ids.append(wq)

    db.commit()
    for wq in created_ids:
        db.refresh(wq)
        if wq.knowledge_point_id:
            existing = db.query(models.ReviewSchedule).filter(
                models.ReviewSchedule.user_id == current_user.id,
                models.ReviewSchedule.knowledge_point_id == wq.knowledge_point_id,
                models.ReviewSchedule.is_completed == False
            ).first()
            if not existing:
                create_review_schedule(
                    user_id=current_user.id,
                    knowledge_point_id=wq.knowledge_point_id,
                    db=db,
                    immediate=True
                )

    # 提交复习计划（防御性 commit：虽然 create_review_schedule 内部已有 commit，
    # 但显式提交可确保该函数行为变更时数据不丢失）
    db.commit()

    invalidate_by_prefix("wrong_questions")
    invalidate_by_prefix("study_stats")

    return {"created": len(created_ids), "ids": [wq.id for wq in created_ids]}


# ========== AI 申诉辩论功能 ==========

class AppealRequest(BaseModel):
    """申诉辩论请求"""
    history_id: int  # 重做历史记录ID
    student_argument: str  # 学生的申诉理由


class AppealChatRequest(BaseModel):
    """申诉对话请求（多轮）"""
    history_id: int
    chat_history: list  # 对话历史 [{"role": "user/assistant", "content": "..."}]
    student_message: str  # 学生最新的发言


@router.post("/wrong-questions/appeal/start")
async def start_appeal(
    req: AppealRequest,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """
    开始申诉辩论：学生认为AI评判有误，提交申诉理由。
    AI将分析学生的申诉，给出是否接受申诉的结论。
    """
    # 查找重做历史记录
    history = db.query(models.WrongQuestionRedoHistory).filter(
        models.WrongQuestionRedoHistory.id == req.history_id,
        models.WrongQuestionRedoHistory.user_id == current_user.id
    ).first()
    
    if not history:
        raise HTTPException(status_code=404, detail="找不到该重做记录")
    
    # 获取错题信息
    wq = db.query(models.WrongQuestion).filter(
        models.WrongQuestion.id == history.wrong_question_id
    ).first()
    
    if not wq:
        raise HTTPException(status_code=404, detail="错题不存在")
    
    # 调用 AI 进行申诉分析
    from ai_service import ai_service
    import traceback
    
    try:
        result = await ai_service.analyze_appeal(
            question_text=wq.question or "",
            correct_answer=wq.correct_answer or "",
            student_redo_answer=history.redo_answer or "",
            student_explanation=history.explanation or "",
            original_judgment={
                "is_correct": history.is_correct,
                "analysis": history.ai_analysis,
                "weakness_found": json.loads(history.weakness_found) if history.weakness_found else []
            },
            student_argument=req.student_argument,
            user=current_user
        )
        
        # 如果 AI 判定学生申诉有效（改为正确），更新历史记录
        if result.get("accept_appeal") and result.get("new_judgment") == "correct":
            history.is_correct = True
            history.ai_analysis = result.get("analysis", history.ai_analysis)
            history.appeal_status = "accepted"
            history.appeal_argument = req.student_argument
            history.appeal_result = json.dumps(result, ensure_ascii=False)
            db.commit()
            
            # 同时更新错题的掌握状态
            wq.redo_count += 1
            if wq.redo_count >= 2:
                wq.is_mastered = True
                wq.status = "mastered"
                wq.next_review_date = None
            db.commit()
        
        return {
            "success": True,
            "result": result
        }
        
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"AI分析失败: {str(e)}")


@router.post("/wrong-questions/appeal/chat")
async def appeal_chat(
    req: AppealChatRequest,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """
    申诉多轮对话：学生可以继续与AI辩论。
    AI会根据对话历史，给出最终判定。
    """
    # 查找重做历史记录
    history = db.query(models.WrongQuestionRedoHistory).filter(
        models.WrongQuestionRedoHistory.id == req.history_id,
        models.WrongQuestionRedoHistory.user_id == current_user.id
    ).first()
    
    if not history:
        raise HTTPException(status_code=404, detail="找不到该重做记录")
    
    # 获取错题信息
    wq = db.query(models.WrongQuestion).filter(
        models.WrongQuestion.id == history.wrong_question_id
    ).first()
    
    if not wq:
        raise HTTPException(status_code=404, detail="错题不存在")
    
    # 调用 AI 进行多轮对话
    from ai_service import ai_service
    import traceback
    
    try:
        result = await ai_service.appeal_chat(
            question_text=wq.question or "",
            correct_answer=wq.correct_answer or "",
            student_redo_answer=history.redo_answer or "",
            student_explanation=history.explanation or "",
            original_judgment={
                "is_correct": history.is_correct,
                "analysis": history.ai_analysis,
                "weakness_found": json.loads(history.weakness_found) if history.weakness_found else []
            },
            chat_history=req.chat_history,
            student_message=req.student_message,
            user=current_user
        )
        
        # 如果对话中 AI 最终判定学生正确，更新历史记录
        if result.get("final_judgment") == "correct":
            history.is_correct = True
            history.ai_analysis = result.get("analysis", history.ai_analysis)
            history.appeal_status = "accepted"
            history.appeal_result = json.dumps(result, ensure_ascii=False)
            db.commit()
            
            # 同时更新错题的掌握状态
            wq.redo_count += 1
            if wq.redo_count >= 2:
                wq.is_mastered = True
                wq.status = "mastered"
                wq.next_review_date = None
            db.commit()
        
        return {
            "success": True,
            "result": result
        }
        
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"AI对话失败: {str(e)}")


# ========== 批量导入错题（Excel） ==========

from fastapi import File, UploadFile
from io import BytesIO
import pandas as pd


@router.post("/wrong-questions/import-excel")
async def import_wrong_questions_excel(
    file: UploadFile = File(..., description="Excel文件(.xlsx)"),
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """
    批量导入错题（Excel格式）
    
    Excel列说明：
    - A列：科目名称（必填，需与系统中的科目名称匹配）
    - B列：知识点（选填，需与系统中的知识点名称匹配）
    - C列：题目内容（必填，支持LaTeX公式 $...$）
    - D列：我的答案（选填）
    - E列：正确答案（选填）
    - F列：解析（选填）
    - G列：难点标签（选填，多个用分号分隔）
    - H列：易错点标签（选填，多个用分号分隔）
    - I列：考点标签（选填，多个用分号分隔）
    
    返回：导入成功数、失败数、失败原因列表
    """
    # 检查文件类型
    if not file.filename or not file.filename.lower().endswith('.xlsx'):
        raise HTTPException(status_code=400, detail="只支持 .xlsx 格式的Excel文件")
    
    # 读取Excel
    try:
        contents = await file.read()
        df = pd.read_excel(BytesIO(contents), header=0)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Excel文件读取失败: {str(e)}")
    
    # 检查列数
    if len(df.columns) < 3:
        raise HTTPException(status_code=400, detail="Excel至少需要3列：科目名称、知识点、题目内容")
    
    # 预加载所有科目和知识点（用于名称匹配）
    all_subjects = db.query(models.Subject).all()
    subject_name_to_id = {s.name: s.id for s in all_subjects}
    
    all_kps = db.query(models.KnowledgePoint).all()
    kp_name_to_id = {kp.title: kp.id for kp in all_kps}
    
    # 导入结果
    imported = 0
    failed = 0
    errors = []
    created_ids = []
    
    for idx, row in df.iterrows():
        row_num = idx + 2  # Excel行号（从2开始，第1行是表头）
        
        try:
            # 获取列值（支持列名或列序号）
            if len(df.columns) >= 9:
                # 有表头的情况
                subject_name = str(row.iloc[0]) if pd.notna(row.iloc[0]) else ""
                kp_name = str(row.iloc[1]) if pd.notna(row.iloc[1]) else ""
                question = str(row.iloc[2]) if pd.notna(row.iloc[2]) else ""
                my_answer = str(row.iloc[3]) if pd.notna(row.iloc[3]) else ""
                correct_answer = str(row.iloc[4]) if pd.notna(row.iloc[4]) else ""
                analysis = str(row.iloc[5]) if pd.notna(row.iloc[5]) else ""
                difficulty_tags = str(row.iloc[6]) if pd.notna(row.iloc[6]) else ""
                mistake_tags = str(row.iloc[7]) if pd.notna(row.iloc[7]) else ""
                exam_tags = str(row.iloc[8]) if pd.notna(row.iloc[8]) else ""
            else:
                # 列数不够
                failed += 1
                errors.append(f"第{row_num}行：列数不足，需要至少9列")
                continue
            
            # 检查必填字段
            subject_name = subject_name.strip()
            question = question.strip()
            
            if not subject_name:
                failed += 1
                errors.append(f"第{row_num}行：科目名称不能为空")
                continue
            
            if not question:
                failed += 1
                errors.append(f"第{row_num}行：题目内容不能为空")
                continue
            
            # 匹配科目
            subject_id = subject_name_to_id.get(subject_name)
            if not subject_id:
                # 尝试模糊匹配
                matched = None
                for name, sid in subject_name_to_id.items():
                    if subject_name in name or name in subject_name:
                        matched = sid
                        break
                if not matched:
                    failed += 1
                    errors.append(f"第{row_num}行：找不到科目「{subject_name}」")
                    continue
                subject_id = matched
            
            # 匹配知识点（选填）
            knowledge_point_id = None
            if kp_name.strip():
                kp_name = kp_name.strip()
                knowledge_point_id = kp_name_to_id.get(kp_name)
                if not knowledge_point_id:
                    # 尝试模糊匹配
                    for name, kpid in kp_name_to_id.items():
                        if kp_name in name or name in kp_name:
                            knowledge_point_id = kpid
                            break
            
            # 处理标签（分号分隔转JSON数组）
            def parse_tags(tag_str: str) -> str:
                if not tag_str.strip():
                    return "[]"
                tags = [t.strip() for t in tag_str.split(';') if t.strip()]
                return json.dumps(tags, ensure_ascii=False)
            
            # 创建错题记录
            wq = models.WrongQuestion(
                user_id=current_user.id,
                subject_id=subject_id,
                knowledge_point_id=knowledge_point_id,
                knowledge_point_ids=json.dumps([knowledge_point_id]) if knowledge_point_id else "[]",
                question=question,
                my_answer=my_answer.strip(),
                correct_answer=correct_answer.strip(),
                analysis=analysis.strip(),
                difficulty_points=parse_tags(difficulty_tags),
                mistake_points=parse_tags(mistake_tags),
                exam_tags=parse_tags(exam_tags),
                is_mastered=False,
                status="unmastered",
                next_review_date=datetime.now(),
                review_count=0
            )
            db.add(wq)
            created_ids.append(wq)
            imported += 1
            
            # 限制导入数量
            if imported >= 200:
                break
                
        except Exception as e:
            failed += 1
            errors.append(f"第{row_num}行：处理失败 - {str(e)}")
    
    # 提交数据库更改
    if created_ids:
        db.commit()
        for wq in created_ids:
            db.refresh(wq)
            # 创建复习计划
            if wq.knowledge_point_id:
                existing = db.query(models.ReviewSchedule).filter(
                    models.ReviewSchedule.user_id == current_user.id,
                    models.ReviewSchedule.knowledge_point_id == wq.knowledge_point_id,
                    models.ReviewSchedule.is_completed == False
                ).first()
                if not existing:
                    create_review_schedule(
                        user_id=current_user.id,
                        knowledge_point_id=wq.knowledge_point_id,
                        db=db,
                        immediate=True
                    )
        db.commit()
    
    invalidate_by_prefix("wrong_questions")
    invalidate_by_prefix("study_stats")
    
    return {
        "success": True,
        "imported": imported,
        "failed": failed,
        "errors": errors[:20] if errors else [],  # 只返回前20条错误
        "message": f"成功导入 {imported} 条错题" + (f"，{failed} 条失败" if failed > 0 else "")
    }


@router.post("/wrong-questions/import-excel-admin/{user_id}")
async def import_wrong_questions_excel_admin(
    user_id: int,
    file: UploadFile = File(..., description="Excel文件(.xlsx)"),
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.require_admin)
):
    """
    管理员批量导入错题到指定学生账号（Excel格式）
    
    用途：管理员帮学生批量导入错题
    """
    # 检查目标学生是否存在
    target_user = db.query(models.User).filter(models.User.id == user_id).first()
    if not target_user:
        raise HTTPException(status_code=404, detail="学生账号不存在")
    if target_user.role != "student":
        raise HTTPException(status_code=400, detail="只能给学生账号导入错题")
    
    # 检查文件类型
    if not file.filename or not file.filename.lower().endswith('.xlsx'):
        raise HTTPException(status_code=400, detail="只支持 .xlsx 格式的Excel文件")
    
    # 读取Excel
    try:
        contents = await file.read()
        df = pd.read_excel(BytesIO(contents), header=0)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Excel文件读取失败: {str(e)}")
    
    if len(df.columns) < 3:
        raise HTTPException(status_code=400, detail="Excel至少需要3列：科目名称、知识点、题目内容")
    
    # 预加载所有科目和知识点
    all_subjects = db.query(models.Subject).all()
    subject_name_to_id = {s.name: s.id for s in all_subjects}
    
    all_kps = db.query(models.KnowledgePoint).all()
    kp_name_to_id = {kp.title: kp.id for kp in all_kps}
    
    # 导入结果
    imported = 0
    failed = 0
    errors = []
    created_ids = []
    
    for idx, row in df.iterrows():
        row_num = idx + 2
        
        try:
            if len(df.columns) >= 9:
                subject_name = str(row.iloc[0]) if pd.notna(row.iloc[0]) else ""
                kp_name = str(row.iloc[1]) if pd.notna(row.iloc[1]) else ""
                question = str(row.iloc[2]) if pd.notna(row.iloc[2]) else ""
                my_answer = str(row.iloc[3]) if pd.notna(row.iloc[3]) else ""
                correct_answer = str(row.iloc[4]) if pd.notna(row.iloc[4]) else ""
                analysis = str(row.iloc[5]) if pd.notna(row.iloc[5]) else ""
                difficulty_tags = str(row.iloc[6]) if pd.notna(row.iloc[6]) else ""
                mistake_tags = str(row.iloc[7]) if pd.notna(row.iloc[7]) else ""
                exam_tags = str(row.iloc[8]) if pd.notna(row.iloc[8]) else ""
            else:
                failed += 1
                errors.append(f"第{row_num}行：列数不足")
                continue
            
            subject_name = subject_name.strip()
            question = question.strip()
            
            if not subject_name:
                failed += 1
                errors.append(f"第{row_num}行：科目名称不能为空")
                continue
            
            if not question:
                failed += 1
                errors.append(f"第{row_num}行：题目内容不能为空")
                continue
            
            # 匹配科目
            subject_id = subject_name_to_id.get(subject_name)
            if not subject_id:
                for name, sid in subject_name_to_id.items():
                    if subject_name in name or name in subject_name:
                        subject_id = sid
                        break
                if not subject_id:
                    failed += 1
                    errors.append(f"第{row_num}行：找不到科目「{subject_name}」")
                    continue
            
            # 匹配知识点
            knowledge_point_id = None
            if kp_name.strip():
                kp_name = kp_name.strip()
                knowledge_point_id = kp_name_to_id.get(kp_name)
                if not knowledge_point_id:
                    for name, kpid in kp_name_to_id.items():
                        if kp_name in name or name in kp_name:
                            knowledge_point_id = kpid
                            break
            
            def parse_tags(tag_str: str) -> str:
                if not tag_str.strip():
                    return "[]"
                tags = [t.strip() for t in tag_str.split(';') if t.strip()]
                return json.dumps(tags, ensure_ascii=False)
            
            # 创建错题（使用目标用户的ID）
            wq = models.WrongQuestion(
                user_id=user_id,  # 使用目标学生的ID
                subject_id=subject_id,
                knowledge_point_id=knowledge_point_id,
                knowledge_point_ids=json.dumps([knowledge_point_id]) if knowledge_point_id else "[]",
                question=question,
                my_answer=my_answer.strip(),
                correct_answer=correct_answer.strip(),
                analysis=analysis.strip(),
                difficulty_points=parse_tags(difficulty_tags),
                mistake_points=parse_tags(mistake_tags),
                exam_tags=parse_tags(exam_tags),
                is_mastered=False,
                status="unmastered",
                next_review_date=datetime.now(),
                review_count=0
            )
            db.add(wq)
            created_ids.append(wq)
            imported += 1
            
            if imported >= 200:
                break
                
        except Exception as e:
            failed += 1
            errors.append(f"第{row_num}行：处理失败 - {str(e)}")
    
    if created_ids:
        db.commit()
        for wq in created_ids:
            db.refresh(wq)
            if wq.knowledge_point_id:
                existing = db.query(models.ReviewSchedule).filter(
                    models.ReviewSchedule.user_id == user_id,
                    models.ReviewSchedule.knowledge_point_id == wq.knowledge_point_id,
                    models.ReviewSchedule.is_completed == False
                ).first()
                if not existing:
                    create_review_schedule(
                        user_id=user_id,
                        knowledge_point_id=wq.knowledge_point_id,
                        db=db,
                        immediate=True
                    )
        db.commit()
    
    invalidate_by_prefix("wrong_questions")
    invalidate_by_prefix("study_stats")
    
    return {
        "success": True,
        "imported": imported,
        "failed": failed,
        "errors": errors[:20] if errors else [],
        "message": f"成功导入 {imported} 条错题到学生「{target_user.username}」" + (f"，{failed} 条失败" if failed > 0 else "")
    }


# ========== 管理员手动为学生添加错题 ==========
class AdminWQCreate(BaseModel):
    """管理员为学生创建错题请求体"""
    subject_id: Optional[int] = None
    knowledge_point_id: Optional[int] = None
    question: str = Field(..., min_length=1, description="题目内容")
    my_answer: Optional[str] = ""
    correct_answer: Optional[str] = ""
    analysis: Optional[str] = ""
    difficulty_points: Optional[str] = "[]"
    mistake_points: Optional[str] = "[]"
    exam_tags: Optional[str] = "[]"


@router.post("/admin/wrong-questions/{user_id}/create")
def admin_create_wrong_question(
    user_id: int,
    req: AdminWQCreate,
    db: Session = Depends(database.get_db),
    _: models.User = Depends(auth.require_admin)
):
    """
    管理员手动为指定学生创建一条错题
    
    用途：管理员在学生管理页面直接为学生添加单条错题（无需Excel）
    """
    # 检查目标学生是否存在
    target_user = db.query(models.User).filter(models.User.id == user_id).first()
    if not target_user:
        raise HTTPException(status_code=404, detail="学生账号不存在")
    if target_user.role != "student":
        raise HTTPException(status_code=400, detail="只能给学生账号添加错题")

    # 处理标签
    def parse_tags(tag_str: str) -> str:
        if not tag_str or not tag_str.strip():
            return "[]"
        tags = [t.strip() for t in tag_str.split(';') if t.strip()]
        return json.dumps(tags, ensure_ascii=False)

    # 创建错题
    wq = models.WrongQuestion(
        user_id=user_id,
        subject_id=req.subject_id,
        knowledge_point_id=req.knowledge_point_id,
        knowledge_point_ids=json.dumps([req.knowledge_point_id]) if req.knowledge_point_id else "[]",
        question=req.question,
        my_answer=req.my_answer or "",
        correct_answer=req.correct_answer or "",
        analysis=req.analysis or "",
        difficulty_points=parse_tags(req.difficulty_points),
        mistake_points=parse_tags(req.mistake_points),
        exam_tags=parse_tags(req.exam_tags),
        is_mastered=False,
        status="unmastered",
        next_review_date=datetime.now(),
        review_count=0
    )
    db.add(wq)
    db.commit()
    db.refresh(wq)

    # 创建复习计划
    if wq.knowledge_point_id:
        existing = db.query(models.ReviewSchedule).filter(
            models.ReviewSchedule.user_id == user_id,
            models.ReviewSchedule.knowledge_point_id == wq.knowledge_point_id,
            models.ReviewSchedule.is_completed == False
        ).first()
        if not existing:
            create_review_schedule(
                user_id=user_id,
                knowledge_point_id=wq.knowledge_point_id,
                db=db,
                immediate=True
            )
        # 提交复习计划（create_review_schedule 内部已有 commit，此处防御性双保险）
        db.commit()

    invalidate_by_prefix("wrong_questions")
    invalidate_by_prefix("study_stats")

    return {
        "success": True,
        "id": wq.id,
        "message": f"已成功为「{target_user.username}」添加1条错题"
    }


# ========== 管理员删除学生错题 ==========
@router.delete("/admin/wrong-questions/{wq_id}")
def admin_delete_wrong_question(
    wq_id: int,
    db: Session = Depends(database.get_db),
    _: models.User = Depends(auth.require_admin)
):
    """管理员删除学生的错题"""
    wq = db.query(models.WrongQuestion).filter(models.WrongQuestion.id == wq_id).first()
    if not wq:
        raise HTTPException(status_code=404, detail="错题不存在")
    
    db.delete(wq)
    db.commit()
    
    invalidate_by_prefix("wrong_questions")
    invalidate_by_prefix("study_stats")
    
    return {"success": True, "message": "已删除该错题"}


@router.get("/wrong-questions/import-template")
async def get_import_template():
    """
    获取错题导入模板说明
    """
    return {
        "columns": [
            {"name": "科目名称", "required": True, "description": "如：初中数学"},
            {"name": "知识点", "required": False, "description": "如：一元二次方程"},
            {"name": "题目内容", "required": True, "description": "支持LaTeX公式，用$包裹"},
            {"name": "我的答案", "required": False, "description": "学生的答案"},
            {"name": "正确答案", "required": False, "description": "标准答案"},
            {"name": "解析", "required": False, "description": "题目解析"},
            {"name": "难点标签", "required": False, "description": "多个用分号分隔"},
            {"name": "易错点标签", "required": False, "description": "多个用分号分隔"},
            {"name": "考点标签", "required": False, "description": "多个用分号分隔"},
        ],
        "tips": [
            "科目名称必须与系统中已有的科目名称完全匹配或部分匹配",
            "知识点可选，但如果填写必须与系统中已有的匹配",
            "LaTeX公式用 $ 包裹，如 $x^2+2x-3=0$",
            "多个标签用英文分号 ; 分隔",
            "空行会被自动跳过",
            "单次最多导入200条错题"
        ]
    }


# ========== 学生端：获取自己的错题重做历史 ==========
from fastapi import Query

@router.get("/wrong-questions/redo-history")
def get_my_redo_history(
    wrong_question_id: Optional[int] = Query(None, description="指定错题ID，不传则返回所有历史"),
    limit: int = Query(50, ge=1, le=200, description="返回条数限制"),
    offset: int = Query(0, ge=0, description="分页偏移"),
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """
    学生端：获取自己的错题重做历史记录
    
    - 查看自己每次讲解、答案、AI评判结果
    - 可按错题ID筛选
    """
    try:
        # 构建查询 - 使用 joinedload 预加载关联
        query = db.query(models.WrongQuestionRedoHistory).options(
            joinedload(models.WrongQuestionRedoHistory.wrong_question)
        ).filter(
            models.WrongQuestionRedoHistory.user_id == current_user.id
        )
        
        # 可选：按错题ID筛选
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
                    weakness_found = json.loads(r.weakness_found) if isinstance(r.weakness_found, str) else r.weakness_found
                except:
                    weakness_found = []
            
            # 获取关联的错题信息
            wq_info = {}
            try:
                wq = r.wrong_question
                if wq:
                    question_text = wq.question or ""
                    if len(question_text) > 200:
                        question_text = question_text[:200] + "..."
                    wq_info = {
                        "id": wq.id,
                        "question": question_text,
                        "correct_answer": wq.correct_answer or "",
                        "my_answer": wq.my_answer or "",
                        "analysis": wq.analysis or "",
                        "subject_name": wq.subject.name if wq.subject else "",
                        "knowledge_point_name": wq.knowledge_point.title if wq.knowledge_point else "",
                        "is_mastered": wq.is_mastered,
                        "redo_count": wq.redo_count or 0,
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


@router.get("/wrong-questions/{wq_id}/redo-history")
def get_single_wrong_question_redo_history(
    wq_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """
    学生端：获取指定错题的重做历史记录
    
    - 查看某道错题的所有重做记录
    - 按时间升序排列
    """
    try:
        # 检查错题是否存在且属于当前用户
        wq = db.query(models.WrongQuestion).filter(
            models.WrongQuestion.id == wq_id,
            models.WrongQuestion.user_id == current_user.id
        ).first()
        
        if not wq:
            raise HTTPException(status_code=404, detail="错题不存在或无权访问")
        
        # 查询历史记录
        records = db.query(models.WrongQuestionRedoHistory).filter(
            models.WrongQuestionRedoHistory.wrong_question_id == wq_id,
            models.WrongQuestionRedoHistory.user_id == current_user.id
        ).order_by(models.WrongQuestionRedoHistory.created_at.asc()).all()
        
        history_list = []
        for r in records:
            weakness_found = []
            if r.weakness_found:
                try:
                    weakness_found = json.loads(r.weakness_found) if isinstance(r.weakness_found, str) else r.weakness_found
                except:
                    weakness_found = []
            
            history_list.append({
                "id": r.id,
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
