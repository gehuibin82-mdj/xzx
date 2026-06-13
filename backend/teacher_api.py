"""
教师端 API 模块
路径前缀：/teacher
功能：班级管理、学习任务、班级概况
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime, timedelta, date
from sqlalchemy.orm import Session
from sqlalchemy import func, and_
import secrets

import models
import database
from auth import require_teacher, get_current_user

router = APIRouter(prefix="/teacher", tags=["教师端"])


# ========== Pydantic 模型 ==========

class ClassCreate(BaseModel):
    name: str
    grade: Optional[str] = ""
    description: Optional[str] = ""

class ClassUpdate(BaseModel):
    name: Optional[str] = None
    grade: Optional[str] = None
    description: Optional[str] = None

class JoinClassRequest(BaseModel):
    invite_code: str

class TaskCreate(BaseModel):
    class_id: int
    title: str
    description: Optional[str] = ""
    knowledge_point_ids: Optional[List[int]] = []
    deadline: Optional[str] = None  # ISO datetime string

class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    knowledge_point_ids: Optional[List[int]] = None
    deadline: Optional[str] = None


# ========== 工具函数 ==========

def _generate_invite_code(class_id: int) -> str:
    """根据 class_id 生成6位邀请码"""
    base = str(class_id * 137 + 42000)
    code = base[-6:].zfill(6)
    return code


def _success(data=None, message="success"):
    return {"code": 200, "message": message, "data": data}


def _error(code: int, message: str):
    return {"code": code, "message": message, "data": None}


# ========== 班级管理 ==========

@router.post("/classes")
def create_class(
    req: ClassCreate,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(require_teacher)
):
    """创建班级"""
    if not req.name.strip():
        return _error(400, "班级名称不能为空")

    cls = models.Class(
        teacher_id=current_user.id,
        name=req.name.strip(),
        grade=req.grade or "",
        description=req.description or "",
        invite_code=""  # 先留空，创建后生成
    )
    db.add(cls)
    db.commit()
    db.refresh(cls)

    # 生成邀请码
    cls.invite_code = _generate_invite_code(cls.id)
    db.commit()

    # 自动添加教师为班级成员
    member = models.ClassMember(
        class_id=cls.id,
        user_id=current_user.id,
        role="teacher"
    )
    db.add(member)
    db.commit()

    return _success({
        "id": cls.id,
        "name": cls.name,
        "grade": cls.grade,
        "description": cls.description,
        "invite_code": cls.invite_code
    }, "班级创建成功")


@router.get("/classes")
def get_classes(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(require_teacher)
):
    """获取我创建的班级列表"""
    classes = db.query(models.Class).filter(
        models.Class.teacher_id == current_user.id
    ).order_by(models.Class.created_at.desc()).all()

    result = []
    for c in classes:
        # 成员数
        try:
            member_count = db.query(func.count(models.ClassMember.id)).filter(
                models.ClassMember.class_id == c.id
            ).scalar() or 0
        except Exception:
            member_count = 0

        result.append({
            "id": c.id,
            "name": c.name,
            "grade": c.grade or "",
            "description": c.description or "",
            "invite_code": c.invite_code or "",
            "member_count": member_count,
            "created_at": c.created_at.isoformat() if c.created_at else None
        })

    return _success(result)


@router.get("/classes/{class_id}")
def get_class_detail(
    class_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(require_teacher)
):
    """班级详情"""
    cls = db.query(models.Class).filter(
        models.Class.id == class_id,
        models.Class.teacher_id == current_user.id
    ).first()
    if not cls:
        return _error(404, "班级不存在")

    # 成员数
    try:
        member_count = db.query(func.count(models.ClassMember.id)).filter(
            models.ClassMember.class_id == class_id
        ).scalar() or 0
        # 任务数
        task_count = db.query(func.count(models.StudyTask.id)).filter(
            models.StudyTask.class_id == class_id
        ).scalar() or 0
    except Exception:
        member_count = 0
        task_count = 0

    return _success({
        "id": cls.id,
        "name": cls.name,
        "grade": cls.grade or "",
        "description": cls.description or "",
        "invite_code": cls.invite_code or "",
        "member_count": member_count,
        "task_count": task_count,
        "created_at": cls.created_at.isoformat() if cls.created_at else None
    })


@router.put("/classes/{class_id}")
def update_class(
    class_id: int,
    req: ClassUpdate,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(require_teacher)
):
    """编辑班级"""
    cls = db.query(models.Class).filter(
        models.Class.id == class_id,
        models.Class.teacher_id == current_user.id
    ).first()
    if not cls:
        return _error(404, "班级不存在")

    if req.name is not None:
        if not req.name.strip():
            return _error(400, "班级名称不能为空")
        cls.name = req.name.strip()
    if req.grade is not None:
        cls.grade = req.grade
    if req.description is not None:
        cls.description = req.description

    db.commit()
    return _success(message="更新成功")


@router.delete("/classes/{class_id}")
def delete_class(
    class_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(require_teacher)
):
    """删除班级（级联删除成员和任务）"""
    cls = db.query(models.Class).filter(
        models.Class.id == class_id,
        models.Class.teacher_id == current_user.id
    ).first()
    if not cls:
        return _error(404, "班级不存在")

    try:
        # 删除班级成员
        db.query(models.ClassMember).filter(
            models.ClassMember.class_id == class_id
        ).delete(synchronize_session=False)

        # 删除任务完成记录
        task_ids = db.query(models.StudyTask.id).filter(
            models.StudyTask.class_id == class_id
        ).all()
        if task_ids:
            tid_list = [t.id for t in task_ids]
            db.query(models.TaskCompletion).filter(
                models.TaskCompletion.task_id.in_(tid_list)
            ).delete(synchronize_session=False)

        # 删除任务
        db.query(models.StudyTask).filter(
            models.StudyTask.class_id == class_id
        ).delete(synchronize_session=False)

        # 删除班级
        db.delete(cls)
        db.commit()
    except Exception as e:
        db.rollback()
        return _error(500, f"删除失败: {str(e)}")

    return _success(message="班级已删除")


@router.get("/classes/{class_id}/members")
def get_class_members(
    class_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(require_teacher)
):
    """成员列表"""
    cls = db.query(models.Class).filter(
        models.Class.id == class_id,
        models.Class.teacher_id == current_user.id
    ).first()
    if not cls:
        return _error(404, "班级不存在")

    members = db.query(models.ClassMember).filter(
        models.ClassMember.class_id == class_id
    ).order_by(models.ClassMember.joined_at).all()

    result = []
    for m in members:
        user = db.query(models.User).filter(models.User.id == m.user_id).first()
        if user:
            result.append({
                "user_id": user.id,
                "username": user.username,
                "real_name": user.real_name or user.username,
                "role": m.role,
                "joined_at": m.joined_at.isoformat() if m.joined_at else None
            })

    return _success(result)


@router.post("/classes/{class_id}/invite")
def generate_invite_code(
    class_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(require_teacher)
):
    """生成/刷新6位邀请码"""
    cls = db.query(models.Class).filter(
        models.Class.id == class_id,
        models.Class.teacher_id == current_user.id
    ).first()
    if not cls:
        return _error(404, "班级不存在")

    # 生成新的邀请码（加随机后缀避免重复）
    code = _generate_invite_code(cls.id)
    # 确保唯一性
    existing = db.query(models.Class).filter(
        models.Class.invite_code == code,
        models.Class.id != cls.id
    ).first()
    if existing:
        code = f"{cls.id}{secrets.randbelow(9000)+1000}"[-6:]

    cls.invite_code = code
    db.commit()

    return _success({"invite_code": code})


@router.post("/classes/join")
def join_class(
    req: JoinClassRequest,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(get_current_user)
):
    """学生加入班级（需登录即可）"""
    invite_code = req.invite_code.strip()
    if not invite_code:
        return _error(400, "邀请码不能为空")

    cls = db.query(models.Class).filter(
        models.Class.invite_code == invite_code
    ).first()
    if not cls:
        return _error(404, "邀请码无效，班级不存在")

    # 检查是否已是成员
    existing = db.query(models.ClassMember).filter(
        models.ClassMember.class_id == cls.id,
        models.ClassMember.user_id == current_user.id
    ).first()
    if existing:
        return _error(400, "你已经是该班级成员")

    # 添加成员
    member = models.ClassMember(
        class_id=cls.id,
        user_id=current_user.id,
        role="student"
    )
    db.add(member)
    db.commit()

    return _success({
        "class_id": cls.id,
        "class_name": cls.name,
        "message": "加入成功"
    })


@router.delete("/classes/{class_id}/members/{user_id}")
def remove_member(
    class_id: int,
    user_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(require_teacher)
):
    """移除成员"""
    cls = db.query(models.Class).filter(
        models.Class.id == class_id,
        models.Class.teacher_id == current_user.id
    ).first()
    if not cls:
        return _error(404, "班级不存在")

    # 不能移除教师自己
    if user_id == current_user.id:
        return _error(400, "不能移除自己")

    member = db.query(models.ClassMember).filter(
        models.ClassMember.class_id == class_id,
        models.ClassMember.user_id == user_id
    ).first()
    if not member:
        return _error(404, "成员不存在")

    try:
        # 同时删除该成员的任务完成记录
        task_ids = db.query(models.StudyTask.id).filter(
            models.StudyTask.class_id == class_id
        ).all()
        if task_ids:
            tid_list = [t.id for t in task_ids]
            db.query(models.TaskCompletion).filter(
                and_(
                    models.TaskCompletion.task_id.in_(tid_list),
                    models.TaskCompletion.user_id == user_id
                )
            ).delete(synchronize_session=False)

        db.delete(member)
        db.commit()
    except Exception as e:
        db.rollback()
        return _error(500, f"移除失败: {str(e)}")

    return _success(message="成员已移除")


# ========== 学习任务 ==========

@router.post("/tasks")
def create_task(
    req: TaskCreate,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(require_teacher)
):
    """创建任务，并为班级每个学生创建 TaskCompletion 记录"""
    # 验证班级归属
    cls = db.query(models.Class).filter(
        models.Class.id == req.class_id,
        models.Class.teacher_id == current_user.id
    ).first()
    if not cls:
        return _error(404, "班级不存在")

    if not req.title.strip():
        return _error(400, "任务标题不能为空")

    import json
    deadline_dt = None
    if req.deadline:
        try:
            deadline_dt = datetime.fromisoformat(req.deadline.replace("Z", "+00:00"))
        except Exception:
            return _error(400, "截止时间格式无效，请使用 ISO 格式")

    task = models.StudyTask(
        class_id=req.class_id,
        teacher_id=current_user.id,
        title=req.title.strip(),
        description=req.description or "",
        knowledge_point_ids=json.dumps(req.knowledge_point_ids or []),
        deadline=deadline_dt
    )
    db.add(task)
    db.commit()
    db.refresh(task)

    # 为班级每个学生创建 TaskCompletion
    try:
        students = db.query(models.ClassMember).filter(
            models.ClassMember.class_id == req.class_id,
            models.ClassMember.role == "student"
        ).all()

        for s in students:
            completion = models.TaskCompletion(
                task_id=task.id,
                user_id=s.user_id,
                status="pending"
            )
            db.add(completion)
        db.commit()
    except Exception as e:
        db.rollback()
        return _error(500, f"任务创建成功但分配学生失败: {str(e)}")

    return _success({
        "id": task.id,
        "title": task.title,
        "assigned_students": len(students) if 'students' in dir() else 0
    }, "任务创建成功")


@router.get("/tasks")
def get_tasks(
    class_id: Optional[int] = Query(None, description="按班级筛选"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=50),
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(require_teacher)
):
    """任务列表"""
    query = db.query(models.StudyTask).filter(
        models.StudyTask.teacher_id == current_user.id
    )

    if class_id:
        query = query.filter(models.StudyTask.class_id == class_id)

    total = query.count()
    tasks = query.order_by(models.StudyTask.created_at.desc()).offset(
        (page - 1) * page_size
    ).limit(page_size).all()

    result = []
    for t in tasks:
        # 完成统计
        try:
            total_c = db.query(func.count(models.TaskCompletion.id)).filter(
                models.TaskCompletion.task_id == t.id
            ).scalar() or 0
            done_c = db.query(func.count(models.TaskCompletion.id)).filter(
                and_(
                    models.TaskCompletion.task_id == t.id,
                    models.TaskCompletion.status == "completed"
                )
            ).scalar() or 0
        except Exception:
            total_c = 0
            done_c = 0

        # 班级名
        cls = db.query(models.Class).filter(models.Class.id == t.class_id).first()
        class_name = cls.name if cls else ""

        result.append({
            "id": t.id,
            "class_id": t.class_id,
            "class_name": class_name,
            "title": t.title,
            "description": t.description or "",
            "deadline": t.deadline.isoformat() if t.deadline else None,
            "total_students": total_c,
            "completed_students": done_c,
            "created_at": t.created_at.isoformat() if t.created_at else None
        })

    return _success({
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": result
    })


@router.get("/tasks/{task_id}")
def get_task_detail(
    task_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(require_teacher)
):
    """任务详情"""
    task = db.query(models.StudyTask).filter(
        models.StudyTask.id == task_id,
        models.StudyTask.teacher_id == current_user.id
    ).first()
    if not task:
        return _error(404, "任务不存在")

    import json
    cls = db.query(models.Class).filter(models.Class.id == task.class_id).first()

    return _success({
        "id": task.id,
        "class_id": task.class_id,
        "class_name": cls.name if cls else "",
        "title": task.title,
        "description": task.description or "",
        "knowledge_point_ids": json.loads(task.knowledge_point_ids) if task.knowledge_point_ids else [],
        "deadline": task.deadline.isoformat() if task.deadline else None,
        "created_at": task.created_at.isoformat() if task.created_at else None
    })


@router.get("/tasks/{task_id}/progress")
def get_task_progress(
    task_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(require_teacher)
):
    """任务完成进度"""
    task = db.query(models.StudyTask).filter(
        models.StudyTask.id == task_id,
        models.StudyTask.teacher_id == current_user.id
    ).first()
    if not task:
        return _error(404, "任务不存在")

    try:
        completions = db.query(models.TaskCompletion).filter(
            models.TaskCompletion.task_id == task_id
        ).all()

        total = len(completions)
        completed = sum(1 for c in completions if c.status == "completed")
        pending = total - completed

        students = []
        for c in completions:
            user = db.query(models.User).filter(models.User.id == c.user_id).first()
            if user:
                students.append({
                    "user_id": user.id,
                    "name": user.real_name or user.username,
                    "status": c.status,
                    "completed_at": c.completed_at.isoformat() if c.completed_at else None
                })
    except Exception as e:
        return _error(500, f"查询失败: {str(e)}")

    return _success({
        "total": total,
        "completed": completed,
        "pending": pending,
        "completion_rate": round(completed / total * 100, 1) if total > 0 else 0,
        "students": students
    })


@router.put("/tasks/{task_id}")
def update_task(
    task_id: int,
    req: TaskUpdate,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(require_teacher)
):
    """修改任务"""
    task = db.query(models.StudyTask).filter(
        models.StudyTask.id == task_id,
        models.StudyTask.teacher_id == current_user.id
    ).first()
    if not task:
        return _error(404, "任务不存在")

    import json
    if req.title is not None:
        if not req.title.strip():
            return _error(400, "任务标题不能为空")
        task.title = req.title.strip()
    if req.description is not None:
        task.description = req.description
    if req.knowledge_point_ids is not None:
        task.knowledge_point_ids = json.dumps(req.knowledge_point_ids)
    if req.deadline is not None:
        if req.deadline:
            try:
                task.deadline = datetime.fromisoformat(req.deadline.replace("Z", "+00:00"))
            except Exception:
                return _error(400, "截止时间格式无效")
        else:
            task.deadline = None

    db.commit()
    return _success(message="任务已更新")


@router.delete("/tasks/{task_id}")
def delete_task(
    task_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(require_teacher)
):
    """删除任务"""
    task = db.query(models.StudyTask).filter(
        models.StudyTask.id == task_id,
        models.StudyTask.teacher_id == current_user.id
    ).first()
    if not task:
        return _error(404, "任务不存在")

    try:
        # 删除完成记录
        db.query(models.TaskCompletion).filter(
            models.TaskCompletion.task_id == task_id
        ).delete(synchronize_session=False)

        db.delete(task)
        db.commit()
    except Exception as e:
        db.rollback()
        return _error(500, f"删除失败: {str(e)}")

    return _success(message="任务已删除")


# ========== 班级概况 ==========

@router.get("/classes/{class_id}/stats")
def get_class_stats(
    class_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(require_teacher)
):
    """班级概况统计"""
    cls = db.query(models.Class).filter(
        models.Class.id == class_id,
        models.Class.teacher_id == current_user.id
    ).first()
    if not cls:
        return _error(404, "班级不存在")

    try:
        # 总成员数（不含教师）
        total_members = db.query(func.count(models.ClassMember.id)).filter(
            and_(
                models.ClassMember.class_id == class_id,
                models.ClassMember.role == "student"
            )
        ).scalar() or 0

        # 今日活跃人数
        today = date.today()
        today_str = today.isoformat()

        student_ids = db.query(models.ClassMember.user_id).filter(
            and_(
                models.ClassMember.class_id == class_id,
                models.ClassMember.role == "student"
            )
        ).all()
        student_id_list = [s[0] for s in student_ids]

        active_today = 0
        if student_id_list:
            active_today = db.query(func.count(func.distinct(models.CheckinRecord.user_id))).filter(
                and_(
                    models.CheckinRecord.user_id.in_(student_id_list),
                    models.CheckinRecord.checkin_date == today_str
                )
            ).scalar() or 0

        # 平均学习时长（本周）
        week_start = today - timedelta(days=today.weekday())
        week_start_dt = datetime.combine(week_start, datetime.min.time())

        avg_study_minutes = 0
        if student_id_list:
            try:
                result = db.query(func.avg(
                    db.query(func.coalesce(func.sum(models.StudyLog.duration_minutes), 0)).filter(
                        and_(
                            models.StudyLog.user_id.in_(student_id_list),
                            models.StudyLog.study_date >= week_start_dt
                        )
                    ).correlate(None).scalar_subquery()
                )).scalar()
                avg_study_minutes = round(result, 1) if result else 0
            except Exception:
                # 回退方案：分别查询每个学生再平均
                try:
                    total_minutes = db.query(func.coalesce(func.sum(models.StudyLog.duration_minutes), 0)).filter(
                        and_(
                            models.StudyLog.user_id.in_(student_id_list),
                            models.StudyLog.study_date >= week_start_dt
                        )
                    ).scalar() or 0
                    active_students = db.query(func.count(func.distinct(models.StudyLog.user_id))).filter(
                        and_(
                            models.StudyLog.user_id.in_(student_id_list),
                            models.StudyLog.study_date >= week_start_dt
                        )
                    ).scalar() or 1
                    avg_study_minutes = round(total_minutes / max(active_students, 1), 1)
                except Exception:
                    avg_study_minutes = 0

        # 学习排行榜前5名（本周学习时长）
        top_students = []
        if student_id_list:
            try:
                student_study = db.query(
                    models.StudyLog.user_id,
                    func.coalesce(func.sum(models.StudyLog.duration_minutes), 0).label("total_min")
                ).filter(
                    and_(
                        models.StudyLog.user_id.in_(student_id_list),
                        models.StudyLog.study_date >= week_start_dt
                    )
                ).group_by(models.StudyLog.user_id).order_by(
                    func.sum(models.StudyLog.duration_minutes).desc()
                ).limit(5).all()

                for uid, total_min in student_study:
                    user = db.query(models.User).filter(models.User.id == uid).first()
                    if user:
                        top_students.append({
                            "user_id": uid,
                            "name": user.real_name or user.username,
                            "study_minutes": int(total_min)
                        })
            except Exception:
                pass

    except Exception as e:
        return _error(500, f"统计查询失败: {str(e)}")

    return _success({
        "total_members": total_members,
        "active_today": active_today,
        "avg_study_minutes": avg_study_minutes,
        "top_students": top_students
    })
