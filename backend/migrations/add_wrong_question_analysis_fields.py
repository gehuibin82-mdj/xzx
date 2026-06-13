"""Sprint 15: add difficulty_points, mistake_points, solution_hints to wrong_questions"""
import sqlite3, os

db_path = r'd:\xiaozixi\backend\xiaozixi.db'
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

cols = [row[1] for row in cursor.execute('PRAGMA table_info(wrong_questions)').fetchall()]
print('Existing columns:', cols)

new_cols = ['difficulty_points', 'mistake_points', 'solution_hints']
for col in new_cols:
    if col not in cols:
        cursor.execute(f"ALTER TABLE wrong_questions ADD COLUMN {col} TEXT DEFAULT '[]'")
        print(f'Added column: {col}')
    else:
        print(f'Column already exists: {col}')

conn.commit()
conn.close()
print('Migration done!')
