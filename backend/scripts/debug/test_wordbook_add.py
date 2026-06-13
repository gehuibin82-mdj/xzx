"""
测试生词本添加功能
"""
import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

import database
import models
import auth
from sqlalchemy.orm import Session

# 创建测试用户并尝试添加生词
db = SessionLocal = database.SessionLocal()

try:
    # 1. 查找或创建测试用户
    test_user = db.query(models.User).filter(models.User.username == "test_wordbook").first()
    if not test_user:
        # 创建测试用户（使用 bcrypt 直接哈希）
        import bcrypt
        hashed_pwd = bcrypt.hashpw("Test1234!".encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
        test_user = models.User(
            username="test_wordbook",
            password=hashed_pwd,
            role="student"
        )
        db.add(test_user)
        db.commit()
        db.refresh(test_user)
        print(f"[OK] Created test user: {test_user.username} (ID: {test_user.id})")
    else:
        print(f"[OK] Using existing user: {test_user.username} (ID: {test_user.id})")
    
    # 2. 模拟添加生词
    word_data = {
        "word": "hello",
        "phonetic": "/həˈləʊ/",
        "translation": "你好",
        "context": "Hello, how are you?",
        "video_hash": "abc123"
    }
    
    print(f"\n[TRY] Adding word: {word_data['word']}")
    
    # 检查是否已存在
    existing = db.query(models.WordBook).filter(
        models.WordBook.user_id == test_user.id,
        models.WordBook.word == word_data["word"].strip().lower()
    ).first()
    
    if existing:
        print(f"[INFO] Word already exists: ID={existing.id}, word={existing.word}")
        # 更新
        existing.phonetic = word_data["phonetic"]
        existing.translation = word_data["translation"]
        existing.context = word_data["context"]
        existing.video_hash = word_data["video_hash"]
        db.commit()
        print(f"[OK] Updated word: ID={existing.id}")
    else:
        # 新增
        new_word = models.WordBook(
            user_id=test_user.id,
            word=word_data["word"].strip().lower(),
            phonetic=word_data["phonetic"],
            translation=word_data["translation"],
            context=word_data["context"],
            video_hash=word_data["video_hash"]
        )
        db.add(new_word)
        db.commit()
        db.refresh(new_word)
        print(f"[OK] Added word: ID={new_word.id}, word={new_word.word}")
    
    # 3. 查询验证
    all_words = db.query(models.WordBook).filter(
        models.WordBook.user_id == test_user.id
    ).all()
    
    print(f"\n[CURRENT] User's wordbook (total {len(all_words)} words):")
    for w in all_words:
        print(f"  - {w.word}: {w.translation}")
    
except Exception as e:
    print(f"[ERROR] {e}")
    import traceback
    traceback.print_exc()
finally:
    db.close()
