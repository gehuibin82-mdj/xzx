"""
学习助手 API 测试
路径前缀: /learning-assistant
"""
import pytest


class TestLearningSuggestions:
    """学习建议测试"""

    def test_get_suggestions_unauthorized(self, test_client):
        """未登录获取学习建议应返回401或403"""
        resp = test_client.get("/learning-assistant/suggestions")
        assert resp.status_code in [401, 403]

    def test_get_suggestions_authorized(self, test_client, auth_headers):
        """已登录获取学习建议应返回200"""
        resp = test_client.get("/learning-assistant/suggestions", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, (list, dict))

    def test_dismiss_suggestion_unauthorized(self, test_client):
        """未登录忽略建议应返回401或403"""
        resp = test_client.post("/learning-assistant/suggestions/dismiss", json={"suggestion_id": 1})
        assert resp.status_code in [401, 403]
