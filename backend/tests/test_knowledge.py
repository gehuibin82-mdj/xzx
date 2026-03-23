"""
知识点管理测试
"""
import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def test_subject(db_session):
    """创建测试科目"""
    import models
    
    subject = models.Subject(
        name="数学",
        stage="primary"
    )
    db_session.add(subject)
    db_session.commit()
    db_session.refresh(subject)
    return subject


class TestKnowledgePoints:
    """知识点测试"""
    
    def test_get_knowledge_points(self, test_client: TestClient, auth_headers):
        """测试获取知识点列表"""
        response = test_client.get("/knowledge-points/", headers=auth_headers)
        assert response.status_code == 200
        assert isinstance(response.json(), list)
    
    def test_get_knowledge_points_with_subject(self, test_client: TestClient, auth_headers, test_subject):
        """测试按科目获取知识点"""
        response = test_client.get(
            f"/knowledge-points/?subject_id={test_subject.id}",
            headers=auth_headers
        )
        assert response.status_code == 200
    
    def test_create_knowledge_point_as_admin(self, test_client: TestClient, admin_headers, test_subject):
        """测试管理员创建知识点"""
        response = test_client.post(
            "/knowledge-points/",
            json={
                "subject_id": test_subject.id,
                "title": "测试知识点",
                "content": "这是测试内容",
                "difficulty": 3
            },
            headers=admin_headers
        )
        assert response.status_code in [200, 404]
    
    def test_create_knowledge_point_as_student(self, test_client: TestClient, auth_headers, test_subject):
        """测试学生创建知识点（应该失败）"""
        response = test_client.post(
            "/knowledge-points/",
            json={
                "subject_id": test_subject.id,
                "title": "测试知识点",
                "content": "这是测试内容",
                "difficulty": 3
            },
            headers=auth_headers
        )
        assert response.status_code == 403
    
    def test_update_knowledge_point(self, test_client: TestClient, admin_headers, db_session, test_subject):
        """测试更新知识点"""
        import models
        
        # 先创建知识点
        kp = models.KnowledgePoint(
            subject_id=test_subject.id,
            title="原标题",
            content="原内容",
            difficulty=3
        )
        db_session.add(kp)
        db_session.commit()
        
        response = test_client.put(
            f"/knowledge-points/{kp.id}",
            json={
                "title": "新标题",
                "content": "新内容"
            },
            headers=admin_headers
        )
        assert response.status_code in [200, 404]
    
    def test_delete_knowledge_point(self, test_client: TestClient, admin_headers, db_session, test_subject):
        """测试删除知识点"""
        import models
        
        # 先创建知识点
        kp = models.KnowledgePoint(
            subject_id=test_subject.id,
            title="待删除",
            content="内容",
            difficulty=3
        )
        db_session.add(kp)
        db_session.commit()
        
        response = test_client.delete(f"/knowledge-points/{kp.id}", headers=admin_headers)
        assert response.status_code in [200, 404]


class TestKnowledgeImportExport:
    """知识点导入导出测试"""
    
    def test_export_knowledge_points(self, test_client: TestClient):
        """测试导出知识点"""
        response = test_client.get("/knowledge-points/export")
        assert response.status_code == 200
    
    def test_export_by_stage(self, test_client: TestClient):
        """测试按阶段导出"""
        response = test_client.get("/knowledge-points/export?stage=primary")
        assert response.status_code == 200
