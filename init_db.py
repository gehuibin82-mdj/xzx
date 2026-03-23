# -*- coding: utf-8 -*-
"""
完整初始化脚本：创建表 + 添加种子数据
运行方式: python init_db.py
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import sqlite3

DB_PATH = os.path.join(os.path.dirname(__file__), 'backend', 'xiaozixi.db')

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()

# 1. 先检查表是否存在，如不存在则创建
print("=" * 50)
print("检查/创建数据库表结构")
print("=" * 50)

# users 表
cur.execute("""CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password TEXT NOT NULL,
    name TEXT DEFAULT '',
    real_name TEXT DEFAULT '',
    role TEXT DEFAULT 'student',
    is_active INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)""")

# subjects 表
cur.execute("""CREATE TABLE IF NOT EXISTS subjects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    stage TEXT DEFAULT 'primary',
    name TEXT NOT NULL,
    description TEXT DEFAULT '',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)""")

# knowledge_points 表
cur.execute("""CREATE TABLE IF NOT EXISTS knowledge_points (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_id INTEGER,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    difficulty INTEGER DEFAULT 3,
    tags TEXT DEFAULT '',
    sort_order INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (subject_id) REFERENCES subjects(id)
)""")

# 其他表（简化处理，确保存在）
for table_name in ['feynman_records', 'wrong_questions', 'review_schedules', 'study_logs', 'user_activities']:
    cur.execute(f"SELECT name FROM sqlite_master WHERE type='table' AND name='{table_name}'")
    if not cur.fetchone():
        print(f"  创建表: {table_name}")
        if table_name == 'feynman_records':
            cur.execute("""CREATE TABLE feynman_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER, knowledge_point_id INTEGER,
                step INTEGER DEFAULT 1, explanation TEXT,
                weak_points TEXT DEFAULT '', self_score INTEGER DEFAULT 0,
                is_mastered INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )""")
        elif table_name == 'wrong_questions':
            cur.execute("""CREATE TABLE wrong_questions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER, knowledge_point_id INTEGER,
                question TEXT, my_answer TEXT DEFAULT '',
                correct_answer TEXT DEFAULT '', analysis TEXT DEFAULT '',
                status TEXT DEFAULT 'unmastered',
                is_mastered INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )""")
        elif table_name == 'review_schedules':
            cur.execute("""CREATE TABLE review_schedules (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER, knowledge_point_id INTEGER,
                next_review_date TIMESTAMP,
                review_count INTEGER DEFAULT 0,
                memory_strength REAL DEFAULT 1.0,
                is_completed INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )""")
        elif table_name == 'study_logs':
            cur.execute("""CREATE TABLE study_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER, activity TEXT,
                duration INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )""")
        elif table_name == 'user_activities':
            cur.execute("""CREATE TABLE user_activities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER, activity_type TEXT,
                activity_date DATE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )""")

conn.commit()
print("  表结构检查完成")

# 2. 添加科目数据
print()
print("=" * 50)
print("添加科目数据")
print("=" * 50)

STAGE_SUBJECTS = {
    "primary": ["语文", "数学", "英语", "道德与法治", "科学"],
    "middle":  ["语文", "数学", "英语", "物理", "化学", "生物", "历史", "地理", "道德与法治"],
    "high":    ["语文", "数学", "英语", "物理", "化学", "生物", "历史", "地理", "政治"],
}
STAGE_LABEL = {"primary": "小学", "middle": "初中", "high": "高中"}

subject_map = {}
for stage, names in STAGE_SUBJECTS.items():
    for name in names:
        cur.execute("SELECT id FROM subjects WHERE stage=? AND name=?", (stage, name))
        row = cur.fetchone()
        if row:
            subject_map[(stage, name)] = row[0]
            print(f"  [已有] {STAGE_LABEL[stage]}-{name}")
        else:
            cur.execute("INSERT INTO subjects (stage, name) VALUES (?, ?)", (stage, name))
            subject_map[(stage, name)] = cur.lastrowid
            print(f"  [新建] {STAGE_LABEL[stage]}-{name}")

conn.commit()

# 3. 添加知识点数据
print()
print("=" * 50)
print("添加知识点数据")
print("=" * 50)

KP_DATA = [
    # 小学数学
    ("primary","数学","认识整数","整数是不含小数和分数的数，包括正整数、零和负整数。例如：-3、-2、-1、0、1、2、3 都是整数。",2),
    ("primary","数学","加法交换律","两个数相加，交换加数的位置，和不变。公式：a + b = b + a。例如：3+5=5+3=8。",2),
    ("primary","数学","乘法分配律","两个数的和与一个数相乘，等于两个加数分别与这个数相乘后再相加。公式：(a+b)×c = a×c + b×c。",3),
    ("primary","数学","分数的意义","把一个整体平均分成若干份，表示其中一份或几份的数叫做分数。如3/4表示把整体分成4份取其中3份。",3),
    ("primary","数学","面积与周长","周长是图形一圈的长度之和；面积是图形所占平面的大小。长方形周长=(长+宽)×2，面积=长×宽。",3),
    # 小学语文
    ("primary","语文","比喻修辞","比喻是用某一具体、浅显的事物来说明另一较抽象、深奥的事物的修辞手法，分为明喻、暗喻、借喻三种。",3),
    ("primary","语文","古诗三首·静夜思","床前明月光，疑是地上霜。举头望明月，低头思故乡。——李白。表达诗人客居他乡对故乡的思念之情。",2),
    # 初中数学
    ("middle","数学","一元一次方程","含有一个未知数，未知数的最高次数是1次的方程叫做一元一次方程。解方程步骤：移项→合并同类项→系数化为1。",4),
    ("middle","数学","勾股定理","直角三角形两直角边的平方和等于斜边的平方。即 a²+b²=c²（c为斜边）。逆定理：满足此关系的三角形是直角三角形。",4),
    ("middle","数学","一次函数","形如 y=kx+b (k≠0) 的函数是一次函数。k是斜率决定倾斜方向，b是截距决定与y轴交点。k>0函数递增，k<0函数递减。",4),
    ("middle","数学","全等三角形","全等三角形：形状和大小完全相同的两个三角形。判定方法：SSS、SAS、ASA、AAS、HL（直角三角形）。",4),
    # 初中物理
    ("middle","物理","速度与加速度","速度v=s/t，表示物体运动快慢；加速度a=(v₂-v₁)/t，表示速度变化快慢。匀速直线运动加速度为0。",4),
    ("middle","物理","牛顿第二定律","物体的加速度与所受合外力成正比，与质量成反比。公式：F=ma。F单位牛顿(N)，m单位千克(kg)，a单位m/s²。",5),
    ("middle","物理","欧姆定律","导体中的电流I与导体两端的电压U成正比，与导体的电阻R成反比。公式：I=U/R。变形：U=IR，R=U/I。",5),
    # 初中化学
    ("middle","化学","质量守恒定律","化学反应前后，参加反应的各物质质量总和等于生成的各物质质量总和。原因：原子种类、数目、质量在反应前后不变。",4),
    ("middle","化学","酸碱盐","酸：电离产生H⁺；碱：电离产生OH⁻；盐：由金属离子和酸根离子构成。pH<7酸性，pH=7中性，pH>7碱性。",5),
    # 高中数学
    ("high","数学","函数的奇偶性","奇函数：f(-x)=-f(x)，图像关于原点对称；偶函数：f(-x)=f(x)，图像关于y轴对称。",5),
    ("high","数学","等差数列","各项之差相等的数列。通项公式：aₙ=a₁+(n-1)d；前n项和：Sₙ=na₁+n(n-1)d/2。",4),
    ("high","数学","导数的几何意义","函数f(x)在x₀处的导数f'(x₀)等于曲线在该点切线的斜率。导数>0函数递增，导数<0函数递减。",5),
    # 高中物理
    ("high","物理","动能定理","合外力对物体做的功等于物体动能的变化量。W合=ΔEk=½mv₂²-½mv₁²。正功使动能增加，负功使动能减小。",5),
    ("high","物理","万有引力定律","任意两个物体之间都存在相互吸引力，F=Gm₁m₂/r²。G=6.67×10⁻¹¹ N·m²/kg²。",5),
    # 高中英语
    ("high","英语","虚拟语气","虚拟语气表示假设、愿望、建议等非真实情况。与现在事实相反：从句用过去式，主句用would+动词原形。",4),
]

kp_ids = []
for stage, subj_name, title, content, diff in KP_DATA:
    subj_id = subject_map.get((stage, subj_name))
    if not subj_id:
        print(f"  [跳过] 找不到科目: {stage}-{subj_name}")
        continue
    cur.execute("SELECT id FROM knowledge_points WHERE subject_id=? AND title=?", (subj_id, title))
    row = cur.fetchone()
    if row:
        kp_ids.append(row[0])
        print(f"  [已有] {title}")
    else:
        cur.execute("INSERT INTO knowledge_points (subject_id, title, content, difficulty) VALUES (?, ?, ?, ?)",
                    (subj_id, title, content, diff))
        kp_ids.append(cur.lastrowid)
        print(f"  [新建] {title}")

conn.commit()
print(f"\n  共 {len(kp_ids)} 个知识点")

# 4. 统计
print()
print("=" * 50)
print("数据统计")
print("=" * 50)

cur.execute("SELECT COUNT(*) FROM users")
print(f"  用户: {cur.fetchone()[0]}")

cur.execute("SELECT COUNT(*) FROM subjects")
print(f"  科目: {cur.fetchone()[0]}")

cur.execute("SELECT COUNT(*) FROM knowledge_points")
print(f"  知识点: {cur.fetchone()[0]}")

conn.close()

print()
print("=" * 50)
print("初始化完成！")
print("=" * 50)
