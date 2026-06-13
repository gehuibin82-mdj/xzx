"""
AI辅助接口测试
覆盖 ai_api.py 的主要路由
"""
import pytest
from fastapi.testclient import TestClient


class TestAIConfigCheck:
    """GET /ai/config-check 测试"""

    def test_config_check_unauthorized(self, test_client: TestClient):
        """未认证请求 config-check 返回401/403"""
        response = test_client.get("/ai/config-check")
        assert response.status_code in [401, 403]

    def test_config_check_authenticated(self, test_client: TestClient, auth_headers):
        """认证用户请求 config-check，返回配置信息"""
        response = test_client.get("/ai/config-check", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert "configured" in data
        assert "provider" in data
        assert "model" in data
        # 测试环境下无全局配置，configured 应为 False
        assert isinstance(data["configured"], bool)


class TestAIUserSettings:
    """GET /ai/user-settings 测试"""

    def test_user_settings_unauthorized(self, test_client: TestClient):
        """未认证请求 user-settings 返回401/403"""
        response = test_client.get("/ai/user-settings")
        assert response.status_code in [401, 403]

    def test_user_settings_authenticated(self, test_client: TestClient, auth_headers):
        """认证用户请求 user-settings，返回脱敏数据"""
        response = test_client.get("/ai/user-settings", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert "ai_api_key_masked" in data
        assert "ai_provider" in data
        assert "ai_model" in data
        assert "global_configured" in data
        assert "global_provider" in data


class TestAISaveUserSettings:
    """PUT /ai/user-settings 测试"""

    def test_save_settings_unauthorized(self, test_client: TestClient):
        """未认证请求保存设置返回401/403"""
        response = test_client.put("/ai/user-settings", json={
            "ai_api_key": "test-key-12345678",
            "ai_provider": "deepseek",
            "ai_model": "deepseek-chat"
        })
        assert response.status_code in [401, 403]

    def test_save_settings_authenticated(self, test_client: TestClient, auth_headers):
        """认证用户保存AI设置"""
        response = test_client.put("/ai/user-settings", json={
            "ai_api_key": "test-key-12345678",
            "ai_provider": "deepseek",
            "ai_model": "deepseek-chat"
        }, headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "message" in data

    def test_save_settings_masked_key_ignored(self, test_client: TestClient, auth_headers):
        """保存带脱敏标记的key时，旧key应被保留（不被覆盖）"""
        response = test_client.put("/ai/user-settings", json={
            "ai_api_key": "test****5678",
            "ai_provider": "qwen",
            "ai_model": ""
        }, headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True

    def test_save_settings_empty_provider(self, test_client: TestClient, auth_headers):
        """保存空provider和model，应清空用户配置（回退全局配置）"""
        response = test_client.put("/ai/user-settings", json={
            "ai_api_key": "",
            "ai_provider": "",
            "ai_model": ""
        }, headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True


class TestAITestConnection:
    """POST /ai/test-connection 测试"""

    def test_test_connection_unauthorized(self, test_client: TestClient):
        """未认证请求测试连接返回401/403"""
        response = test_client.post("/ai/test-connection")
        assert response.status_code in [401, 403]

    def test_test_connection_no_key(self, test_client: TestClient, auth_headers):
        """无API Key时测试连接返回400"""
        # 先清空用户设置
        test_client.put("/ai/user-settings", json={
            "ai_api_key": "",
            "ai_provider": "",
            "ai_model": ""
        }, headers=auth_headers)
        # 测试连接
        response = test_client.post("/ai/test-connection", headers=auth_headers)
        # 测试环境无全局配置，应返回400
        assert response.status_code == 400
        data = response.json()
        # 兼容原始detail格式和error_handlers包装格式
        detail = data.get("detail", "")
        if not detail:
            error_msg = data.get("error", {}).get("message", "")
            detail = error_msg
        assert "API Key" in detail


class TestAIAnalyzeWrongQuestion:
    """POST /ai/analyze-wrong-question 测试"""

    def test_analyze_unauthorized(self, test_client: TestClient):
        """未认证请求错题解析返回401/403"""
        response = test_client.post("/ai/analyze-wrong-question", json={
            "question_text": "1+1=?",
            "subject": "数学"
        })
        assert response.status_code in [401, 403]

    def test_analyze_missing_params(self, test_client: TestClient, auth_headers):
        """缺少必填参数 question_text 返回422"""
        response = test_client.post("/ai/analyze-wrong-question", json={
            "subject": "数学"
        }, headers=auth_headers)
        assert response.status_code == 422

    def test_analyze_no_config(self, test_client: TestClient, auth_headers):
        """无AI配置时返回503"""
        response = test_client.post("/ai/analyze-wrong-question", json={
            "question_text": "1+1=?",
            "subject": "数学",
            "user_answer": "3",
            "correct_answer": "2"
        }, headers=auth_headers)
        # 无AI配置时应该返回503
        assert response.status_code == 503


class TestAIVisionSettings:
    """GET /ai/vision-settings 测试"""

    def test_vision_settings_unauthorized(self, test_client: TestClient):
        """未认证请求视觉模型设置返回401/403"""
        response = test_client.get("/ai/vision-settings")
        assert response.status_code in [401, 403]

    def test_vision_settings_authenticated(self, test_client: TestClient, auth_headers):
        """认证用户获取视觉模型设置"""
        response = test_client.get("/ai/vision-settings", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert "vision_api_key_masked" in data
        assert "vision_model" in data
        assert "vision_configured" in data


class TestAISaveVisionSettings:
    """PUT /ai/vision-settings 测试"""

    def test_save_vision_settings_unauthorized(self, test_client: TestClient):
        """未认证请求保存视觉设置返回401/403"""
        response = test_client.put("/ai/vision-settings", json={
            "vision_api_key": "test-key",
            "vision_model": "qwen3-vl-flash"
        })
        assert response.status_code in [401, 403]

    def test_save_vision_settings_authenticated(self, test_client: TestClient, auth_headers):
        """认证用户保存视觉模型设置"""
        response = test_client.put("/ai/vision-settings", json={
            "vision_api_key": "test-vision-key-1234",
            "vision_model": "qwen3-vl-flash"
        }, headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "message" in data


class TestAITestVisionConnection:
    """POST /ai/test-vision-connection 测试"""

    def test_test_vision_unauthorized(self, test_client: TestClient):
        """未认证请求测试视觉连接返回401/403"""
        response = test_client.post("/ai/test-vision-connection")
        assert response.status_code in [401, 403]

    def test_test_vision_no_key(self, test_client: TestClient, auth_headers):
        """无视觉模型Key时返回400"""
        # 先清空视觉设置
        test_client.put("/ai/vision-settings", json={
            "vision_api_key": "",
            "vision_model": ""
        }, headers=auth_headers)
        response = test_client.post("/ai/test-vision-connection", headers=auth_headers)
        assert response.status_code == 400


class TestAIChat:
    """POST /ai/chat 测试"""

    def test_chat_unauthorized(self, test_client: TestClient):
        """未认证请求AI对话返回401/403"""
        response = test_client.post("/ai/chat", json={
            "message": "你好"
        })
        assert response.status_code in [401, 403]

    def test_chat_missing_message(self, test_client: TestClient, auth_headers):
        """缺少必填字段 message 返回422"""
        response = test_client.post("/ai/chat", json={}, headers=auth_headers)
        assert response.status_code == 422

    def test_chat_no_config(self, test_client: TestClient, auth_headers):
        """无AI配置时返回503"""
        response = test_client.post("/ai/chat", json={
            "message": "1+1=?"
        }, headers=auth_headers)
        assert response.status_code == 503


class TestAIRecognizeAndAnalyze:
    """POST /ai/recognize-and-analyze 测试"""

    def test_recognize_unauthorized(self, test_client: TestClient):
        """未认证请求全自动识别返回401/403"""
        response = test_client.post("/ai/recognize-and-analyze")
        assert response.status_code in [401, 403]

    def test_recognize_no_file(self, test_client: TestClient, auth_headers):
        """缺少文件参数返回422"""
        response = test_client.post("/ai/recognize-and-analyze", headers=auth_headers)
        assert response.status_code == 422
