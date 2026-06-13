"""
学习路径 API 测试
路径前缀: /learning-path
"""
import pytest


class TestLearningPathOverview:
    """学习路径总览测试"""

    def test_get_overview_unauthorized(self, test_client):
        """未登录获取学习路径总览应返回401或403"""
        resp = test_client.get("/learning-path/overview")
        assert resp.status_code in [401, 403]

    def test_get_overview_authorized(self, test_client, auth_headers):
        """已登录获取学习路径总览应返回200"""
        resp = test_client.get("/learning-path/overview", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, (list, dict))


class TestLearningPathSubject:
    """学科学习路径测试"""

    def test_get_subject_path_unauthorized(self, test_client):
        """未登录获取学科路径应返回401或403"""
        resp = test_client.get("/learning-path/subjects/1")
        assert resp.status_code in [401, 403]

    def test_get_subject_path_authorized(self, test_client, auth_headers):
        """已登录获取学科路径应返回200"""
        resp = test_client.get("/learning-path/subjects/1", headers=auth_headers)
        # 可能返回200（有数据）或404（科目不存在）
        assert resp.status_code in [200, 404]

    def test_get_unlock_status_unauthorized(self, test_client):
        """未登录获取解锁状态应返回401或403"""
        resp = test_client.get("/learning-path/check-unlock/1")
        assert resp.status_code in [401, 403]

    def test_get_unlock_status_authorized(self, test_client, auth_headers):
        """已登录获取解锁状态应返回200"""
        resp = test_client.get("/learning-path/check-unlock/1", headers=auth_headers)
        # 可能返回200或404
        assert resp.status_code in [200, 404]
