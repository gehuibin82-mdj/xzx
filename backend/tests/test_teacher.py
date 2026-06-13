"""
教师端 API 测试
路径前缀: /teacher
注意: teacher 路由使用 require_teacher 依赖，普通学生用户会被拒绝(403)
"""
import pytest


class TestTeacherClasses:
    """班级管理相关测试"""

    def test_get_classes_unauthorized(self, test_client):
        """未登录访问班级列表应返回401或403"""
        resp = test_client.get("/teacher/classes")
        assert resp.status_code in [401, 403]

    def test_get_classes_student_forbidden(self, test_client, auth_headers):
        """学生角色访问班级列表应返回403"""
        resp = test_client.get("/teacher/classes", headers=auth_headers)
        assert resp.status_code == 403

    def test_create_class_invalid_params(self, test_client, admin_headers):
        """缺少必填参数创建班级应返回403（教师权限不足）或422"""
        resp = test_client.post("/teacher/classes", json={}, headers=admin_headers)
        assert resp.status_code in [403, 422]
