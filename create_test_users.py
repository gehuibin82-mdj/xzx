# -*- coding: utf-8 -*-
"""
创建测试学生虚拟号并插入今日复习数据
"""
import urllib.request
import json
import sys
import os
from datetime import datetime, timedelta

# 强制 UTF-8 输出
sys.stdout.reconfigure(encoding='utf-8')

BASE_URL = "http://localhost:8000"

def api_post(path, data):
    url = BASE_URL + path
    body = json.dumps(data, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req) as res:
            return json.loads(res.read().decode())
    except urllib.error.HTTPError as e:
        err = e.read().decode()
        print(f"  HTTP {e.code}: {err}")
        return None

def api_get(path):
    url = BASE_URL + path
    req = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(req) as res:
        return json.loads(res.read().decode())

def api_put(path, data):
    url = BASE_URL + path
    body = json.dumps(data, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="PUT")
    with urllib.request.urlopen(req) as res:
        return json.loads(res.read().decode())

# ========== 步骤1：创建2个测试学生 ==========
print("=" * 50)
print("步骤1：创建测试学生虚拟号")
print("=" * 50)

students = [
    {"username": "test_student1", "password": "123456", "real_name": "测试学生小明", "role": "student"},
    {"username": "test_student2", "password": "123456", "real_name": "测试学生小红", "role": "student"},
]

student_ids = []
for s in students:
    result = api_post("/users/", s)
    if result and "id" in result:
        print(f"  [OK] 创建成功: {s['real_name']} (用户名: {s['username']}, ID: {result.get('id')})")
        student_ids.append(result["id"])
    else:
        print(f"  [已存在] 用户 {s['username']}，尝试登录获取ID...")
        login_result = api_post("/users/login", {"username": s["username"], "password": s["password"]})
        if login_result:
            uid = login_result["user"]["id"]
            print(f"  [OK] 已获取ID: {s['real_name']} (ID: {uid})")
            student_ids.append(uid)

print(f"\n  学生ID列表: {student_ids}")

# ========== 步骤2：获取知识点列表 ==========
print("\n" + "=" * 50)
print("步骤2：获取知识点列表")
print("=" * 50)

kps = api_get("/knowledge-points/")
if not kps:
    print("  [警告] 没有知识点！请先在管理员后台添加知识点。")
    sys.exit(1)

print(f"  共有 {len(kps)} 个知识点，取前6个用于测试")
test_kps = kps[:min(6, len(kps))]
for kp in test_kps:
    print(f"  - [{kp['id']}] {kp['title']}")

# ========== 步骤3：为每个学生创建费曼记录（完成第4步，自动创建复习计划）==========
print("\n" + "=" * 50)
print("步骤3：创建费曼记录（触发复习计划生成）")
print("=" * 50)

for student_id in student_ids:
    print(f"\n  为学生 ID={student_id} 创建费曼记录:")
    for kp in test_kps[:3]:
        fr = api_post("/feynman-records/", {
            "user_id": student_id,
            "knowledge_point_id": kp["id"],
            "step": 1,
            "explanation": f"这是{kp['title']}的学习说明，理解了核心概念。",
            "weak_points": ""
        })
        if fr:
            upd = api_put(f"/feynman-records/{fr['id']}", {"step": 4, "self_score": 8})
            print(f"  [OK] 知识点「{kp['title']}」费曼记录完成第4步，已生成5次复习计划")

# ========== 步骤4：直接在数据库插入今日复习条目 ==========
print("\n" + "=" * 50)
print("步骤4：直接插入今日复习数据（让复习面立即显示）")
print("=" * 50)

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "backend"))

from database import SessionLocal
import models

db = SessionLocal()
today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
tomorrow = today + timedelta(days=1)

insert_count = 0
extra_kps = test_kps[3:] if len(test_kps) > 3 else test_kps[:3]

for student_id in student_ids:
    for kp in extra_kps:
        existing = db.query(models.ReviewSchedule).filter(
            models.ReviewSchedule.user_id == student_id,
            models.ReviewSchedule.knowledge_point_id == kp["id"],
            models.ReviewSchedule.next_review_date >= today,
            models.ReviewSchedule.next_review_date < tomorrow,
            models.ReviewSchedule.is_completed == False
        ).first()
        if not existing:
            schedule = models.ReviewSchedule(
                user_id=student_id,
                knowledge_point_id=kp["id"],
                next_review_date=datetime.now(),
                review_count=0,
                memory_strength=1.0,
                is_completed=False
            )
            db.add(schedule)
            insert_count += 1
            print(f"  [OK] 学生ID={student_id} 添加今日复习: 「{kp['title']}」")

db.commit()
db.close()
print(f"\n  共直接插入 {insert_count} 条今日复习数据")

# ========== 步骤5：验证 ==========
print("\n" + "=" * 50)
print("步骤5：验证今日复习数据")
print("=" * 50)

for student_id in student_ids:
    reviews = api_get(f"/review-schedules/today?user_id={student_id}")
    print(f"\n  学生ID={student_id} 今日复习任务数: {len(reviews)}")
    for r in reviews:
        print(f"    - {r['knowledge_point_title']} (第{r['review_count']+1}次复习)")

print("\n" + "=" * 50)
print("全部完成！测试账号信息：")
print("=" * 50)
for s in students:
    print(f"  用户名: {s['username']}  密码: {s['password']}  姓名: {s['real_name']}")
print("\n登录后进入「今日复习」页面即可看到复习任务！")
