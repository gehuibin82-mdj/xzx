"""测试学习报告API"""
import httpx
import json

base = "http://localhost:8002"

# 先登录获取token - 注意登录路由不带/api前缀
try:
    r = httpx.post(f"{base}/users/login", json={"username": "ran", "password": "123456"}, timeout=10)
    login_data = r.json()
    token = login_data.get("token") or login_data.get("access_token", "")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    print(f"[LOGIN] token obtained: {bool(token)}")
except Exception as e:
    print(f"[LOGIN] FAIL: {e}")
    headers = {}

# Test 1: Monthly report endpoint
try:
    r = httpx.get(f"{base}/api/wrong-questions/report", params={"period": "month"}, headers=headers, timeout=10)
    data = r.json()
    code = data.get("code")
    has_data = "data" in data
    period_val = data.get("data", {}).get("period", "N/A") if has_data else "N/A"
    stats = data.get("data", {}).get("stats", {}) if has_data else {}
    wrong_count = stats.get("wrong_questions_count", "N/A")
    print(f"[TEST 1] Monthly report: code={code}, has_data={has_data}, period={period_val}, wrong_count={wrong_count}")
except Exception as e:
    print(f"[TEST 1] FAIL: {e}")

# Test 2: Custom period with start_date and end_date
try:
    r = httpx.get(f"{base}/api/wrong-questions/report", params={"period": "custom", "start_date": "2026-03-01", "end_date": "2026-03-31"}, headers=headers, timeout=10)
    data = r.json()
    code = data.get("code")
    has_data = "data" in data
    date_range = data.get("data", {}).get("date_range", "N/A") if has_data else "N/A"
    print(f"[TEST 2] Custom report: code={code}, has_data={has_data}, date_range={date_range}")
except Exception as e:
    print(f"[TEST 2] FAIL: {e}")

# Test 3: Custom period without dates (should fail with 400)
try:
    r = httpx.get(f"{base}/api/wrong-questions/report", params={"period": "custom"}, headers=headers, timeout=10)
    print(f"[TEST 3] Custom without dates: status={r.status_code} (expected 400)")
except Exception as e:
    print(f"[TEST 3] FAIL: {e}")

# Test 4: Day report
try:
    r = httpx.get(f"{base}/api/wrong-questions/report", params={"period": "day"}, headers=headers, timeout=10)
    data = r.json()
    code = data.get("code")
    print(f"[TEST 4] Day report: code={code}")
except Exception as e:
    print(f"[TEST 4] FAIL: {e}")

# Test 5: Week report
try:
    r = httpx.get(f"{base}/api/wrong-questions/report", params={"period": "week"}, headers=headers, timeout=10)
    data = r.json()
    code = data.get("code")
    print(f"[TEST 5] Week report: code={code}")
except Exception as e:
    print(f"[TEST 5] FAIL: {e}")

print("\nAll tests completed.")
