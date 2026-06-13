import sqlite3
import json

conn = sqlite3.connect('D:/xiaozixi/backend/xiaozixi.db')
cur = conn.cursor()
cur.execute('SELECT redo_ai_analysis FROM wrong_questions WHERE id = 43')
row = cur.fetchone()

if row and row[0]:
    raw = row[0]
    print('原始数据长度:', len(raw))
    print('原始数据:')
    print(raw)
    print()
    print('=== 尝试解析 ===')
    try:
        data = json.loads(raw)
        print('解析成功!')
        print('is_correct:', data.get('is_correct'))
        print('analysis长度:', len(data.get('analysis', '')))
        print('weakness_found:', data.get('weakness_found'))
        print('guidance长度:', len(data.get('guidance', '')))
        print('encouragement长度:', len(data.get('encouragement', '')))
    except Exception as e:
        print('解析失败:', e)
else:
    print('没有数据')

conn.close()
