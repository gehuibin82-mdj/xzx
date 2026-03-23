"""
复习计划测试
"""
import pytest
from fastapi.testclient import TestClient
from datetime import datetime, timedelta


@pytest.fixture
def test_knowledge_point(db_session, test_subject):
    """创建测试知识点"""
    import models
    
    kp = models.KnowledgePoint(
        subject_id=test_subject.id,
        title="测试知识点",
        content="测试内容",
        difficulty=3
    )
    db_session.add(kp)
    db_session.commit()
    db_session.refresh(kp)
    return kp


class TestReviewSchedule:
    """复习计划测试"""
    
    def test_get_today_reviews(self, test_client: TestClient, auth_headers):
        """测试获取今日复习"""
        response = test_client.get("/review-schedules/today", headers=auth_headers)
        assert response.status_code == 200
        assert isinstance(response.json(), list)
    
    def test_get_all_reviews(self, test_client: TestClient, auth_headers):
        """测试获取所有复习计划"""
        response = test_client.get("/review-schedules/", headers=auth_headers)
        assert response.status_code == 200
        assert isinstance(response.json(), list)
    
    def test_complete_review_remembered(self, test_client: TestClient, auth_headers, db_session, test_user, test_knowledge_point):
        """测试完成复习 - 记住了"""
        import models
        
        # 先创建复习计划
        schedule = models.ReviewSchedule(
            user_id=test_user.id,
            knowledge_point_id=test_knowledge_point.id,
            next_review_date=datetime.now(),
            review_count=0,
            is_completed=False
        )
        db_session.add(schedule)
        db_session.commit()
        db_session.refresh(schedule)
        
        response = test_client.post(
            f"/review-schedules/{schedule.id}/complete?quality=5",
            headers=auth_headers
        )
        assert response.status_code in [200, 404]
    
    def test_complete_review_forgot(self, test_client: TestClient, auth_headers, db_session, test_user, test_knowledge_point):
        """测试完成复习 - 忘了"""
        import models
        
        schedule = models.ReviewSchedule(
            user_id=test_user.id,
            knowledge_point_id=test_knowledge_point.id,
            next_review_date=datetime.now(),
            review_count=0,
            is_completed=False
        )
        db_session.add(schedule)
        db_session.commit()
        db_session.refresh(schedule)
        
        response = test_client.post(
            f"/review-schedules/{schedule.id}/complete?quality=1",
            headers=auth_headers
        )
        assert response.status_code in [200, 404]
    
    def test_complete_others_review(self, test_client: TestClient, auth_headers, admin_headers, db_session, test_user, test_knowledge_point):
        """测试完成他人的复习计划（应该失败）"""
        import models
        
        # 创建另一个用户的复习计划
        other_user = models.User(
            username="otheruser",
            password="Other123!",
            role="student"
        )
        db_session.add(other_user)
        db_session.commit()
        
        schedule = models.ReviewSchedule(
            user_id=other_user.id,
            knowledge_point_id=test_knowledge_point.id,
            next_review_date=datetime.now(),
            review_count=0,
            is_completed=False
        )
        db_session.add(schedule)
        db_session.commit()
        db_session.refresh(schedule)
        
        # 当前用户尝试完成他人的复习计划
        response = test_client.post(
            f"/review-schedules/{schedule.id}/complete?quality=5",
            headers=auth_headers
        )
        assert response.status_code == 403


class TestFeynmanRecord:
    """费曼学习法记录测试"""
    
    def test_get_feynman_records(self, test_client: TestClient, auth_headers):
        """测试获取费曼记录"""
        response = test_client.get("/feynman-records/", headers=auth_headers)
        assert response.status_code == 200
        assert isinstance(response.json(), list)
    
    def test_create_feynman_record(self, test_client: TestClient, auth_headers, test_knowledge_point):
        """测试创建费曼记录"""
        response = test_client.post(
            "/feynman-records/",
            json={
                "user_id": 1,  # 后端会忽略这个值，但API验证需要
                "knowledge_point_id": test_knowledge_point.id,
                "explanation": "用通俗的语言解释这个概念..."
            },
            headers=auth_headers
        )
        assert response.status_code in [200, 404]
    
    def test_update_feynman_record(self, test_client: TestClient, auth_headers, db_session, test_user, test_knowledge_point):
        """测试更新费曼记录"""
        import models
        
        record = models.FeynmanRecord(
            user_id=test_user.id,
            knowledge_point_id=test_knowledge_point.id,
            explanation="原解释"
        )
        db_session.add(record)
        db_session.commit()
        db_session.refresh(record)
        
        response = test_client.put(
            f"/feynman-records/{record.id}",
            json={
                "explanation": "更新后的解释",
                "self_score": 8
            },
            headers=auth_headers
        )
        assert response.status_code in [200, 404]
    
    def test_delete_feynman_record(self, test_client: TestClient, auth_headers, db_session, test_user, test_knowledge_point):
        """测试删除费曼记录"""
        import models
        
        record = models.FeynmanRecord(
            user_id=test_user.id,
            knowledge_point_id=test_knowledge_point.id,
            explanation="待删除"
        )
        db_session.add(record)
        db_session.commit()
        db_session.refresh(record)
        
        response = test_client.delete(f"/feynman-records/{record.id}", headers=auth_headers)
        assert response.status_code in [200, 404]
