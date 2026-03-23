"""
缓存模块：使用 Redis 缓存高频查询数据
支持异步操作、自动失效、优雅降级
"""

import json
import logging
import hashlib
from functools import wraps
from typing import Optional, Callable, Any, TYPE_CHECKING
from datetime import datetime
import os

if TYPE_CHECKING:
    import redis

try:
    import redis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False
    
logger = logging.getLogger(__name__)

# ========== Redis 连接配置 ==========

def get_redis_client() -> Optional['redis.Redis']:
    """
    获取 Redis 连接，从 settings 读取配置
    REDIS_URL=redis://[:password]@host:port/db
    """
    if not REDIS_AVAILABLE:
        logger.warning("Redis 模块未安装，缓存功能已禁用。运行: pip install redis")
        return None
    
    try:
        # 从 settings 读取 Redis URL
        from config import settings
        redis_url = settings.REDIS_URL
        client = redis.from_url(redis_url, decode_responses=True)
        # 测试连接
        client.ping()
        logger.info("✅ Redis 缓存已连接")
        return client
    except Exception as e:
        logger.warning(f"⚠️  Redis 连接失败，缓存功能已禁用: {e}")
        return None

# 全局 Redis 客户端
redis_client = get_redis_client()


# ========== 缓存装饰器 ==========

def cache_response(
    timeout: int = 3600,
    key_prefix: str = "cache",
    invalidate_on: Optional[list] = None
):
    """
    通用缓存装饰器，支持同步和异步函数
    
    参数：
        timeout: 缓存过期时间（秒）, 默认 1 小时
        key_prefix: 缓存 key 前缀，用于区分不同功能
        invalidate_on: 需要触发缓存失效的操作列表，如 ['subject:create', 'subject:delete']
    
    使用示例：
        @cache_response(timeout=3600, key_prefix="subjects")
        def get_subjects(stage: str = None):
            ...
            
        @cache_response(timeout=1800, key_prefix="knowledge_points")
        async def get_knowledge_points(subject_id: int):
            ...
    """
    def decorator(func):
        # 判断是异步函数还是同步函数
        is_async = hasattr(func, '__await__') or hasattr(func, '_is_coroutine')
        
        # 同步函数包装
        if not is_async:
            @wraps(func)
            def sync_wrapper(*args, **kwargs):
                if not redis_client:
                    # Redis 不可用，直接执行函数
                    return func(*args, **kwargs)
                
                # 生成缓存 key
                cache_key = _generate_cache_key(key_prefix, func.__name__, args, kwargs)
                
                # 尝试从缓存获取
                try:
                    cached = redis_client.get(cache_key)
                    if cached:
                        logger.debug(f"✓ 缓存命中: {cache_key}")
                        return json.loads(cached)
                except Exception as e:
                    logger.warning(f"⚠️  缓存读取失败: {e}")
                
                # 执行函数
                result = func(*args, **kwargs)
                
                # 写入缓存
                try:
                    redis_client.setex(
                        cache_key,
                        timeout,
                        json.dumps(result, default=str)  # default=str 处理日期对象
                    )
                    logger.debug(f"✓ 数据已缓存: {cache_key} (TTL: {timeout}s)")
                except Exception as e:
                    logger.warning(f"⚠️  缓存写入失败: {e}")
                
                return result
            
            return sync_wrapper
        
        # 异步函数包装
        else:
            @wraps(func)
            async def async_wrapper(*args, **kwargs):
                if not redis_client:
                    return await func(*args, **kwargs)
                
                cache_key = _generate_cache_key(key_prefix, func.__name__, args, kwargs)
                
                try:
                    cached = redis_client.get(cache_key)
                    if cached:
                        logger.debug(f"✓ 缓存命中: {cache_key}")
                        return json.loads(cached)
                except Exception as e:
                    logger.warning(f"⚠️  缓存读取失败: {e}")
                
                result = await func(*args, **kwargs)
                
                try:
                    redis_client.setex(
                        cache_key,
                        timeout,
                        json.dumps(result, default=str)
                    )
                    logger.debug(f"✓ 数据已缓存: {cache_key} (TTL: {timeout}s)")
                except Exception as e:
                    logger.warning(f"⚠️  缓存写入失败: {e}")
                
                return result
            
            return async_wrapper
    
    return decorator


