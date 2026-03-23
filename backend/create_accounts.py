# -*- coding: utf-8 -*-
"""
初始化账号脚本 - 直接写入数据库（绕过密码强度校验，用于初始化）
运行方式: python create_accounts.py
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database import SessionLocal
import models
import bcrypt

def hash_pw(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

db = SessionLocal()

# 要创建的账号列表：(username, password, real_name, role)
ACCOUNTS = [
    ("admin",        "Admin@123456",   "管理员",     "admin"),
    ("test_student1","Student@123456", "测试学生小明","student"),
    ("test_student2","Student@123456", "测试学生小红","student"),
]

print("=" * 50)
print("初始化账号")
print("=" * 50)

for username, password, real_name, role in ACCOUNTS:
    existing = db.query(models.User).filter(models.User.username == username).first()
    if existing:
        print(f"[已存在] {username} (ID={existing.id}), 跳过")
        continue
    
    user = models.User(
        username=username,
        password=hash_pw(password),
        role=role,
        is_active=True,
    )
    # 设置 real_name（如果字段存在）
    if hasattr(user, 'real_name'):
        user.real_name = real_name
    if hasattr(user, 'name'):
        user.name = real_name

    db.add(user)
    db.flush()
    print(f"[创建成功] ID={user.id}  用户名={username}  角色={role}  密码={password}")

db.commit()
db.close()

print()
print("=" * 50)
print("账号创建完成！以下是登录信息：")
print("=" * 50)
print()
print("【管理员账号】")
print("  用户名: admin")
print("  密  码: Admin@123456")
print()
print("【学生账号】")
print("  用户名: test_student1")
print("  密  码: Student@123456")
print()
print("  用户名: test_student2")
print("  密  码: Student@123456")
print()
print("前端地址: http://localhost:5173")
