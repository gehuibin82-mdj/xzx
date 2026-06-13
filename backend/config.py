"""
集中配置管理模块
使用 Pydantic BaseSettings 从环境变量或 .env 文件读取配置
"""
import os
from functools import lru_cache
from typing import Set


class Settings:
    """应用配置类"""
    
    def __init__(self):
        # ========== 基础路径配置 ==========
        self.BASE_DIR = os.path.dirname(os.path.abspath(__file__))
        
        # ========== JWT 配置 ==========
        self.JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "").strip()
        self.JWT_ALGORITHM = "HS256"
        self.JWT_EXPIRE_HOURS = 168  # Token 有效期：7天（原24小时太短）
        
        # ========== 上传配置 ==========
        self.UPLOAD_DIR = os.path.join(self.BASE_DIR, "uploads")
        self.MAX_UPLOAD_SIZE = 20 * 1024 * 1024  # 单文件限制: 20MB
        self.MAX_USER_STORAGE = int(os.environ.get("MAX_USER_STORAGE", "1073741824"))  # 默认1GB
        self.ALLOWED_IMAGE_TYPES: Set[str] = {"image/jpeg", "image/png", "image/gif", "image/webp"}
        
        # ========== 日志配置 ==========
        self.LOG_FILE = os.environ.get("LOG_FILE", os.path.join(self.BASE_DIR, "app.log"))
        
        # ========== CORS 配置 ==========
        self.ALLOWED_ORIGINS = os.environ.get("ALLOWED_ORIGINS", "").strip()
        
        # ========== 数据库配置 ==========
        self.DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./xiaozixi.db")
        
        # ========== Redis 配置 ==========
        self.REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
        
        # ========== 服务器配置 ==========
        self.HOST = os.environ.get("HOST", "0.0.0.0")
        self.PORT = int(os.environ.get("PORT", "8000"))
        
        # ========== AI配置 ==========
        self.AI_PROVIDER = os.environ.get("AI_PROVIDER", "deepseek").lower()
        self.AI_API_KEY = os.environ.get("AI_API_KEY", "")
        self.AI_API_KEY_ENV = "AI_API_KEY"  # 环境变量名提示
        self.AI_MODEL = os.environ.get("AI_MODEL", "deepseek-reasoner")
        # 预留其他provider的配置
        self.QWEN_API_KEY = os.environ.get("QWEN_API_KEY", "")
        self.HUNYUAN_SECRET_ID = os.environ.get("HUNYUAN_SECRET_ID", "")
        self.HUNYUAN_SECRET_KEY = os.environ.get("HUNYUAN_SECRET_KEY", "")
        self.VISION_API_KEY = os.environ.get("VISION_API_KEY", "")
        self.VISION_API_PROVIDER = os.environ.get("VISION_API_PROVIDER", "qwen").lower()
        
        # 确保上传目录存在
        os.makedirs(self.UPLOAD_DIR, exist_ok=True)
    
    def is_production(self) -> bool:
        """判断是否为生产环境。

        以 PRODUCTION 环境变量为唯一权威来源。
        ALLOWED_ORIGINS 不再作为判断依据（避免误判）。
        """
        return os.environ.get("PRODUCTION", "").strip().lower() in ("1", "true", "yes")


@lru_cache()
def get_settings() -> Settings:
    """获取配置单例（带缓存）"""
    return Settings()


# 全局配置实例
settings = get_settings()
