"""
题库管理 API 测试
路径：/questions/（管理端题目CRUD）
注意：question_api.py 路由无 prefix，直接挂在 /questions/ 下
"""
import pytest
from fastapi.testclient import TestClient


class TestQuestionList:
    """题目列表测试"""

    def test_list_with_admin(self, test_client: TestClient, admin_headers):
        """管理员获取题目列表"""
        response = test_client.get("/questions/", headers=admin_headers)
        assert response.status_code == 200

    def test_list_without_auth(self, test_client: TestClient):
        """未认证用户获取题目列表，应返回401或403"""
        response = test_client.get("/questions/")
        assert response.status_code in [401, 403]

    def test_list_with_auth(self, test_client: TestClient, auth_headers):
        """普通学生获取题目列表"""
        response = test_client.get("/questions/", headers=auth_headers)
        # 学生可能无权限（403）或有权限（200）
        assert response.status_code in [200, 403]


class TestQuestionCreate:
    """创建题目测试"""

    def test_create_without_auth(self, test_client: TestClient):
        """未认证用户创建题目，应返回401或403"""
        response = test_client.post("/questions/", json={
            "subject_id": 1,
            "question_text": "测试题目",
            "question_type": "single_choice",
            "options": [
                {"option_key": "A", "option_text": "选项A", "is_correct": True},
                {"option_key": "B", "option_text": "选项B", "is_correct": False}
            ]
        })
        assert response.status_code in [401, 403]
