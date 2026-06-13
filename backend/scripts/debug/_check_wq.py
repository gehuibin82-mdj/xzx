import sqlite3
conn = sqlite3.connect('xiaozixi.db')
cur = conn.cursor()
ids = [28, 26, 18, 16, 19, 13, 10, 8]
placeholders = ','.join('?' * len(ids))
cur.execute(f'SELECT id, question, correct_answer, analysis FROM wrong_questions WHERE id IN ({placeholders}) ORDER BY id', ids)
rows = cur.fetchall()
for r in rows:
    print(f'=== ID {r[0]} ===')
    print(f'题目: {r[1][:150]}')
    print(f'答案: {r[2][:80] if r[2] else "无"}')
    print(f'解析: {r[3][:80] if r[3] else "无"}')
    print()
