"""
后台任务模块：处理长时间运行的任务（如大量数据导入）
使用 Redis 存储任务状态，支持进度查询
"""

import json
import logging
import uuid
from datetime import datetime
from typing import Optional, Any, Dict
from threading import Thread

from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


class TaskManager:
    """
    任务管理器：负责创建、更新、查询后台任务
    使用 Redis 存储任务状态
    """
    
    TASK_PREFIX = "task:"
    TASK_TTL = 3600 * 24  # 任务状态保留24小时
    
    def __init__(self, redis_client):
        self.redis = redis_client
    
    def create_task(self, task_type: str, total: int = 0) -> str:
        """创建新任务，返回 task_id"""
        task_id = str(uuid.uuid4())
        task_data = {
            "task_id": task_id,
            "type": task_type,
            "status": "pending",  # pending, processing, completed, failed
            "progress": 0,
            "total": total,
            "current": 0,
            "result": None,
            "error": None,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat()
        }
        
        if self.redis:
            try:
                self.redis.setex(
                    f"{self.TASK_PREFIX}{task_id}",
                    self.TASK_TTL,
                    json.dumps(task_data, default=str)
                )
                logger.info(f"✅ 创建任务成功: {task_id} ({task_type})")
            except Exception as e:
                logger.warning(f"⚠️  Redis 不可用，任务状态将不保存: {e}")
        
        return task_id
    
    def update_task(
        self,
        task_id: str,
        status: str = None,
        progress: int = None,
        current: int = None,
        result: Any = None,
        error: str = None
    ):
        """更新任务进度"""
        task_data = self.get_task(task_id)
        if not task_data:
            logger.warning(f"⚠️  任务不存在: {task_id}")
            return
        
        if status:
            task_data["status"] = status
        if progress is not None:
            task_data["progress"] = progress
        if current is not None:
            task_data["current"] = current
            if task_data.get("total", 0) > 0:
                task_data["progress"] = int(current / task_data["total"] * 100)
        if result is not None:
            task_data["result"] = result
        if error:
            task_data["error"] = error
        
        task_data["updated_at"] = datetime.now().isoformat()
        
        if self.redis:
            try:
                self.redis.setex(
                    f"{self.TASK_PREFIX}{task_id}",
                    self.TASK_TTL,
                    json.dumps(task_data, default=str)
                )
            except Exception as e:
                logger.warning(f"⚠️  更新任务状态失败: {e}")
    
    def get_task(self, task_id: str) -> Optional[Dict]:
        """获取任务状态"""
        if not self.redis:
            return None
        
        try:
            data = self.redis.get(f"{self.TASK_PREFIX}{task_id}")
            if data:
                return json.loads(data)
        except Exception as e:
            logger.warning(f"⚠️  获取任务状态失败: {e}")
        return None
    
    def get_task_status(self, task_id: str) -> Dict:
        """获取任务状态（返回友好格式）"""
        task = self.get_task(task_id)
        if not task:
            return {
                "task_id": task_id,
                "status": "not_found",
                "message": "任务不存在或已过期"
            }
        
        return {
            "task_id": task_id,
            "type": task.get("type"),
            "status": task.get("status"),
            "progress": task.get("progress", 0),
            "current": task.get("current", 0),
            "total": task.get("total", 0),
            "result": task.get("result"),
            "error": task.get("error"),
            "created_at": task.get("created_at"),
            "updated_at": task.get("updated_at")
        }


# 全局任务管理器
from cache import redis_client as cache_redis_client

task_manager = TaskManager(cache_redis_client)


# ========== 后台任务处理函数 ==========

def run_import_knowledge_points(
    task_id: str,
    items: list,
    db_session_factory
):
    """
    后台处理知识点导入任务
    
    Args:
        task_id: 任务ID
        items: 要导入的知识点列表
        db_session_factory: 数据库会话工厂（用于在线程中创建会话）
    """
    from models import KnowledgePoint, Subject
    
    task_manager.update_task(task_id, status="processing", total=len(items))
    
    count = 0
    errors = []
    STAGE_MAP = {"primary": "小学", "middle": "初中", "high": "高中"}
    
    # 创建新的数据库会话
    db = db_session_factory()
    
    try:
        for i, item in enumerate(items):
            try:
                # 按 stage + name 精准匹配科目
                sub = db.query(Subject).filter(
                    Subject.stage == item["stage"],
                    Subject.name == item["subject_name"]
                ).first()
                
                if not sub:
                    errors.append(f"第{i+1}行: 科目不存在({STAGE_MAP.get(item['stage'], item['stage'])}-{item['subject_name']})")
                    task_manager.update_task(task_id, current=i+1)
                    continue
                
                kp = KnowledgePoint(
                    subject_id=sub.id,
                    title=item["title"],
                    content=item["content"],
                    difficulty=item.get("difficulty", 3),
                    tags=item.get("tags", "")
                )
                db.add(kp)
                count += 1
                
                # 每10条提交一次，减少内存占用
                if count % 10 == 0:
                    db.commit()
                
                task_manager.update_task(task_id, current=i+1)
                
            except Exception as e:
                errors.append(f"第{i+1}行: {str(e)}")
                logger.warning(f"导入知识点失败: {e}")
        
        # 最后提交剩余数据
        db.commit()
        
        # 清除知识点缓存
        from cache import invalidate_by_prefix
        if count > 0:
            invalidate_by_prefix("knowledge_points")
        
        task_manager.update_task(
            task_id,
            status="completed",
            current=len(items),
            result={
                "imported": count,
                "errors": errors[:100]  # 最多返回100条错误
            }
        )
        logger.info(f"✅ 导入任务完成: {task_id}, 成功 {count} 条")
        
    except Exception as e:
        task_manager.update_task(
            task_id,
            status="failed",
            error=str(e)
        )
        logger.error(f"❌ 导入任务失败: {task_id}, {e}")
        
    finally:
        db.close()


def run_import_users(task_id: str, items: list, db_session_factory):
    """后台处理用户导入任务"""
    from models import User
    import bcrypt
    
    task_manager.update_task(task_id, status="processing", total=len(items))
    
    count = 0
    errors = []
    db = db_session_factory()
    
    try:
        for i, item in enumerate(items):
            try:
                # 检查用户名是否已存在
                existing = db.query(User).filter(User.username == item["username"]).first()
                if existing:
                    errors.append(f"第{i+1}行: 用户名已存在 ({item['username']})")
                    continue
                
                hashed = bcrypt.hashpw(item["password"].encode(), bcrypt.gensalt())
                user = User(
                    username=item["username"],
                    password=hashed.decode(),
                    role=item.get("role", "student"),
                    email=item.get("email", ""),
                    nickname=item.get("nickname", item["username"])
                )
                db.add(user)
                count += 1
                
                if count % 10 == 0:
                    db.commit()
                
                task_manager.update_task(task_id, current=i+1)
                
            except Exception as e:
                errors.append(f"第{i+1}行: {str(e)}")
        
        db.commit()
        
        # 清除用户缓存
        from cache import invalidate_by_prefix
        invalidate_by_prefix("users")
        
        task_manager.update_task(
            task_id,
            status="completed",
            current=len(items),
            result={
                "imported": count,
                "errors": errors[:100]
            }
        )
        logger.info(f"✅ 用户导入任务完成: {task_id}, 成功 {count} 条")
        
    except Exception as e:
        task_manager.update_task(task_id, status="failed", error=str(e))
        logger.error(f"❌ 用户导入任务失败: {task_id}, {e}")
        
    finally:
        db.close()
