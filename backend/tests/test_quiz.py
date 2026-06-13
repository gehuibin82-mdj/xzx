"""
题库练习 API 测试
路径前缀：/quiz
"""
import pytest
from fastapi.testclient import TestClient


class TestQuizStats:
    """答题统计测试"""

    def test_stats_with_auth(self, test_client: TestClient, auth_headers):
        """认证用户获取答题统计"""
        response = test_client.get("/quiz/stats", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        # 新用户无答题记录，应返回空统计
        assert "total_questions" in data
        assert "accuracy" in data

    def test_stats_without_auth(self, test_client: TestClient):
        """未认证用户获取答题统计，应返回401或403"""
        response = test_client.get("/quiz/stats")
        assert response.status_code in [401, 403]

    def test_stats_with_subject_filter(self, test_client: TestClient, auth_headers):
        """按科目筛选答题统计"""
        response = test_client.get("/quiz/stats?subject_id=1", headers=auth_headers)
        assert response.status_code == 200


class TestQuizHistory:
    """练习历史测试"""

    def test_history_with_auth(self, test_client: TestClient, auth_headers):
        """认证用户获取练习历史"""
        response = test_client.get("/quiz/history", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert "total" in data
        assert "items" in data

    def test_history_without_auth(self, test_client: TestClient):
        """未认证用户获取练习历史，应返回401或403"""
        response = test_client.get("/quiz/history")
        assert response.status_code in [401, 403]

    def test_history_pagination(self, test_client: TestClient, auth_headers):
        """练习历史分页参数"""
        response = test_client.get(
            "/quiz/history?page=1&page_size=5", headers=auth_headers
        )
        assert response.status_code == 200
