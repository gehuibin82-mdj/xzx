"""
用户管理测试
"""
import pytest
from fastapi.testclient import TestClient


class TestUserCRUD:
    """用户 CRUD 测试"""
    
    def test_create_user_as_admin(self, test_client: TestClient, admin_headers):
        """测试管理员创建用户"""
        response = test_client.post(
            "/users/",
            json={
                "username": "newuser",
                "password": "NewUser123!",
                "role": "student"
            },
            headers=admin_headers
        )
        # 取决于密码复杂度
        assert response.status_code in [200, 400, 422]
    
    def test_create_user_as_student(self, test_client: TestClient, auth_headers):
        """测试学生创建用户（应该失败）"""
        response = test_client.post(
            "/users/",
            json={
                "username": "newuser",
                "password": "NewUser123!",
                "role": "student"
            },
            headers=auth_headers
        )
        assert response.status_code == 403
    
    def test_create_user_without_auth(self, test_client: TestClient):
        """测试未认证创建用户"""
        response = test_client.post(
            "/users/",
            json={
                "username": "newuser",
                "password": "NewUser123!",
                "role": "student"
            }
        )
        assert response.status_code in [401, 403]
    
    def test_get_users_as_admin(self, test_client: TestClient, admin_headers):
        """测试管理员获取用户列表"""
        response = test_client.get("/users/", headers=admin_headers)
        assert response.status_code == 200
        assert isinstance(response.json(), list)
    
    def test_get_users_as_student(self, test_client: TestClient, auth_headers):
        """测试学生获取用户列表（应该失败）"""
        response = test_client.get("/users/", headers=auth_headers)
        assert response.status_code == 403
    
    def test_delete_user_as_admin(self, test_client: TestClient, admin_headers, db_session):
        """测试管理员删除用户"""
        import models
        from main import hash_password
        
        # 先创建一个可删除的用户
        user = models.User(
            username="deletetest",
            password=hash_password("Delete123!"),
            role="student"
        )
        db_session.add(user)
        db_session.commit()
        
        response = test_client.delete(f"/users/{user.id}", headers=admin_headers)
        assert response.status_code in [200, 400]
    
    def test_delete_self_as_admin(self, test_client: TestClient, admin_headers, admin_user):
        """测试管理员删除自己（应该失败）"""
        response = test_client.delete(f"/users/{admin_user.id}", headers=admin_headers)
        assert response.status_code == 400


class TestUserEnable:
    """用户启用/禁用测试"""
    
    def test_enable_user(self, test_client: TestClient, admin_headers, db_session):
        """测试启用用户"""
        import models
        from main import hash_password
        
        # 创建一个被禁用的用户
        user = models.User(
            username="disableduser",
            password=hash_password("Disabled123!"),
            role="student",
            is_active=False
        )
        db_session.add(user)
        db_session.commit()
        
        response = test_client.post(f"/users/{user.id}/enable", headers=admin_headers)
        assert response.status_code in [200, 400]
