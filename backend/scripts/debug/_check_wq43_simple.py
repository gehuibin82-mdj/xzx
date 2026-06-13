import sqlite3
import json

conn = sqlite3.connect('D:/xiaozixi/backend/xiaozixi.db')
cur = conn.cursor()
cur.execute('SELECT analysis, redo_ai_analysis FROM wrong_questions WHERE id = 43')
row = cur.fetchone()

if row:
    analysis = row[0] or ''
    redo_ai = row[1] or ''
    
    print('=== analysis 字段 ===')
    print('长度:', len(analysis))
    print('是否为空:', analysis == '')
    if analysis:
        print('前200字符:', analysis[:200])
    
    print()
    print('=== redo_ai_analysis 字段 ===')
    print('长度:', len(redo_ai))
    print('是否为空:', redo_ai == '')
    if redo_ai:
        print('前200字符:', redo_ai[:200])
else:
    print('ID 43 not found')

conn.close()
