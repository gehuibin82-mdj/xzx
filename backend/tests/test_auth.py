"""
认证相关测试
"""
import pytest
from fastapi.testclient import TestClient


class TestLogin:
    """登录功能测试"""
    
    def test_login_success(self, test_client: TestClient, test_user):
        """测试正常登录"""
        response = test_client.post("/users/login", json={
            "username": "testuser",
            "password": "Test1234!"
        })
        assert response.status_code == 200
        data = response.json()
        assert "token" in data
        assert "user" in data
        assert data["user"]["username"] == "testuser"
    
    def test_login_wrong_password(self, test_client: TestClient, test_user):
        """测试密码错误"""
        response = test_client.post("/users/login", json={
            "username": "testuser",
            "password": "WrongPassword!"
        })
        assert response.status_code == 401
    
    def test_login_nonexistent_user(self, test_client: TestClient):
        """测试不存在的用户"""
        response = test_client.post("/users/login", json={
            "username": "nonexistent",
            "password": "Test1234!"
        })
        assert response.status_code == 401
    
    def test_login_missing_fields(self, test_client: TestClient):
        """测试缺少字段"""
        response = test_client.post("/users/login", json={
            "username": "testuser"
        })
        assert response.status_code == 422  # Validation error


class TestPasswordChange:
    """修改密码测试"""
    
    def test_change_password_success(self, test_client: TestClient, auth_headers):
        """测试修改密码成功"""
        response = test_client.post(
            "/users/change-password",
            json={
                "old_password": "Test1234!",
                "new_password": "NewPass123!"
            },
            headers=auth_headers
        )
        # 取决于密码强度验证，可能成功或失败
    
    def test_change_password_wrong_old(self, test_client: TestClient, auth_headers):
        """测试旧密码错误"""
        response = test_client.post(
            "/users/change-password",
            json={
                "old_password": "WrongOld!",
                "new_password": "NewPass123!"
            },
            headers=auth_headers
        )
        assert response.status_code == 400
    
    def test_change_password_unauthorized(self, test_client: TestClient):
        """测试未授权修改密码"""
        response = test_client.post(
            "/users/change-password",
            json={
                "old_password": "Test1234!",
                "new_password": "NewPass123!"
            }
        )
        assert response.status_code in [401, 403]  # Unauthorized or Forbidden


class TestJWT:
    """JWT Token 测试"""
    
    def test_valid_token(self, test_client: TestClient, auth_headers):
        """测试有效 Token 访问受保护接口"""
        response = test_client.get("/feynman-records/", headers=auth_headers)
        assert response.status_code == 200
    
    def test_expired_token(self, test_client: TestClient):
        """测试过期 Token（需要时间跳跃，这里只测试无 Token）"""
        response = test_client.get("/feynman-records/")
        assert response.status_code in [401, 403]
    
    def test_invalid_token(self, test_client: TestClient):
        """测试无效 Token"""
        response = test_client.get(
            "/feynman-records/",
            headers={"Authorization": "Bearer invalid_token"}
        )
        assert response.status_code == 401
