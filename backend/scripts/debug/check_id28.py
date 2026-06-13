"""检查错题ID28的公式显示问题"""
from database import SessionLocal
from models import WrongQuestion
import re

db = SessionLocal()
item = db.query(WrongQuestion).filter(WrongQuestion.id == 28).first()

if item:
    print("=" * 80)
    print(f"错题ID: {item.id}")
    print("=" * 80)
    
    # 检查question字段
    print("\n【题目内容分析】")
    print(f"长度: {len(item.question) if item.question else 0} 字符")
    
    # 提取所有$...$格式的公式
    formulas = re.findall(r'\$([^\$]+)\$', item.question)
    print(f"\n发现{len(formulas)}个行内公式：")
    for i, f in enumerate(formulas, 1):
        print(f"  {i}. {f[:50]}{'...' if len(f) > 50 else ''}")
    
    # 检查是否有$$ 块级公式
    block_formulas = re.findall(r'\$\$([^\$]+)\$\$', item.question)
    print(f"\n发现{len(block_formulas)}个块级公式")
    
    # 检查特殊问题
    print("\n【问题检查】")
    if '\\"' in item.question:
        print("⚠️ 发现转义的引号：\\'")
    if '\\\\' in item.question:
        print("? 发现双反斜杠（可能是转义的反斜杠）")
    if '\\text' in item.question:
        print("✓ 包含 \\text 命令")
    if '\\circ' in item.question:
        print("✓ 包含 \\circ 命令")
    if '\\triangle' in item.question:
        print("✓ 包含 \\triangle 命令")
    
    # 检查correct_answer
    print("\n【正确答案分析】")
    print(f"长度: {len(item.correct_answer) if item.correct_answer else 0} 字符")
    if item.correct_answer:
        ca_formulas = re.findall(r'\$\$([^\$]{0,100})\$\$', item.correct_answer, re.DOTALL)
        print(f"发现{len(ca_formulas)}个块级公式")
        if ca_formulas:
            print(f"第一个块级公式（前50字）: {ca_formulas[0][:50]}...")
    
    # 检查my_answer
    print("\n【我的答案】")
    if not item.my_answer:
        print("空（未填写）")
    else:
        print(f"长度: {len(item.my_answer)} 字符")
        print(f"内容: {item.my_answer[:100]}...")
    
    # 综合诊断
    print("\n" + "=" * 80)
    print("【诊断结论】")
    if not formulas and not block_formulas:
        print("❌ 题目中未发现任何公式标记（缺少 $ 符号）")
    else:
        print(f"✅ 题目中包含 {len(formulas)} 个行内公式和 {len(block_formulas)} 个块级公式")
        print("📝 如果仍未正常显示，问题可能是：")
        print("   1. MarkdownKatex 组件未正确初始化")
        print("   2. KaTeX 库中不支持某些 LaTeX 命令")
        print("   3. 浏览器缓存问题")
else:
    print("❌ 错题ID28不存在")

db.close()
