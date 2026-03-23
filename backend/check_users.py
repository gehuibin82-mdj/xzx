import sqlite3

conn = sqlite3.connect('xiaozixi.db')
cur = conn.cursor()

# 查所有表
cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = cur.fetchall()
print("=== 所有表 ===")
for t in tables:
    print(f"  {t[0]}")

# 查 users 表
print("\n=== 用户数据 ===")
for table_name in [t[0] for t in tables]:
    if 'user' in table_name.lower():
        try:
            cur.execute(f"SELECT * FROM {table_name} LIMIT 20")
            cols = [d[0] for d in cur.description]
            rows = cur.fetchall()
            print(f"\n表名: {table_name}")
            print(f"列: {cols}")
            for row in rows:
                # 密码只显示前30字符
                row_data = list(row)
                for i, col in enumerate(cols):
                    if 'password' in col.lower() and row_data[i]:
                        row_data[i] = str(row_data[i])[:30] + '...'
                print(f"  {dict(zip(cols, row_data))}")
        except Exception as e:
            print(f"  查询失败: {e}")

conn.close()
