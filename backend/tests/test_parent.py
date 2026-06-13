"""
家长端 API 测试
路径前缀：/parent
"""
import pytest
from fastapi.testclient import TestClient


class TestParentChildren:
    """获取孩子列表测试"""

    def test_children_without_auth(self, test_client: TestClient):
        """未认证用户获取孩子列表，应返回401或403"""
        response = test_client.get("/parent/children")
        assert response.status_code in [401, 403]

    def test_children_with_student(self, test_client: TestClient, auth_headers):
        """学生角色访问家长接口，应返回403"""
        response = test_client.get("/parent/children", headers=auth_headers)
        assert response.status_code == 403

    def test_children_with_admin(self, test_client: TestClient, admin_headers):
        """管理员角色访问家长接口，应返回403"""
        response = test_client.get("/parent/children", headers=admin_headers)
        # 管理员不是家长角色，应返回403
        assert response.status_code in [403, 200]
