
import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import database
import models
import json

db = database.SessionLocal()

print("=" * 80)
print("查询错题ID 37的详细信息")
print("=" * 80)

# 查询错题基本信息
print("\n1. 查询错题基本信息:")
wq = db.query(models.WrongQuestion).filter(models.WrongQuestion.id == 37).first()
if wq:
    print(f"   ID: {wq.id}")
    print(f"   user_id: {wq.user_id}")
    print(f"   subject_id: {wq.subject_id}")
    print(f"   redo_count: {wq.redo_count}")
    print(f"   is_mastered: {wq.is_mastered}")
    print(f"   created_at: {wq.created_at}")
    print(f"\n   字段列表: {dir(wq)}")
    
    # 检查AI相关字段
    print(f"\n   AI相关字段:")
    print(f"   - redo_ai_analysis: {wq.redo_ai_analysis}")
    print(f"   - analysis: {wq.analysis}")
else:
    print("   ❌ 错题ID 37不存在")

print("\n" + "=" * 80)
print("2. 查询错题ID 37的重做历史记录:")
print("=" * 80)

histories = db.query(models.WrongQuestionRedoHistory).filter(
    models.WrongQuestionRedoHistory.wrong_question_id == 37
).order_by(models.WrongQuestionRedoHistory.created_at.asc()).all()

print(f"\n找到 {len(histories)} 条重做历史记录:")

for i, history in enumerate(histories, 1):
    print(f"\n--- 历史记录 {i} (ID: {history.id}) ---")
    print(f"   created_at: {history.created_at}")
    print(f"   is_correct: {history.is_correct}")
    print(f"   explanation: {history.explanation[:100] if history.explanation else 'None'}...")
    print(f"   ai_analysis: {history.ai_analysis[:100] if history.ai_analysis else 'None'}...")
    print(f"   weakness_found: {history.weakness_found}")
    print(f"   guidance: {history.guidance[:100] if history.guidance else 'None'}...")
    print(f"   encouragement: {history.encouragement[:100] if history.encouragement else 'None'}...")

print("\n" + "=" * 80)

db.close()

