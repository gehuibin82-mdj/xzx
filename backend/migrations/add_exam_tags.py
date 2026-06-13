# -*- coding: conf -*-
"""Migration: Add exam_tags column to wrong_questions table"""

def upgrade(conn):
    cursor = conn.cursor()
    # Check if column already exists
    cursor.execute("PRAGMA table_info(wrong_questions)")
    columns = [row[1] for row in cursor.fetchall()]
    if 'exam_tags' not in columns:
        cursor.execute("""
            ALTER TABLE wrong_questions
            ADD COLUMN exam_tags TEXT DEFAULT '[]'
        """)
        print("[migration] Added exam_tags column to wrong_questions")
    else:
        print("[migration] exam_tags column already exists, skipping")
    conn.commit()

def downgrade(conn):
    cursor = conn.cursor()
    cursor.execute("PRAGMA table_info(wrong_questions)")
    columns = [row[1] for row in cursor.fetchall()]
    if 'exam_tags' in columns:
        # SQLite does not support DROP COLUMN before 3.35.0, skip for compatibility
        print("[migration] SQLite does not support DROP COLUMN, skip downgrade")
    conn.commit()
