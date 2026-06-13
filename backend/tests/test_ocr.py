"""
OCR接口测试
覆盖 ocr_api.py 的主要路由
注意：OCR依赖winrt，测试环境可能无法运行实际OCR，重点覆盖401/400/404场景
"""
import pytest
from fastapi.testclient import TestClient


class TestOCRRecognize:
    """POST /ocr/recognize 测试"""

    def test_recognize_unauthorized(self, test_client: TestClient):
        """未认证请求OCR识别返回401/403"""
        response = test_client.post("/ocr/recognize", json={
            "image_path": "/uploads/1/test.jpg"
        })
        assert response.status_code in [401, 403]

    def test_recognize_missing_params(self, test_client: TestClient, auth_headers):
        """缺少必填参数 image_path 返回422"""
        response = test_client.post("/ocr/recognize", json={}, headers=auth_headers)
        assert response.status_code == 422

    def test_recognize_file_not_found(self, test_client: TestClient, auth_headers):
        """图片文件不存在返回404"""
        response = test_client.post("/ocr/recognize", json={
            "image_path": "/uploads/99999/nonexistent.jpg"
        }, headers=auth_headers)
        assert response.status_code == 404

    def test_recognize_path_traversal_blocked(self, test_client: TestClient, auth_headers):
        """路径穿越攻击应被阻止返回403"""
        response = test_client.post("/ocr/recognize", json={
            "image_path": "/uploads/../../../etc/passwd"
        }, headers=auth_headers)
        assert response.status_code in [403, 404]