# ========== 缓存管理函数 ==========

def invalidate_cache(pattern: str = "*"):
    """
    清除指定模式的缓存
    
    参数：
        pattern: key 模式（支持 * 通配符）
        
    使用示例：
        invalidate_cache("cache:subjects:*")  # 清除所有科目相关缓存
        invalidate_cache("cache:knowledge_points:*")  # 清除所有知识点缓存
    """
    if not redis_client:
        return 0
    
    try:
        keys = redis_client.keys(pattern)
        if keys:
            deleted = redis_client.delete(*keys)
            logger.info(f"✓ 已清除 {deleted} 个缓存项: {pattern}")
            return deleted
        return 0
    except Exception as e:
        logger.warning(f"⚠️  缓存清除失败: {e}")
        return 0


def invalidate_by_prefix(prefix: str):
    """按前缀清除缓存（推荐用法）"""
    return invalidate_cache(f"cache:{prefix}:*")


# ========== 内部辅助函数 ==========

def _generate_cache_key(
    prefix: str,
    func_name: str,
    args: tuple,
    kwargs: dict
) -> str:
    """
    生成缓存 key
    key 格式: cache:{prefix}:{func_name}:{args_hash}:{kwargs_hash}
    使用 hashlib.md5 生成稳定的哈希值，避免 Python hash() 的随机化问题
    """
    # 过滤掉 Session, Request 等不可 JSON 序列化的对象
    safe_args = []
    for arg in args:
        if _is_serializable(arg):
            safe_args.append(arg)
    
    safe_kwargs = {k: v for k, v in kwargs.items() if _is_serializable(v)}
    
    try:
        args_str = json.dumps(safe_args, default=str, sort_keys=True)
        kwargs_str = json.dumps(safe_kwargs, default=str, sort_keys=True)
        
        # 使用 MD5 生成稳定的哈希值
        args_hash = hashlib.md5(args_str.encode('utf-8')).hexdigest()[:16]
        kwargs_hash = hashlib.md5(kwargs_str.encode('utf-8')).hexdigest()[:16]
        
        key = f"cache:{prefix}:{func_name}:{args_hash}:{kwargs_hash}"
        return key
    except Exception as e:
        logger.error(f"❌ 生成缓存 key 失败: {e}")
        return f"cache:{prefix}:{func_name}:error"


def _is_serializable(obj: Any) -> bool:
    """检查对象是否可以 JSON 序列化"""
    if obj is None or isinstance(obj, (str, int, float, bool)):
        return True
    if isinstance(obj, (list, tuple)):
        return all(_is_serializable(item) for item in obj)
    if isinstance(obj, dict):
        return all(_is_serializable(k) and _is_serializable(v) for k, v in obj.items())
    return False


# ========== 缓存预热函数 ==========

def warmup_cache(db_session):
    """
    启动时预热常用缓存（可选）
    这样首次访问用户会获得更好的性能
    """
    if not redis_client:
        return
    
    try:
        logger.info("🔥 开始缓存预热...")
        import models
        
        # 预热科目列表
        subjects = db_session.query(models.Subject).all()
        cache_key = "cache:subjects:get_subjects:"
        redis_client.setex(
            cache_key,
            3600,
            json.dumps([{"id": s.id, "stage": s.stage, "name": s.name} for s in subjects], default=str)
        )
        logger.info(f"✓ 科目列表缓存已预热 ({len(subjects)} 项)")
        
    except Exception as e:
        logger.warning(f"⚠️  缓存预热失败: {e}")
