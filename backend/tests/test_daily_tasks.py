"""
每日任务 API 测试
路径前缀: /daily-tasks
"""
import pytest


class TestDailyTasksToday:
    """今日任务相关测试"""

    def test_get_today_unauthorized(self, test_client):
        """未登录获取今日任务应返回401或403"""
        resp = test_client.get("/daily-tasks/today")
        assert resp.status_code in [401, 403]

    def test_get_today_authorized(self, test_client, auth_headers):
        """已登录获取今日任务应返回200"""
        resp = test_client.get("/daily-tasks/today", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        # 返回结构应包含任务列表
        assert isinstance(data, (list, dict))

    def test_get_progress_unauthorized(self, test_client):
        """未登录获取任务进度应返回401或403"""
        resp = test_client.get("/daily-tasks/progress")
        assert resp.status_code in [401, 403]

    def test_get_progress_authorized(self, test_client, auth_headers):
        """已登录获取任务进度应返回200"""
        resp = test_client.get("/daily-tasks/progress", headers=auth_headers)
        assert resp.status_code == 200
