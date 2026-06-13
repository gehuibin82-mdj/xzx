"""
学习角色系统 API 测试
路径前缀: /level
"""
import pytest


class TestLevelInfo:
    """等级信息测试"""

    def test_get_level_info_unauthorized(self, test_client):
        """未登录获取等级信息应返回401或403"""
        resp = test_client.get("/level/info")
        assert resp.status_code in [401, 403]

    def test_get_level_info_authorized(self, test_client, auth_headers):
        """已登录获取等级信息应返回200"""
        resp = test_client.get("/level/info", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, dict)


class TestLevelHistory:
    """等级历史测试"""

    def test_get_history_unauthorized(self, test_client):
        """未登录获取等级历史应返回401或403"""
        resp = test_client.get("/level/history")
        assert resp.status_code in [401, 403]

    def test_get_history_authorized(self, test_client, auth_headers):
        """已登录获取等级历史应返回200"""
        resp = test_client.get("/level/history", headers=auth_headers)
        assert resp.status_code == 200


class TestLevelRankings:
    """等级排行测试"""

    def test_get_rankings_unauthorized(self, test_client):
        """未登录获取等级排行应返回401或403"""
        resp = test_client.get("/level/rankings")
        assert resp.status_code in [401, 403]

    def test_get_rankings_authorized(self, test_client, auth_headers):
        """已登录获取等级排行应返回200"""
        resp = test_client.get("/level/rankings", headers=auth_headers)
        assert resp.status_code == 200
