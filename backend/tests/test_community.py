"""
社区交流 API 测试
路径前缀: /community
"""
import pytest


class TestCommunityPosts:
    """社区帖子相关测试"""

    def test_get_posts_unauthorized(self, test_client):
        """未登录获取帖子列表应返回401或403"""
        resp = test_client.get("/community/posts")
        assert resp.status_code in [401, 403]

    def test_get_posts_authorized(self, test_client, auth_headers):
        """已登录获取帖子列表应返回200或空列表"""
        resp = test_client.get("/community/posts", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        if isinstance(data, list):
            assert isinstance(data, list)
        else:
            assert isinstance(data, dict)

    def test_get_posts_with_pagination(self, test_client, auth_headers):
        """分页参数应正常工作"""
        resp = test_client.get("/community/posts?page=1&page_size=10", headers=auth_headers)
        assert resp.status_code == 200

    def test_get_nonexistent_post(self, test_client, auth_headers):
        """访问不存在的帖子应返回404"""
        resp = test_client.get("/community/posts/99999", headers=auth_headers)
        assert resp.status_code == 404
