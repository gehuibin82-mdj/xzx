"""
测试配置和公共 fixtures
"""
import pytest
import os
import sys
import tempfile
from pathlib import Path

# 将 backend 目录添加到 Python 路径
backend_dir = Path(__file__).parent.parent
sys.path.insert(0, str(backend_dir))

# 设置测试环境变量
os.environ["TESTING"] = "1"


@pytest.fixture(scope="session")
def test_app():
    """创建测试应用"""
    # 使用临时目录避免路径问题和污染项目数据库
    test_db_path = os.path.join(tempfile.gettempdir(), "xiaozixi_test.db")
    os.environ["DATABASE_URL"] = f"sqlite:///{test_db_path}"
    
    # 确保导入 database 在设置环境变量之后
    from database import Base, engine
    # 创建所有测试数据库表
    Base.metadata.create_all(bind=engine)
    
    yield
    
    # 清理：关闭所有连接后删除测试数据库文件
    engine.dispose()
    import gc; gc.collect()
    try:
        if os.path.exists(test_db_path):
            os.remove(test_db_path)
    except PermissionError:
        pass  # Windows 上 SQLite 连接可能未完全释放
    for ext in ["-wal", "-shm"]:
        p = test_db_path + ext
        try:
            if os.path.exists(p):
                os.remove(p)
        except PermissionError:
            pass


@pytest.fixture(scope="session")
def test_client(test_app):
    """测试客户端 fixture"""
    from fastapi.testclient import TestClient
    from main import app
    
    with TestClient(app) as client:
        yield client


@pytest.fixture(autouse=True)
def cleanup_db():
    """每个测试后清理数据（不删表），关闭外键检查避免级联问题"""
    yield
    try:
        from database import Base, engine
        from sqlalchemy import text
        with engine.connect() as conn:
            # SQLite 关闭外键检查，避免删除顺序问题
            conn.execute(text("PRAGMA foreign_keys = OFF"))
            for table in reversed(Base.metadata.sorted_tables):
                try:
                    conn.execute(text(f"DELETE FROM {table.name}"))
                except Exception:
                    pass
            conn.commit()
    except Exception:
        pass


@pytest.fixture
def db_session():
    """数据库会话 fixture"""
    from database import SessionLocal
    
    db = SessionLocal()
    try:
        yield db
    finally:
        db.rollback()
        db.close()


@pytest.fixture
def test_user(db_session, test_client):
    """创建测试用户并确保可以登录"""
    import models
    from main import hash_password
    
    # 先用 raw SQL 检查用户是否已存在（避免 session 缓存问题）
    from database import engine
    from sqlalchemy import text
    with engine.connect() as conn:
        row = conn.execute(text("SELECT id FROM users WHERE username = 'testuser'")).fetchone()
        if row:
            existing = db_session.query(models.User).filter_by(username="testuser").first()
            if existing:
                return existing
    
    user = models.User(
        username="testuser",
        password=hash_password("Test1234!"),
        role="student"
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def test_subject(db_session):
    """创建测试科目"""
    import models
    
    existing = db_session.query(models.Subject).filter_by(name="测试数学", stage="primary").first()
    if existing:
        return existing
    
    subject = models.Subject(
        name="测试数学",
        stage="primary"
    )
    db_session.add(subject)
    db_session.commit()
    db_session.refresh(subject)
    return subject


@pytest.fixture
def admin_user(db_session, test_client):
    """创建管理员用户"""
    import models
    from main import hash_password
    
    # 用 raw SQL 检查避免缓存问题
    from database import engine
    from sqlalchemy import text
    with engine.connect() as conn:
        row = conn.execute(text("SELECT id FROM users WHERE username = 'testadmin'")).fetchone()
        if row:
            existing = db_session.query(models.User).filter_by(username="testadmin").first()
            if existing:
                return existing
    
    user = models.User(
        username="testadmin",
        password=hash_password("Admin123!"),
        role="admin"
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def auth_headers(test_client, test_user):
    """获取测试用户的认证头"""
    response = test_client.post("/users/login", json={
        "username": "testuser",
        "password": "Test1234!"
    })
    if response.status_code == 200:
        data = response.json()
        token = data.get("token") or data.get("access_token", "")
        return {"Authorization": f"Bearer {token}"}
    return {}


@pytest.fixture
def admin_headers(test_client, admin_user):
    """获取管理员的认证头"""
    response = test_client.post("/users/login", json={
        "username": "testadmin",
        "password": "Admin123!"
    })
    if response.status_code == 200:
        data = response.json()
        token = data.get("token") or data.get("access_token", "")
        return {"Authorization": f"Bearer {token}"}
    return {}
