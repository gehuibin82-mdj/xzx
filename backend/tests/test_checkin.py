"""
每日打卡相关测试
"""
import pytest
from fastapi.testclient import TestClient


class TestCheckin:
    """每日打卡 API 测试"""

    def test_checkin_success(self, test_client: TestClient, auth_headers):
        """测试今日打卡"""
        response = test_client.post(
            "/checkin/",
            json={},
            headers=auth_headers
        )
        # 成功返回200或201
        assert response.status_code in [200, 201]
        data = response.json()
        assert "message" in data
        assert "streak" in data

    def test_checkin_duplicate(self, test_client: TestClient, auth_headers):
        """测试重复打卡（同一天打两次）"""
        # 先打一次
        test_client.post("/checkin/", json={}, headers=auth_headers)
        # 第二次应返回400
        response = test_client.post(
            "/checkin/",
            json={},
            headers=auth_headers
        )
        assert response.status_code == 400

    def test_checkin_unauthorized(self, test_client: TestClient):
        """测试未授权打卡"""
        response = test_client.post("/checkin/", json={})
        assert response.status_code in [401, 403]

    def test_get_calendar(self, test_client: TestClient, auth_headers):
        """测试获取打卡日历"""
        response = test_client.get(
            "/checkin/calendar",
            headers=auth_headers
        )
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, (dict, list))

    def test_get_streak(self, test_client: TestClient, auth_headers):
        """测试获取连续打卡天数"""
        response = test_client.get(
            "/checkin/streak",
            headers=auth_headers
        )
        assert response.status_code == 200
        data = response.json()
        assert "streak" in data or isinstance(data, dict)
