"""
通过 HTTP API 测试生词本功能
"""
import requests
import json

BASE_URL = "http://localhost:8000"

# 1. 先登录获取 token
print("[1] Login to get token...")
login_data = {
    "username": "test_wordbook",
    "password": "Test1234!"
}

try:
    resp = requests.post(f"{BASE_URL}/users/login", json=login_data)
    print(f"Status: {resp.status_code}")
    print(f"Response: {resp.text}")
    
    if resp.status_code == 200:
        token = resp.json()["token"]
        print(f"[OK] Got token: {token[:20]}...")
        
        # 2. 添加生词
        print("\n[2] Adding word to wordbook...")
        headers = {"Authorization": f"Bearer {token}"}
        word_data = {
            "word": "world",
            "phonetic": "/wɜːld/",
            "translation": "世界",
            "context": "Hello world!",
            "video_hash": "xyz789"
        }
        
        resp = requests.post(f"{BASE_URL}/api/word-book", json=word_data, headers=headers)
        print(f"Status: {resp.status_code}")
        print(f"Response: {resp.text}")
        
        # 3. 查询生词本
        print("\n[3] Getting wordbook...")
        resp = requests.get(f"{BASE_URL}/api/word-book", headers=headers)
        print(f"Status: {resp.status_code}")
        print(f"Response: {json.dumps(resp.json(), indent=2, ensure_ascii=False)}")
        
    else:
        print(f"[ERROR] Login failed: {resp.text}")
        
except requests.exceptions.ConnectionError:
    print("[ERROR] Cannot connect to server. Is it running on port 8000?")
except Exception as e:
    print(f"[ERROR] {e}")
    import traceback
    traceback.print_exc()
