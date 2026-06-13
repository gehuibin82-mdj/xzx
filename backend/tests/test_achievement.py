"""
成就系统相关测试
"""
import pytest
from fastapi.testclient import TestClient


class TestAchievement:
    """成就系统 API 测试"""

    def test_get_achievements_success(self, test_client: TestClient, auth_headers):
        """测试获取成就列表"""
        response = test_client.get("/achievements/", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

    def test_get_achievements_has_builtin(self, test_client: TestClient, auth_headers):
        """测试成就列表包含内置成就"""
        response = test_client.get("/achievements/", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        # 应至少有内置成就（如 FIRST_FEYNMAN 等）
        codes = [item.get("code") for item in data]
        assert "FIRST_FEYNMAN" in codes

    def test_get_achievements_unauthorized(self, test_client: TestClient):
        """测试未授权访问成就列表"""
        response = test_client.get("/achievements/")
        assert response.status_code in [401, 403]

    def test_achievement_check(self, test_client: TestClient, auth_headers):
        """测试成就检测接口"""
        response = test_client.post(
            "/achievements/check",
            headers=auth_headers
        )
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, (list, dict))
