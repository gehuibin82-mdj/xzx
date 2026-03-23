import sqlite3
import os

# 检查 D:\xiaozixi\xiaozixi.db
db_path = r'D:\xiaozixi\xiaozixi.db'
print(f"检查: {db_path}")
print(f"文件存在: {os.path.exists(db_path)}")

if os.path.exists(db_path):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = [t[0] for t in cur.fetchall()]
    print(f"表: {tables}")
    print()
    for t in tables:
        try:
            count = cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            print(f"  {t}: {count} 条")
        except:
            print(f"  {t}: 查询失败")
    
    # 查看用户
    print("\n=== 用户数据 ===")
    cur.execute("SELECT id, username, role FROM users LIMIT 10")
    for row in cur.fetchall():
        print(f"  {row}")
    
    # 查看知识点数量
    print("\n=== 知识点 ===")
    cur.execute("SELECT COUNT(*) FROM knowledge_points")
    print(f"  总数: {cur.fetchone()[0]}")
    
    conn.close()
