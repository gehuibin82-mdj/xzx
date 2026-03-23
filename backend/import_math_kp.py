"""导入初中数学知识点"""
import sys
sys.path.insert(0, 'D:/xiaozixi/backend')
import pandas as pd
from database import SessionLocal
import models
from datetime import datetime

# 读取Excel文件
df = pd.read_excel(r'C:\Users\Administrator\Desktop\初中数学知识点完整版.xlsx')

# 筛选初中数学
df_math = df[(df['阶段'] == '初中') & (df['科目'] == '数学')].copy()
print(f"准备导入 {len(df_math)} 条知识点...")

# 连接数据库
db = SessionLocal()

# 查找初中数学科目
subject = db.query(models.Subject).filter(
    models.Subject.stage == 'middle',
    models.Subject.name == '数学'
).first()

if not subject:
    print("未找到初中数学科目，创建...")
    subject = models.Subject(
        stage='middle',
        name='数学',
        description='初中数学知识点库'
    )
    db.add(subject)
    db.commit()
    db.refresh(subject)
    print(f"创建科目成功，ID: {subject.id}")
else:
    print(f"找到初中数学科目，ID: {subject.id}")

# 检查是否已有该科目的知识点
existing_count = db.query(models.KnowledgePoint).filter(
    models.KnowledgePoint.subject_id == subject.id
).count()
print(f"该科目已有 {existing_count} 个知识点")

# 清空该科目下的知识点
if existing_count > 0:
    print(f"清空 {existing_count} 个现有知识点...")
    db.query(models.KnowledgePoint).filter(
        models.KnowledgePoint.subject_id == subject.id
    ).delete()
    db.commit()

# 导入知识点
success_count = 0
for idx, row in df_math.iterrows():
    title = str(row['标题']).strip()
    content = str(row['内容']).strip() if pd.notna(row['内容']) else ''
    
    # 处理难度（默认3）
    try:
        difficulty = int(row['难度']) if pd.notna(row['难度']) else 3
        difficulty = max(1, min(5, difficulty))  # 限制在1-5
    except:
        difficulty = 3
    
    # 处理标签
    tags = str(row['标签']).strip() if pd.notna(row['标签']) else ''
    
    kp = models.KnowledgePoint(
        subject_id=subject.id,
        title=title,
        content=content,
        difficulty=difficulty,
        tags=tags
    )
    db.add(kp)
    success_count += 1

db.commit()
print(f"\n[OK] Import complete! Total: {success_count} knowledge points to Middle School Math (ID:{subject.id})")

# 验证
total = db.query(models.KnowledgePoint).filter(
    models.KnowledgePoint.subject_id == subject.id
).count()
print(f"验证：初中数学科目现有 {total} 个知识点")

db.close()
