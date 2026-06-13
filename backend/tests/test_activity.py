"""
用户活动打卡 API 测试
路径前缀：/activities
"""
import pytest
from fastapi.testclient import TestClient


class TestActivityRecord:
    """活动记录测试"""

    def test_record_with_auth(self, test_client: TestClient, auth_headers):
        """认证用户记录学习活动"""
        response = test_client.post(
            "/activities/record?activity_type=login",
            headers=auth_headers
        )
        assert response.status_code == 200
        data = response.json()
        assert "recorded" in data

    def test_record_without_auth(self, test_client: TestClient):
        """未认证用户记录活动，应返回401或403"""
        response = test_client.post(
            "/activities/record?activity_type=login"
        )
        assert response.status_code in [401, 403]


class TestActivityStreak:
    """连续打卡测试"""

    def test_streak_with_auth(self, test_client: TestClient, auth_headers):
        """认证用户获取连续打卡信息"""
        response = test_client.get("/activities/streak", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert "current_streak" in data
        assert "longest_streak" in data
        assert "today_checkedin" in data

    def test_streak_without_auth(self, test_client: TestClient):
        """未认证用户获取打卡信息，应返回401或403"""
        response = test_client.get("/activities/streak")
        assert response.status_code in [401, 403]
