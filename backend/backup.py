"""
数据备份与恢复模块
功能：数据库备份、恢复、导出
"""
import os
import json
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path

# 备份目录
BACKUP_DIR = Path(__file__).parent / "backups"
BACKUP_DIR.mkdir(exist_ok=True)

def create_backup(include_users: bool = True, include_study_data: bool = True) -> dict:
    """
    创建数据库备份
    
    Args:
        include_users: 是否包含用户数据
        include_study_data: 是否包含学习数据
    
    Returns:
        dict: 备份数据
    """
    import models
    from database import SessionLocal
    
    db = SessionLocal()
    try:
        backup_data = {
            "version": "1.0",
            "created_at": datetime.now().isoformat(),
            "stats": {
                "users": 0,
                "subjects": 0,
                "knowledge_points": 0,
                "wrong_questions": 0,
                "feynman_records": 0,
                "study_logs": 0,
            }
        }
        
        # 用户数据
        if include_users:
            users = db.query(models.User).all()
            backup_data["users"] = [
                {
                    "id": u.id,
                    "username": u.username,
                    "email": u.email,
                    "role": u.role,
                    "real_name": u.real_name,
                    "is_active": u.is_active,
                    "created_at": u.created_at.isoformat() if u.created_at else None,
                }
                for u in users
            ]
            backup_data["stats"]["users"] = len(users)
        
        # 科目
        subjects = db.query(models.Subject).all()
        backup_data["subjects"] = [
            {
                "id": s.id,
                "name": s.name,
                "description": s.description,
                "created_at": s.created_at.isoformat() if s.created_at else None,
            }
            for s in subjects
        ]
        backup_data["stats"]["subjects"] = len(subjects)
        
        # 知识点
        knowledge_points = db.query(models.KnowledgePoint).all()
        backup_data["knowledge_points"] = [
            {
                "id": kp.id,
                "subject_id": kp.subject_id,
                "title": kp.title,
                "content": kp.content,
                "difficulty": kp.difficulty,
                "tags": kp.tags,
                "grade": kp.grade,
                "semester": kp.semester,
                "prerequisite_ids": kp.prerequisite_ids,
            }
            for kp in knowledge_points
        ]
        backup_data["stats"]["knowledge_points"] = len(knowledge_points)
        
        if include_study_data:
            # 错题
            wrong_questions = db.query(models.WrongQuestion).all()
            backup_data["wrong_questions"] = [
                {
                    "id": wq.id,
                    "user_id": wq.user_id,
                    "knowledge_point_id": wq.knowledge_point_id,
                    "question": wq.question,
                    "my_answer": wq.my_answer,
                    "correct_answer": wq.correct_answer,
                    "analysis": wq.analysis,
                    "image_url": wq.image_url,
                    "is_mastered": wq.is_mastered,
                    "redo_count": wq.redo_count,
                    "created_at": wq.created_at.isoformat() if wq.created_at else None,
                }
                for wq in wrong_questions
            ]
            backup_data["stats"]["wrong_questions"] = len(wrong_questions)
            
            # 费曼记录
            feynman_records = db.query(models.FeynmanRecord).all()
            backup_data["feynman_records"] = [
                {
                    "id": fr.id,
                    "user_id": fr.user_id,
                    "knowledge_point_id": fr.knowledge_point_id,
                    "explanation": fr.explanation,
                    "self_score": fr.self_score,
                    "ai_feedback": getattr(fr, 'ai_feedback', None),
                    "created_at": fr.created_at.isoformat() if fr.created_at else None,
                }
                for fr in feynman_records
            ]
            backup_data["stats"]["feynman_records"] = len(feynman_records)
            
            # 学习日志
            study_logs = db.query(models.StudyLog).all()
            backup_data["study_logs"] = [
                {
                    "id": sl.id,
                    "user_id": sl.user_id,
                    "study_date": sl.study_date.isoformat() if sl.study_date else None,
                    "duration_minutes": sl.duration_minutes,
                    "content": sl.content or "",
                }
                for sl in study_logs
            ]
            backup_data["stats"]["study_logs"] = len(study_logs)
        
        return backup_data
        
    finally:
        db.close()


