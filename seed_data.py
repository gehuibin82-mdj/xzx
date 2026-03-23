# -*- coding: utf-8 -*-
"""
种子数据脚本：
1. 批量添加各学段知识点
2. 为测试学生（ID=3,4）插入多条今日复习任务
"""
import sys, os
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'backend'))

from database import SessionLocal
import models
from datetime import datetime, timedelta

db = SessionLocal()

# ============================================================
# 步骤1：确保各学段科目存在
# ============================================================
print("=" * 55)
print("步骤1：初始化学段科目")
print("=" * 55)

STAGE_SUBJECTS = {
    "primary": ["语文", "数学", "英语", "道德与法治", "科学"],
    "middle":  ["语文", "数学", "英语", "物理", "化学", "生物", "历史", "地理", "道德与法治"],
    "high":    ["语文", "数学", "英语", "物理", "化学", "生物", "历史", "地理", "政治"],
}

subject_map = {}  # (stage, name) -> subject_id
for stage, names in STAGE_SUBJECTS.items():
    stage_label = {"primary":"小学","middle":"初中","high":"高中"}[stage]
    for name in names:
        existing = db.query(models.Subject).filter(
            models.Subject.stage == stage,
            models.Subject.name == name
        ).first()
        if not existing:
            sub = models.Subject(stage=stage, name=name, description="")
            db.add(sub)
            db.flush()
            subject_map[(stage, name)] = sub.id
            print(f"  [新建] {stage_label}-{name} (id={sub.id})")
        else:
            subject_map[(stage, name)] = existing.id
            print(f"  [已有] {stage_label}-{name} (id={existing.id})")

db.commit()

# ============================================================
# 步骤2：批量添加知识点
# ============================================================
print()
print("=" * 55)
print("步骤2：批量添加知识点")
print("=" * 55)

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
    ("high","数学","函数的奇偶性","奇函数：f(-x)=-f(x)，图像关于原点对称；偶函数：f(-x)=f(x)，图像关于y轴对称。判断步骤：①确认定义域关于原点对称②验证f(-x)与f(x)的关系。",5),
    ("high","数学","等差数列","各项之差相等的数列。通项公式：aₙ=a₁+(n-1)d；前n项和：Sₙ=na₁+n(n-1)d/2 = n(a₁+aₙ)/2。",4),
    ("high","数学","导数的几何意义","函数f(x)在x₀处的导数f'(x₀)等于曲线在该点切线的斜率。导数>0函数递增，导数<0函数递减，导数=0可能是极值点。",5),
    # 高中物理
    ("high","物理","动能定理","合外力对物体做的功等于物体动能的变化量。W合=ΔEk=½mv₂²-½mv₁²。正功使动能增加，负功使动能减小。",5),
    ("high","物理","万有引力定律","任意两个物体之间都存在相互吸引力，F=Gm₁m₂/r²。G=6.67×10⁻¹¹ N·m²/kg²。应用：计算天体质量、卫星轨道速度等。",5),
    # 高中英语
    ("high","英语","虚拟语气","虚拟语气表示假设、愿望、建议等非真实情况。与现在事实相反：if从句用过去式，主句用would/could/should+动词原形。与过去事实相反：if从句用had+过去分词，主句用would have+过去分词。",4),
]

new_kp_ids = []
for stage, subj_name, title, content, diff in KP_DATA:
    subj_id = subject_map.get((stage, subj_name))
    if not subj_id:
        print(f"  [跳过] 找不到科目: {stage}-{subj_name}")
        continue
    # 检查是否已存在
    existing = db.query(models.KnowledgePoint).filter(
        models.KnowledgePoint.subject_id == subj_id,
        models.KnowledgePoint.title == title
    ).first()
    if not existing:
        kp = models.KnowledgePoint(
            subject_id=subj_id,
            title=title,
            content=content,
            difficulty=diff,
            tags=""
        )
        db.add(kp)
        db.flush()
        new_kp_ids.append(kp.id)
        STAGE_LABEL = {"primary":"小学","middle":"初中","high":"高中"}
        print(f"  [新建] {STAGE_LABEL[stage]}-{subj_name}：{title} (id={kp.id})")
    else:
        new_kp_ids.append(existing.id)
        print(f"  [已有] {title}")

db.commit()
print(f"\n  共 {len(new_kp_ids)} 个知识点可用于复习测试")

# ============================================================
# 步骤3：为测试学生插入今日复习任务
# ============================================================
print()
print("=" * 55)
print("步骤3：为测试学生插入今日复习任务")
print("=" * 55)

STUDENT_IDS = [3, 4]  # test_student1, test_student2
today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
tomorrow = today + timedelta(days=1)

# 每人取前8个知识点作为今日复习
review_kp_ids = new_kp_ids[:8]
insert_count = 0

for student_id in STUDENT_IDS:
    print(f"\n  学生 ID={student_id}:")
    for kp_id in review_kp_ids:
        # 检查是否已存在今日复习
        existing = db.query(models.ReviewSchedule).filter(
            models.ReviewSchedule.user_id == student_id,
            models.ReviewSchedule.knowledge_point_id == kp_id,
            models.ReviewSchedule.next_review_date >= today,
            models.ReviewSchedule.next_review_date < tomorrow,
            models.ReviewSchedule.is_completed == False
        ).first()
        if not existing:
            kp = db.query(models.KnowledgePoint).filter(models.KnowledgePoint.id == kp_id).first()
            schedule = models.ReviewSchedule(
                user_id=student_id,
                knowledge_point_id=kp_id,
                next_review_date=datetime.now(),
                review_count=0,
                memory_strength=1.0,
                is_completed=False
            )
            db.add(schedule)
            insert_count += 1
            print(f"    [新增] {kp.title if kp else kp_id}")
        else:
            kp = db.query(models.KnowledgePoint).filter(models.KnowledgePoint.id == kp_id).first()
            print(f"    [已有] {kp.title if kp else kp_id}")

db.commit()
db.close()
print(f"\n  共新插入 {insert_count} 条今日复习记录")

# ============================================================
# 步骤4：验证 API 返回
# ============================================================
print()
print("=" * 55)
print("步骤4：API 验证")
print("=" * 55)

import urllib.request, json

def api_get(path):
    url = "http://localhost:8000" + path
    with urllib.request.urlopen(url) as res:
        return json.loads(res.read().decode())

for sid in STUDENT_IDS:
    reviews = api_get(f"/review-schedules/today?user_id={sid}")
    print(f"\n  学生 ID={sid} 今日复习任务数: {len(reviews)}")
    for r in reviews[:5]:
        print(f"    - {r['knowledge_point_title']} (第{r['review_count']+1}次)")
    if len(reviews) > 5:
        print(f"    ... 还有 {len(reviews)-5} 条")

print()
print("=" * 55)
print("全部完成！")
print("=" * 55)
print()
print("  测试账号：")
print("  用户名: test_student1  密码: 123456  姓名: 测试学生小明")
print("  用户名: test_student2  密码: 123456  姓名: 测试学生小红")
print()
print("  登录后进入「今日复习」页面，即可看到复习任务。")
print("  前端地址：http://localhost:5173")
