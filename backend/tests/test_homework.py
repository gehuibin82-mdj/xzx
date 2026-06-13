"""
作业系统 API 测试
路由前缀: /homeworks（直接挂载，无额外prefix）
"""
import pytest


class TestHomeworkList:
    """作业列表相关测试"""

    def test_get_homeworks_unauthorized(self, test_client):
        """未登录获取作业列表应返回401或403"""
        resp = test_client.get("/homeworks/")
        assert resp.status_code in [401, 403]

    def test_get_homeworks_authorized(self, test_client, auth_headers):
        """已登录获取作业列表应返回200或空列表"""
        resp = test_client.get("/homeworks/", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        # 支持列表或分页结构
        assert isinstance(data, (list, dict))

    def test_get_homeworks_with_pagination(self, test_client, auth_headers):
        """分页参数应正常工作"""
        resp = test_client.get("/homeworks/?page=1&page_size=5", headers=auth_headers)
        assert resp.status_code == 200


class TestMyHomeworkRecords:
    """我的作业记录测试"""

    def test_get_my_records_unauthorized(self, test_client):
        """未登录获取作业记录应返回401或403"""
        resp = test_client.get("/my-homework-records")
        assert resp.status_code in [401, 403]

    def test_get_my_records_authorized(self, test_client, auth_headers):
        """已登录获取作业记录应返回200"""
        resp = test_client.get("/my-homework-records", headers=auth_headers)
        assert resp.status_code == 200
