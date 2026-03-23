"""
数据备份与恢复模块
功能：
- 导出全部数据为 JSON 文件
- 从 JSON 文件恢复数据
- 自动备份（定时任务）
"""
import os
import json
import shutil
import sqlite3
from datetime import datetime
from typing import Dict, List, Any, Optional
from pathlib import Path
import models
from database import SessionLocal
from config import settings

# 备份目录
BACKUP_DIR = Path("backups")
BACKUP_DIR.mkdir(exist_ok=True)


def get_all_tables() -> List[str]:
    """获取所有业务数据表（排除系统表）"""
    return [
        "users",
        "subjects", 
        "knowledge_points",
        "feynman_records",
        "wrong_questions",
        "review_schedules",
        "study_logs",
        "user_activities",
    ]


def export_table_to_dict(db, table_name: str) -> List[Dict]:
    """将单个表导出为字典列表"""
    # 表名到模型类的映射
    table_map = {
        "users": models.User,
        "subjects": models.Subject,
        "knowledge_points": models.KnowledgePoint,
        "feynman_records": models.FeynmanRecord,
        "wrong_questions": models.WrongQuestion,
        "review_schedules": models.ReviewSchedule,
        "study_logs": models.StudyLog,
        "user_activities": models.UserActivity,
    }
    
    model_class = table_map.get(table_name)
    if model_class is None:
        print(f"未知表: {table_name}")
        return []
    
    try:
        records = db.query(model_class).all()
        return [_record_to_dict(r) for r in records]
    except Exception as e:
        print(f"导出表 {table_name} 失败: {e}")
        return []


def _record_to_dict(record) -> Dict:
    """将 SQLAlchemy 记录转为字典"""
    result = {}
    for col in record.__table__.columns:
        value = getattr(record, col.name)
        if isinstance(value, datetime):
            result[col.name] = value.isoformat()
        elif hasattr(value, '__dict__'):
            # 跳过关系对象
            continue
        else:
            result[col.name] = value
    return result


def create_backup(include_users: bool = True, include_study_data: bool = True) -> Dict[str, Any]:
    """
    创建数据备份
    
    Args:
        include_users: 是否包含用户数据
        include_study_data: 是否包含学习记录（错题、费曼记录等）
    
    Returns:
        备份信息字典
    """
    db = SessionLocal()
    backup_data = {
        "version": "1.0",
        "created_at": datetime.now().isoformat(),
        "tables": {}
    }
    
    try:
        # 确定要导出的表
        tables = get_all_tables()
        
        # 根据参数决定是否包含敏感数据
        if not include_users:
            tables.remove("users")
        if not include_study_data:
            tables_to_remove = ["feynman_records", "wrong_questions", "review_schedules", "study_logs", "user_activities"]
            tables = [t for t in tables if t not in tables_to_remove]
        
        # 导出每个表
        for table in tables:
            backup_data["tables"][table] = export_table_to_dict(db, table)
        
        # 统计信息
        backup_data["stats"] = {
            "total_records": sum(len(v) for v in backup_data["tables"].values()),
            "tables_count": len(backup_data["tables"]),
            "include_users": include_users,
            "include_study_data": include_study_data,
        }
        
        return backup_data
        
    finally:
        db.close()


def save_backup_to_file(backup_data: Dict, filename: Optional[str] = None) -> str:
    """
    将备份数据保存到文件
    
    Args:
        backup_data: 备份数据字典
        filename: 指定文件名，默认自动生成
    
    Returns:
        保存的文件路径
    """
    if filename is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"backup_{timestamp}.json"
    
    filepath = BACKUP_DIR / filename
    
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(backup_data, f, ensure_ascii=False, indent=2)
    
    return str(filepath)


def list_backups() -> List[Dict[str, Any]]:
    """列出所有备份文件"""
    backups = []
    for f in BACKUP_DIR.glob("backup_*.json"):
        stat = f.stat()
        # 读取文件获取统计信息
        try:
            with open(f, encoding="utf-8") as fp:
                data = json.load(fp)
                stats = data.get("stats", {})
                backups.append({
                    "filename": f.name,
                    "filepath": str(f),
                    "created_at": data.get("created_at", ""),
                    "total_records": stats.get("total_records", 0),
                    "tables_count": stats.get("tables_count", 0),
                    "size_kb": round(stat.st_size / 1024, 1),
                })
        except:
            backups.append({
                "filename": f.name,
                "filepath": str(f),
                "created_at": "",
                "size_kb": round(stat.st_size / 1024, 1),
            })
    
    # 按时间倒序
    backups.sort(key=lambda x: x["created_at"], reverse=True)
    return backups


