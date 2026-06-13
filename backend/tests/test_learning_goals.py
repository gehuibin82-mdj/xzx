"""
学习目标 API 测试
路径前缀: /learning-goals
"""
import pytest


class TestLearningGoalsCurrent:
    """当前学习目标测试"""

    def test_get_current_goals_unauthorized(self, test_client):
        """未登录获取当前目标应返回401或403"""
        resp = test_client.get("/learning-goals/current")
        assert resp.status_code in [401, 403]

    def test_get_current_goals_authorized(self, test_client, auth_headers):
        """已登录获取当前目标应返回200"""
        resp = test_client.get("/learning-goals/current", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, (list, dict))


class TestLearningGoalsProgress:
    """学习目标进度测试"""

    def test_get_progress_unauthorized(self, test_client):
        """未登录获取目标进度应返回401或403"""
        resp = test_client.get("/learning-goals/progress")
        assert resp.status_code in [401, 403]

    def test_get_progress_authorized(self, test_client, auth_headers):
        """已登录获取目标进度应返回200"""
        resp = test_client.get("/learning-goals/progress", headers=auth_headers)
        assert resp.status_code == 200
