"""
日志配置模块
- 支持日志轮转（RotatingFileHandler）
- 支持日志分级（DEBUG, INFO, WARNING, ERROR, CRITICAL）
- 自动记录请求访问日志
"""
import os
import logging
from logging.handlers import RotatingFileHandler
from logging import Formatter
from datetime import datetime
from typing import Optional

# 从配置读取日志路径
def get_log_dir() -> str:
    """获取日志目录"""
    from config import settings
    log_dir = os.path.dirname(settings.LOG_FILE)
    if log_dir and not os.path.exists(log_dir):
        os.makedirs(log_dir, exist_ok=True)
    return log_dir or "./logs"


def setup_logging(
    log_file: str = None,
    level: int = logging.INFO,
    max_bytes: int = 10 * 1024 * 1024,  # 10MB
    backup_count: int = 5
) -> logging.Logger:
    """
    配置应用日志
    
    Args:
        log_file: 日志文件路径
        level: 日志级别
        max_bytes: 单个日志文件最大字节数
        backup_count: 保留的日志文件数量
    """
    from config import settings
    
    # 获取日志文件路径
    if not log_file:
        log_file = settings.LOG_FILE
    
    # 确保日志目录存在
    log_dir = os.path.dirname(log_file)
    if log_dir and not os.path.exists(log_dir):
        os.makedirs(log_dir, exist_ok=True)
    
    # 创建日志器
    logger = logging.getLogger("xiaozixi")
    logger.setLevel(level)
    
    # 避免重复添加处理器
    if logger.handlers:
        return logger
    
    # 日志格式
    detailed_format = Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    simple_format = Formatter(
        '%(asctime)s - %(levelname)s - %(message)s',
        datefmt='%H:%M:%S'
    )
    
    # 1. 文件处理器（轮转）
    file_handler = RotatingFileHandler(
        log_file,
        maxBytes=max_bytes,
        backupCount=backup_count,
        encoding='utf-8'
    )
    file_handler.setLevel(level)
    file_handler.setFormatter(detailed_format)
    logger.addHandler(file_handler)
    
    # 2. 控制台处理器
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.WARNING)  # 控制台只显示 WARNING 及以上
    console_handler.setFormatter(simple_format)
    logger.addHandler(console_handler)
    
    return logger


def get_logger(name: str = "xiaozixi") -> logging.Logger:
    """获取日志器"""
    logger = logging.getLogger(name)
    if not logger.handlers:
        setup_logging()
    return logger


# 预定义的日志器
app_logger = get_logger("xiaozixi")
access_logger = get_logger("xiaozixi.access")
error_logger = get_logger("xiaozixi.error")


# ========== 便捷日志方法 ==========

def log_request(method: str, path: str, status_code: int, duration_ms: float, user: str = "anonymous"):
    """记录API请求"""
    access_logger.info(f"{method} {path} {status_code} {duration_ms:.0f}ms user={user}")


def log_login(username: str, success: bool, ip: str = "unknown"):
    """记录登录事件"""
    if success:
        app_logger.info(f"登录成功: {username} ip={ip}")
    else:
        app_logger.warning(f"登录失败: {username} ip={ip}")


def log_error(error: Exception, context: str = ""):
    """记录错误"""
    error_logger.exception(f"错误 {context}: {type(error).__name__}: {str(error)}")


def log_warning(message: str):
    """记录警告"""
    app_logger.warning(message)


def log_info(message: str):
    """记录信息"""
    app_logger.info(message)
