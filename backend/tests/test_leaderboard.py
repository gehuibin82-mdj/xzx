"""
排行榜相关测试
"""
import pytest
from fastapi.testclient import TestClient


class TestLeaderboard:
    """排行榜 API 测试"""

    def test_daily_leaderboard_success(self, test_client: TestClient, auth_headers):
        """测试今日学习时长排行榜"""
        response = test_client.get("/leaderboard/daily", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        # 每项应包含 rank、user_id、username、value、is_self 字段
        if data:
            item = data[0]
            assert "rank" in item
            assert "username" in item
            assert "value" in item

    def test_points_leaderboard_success(self, test_client: TestClient, auth_headers):
        """测试累计积分排行榜"""
        response = test_client.get("/leaderboard/points", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

    def test_checkin_leaderboard_success(self, test_client: TestClient, auth_headers):
        """测试连续打卡排行榜"""
        response = test_client.get("/leaderboard/checkin", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

    def test_daily_leaderboard_unauthorized(self, test_client: TestClient):
        """测试未授权访问排行榜"""
        response = test_client.get("/leaderboard/daily")
        assert response.status_code in [401, 403]

    def test_leaderboard_with_limit(self, test_client: TestClient, auth_headers):
        """测试带 limit 参数的排行榜"""
        response = test_client.get(
            "/leaderboard/daily",
            params={"limit": 5},
            headers=auth_headers
        )
        assert response.status_code == 200
