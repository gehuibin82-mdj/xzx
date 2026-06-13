"""
管理数据看板 API 测试
路径前缀：/admin/stats
"""
import pytest
from fastapi.testclient import TestClient


class TestAdminStatsOverview:
    """管理看板概览测试"""

    def test_overview_with_admin(self, test_client: TestClient, admin_headers):
        """管理员获取看板概览"""
        response = test_client.get("/admin/stats/overview", headers=admin_headers)
        assert response.status_code == 200
        data = response.json()
        # 应返回概览统计数据
        assert isinstance(data, dict) or isinstance(data, list)

    def test_overview_with_student(self, test_client: TestClient, auth_headers):
        """普通学生访问管理看板，应返回403"""
        response = test_client.get("/admin/stats/overview", headers=auth_headers)
        assert response.status_code == 403

    def test_overview_without_auth(self, test_client: TestClient):
        """未认证用户访问管理看板，应返回401或403"""
        response = test_client.get("/admin/stats/overview")
        assert response.status_code in [401, 403]


class TestAdminStatsActivity:
    """管理看板活动趋势测试"""

    def test_activity_trend_with_admin(self, test_client: TestClient, admin_headers):
        """管理员获取活动趋势"""
        response = test_client.get("/admin/stats/activity-trend", headers=admin_headers)
        assert response.status_code == 200

    def test_activity_trend_without_auth(self, test_client: TestClient):
        """未认证用户获取活动趋势，应返回401或403"""
        response = test_client.get("/admin/stats/activity-trend")
        assert response.status_code in [401, 403]
