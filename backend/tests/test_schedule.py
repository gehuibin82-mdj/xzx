"""
课程表相关测试
"""
import pytest
from fastapi.testclient import TestClient


class TestSchedule:
    """课程表 API 测试"""

    def test_get_schedules_success(self, test_client: TestClient, auth_headers):
        """测试获取课程表列表"""
        response = test_client.get("/schedule/", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

    def test_get_schedules_unauthorized(self, test_client: TestClient):
        """测试未授权访问课程表"""
        response = test_client.get("/schedule/")
        assert response.status_code in [401, 403]

    def test_create_schedule_success(self, test_client: TestClient, auth_headers):
        """测试新增课程安排"""
        payload = {
            "subject_name": "语文",
            "day_of_week": 1,
            "start_time": "08:00",
            "end_time": "09:00"
        }
        response = test_client.post(
            "/schedule/",
            json=payload,
            headers=auth_headers
        )
        assert response.status_code in [200, 201]
        data = response.json()
        assert "id" in data

    def test_create_schedule_invalid_day(self, test_client: TestClient, auth_headers):
        """测试无效的星期参数（day_of_week 超出 0-6 范围）"""
        payload = {
            "subject_name": "数学",
            "day_of_week": 7,
            "start_time": "10:00",
            "end_time": "11:00"
        }
        response = test_client.post(
            "/schedule/",
            json=payload,
            headers=auth_headers
        )
        # day_of_week 必须为 0-6，否则返回 400
        assert response.status_code == 400

    def test_create_schedule_missing_fields(self, test_client: TestClient, auth_headers):
        """测试缺少必填字段"""
        payload = {
            "subject_name": "英语"
        }
        response = test_client.post(
            "/schedule/",
            json=payload,
            headers=auth_headers
        )
        # 缺少 day_of_week / start_time / end_time，返回 422
        assert response.status_code == 422
