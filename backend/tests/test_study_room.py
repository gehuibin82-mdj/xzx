"""
自习室计时 API 测试
路径前缀：/study-room
"""
import pytest
from fastapi.testclient import TestClient


class TestStudyRoomStart:
    """开始自习测试"""

    def test_start_with_auth(self, test_client: TestClient, auth_headers):
        """认证用户开始自习"""
        response = test_client.post(
            "/study-room/start",
            json={"session_type": "free"},
            headers=auth_headers
        )
        assert response.status_code == 200
        data = response.json()
        assert "session_id" in data

    def test_start_without_auth(self, test_client: TestClient):
        """未认证用户开始自习，应返回401或403"""
        response = test_client.post(
            "/study-room/start",
            json={"session_type": "free"}
        )
        assert response.status_code in [401, 403]


class TestStudyRoomToday:
    """今日学习概览测试"""

    def test_today_with_auth(self, test_client: TestClient, auth_headers):
        """认证用户获取今日学习概览"""
        response = test_client.get("/study-room/today", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert "duration_seconds" in data
        assert "sessions" in data
        assert "checked_in" in data

    def test_today_without_auth(self, test_client: TestClient):
        """未认证用户获取今日学习概览，应返回401或403"""
        response = test_client.get("/study-room/today")
        assert response.status_code in [401, 403]