def save_backup_to_file(backup_data: dict) -> str:
    """
    保存备份数据到文件
    
    Args:
        backup_data: 备份数据
    
    Returns:
        str: 文件路径
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"backup_{timestamp}.json"
    filepath = BACKUP_DIR / filename
    
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(backup_data, f, ensure_ascii=False, indent=2)
    
    return str(filepath)


def list_backups() -> list:
    """
    列出所有备份文件
    
    Returns:
        list: 备份文件列表
    """
    backups = []
    
    if not BACKUP_DIR.exists():
        return backups
    
    for file in BACKUP_DIR.glob("backup_*.json"):
        try:
            stat = file.stat()
            backups.append({
                "filename": file.name,
                "size": stat.st_size,
                "created_at": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                "type": "json"
            })
        except Exception:
            continue
    
    # 也列出 SQLite 备份
    for file in BACKUP_DIR.glob("*.db.backup"):
        try:
            stat = file.stat()
            backups.append({
                "filename": file.name,
                "size": stat.st_size,
                "created_at": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                "type": "sqlite"
            })
        except Exception:
            continue
    
    # 按时间倒序排列
    backups.sort(key=lambda x: x["created_at"], reverse=True)
    return backups


def import_backup(backup_data: dict, mode: str = "merge") -> dict:
    """
    导入备份数据
    
    Args:
        backup_data: 备份数据
        mode: 导入模式 (merge/replace)
    
    Returns:
        dict: 导入结果
    """
    import models
    from database import SessionLocal
    
    db = SessionLocal()
    try:
        result = {
            "imported": {
                "users": 0,
                "subjects": 0,
                "knowledge_points": 0,
                "wrong_questions": 0,
                "feynman_records": 0,
                "study_logs": 0,
            },
            "skipped": 0,
            "errors": []
        }
        
        if mode == "replace":
            # 清空现有数据（危险操作）
            db.query(models.StudyLog).delete()
            db.query(models.FeynmanRecord).delete()
            db.query(models.WrongQuestion).delete()
            db.query(models.KnowledgePoint).delete()
            db.query(models.Subject).delete()
            db.commit()
        
        # 导入科目
        if "subjects" in backup_data:
            for s in backup_data["subjects"]:
                try:
                    existing = db.query(models.Subject).filter(models.Subject.id == s["id"]).first()
                    if existing and mode == "merge":
                        result["skipped"] += 1
                        continue
                    
                    if existing:
                        existing.name = s["name"]
                        existing.description = s.get("description", "")
                    else:
                        new_subject = models.Subject(
                            id=s["id"],
                            name=s["name"],
                            description=s.get("description", ""),
                        )
                        db.add(new_subject)
                    result["imported"]["subjects"] += 1
                except Exception as e:
                    result["errors"].append(f"Subject {s.get('id')}: {str(e)}")
        
        # 导入知识点
        if "knowledge_points" in backup_data:
            for kp in backup_data["knowledge_points"]:
                try:
                    existing = db.query(models.KnowledgePoint).filter(models.KnowledgePoint.id == kp["id"]).first()
                    if existing and mode == "merge":
                        result["skipped"] += 1
                        continue
                    
                    if existing:
                        existing.title = kp["title"]
                        existing.content = kp["content"]
                        existing.difficulty = kp.get("difficulty", 3)
                        existing.tags = kp.get("tags", "")
                    else:
                        new_kp = models.KnowledgePoint(
                            id=kp["id"],
                            subject_id=kp["subject_id"],
                            title=kp["title"],
                            content=kp["content"],
                            difficulty=kp.get("difficulty", 3),
                            tags=kp.get("tags", ""),
                            grade=kp.get("grade", ""),
                            semester=kp.get("semester", ""),
                            prerequisite_ids=kp.get("prerequisite_ids", "[]"),
                        )
                        db.add(new_kp)
                    result["imported"]["knowledge_points"] += 1
                except Exception as e:
                    result["errors"].append(f"KnowledgePoint {kp.get('id')}: {str(e)}")
        
        db.commit()
        return result
        
    except Exception as e:
        db.rollback()
        return {"error": str(e)}
    finally:
        db.close()


def delete_backup_file(filepath: str) -> bool:
    """
    删除备份文件
    
    Args:
        filepath: 文件路径
    
    Returns:
        bool: 是否成功
    """
    try:
        path = Path(filepath)
        if path.exists() and path.parent == BACKUP_DIR:
            path.unlink()
            return True
        return False
    except Exception:
        return False


def backup_sqlite_db() -> str:
    """
    备份 SQLite 数据库文件
    
    Returns:
        str: 备份文件路径
    """
    db_path = Path(__file__).parent / "xiaozixi.db"
    if not db_path.exists():
        raise FileNotFoundError("数据库文件不存在")
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = BACKUP_DIR / f"xiaozixi_{timestamp}.db.backup"
    
    shutil.copy2(db_path, backup_path)
    return str(backup_path)


def restore_sqlite_db(backup_filename: str) -> bool:
    """
    从备份恢复 SQLite 数据库
    
    Args:
        backup_filename: 备份文件名
    
    Returns:
        bool: 是否成功
    """
    backup_path = BACKUP_DIR / backup_filename
    if not backup_path.exists():
        raise FileNotFoundError("备份文件不存在")
    
    db_path = Path(__file__).parent / "xiaozixi.db"
    
    # 先备份当前数据库
    if db_path.exists():
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        temp_backup = BACKUP_DIR / f"xiaozixi_pre_restore_{timestamp}.db.backup"
        shutil.copy2(db_path, temp_backup)
    
    # 恢复数据库
    shutil.copy2(backup_path, db_path)
    return True