import sqlite3
import json

conn = sqlite3.connect('D:/xiaozixi/backend/xiaozixi.db')
cur = conn.cursor()

# 检查 ID43 的重做历史
cur.execute('''
    SELECT id, wrong_question_id, redo_answer, explanation, is_correct, 
           ai_analysis, created_at
    FROM wrong_question_redo_history 
    WHERE wrong_question_id = 43
    ORDER BY created_at DESC
''')
rows = cur.fetchall()

print(f'ID43 的重做历史记录数: {len(rows)}')
for row in rows:
    print(f'\n--- 历史记录 ID: {row[0]} ---')
    print(f'重做答案: {row[2][:100] if row[2] else "无"}...')
    print(f'讲解内容: {row[3][:100] if row[3] else "无"}...')
    print(f'是否正确: {row[4]}')
    print(f'AI分析: {row[5][:100] if row[5] else "无"}...')
    print(f'创建时间: {row[6]}')

conn.close()
