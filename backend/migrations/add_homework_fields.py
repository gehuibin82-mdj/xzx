"""Add homework fields: deadline + allow_resubmit"""
import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "xiaozixi.db")

def migrate():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    try:
        cursor.execute("ALTER TABLE exams ADD COLUMN deadline DATETIME")
    except Exception:
        pass
    try:
        cursor.execute("ALTER TABLE exams ADD COLUMN allow_resubmit BOOLEAN DEFAULT 0")
    except Exception:
        pass
    conn.commit()
    conn.close()
    print("Migration completed: homework fields added")

if __name__ == "__main__":
    migrate()
