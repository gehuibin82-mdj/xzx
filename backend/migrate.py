"""
数据库迁移脚本 - 给现有表添加新字段
"""
import sys
sys.path.insert(0, 'D:/xiaozixi/backend')

from sqlalchemy import text
import database

engine = database.engine

migrations = [
    # 错题表添加 image_url 字段
    ("wrong_questions", "image_url", "ALTER TABLE wrong_questions ADD COLUMN IF NOT EXISTS image_url VARCHAR(500) DEFAULT ''"),
    # 费曼记录表添加 self_score 字段（如不存在）
    ("feynman_records", "self_score", "ALTER TABLE feynman_records ADD COLUMN IF NOT EXISTS self_score INTEGER DEFAULT 0"),
    # 费曼记录表添加 weak_points 字段（如不存在）
    ("feynman_records", "weak_points", "ALTER TABLE feynman_records ADD COLUMN IF NOT EXISTS weak_points TEXT DEFAULT ''"),
    # 费曼记录表添加 step 字段（如不存在）
    ("feynman_records", "step", "ALTER TABLE feynman_records ADD COLUMN IF NOT EXISTS step INTEGER DEFAULT 1"),
]

with engine.connect() as conn:
    for table, col, sql in migrations:
        try:
            conn.execute(text(sql))
            conn.commit()
            print(f"[OK] {table}.{col} - added or already exists")
        except Exception as e:
            conn.rollback()
            print(f"[WARN] {table}.{col} - {e}")

print("Migration done!")
