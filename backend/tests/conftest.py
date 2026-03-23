"""
测试配置和公共 fixtures
"""
import pytest
import os
import sys
from pathlib import Path

# 将 backend 目录添加到 Python 路径
backend_dir = Path(__file__).parent.parent
sys.path.insert(0, str(backend_dir))

# 设置测试环境变量
os.environ["TESTING"] = "1"


@pytest.fixture(scope="session")
def test_app():
    """创建测试应用"""
    # 导入前先设置环境变量
    os.environ["DATABASE_URL"] = "sqlite:///./test.db"
    
    from database import Base, engine
    # 创建测试数据库表
    Base.metadata.create_all(bind=engine)
    
    yield
    
    # 清理
    Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="session")
def test_client(test_app):
    """测试客户端 fixture"""
    from fastapi.testclient import TestClient
    from main import app
    
    with TestClient(app) as client:
        yield client


@pytest.fixture(autouse=True)
def cleanup_db():
    """每个测试后清理数据库"""
    yield
    # 测试后清理
    from database import Base, engine
    from sqlalchemy import text
    with engine.connect() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(text(f"DELETE FROM {table.name}"))
        conn.commit()


@pytest.fixture
def db_session():
    """数据库会话 fixture"""
    from database import SessionLocal
    
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def test_user(db_session):
    """创建测试用户"""
    import models
    from main import hash_password
    
    # 检查用户是否已存在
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
    
    # 检查科目是否已存在
    existing = db_session.query(models.Subject).filter_by(name="数学", stage="primary").first()
    if existing:
        return existing
    
    subject = models.Subject(
        name="数学",
        stage="primary"
    )
    db_session.add(subject)
    db_session.commit()
    db_session.refresh(subject)
    return subject


@pytest.fixture
def admin_user(db_session):
    """创建管理员用户"""
    import models
    from main import hash_password
    
    # 检查用户是否已存在
    existing = db_session.query(models.User).filter_by(username="admin").first()
    if existing:
        return existing
    
    user = models.User(
        username="admin",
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
        token = response.json()["token"]
        return {"Authorization": f"Bearer {token}"}
    return {}


@pytest.fixture
def admin_headers(test_client, admin_user):
    """获取管理员的认证头"""
    response = test_client.post("/users/login", json={
        "username": "admin",
        "password": "Admin123!"
    })
    if response.status_code == 200:
        token = response.json()["token"]
        return {"Authorization": f"Bearer {token}"}
    return {}
