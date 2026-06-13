"""
智能推荐相关测试
"""
import pytest
from fastapi.testclient import TestClient


class TestRecommendations:
    """智能推荐 API 测试"""

    def test_get_recommendations_success(self, test_client: TestClient, auth_headers, test_user):
        """测试获取个性化推荐"""
        response = test_client.get(
            f"/recommendations/{test_user.id}",
            headers=auth_headers
        )
        assert response.status_code == 200
        data = response.json()
        # API返回 dict: {"recommendations": [], "total": 0, "user_stats": {...}}
        assert isinstance(data, dict)
        assert "recommendations" in data

    def test_get_recommendations_with_limit(self, test_client: TestClient, auth_headers, test_user):
        """测试带 limit 参数的推荐"""
        response = test_client.get(
            f"/recommendations/{test_user.id}",
            params={"limit": 5},
            headers=auth_headers
        )
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, dict)
        assert "recommendations" in data

    def test_get_recommendations_with_subject(self, test_client: TestClient, auth_headers, test_user):
        """测试按科目筛选推荐"""
        response = test_client.get(
            f"/recommendations/{test_user.id}",
            params={"subject_id": 1},
            headers=auth_headers
        )
        assert response.status_code == 200

    def test_get_recommendations_unauthorized(self, test_client: TestClient, test_user):
        """测试未授权访问推荐接口"""
        response = test_client.get(f"/recommendations/{test_user.id}")
        assert response.status_code in [401, 403]

    def test_get_weak_points(self, test_client: TestClient, auth_headers, test_user):
        """测试获取薄弱知识点"""
        response = test_client.get(
            f"/recommendations/{test_user.id}/weak-points",
            headers=auth_headers
        )
        assert response.status_code == 200
