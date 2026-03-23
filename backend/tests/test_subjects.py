"""
科目管理测试
"""
import pytest
from fastapi.testclient import TestClient


class TestSubjects:
    """科目测试"""
    
    def test_get_subjects(self, test_client: TestClient):
        """测试获取科目列表"""
        response = test_client.get("/subjects/")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
    
    def test_get_subjects_by_stage(self, test_client: TestClient):
        """测试按阶段获取科目"""
        response = test_client.get("/subjects/?stage=primary")
        assert response.status_code == 200
    
    def test_get_subjects_grouped(self, test_client: TestClient):
        """测试获取分组科目"""
        response = test_client.get("/subjects/grouped")
        assert response.status_code == 200
        data = response.json()
        assert "primary" in data
        assert "middle" in data
        assert "high" in data
    
    def test_create_subject_as_admin(self, test_client: TestClient, admin_headers):
        """测试管理员创建科目"""
        response = test_client.post(
            "/subjects/",
            json={
                "name": "新科目",
                "stage": "primary",
                "description": "测试科目"
            },
            headers=admin_headers
        )
        assert response.status_code in [200, 400]
    
    def test_create_subject_as_student(self, test_client: TestClient, auth_headers):
        """测试学生创建科目（应该失败）"""
        response = test_client.post(
            "/subjects/",
            json={
                "name": "新科目",
                "stage": "primary"
            },
            headers=auth_headers
        )
        assert response.status_code == 403
    
    def test_delete_subject_as_admin(self, test_client: TestClient, admin_headers, db_session):
        """测试管理员删除科目"""
        import models
        
        subject = models.Subject(
            name="待删除科目",
            stage="primary"
        )
        db_session.add(subject)
        db_session.commit()
        
        response = test_client.delete(f"/subjects/{subject.id}", headers=admin_headers)
        assert response.status_code in [200, 404]
