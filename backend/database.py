from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, declarative_base as orm_declarative_base
import os
import ssl

# 自动加载同目录下的 .env 文件（python-dotenv）
try:
    from dotenv import load_dotenv
    load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), ".env"))
except ImportError:
    pass  # 未安装 python-dotenv 时忽略，依赖系统环境变量

# -------------------------------------------------------
# 数据库连接配置（从环境变量读取，避免明文硬编码）
#
# 方式一（推荐）：直接设置完整连接串
#   DATABASE_URL=postgresql://user:password@host:port/dbname
#
# 方式二：分项设置
#   DB_HOST=localhost  DB_PORT=5432
#   DB_NAME=xiaozixi  DB_USER=postgres  DB_PASSWORD=your_password
# -------------------------------------------------------

# 判断是否处于生产环境
# 只有明确设置 PRODUCTION=true 才视为生产环境
_is_production = bool(
    os.environ.get("PRODUCTION", "").strip().lower() in ("1", "true", "yes")
)

def _build_database_url() -> str:
    """从环境变量构建数据库连接 URL，若未配置则回退到 SQLite（仅开发环境）"""
    url = os.environ.get("DATABASE_URL")
    if url:
        return url
    
    # 检查是否有 PostgreSQL 配置
    host = os.environ.get("DB_HOST")
    password = os.environ.get("DB_PASSWORD")
    
    if host and password:
        # 使用 PostgreSQL
        port = os.environ.get("DB_PORT", "5432")
        name = os.environ.get("DB_NAME", "xiaozixi")
        user = os.environ.get("DB_USER", "postgres")
        return f"postgresql://{user}:{password}@{host}:{port}/{name}"
    else:
        # 回退到 SQLite（开发环境默认）
        base_dir = os.path.dirname(os.path.abspath(__file__))
        return f"sqlite:///{os.path.join(base_dir, 'xiaozixi.db')}"

DATABASE_URL = _build_database_url()

# 数据库连接配置
_db_config = {
    "url": DATABASE_URL,
    "echo": False,  # 生产环境设置为False，避免SQL日志泄露
}

# SQLite 特定配置：允许跨线程访问
if DATABASE_URL.startswith("sqlite"):
    _db_config["connect_args"] = {"check_same_thread": False}

# 生产环境强制使用SSL连接（仅 PostgreSQL 支持，SQLite 不需要 SSL）
if _is_production and DATABASE_URL.startswith("postgresql"):
    print("\n[生产环境] 正在配置SSL安全连接...\n")
    try:
        ssl_context = ssl.create_default_context()
        ssl_context.check_hostname = True
        ssl_context.verify_mode = ssl.CERT_REQUIRED

        _db_config["connect_args"] = {
            "sslmode": "require",
            "sslrootcert": os.environ.get("DB_SSL_ROOT_CERT", ""),  # CA证书路径
        }
    except Exception as e:
        print(f"[警告] SSL配置失败: {e}")
        print("   请确保数据库支持SSL连接并提供正确的证书配置。\n")

engine = create_engine(**_db_config)

# SQLite WAL 模式优化（提升并发读写性能，解决 gunicorn 多 worker 并发写入冲突）
if DATABASE_URL.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=30000")  # 30秒等待数据库锁，避免并发写入时立即失败
        cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = orm_declarative_base()

# 获取数据库会话
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()