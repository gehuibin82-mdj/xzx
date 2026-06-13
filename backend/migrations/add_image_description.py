"""Add image_description column to wrong_questions table"""
import sqlite3, os

db_path = r'd:\xiaozixi\backend\xiaozixi.db'
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

cols = [row[1] for row in cursor.execute('PRAGMA table_info(wrong_questions)').fetchall()]
print('Existing columns:', cols)

if 'image_description' not in cols:
    cursor.execute("ALTER TABLE wrong_questions ADD COLUMN image_description TEXT DEFAULT ''")
    print('Added column: image_description')
else:
    print('Column already exists: image_description')

conn.commit()
conn.close()
print('Migration done!')