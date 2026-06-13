"""
审计日志 API 测试
路径前缀: /audit
"""
import pytest


class TestAuditLogs:
    """审计日志测试"""

    def test_get_logs_unauthorized(self, test_client):
        """未登录获取审计日志应返回401或403"""
        resp = test_client.get("/audit/logs")
        assert resp.status_code in [401, 403]

    def test_get_logs_as_student_forbidden(self, test_client, auth_headers):
        """学生角色获取审计日志应返回403"""
        resp = test_client.get("/audit/logs", headers=auth_headers)
        assert resp.status_code == 403

    def test_get_logs_as_admin(self, test_client, admin_headers):
        """管理员获取审计日志应返回200"""
        resp = test_client.get("/audit/logs", headers=admin_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, (list, dict))