def load_backup_from_file(filepath: str) -> Dict:
    """从文件加载备份数据"""
    with open(filepath, encoding="utf-8") as f:
        return json.load(f)


def import_backup(backup_data: Dict, mode: str = "merge") -> Dict[str, Any]:
    """
    导入备份数据
    
    Args:
        backup_data: 备份数据字典
        mode: 导入模式
            - "merge": 合并（追加不覆盖）
            - "replace": 替换（先清空再导入）
    
    Returns:
        导入结果统计
    """
    db = SessionLocal()
    results = {
        "success": True,
        "imported": {},
        "errors": [],
    }
    
    try:
        tables_data = backup_data.get("tables", {})
        
        for table_name, records in tables_data.items():
            if not records:
                continue
                
            try:
                imported_count = _import_table_data(db, table_name, records, mode)
                results["imported"][table_name] = imported_count
            except Exception as e:
                results["errors"].append(f"表 {table_name}: {str(e)}")
        
        db.commit()
        
    except Exception as e:
        db.rollback()
        results["success"] = False
        results["errors"].append(str(e))
    finally:
        db.close()
    
    return results


def _import_table_data(db, table_name: str, records: List[Dict], mode: str) -> int:
    """导入单个表的数据"""
    # 获取模型类
    table_map = {
        "users": models.User,
        "subjects": models.Subject,
        "knowledge_points": models.KnowledgePoint,
        "feynman_records": models.FeynmanRecord,
        "wrong_questions": models.WrongQuestion,
        "review_schedules": models.ReviewSchedule,
        "study_logs": models.StudyLog,
        "user_activities": models.UserActivity,
    }
    
    model_class = table_map.get(table_name)
    if model_class is None:
        raise ValueError(f"未知表: {table_name}")
    
    # 如果是替换模式，先清空表
    if mode == "replace":
        db.query(model_class).delete()
    
    # 插入数据
    imported = 0
    for record_data in records:
        # 移除 id，让数据库自动生成
        record_data = dict(record_data)
        record_data.pop("id", None)
        
        # 转换日期字符串
        for col_name, col_type in model_class.__table__.columns.items():
            if col_type.type.__class__.__name__ == "DateTime":
                if col_name in record_data and isinstance(record_data[col_name], str):
                    record_data[col_name] = datetime.fromisoformat(record_data[col_name])
        
        # 创建记录
        obj = model_class(**record_data)
        db.add(obj)
        imported += 1
    
    db.flush()
    return imported


def delete_backup_file(filepath: str) -> bool:
    """删除备份文件"""
    try:
        os.remove(filepath)
        return True
    except:
        return False


def auto_backup(include_users: bool = False, include_study_data: bool = True) -> str:
    """
    执行自动备份
    默认不包含用户数据（安全），只包含学习数据
    """
    backup_data = create_backup(include_users=include_users, include_study_data=include_study_data)
    filepath = save_backup_to_file(backup_data)
    return filepath


# ========== SQLite 数据库直接备份 ==========

def backup_sqlite_db(target_path: Optional[str] = None) -> str:
    """
    直接备份 SQLite 数据库文件
    
    Args:
        target_path: 目标路径，默认备份到 backup 目录
    
    Returns:
        备份文件路径
    """
    db_path = settings.DATABASE_URL.replace("sqlite:///", "")
    
    if target_path is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        target_path = BACKUP_DIR / f"db_backup_{timestamp}.db"
    
    shutil.copy2(db_path, target_path)
    return str(target_path)


def restore_sqlite_db(backup_path: str) -> bool:
    """
    从备份恢复 SQLite 数据库
    
    Args:
        backup_path: 备份文件路径
    
    Returns:
        是否成功
    """
    db_path = settings.DATABASE_URL.replace("sqlite:///", "")
    
    try:
        # 先关闭所有连接（生产环境需要）
        shutil.copy2(backup_path, db_path)
        return True
    except Exception as e:
        print(f"恢复数据库失败: {e}")
        return False
