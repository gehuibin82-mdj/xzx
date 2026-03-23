"""测试备份API"""
import requests
import json

BASE = "http://localhost:8002"

# 1. 登录获取token
r = requests.post(f"{BASE}/users/login", json={"username":"admin","password":"Admin@123456"})
print("登录:", r.status_code)
token = r.json().get("token", "")
print("Token:", token[:30] + "...")

headers = {"Authorization": f"Bearer {token}"}

# 2. 测试创建备份
print("\n创建备份...")
r = requests.post(f"{BASE}/backup/create", json={"include_users": True, "include_study_data": True}, headers=headers)
print("创建备份:", r.status_code, r.text[:200])

# 3. 测试列出备份
print("\n列出备份...")
r = requests.get(f"{BASE}/backup/list", headers=headers)
print("列出备份:", r.status_code)
if r.status_code == 200:
    print("备份列表:", r.json())
else:
    print("响应:", r.text)
