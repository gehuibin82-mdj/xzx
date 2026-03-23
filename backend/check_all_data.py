# -*- coding: utf-8 -*-
"""检查数据库所有表的数据量"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import sqlite3

conn = sqlite3.connect('xiaozixi.db')
cur = conn.cursor()

cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = [t[0] for t in cur.fetchall()]

print("=" * 50)
print("数据库各表数据统计")
print("=" * 50)

total_rows = 0
for table in tables:
    cur.execute(f"SELECT COUNT(*) FROM {table}")
    count = cur.fetchone()[0]
    total_rows += count
    status = "[OK]" if count > 0 else "[EMPTY]"
    print(f"  {status}  {table:30s} {count} 条")

print(f"\n  合计: {total_rows} 条数据")

# 详细看 users 表
print("\n=== users 表详情 ===")
cur.execute("SELECT id, username, role, is_active, created_at FROM users")
rows = cur.fetchall()
if rows:
    for r in rows:
        print(f"  ID={r[0]}  {r[1]:20s}  角色={r[2]}  激活={r[3]}  创建时间={r[4]}")
else:
    print("  (空)")

# 看 subjects 表
print("\n=== subjects 表详情 ===")
cur.execute("SELECT id, stage, name FROM subjects LIMIT 20")
rows = cur.fetchall()
if rows:
    for r in rows:
        print(f"  ID={r[0]}  {r[1]:10s}  {r[2]}")
    cur.execute("SELECT COUNT(*) FROM subjects")
    total = cur.fetchone()[0]
    if total > 20:
        print(f"  ... 共 {total} 条")
else:
    print("  (空)")

# 看 knowledge_points 表
print("\n=== knowledge_points 统计 ===")
cur.execute("SELECT COUNT(*) FROM knowledge_points")
kp_count = cur.fetchone()[0]
print(f"  共 {kp_count} 条知识点")

conn.close()
