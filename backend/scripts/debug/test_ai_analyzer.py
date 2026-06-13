"""
测试AI学习分析接口
"""
import asyncio
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

# 测试数据
test_data = {
    "period": "day",
    "stats": {
        "wrong_questions_count": 5,
        "redo_count": 8,
        "feynman_count": 3,
        "ai_judgment_count": 2,
        "mastered_count": 1,
        "total_review_time": 120
    },
    "knowledge_points": [
        {
            "id": 1,
            "title": "一元二次方程",
            "subject_name": "数学",
            "wrong_count": 3,
            "redo_count": 5,
            "feynman_count": 2,
            "mastered": False
        },
        {
            "id": 2,
            "title": "勾股定理",
            "subject_name": "数学",
            "wrong_count": 1,
            "redo_count": 2,
            "feynman_count": 1,
            "mastered": True
        }
    ]
}

def test_ai_analyzer_endpoint():
    """测试AI分析接口"""
    print("测试AI学习分析接口...")
    
    # 注意：这里需要先登录获取token，但为了简单测试，我们只检查接口是否存在
    response = client.post("/ai/analyze-report", json=test_data)
    
    print(f"状态码: {response.status_code}")
    print(f"响应: {response.json()}")
    
    if response.status_code == 200:
        print("✅ 接口测试通过")
        return True
    else:
        print(f"❌ 接口测试失败: {response.status_code}")
        return False

if __name__ == "__main__":
    test_ai_analyzer_endpoint()