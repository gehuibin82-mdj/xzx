import sqlite3
import json

conn = sqlite3.connect('D:/xiaozixi/backend/xiaozixi.db')
cur = conn.cursor()
cur.execute('SELECT id, question, analysis, mistake_analysis, redo_ai_analysis FROM wrong_questions WHERE id = 43')
row = cur.fetchone()

if row:
    print('=== ID 43 详情 ===')
    print('question:', row[1])
    print()
    print('=== analysis (AI分析) ===')
    print('长度:', len(row[2] or ''))
    print('内容:', row[2])
    print()
    print('=== mistake_analysis ===')
    print('长度:', len(row[3] or ''))
    print('内容:', row[3])
    print()
    print('=== redo_ai_analysis (重做AI评判) ===')
    print('长度:', len(row[4] or ''))
    if row[4]:
        try:
            data = json.loads(row[4])
            print('解析成功:')
            print(json.dumps(data, ensure_ascii=False, indent=2))
        except Exception as e:
            print('解析失败:', e)
            print('原始内容:', row[4])
    else:
        print('为空')
else:
    print('ID 43 not found')

conn.close()
