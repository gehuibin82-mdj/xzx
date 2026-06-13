import sqlite3
conn = sqlite3.connect('D:/xiaozixi/backend/xiaozixi.db')
cur = conn.cursor()
cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = [r[0] for r in cur.fetchall()]
print('Tables:', tables)

# Check if wrong_questions table exists
if 'wrong_questions' in tables:
    cur.execute("SELECT id, analysis FROM wrong_questions WHERE id = 43")
    row = cur.fetchone()
    if row:
        print('ID:', row[0])
        content = row[1] or ''
        print('analysis length:', len(content))
        print('First 500 chars:')
        print(repr(content[:500]))
        print('...')
        print('Last 500 chars:')
        print(repr(content[-500:]))
    else:
        print('ID 43 not found')
else:
    print('wrong_questions table not found')

# Also check for redo_ai_analysis
if 'wrong_questions' in tables:
    cur.execute("SELECT id, redo_ai_analysis FROM wrong_questions WHERE id = 43")
    row = cur.fetchone()
    if row:
        content = row[1] or ''
        print('\nredo_ai_analysis length:', len(content))
        print('redo_ai_analysis first 500:', repr(content[:500]))

conn.close()
