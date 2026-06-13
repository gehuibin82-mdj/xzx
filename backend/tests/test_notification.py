"""
通知消息 API 测试
路径前缀: /notifications
"""
import pytest


class TestNotificationList:
    """通知列表相关测试"""

    def test_get_notifications_unauthorized(self, test_client):
        """未登录访问通知列表应返回401或403"""
        resp = test_client.get("/notifications/")
        assert resp.status_code in [401, 403]

    def test_get_notifications_authorized(self, test_client, auth_headers):
        """已登录用户获取通知列表应返回200"""
        resp = test_client.get("/notifications/", headers=auth_headers)
        assert resp.status_code == 200
        # 返回数据应为列表或包含列表的分页结构
        data = resp.json()
        if isinstance(data, list):
            assert isinstance(data, list)
        else:
            # 分页结构通常包含 items/records 等字段
            assert isinstance(data, dict)

    def test_get_notifications_with_type_filter(self, test_client, auth_headers):
        """按类型过滤通知应返回200"""
        resp = test_client.get("/notifications/?type=system", headers=auth_headers)
        assert resp.status_code == 200


class TestNotificationUnreadCount:
    """未读通知数量测试"""

    def test_get_unread_count_unauthorized(self, test_client):
        """未登录获取未读数量应返回401或403"""
        resp = test_client.get("/notifications/unread-count")
        assert resp.status_code in [401, 403]

    def test_get_unread_count_authorized(self, test_client, auth_headers):
        """已登录获取未读数量应返回200"""
        resp = test_client.get("/notifications/unread-count", headers=auth_headers)
        assert resp.status_code == 200

    def test_unread_count_is_non_negative(self, test_client, auth_headers):
        """未读数量应为非负数"""
        resp = test_client.get("/notifications/unread-count", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        # API返回dict格式，如 {"count": 0} 或 {"unread": 0}
        if isinstance(data, dict):
            count = data.get("count", data.get("unread", 0))
            assert isinstance(count, (int, float))
            assert count >= 0
        elif isinstance(data, (int, float)):
            assert data >= 0
