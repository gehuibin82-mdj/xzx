"""
数据库迁移脚本 - 给现有表添加新字段
"""
import sys
import os

# 动态获取当前文件所在目录，兼容 Windows/Linux/Docker 环境
_backend_dir = os.path.dirname(os.path.abspath(__file__))
if _backend_dir not in sys.path:
    sys.path.insert(0, _backend_dir)

from sqlalchemy import text
import database

engine = database.engine

def get_existing_columns(conn, table_name):
    """获取表的所有列名"""
    return [row[1] for row in conn.execute(text(f"PRAGMA table_info({table_name})")).fetchall()]

migrations = [
    # 错题表添加 image_url 字段
    ("wrong_questions", "image_url", "ALTER TABLE wrong_questions ADD COLUMN image_url VARCHAR(500) DEFAULT ''"),
    # 错题表添加 my_answer_image_url 字段（我的答案图片）
    ("wrong_questions", "my_answer_image_url", "ALTER TABLE wrong_questions ADD COLUMN my_answer_image_url VARCHAR(500) DEFAULT ''"),
    # 错题表添加遗忘曲线字段（复习调度）
    ("wrong_questions", "next_review_date", "ALTER TABLE wrong_questions ADD COLUMN next_review_date DATETIME"),
    ("wrong_questions", "review_count", "ALTER TABLE wrong_questions ADD COLUMN review_count INTEGER DEFAULT 0"),
    # 错题表添加 subject_id 字段（没选知识点时也能按科目分类）
    ("wrong_questions", "subject_id", "ALTER TABLE wrong_questions ADD COLUMN subject_id INTEGER REFERENCES subjects(id)"),
    # 费曼记录表添加 self_score 字段
    ("feynman_records", "self_score", "ALTER TABLE feynman_records ADD COLUMN self_score INTEGER DEFAULT 0"),
    # 费曼记录表添加 weak_points 字段
    ("feynman_records", "weak_points", "ALTER TABLE feynman_records ADD COLUMN weak_points TEXT DEFAULT ''"),
    # 费曼记录表添加 step 字段
    ("feynman_records", "step", "ALTER TABLE feynman_records ADD COLUMN step INTEGER DEFAULT 1"),
    # 打卡记录表添加 streak_days 字段
    ("checkin_records", "streak_days", "ALTER TABLE checkin_records ADD COLUMN streak_days INTEGER DEFAULT 1"),
    # 题库表添加 fill_answer 字段（填空题答案）
    ("questions", "fill_answer", "ALTER TABLE questions ADD COLUMN fill_answer TEXT DEFAULT ''"),
    # 题库表添加 image_url 字段（题目配图）
    ("questions", "image_url", "ALTER TABLE questions ADD COLUMN image_url VARCHAR(500) DEFAULT ''"),
    # 错题表添加 correct_answer_image_url 字段（正确答案图片）
    ("wrong_questions", "correct_answer_image_url", "ALTER TABLE wrong_questions ADD COLUMN correct_answer_image_url VARCHAR(500) DEFAULT ''"),
    # 用户表添加AI辅助配置字段
    ("users", "ai_api_key", "ALTER TABLE users ADD COLUMN ai_api_key VARCHAR(255) DEFAULT ''"),
    ("users", "ai_provider", "ALTER TABLE users ADD COLUMN ai_provider VARCHAR(30) DEFAULT ''"),
    ("users", "ai_model", "ALTER TABLE users ADD COLUMN ai_model VARCHAR(50) DEFAULT ''"),
]

# 缓存已查询的表列信息，避免重复 PRAGMA 查询
_columns_cache = {}

with engine.connect() as conn:
    for table, col, sql in migrations:
        if table not in _columns_cache:
            _columns_cache[table] = get_existing_columns(conn, table)
        if col in _columns_cache[table]:
            print(f"[OK] {table}.{col} - already exists")
            continue
        try:
            conn.execute(text(sql))
            conn.commit()
            _columns_cache[table].append(col)
            print(f"[OK] {table}.{col} - added")
        except Exception as e:
            conn.rollback()
            print(f"[WARN] {table}.{col} - {e}")

# ===== Sprint 8: 创建考试系统表 =====
print("\n--- Sprint 8: Creating exam tables if not exist ---")

exam_tables_sql = [
    """CREATE TABLE IF NOT EXISTS exams (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title VARCHAR(200) NOT NULL,
        description TEXT DEFAULT '',
        creator_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
        subject_id INTEGER REFERENCES subjects(id),
        duration_minutes INTEGER DEFAULT 30,
        total_score INTEGER DEFAULT 100,
        pass_score INTEGER DEFAULT 60,
        question_count INTEGER DEFAULT 0,
        is_published BOOLEAN DEFAULT 0,
        is_active BOOLEAN DEFAULT 1,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )""",
    """CREATE INDEX IF NOT EXISTS idx_exam_subject ON exams(subject_id)""",
    """CREATE INDEX IF NOT EXISTS idx_exam_creator ON exams(creator_id)""",
    """CREATE TABLE IF NOT EXISTS exam_questions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        exam_id INTEGER NOT NULL REFERENCES exams(id) ON DELETE CASCADE,
        question_id INTEGER NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
        score INTEGER DEFAULT 5,
        sort_order INTEGER DEFAULT 0
    )""",
    """CREATE INDEX IF NOT EXISTS idx_eq_exam ON exam_questions(exam_id)""",
    """CREATE INDEX IF NOT EXISTS idx_eq_question ON exam_questions(question_id)""",
    """CREATE TABLE IF NOT EXISTS exam_records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        exam_id INTEGER NOT NULL REFERENCES exams(id) ON DELETE CASCADE,
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        score INTEGER DEFAULT 0,
        total_score INTEGER DEFAULT 100,
        correct_count INTEGER DEFAULT 0,
        total_count INTEGER DEFAULT 0,
        time_spent_seconds INTEGER DEFAULT 0,
        is_passed BOOLEAN DEFAULT 0,
        is_submitted BOOLEAN DEFAULT 0,
        started_at DATETIME,
        submitted_at DATETIME,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )""",
    """CREATE INDEX IF NOT EXISTS idx_er_exam ON exam_records(exam_id)""",
    """CREATE INDEX IF NOT EXISTS idx_er_user ON exam_records(user_id)""",
    """CREATE INDEX IF NOT EXISTS idx_er_exam_user ON exam_records(exam_id, user_id)""",
    """CREATE TABLE IF NOT EXISTS exam_answers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        record_id INTEGER NOT NULL REFERENCES exam_records(id) ON DELETE CASCADE,
        question_id INTEGER REFERENCES questions(id),
        user_answer TEXT DEFAULT '',
        is_correct BOOLEAN DEFAULT 0,
        score INTEGER DEFAULT 0,
        time_spent_seconds INTEGER DEFAULT 0
    )""",
    """CREATE INDEX IF NOT EXISTS idx_ea_record ON exam_answers(record_id)""",
]

with engine.connect() as conn:
    for sql in exam_tables_sql:
        try:
            conn.execute(text(sql))
            conn.commit()
        except Exception as e:
            conn.rollback()
            print(f"[WARN] {e}")
    print("[OK] Exam tables created or already exist.")

# ===== 回填：为现有打卡记录计算 streak_days =====
print("\n--- Backfilling streak_days for existing checkin records ---")
from sqlalchemy import text as sql_text
from datetime import datetime, timedelta as td

with engine.connect() as conn:
    # 获取所有用户的所有打卡记录（按日期升序）
    rows = conn.execute(sql_text(
        "SELECT user_id, checkin_date FROM checkin_records ORDER BY user_id, checkin_date ASC"
    )).fetchall()

    if not rows:
        print("No checkin records to backfill.")
    else:
        from collections import defaultdict
        user_dates = defaultdict(list)
        for r in rows:
            user_dates[r[0]].append(r[1])

        updated = 0
        for user_id, dates in user_dates.items():
            # 计算连续打卡天数
            running_streak = 0
            prev_date = None
            for ds in dates:
                current = datetime.strptime(ds, "%Y-%m-%d").date()
                if prev_date is not None and (current - prev_date).days == 1:
                    running_streak += 1
                else:
                    running_streak = 1
                conn.execute(sql_text(
                    "UPDATE checkin_records SET streak_days = :streak WHERE user_id = :uid AND checkin_date = :date"
                ), {"streak": running_streak, "uid": user_id, "date": ds})
                prev_date = current
                updated += 1

        conn.commit()
        print(f"[OK] Backfilled streak_days for {updated} records across {len(user_dates)} users.")

print("Migration done!")

# ===== Sprint 15: 用户表添加视觉模型配置字段 =====
print("\n--- Sprint 15: Adding vision model fields to users table ---")

def add_vision_model_fields():
    """给users表添加视觉模型API Key和模型名字段"""
    with engine.connect() as conn:
        # 检查并添加 vision_api_key 字段
        cols = [row[1] for row in conn.execute(text("PRAGMA table_info(users)")).fetchall()]
        if "vision_api_key" not in cols:
            conn.execute(text("ALTER TABLE users ADD COLUMN vision_api_key VARCHAR(255) DEFAULT ''"))
            conn.commit()
            print("[OK] users.vision_api_key - added")
        else:
            print("[OK] users.vision_api_key - already exists")

        # 检查并添加 vision_model 字段
        cols = [row[1] for row in conn.execute(text("PRAGMA table_info(users)")).fetchall()]
        if "vision_model" not in cols:
            conn.execute(text("ALTER TABLE users ADD COLUMN vision_model VARCHAR(50) DEFAULT ''"))
            conn.commit()
            print("[OK] users.vision_model - added")
        else:
            print("[OK] users.vision_model - already exists")

add_vision_model_fields()
print("Sprint 15 migration done!")

# ===== 错题表添加费曼重做相关字段 =====
print("\n--- Adding redo fields to wrong_questions table ---")

def add_redo_fields():
    """给wrong_questions表添加费曼学习法重做相关字段"""
    redo_migrations = [
        ("wrong_questions", "redo_answer", "ALTER TABLE wrong_questions ADD COLUMN redo_answer TEXT DEFAULT ''"),
        ("wrong_questions", "redo_answer_image_url", "ALTER TABLE wrong_questions ADD COLUMN redo_answer_image_url VARCHAR(500) DEFAULT ''"),
        ("wrong_questions", "redo_explanation", "ALTER TABLE wrong_questions ADD COLUMN redo_explanation TEXT DEFAULT ''"),
        ("wrong_questions", "redo_count", "ALTER TABLE wrong_questions ADD COLUMN redo_count INTEGER DEFAULT 0"),
        ("wrong_questions", "redo_at", "ALTER TABLE wrong_questions ADD COLUMN redo_at DATETIME"),
        ("wrong_questions", "redo_ai_analysis", "ALTER TABLE wrong_questions ADD COLUMN redo_ai_analysis TEXT DEFAULT ''"),
    ]
    with engine.connect() as conn:
        # 先获取现有列名
        cols = [row[1] for row in conn.execute(text("PRAGMA table_info(wrong_questions)")).fetchall()]
        for table, col, sql in redo_migrations:
            if col in cols:
                print(f"[OK] {table}.{col} - already exists")
                continue
            try:
                conn.execute(text(sql))
                conn.commit()
                print(f"[OK] {table}.{col} - added")
            except Exception as e:
                conn.rollback()
                print(f"[WARN] {table}.{col} - {e}")

add_redo_fields()
print("Redo fields migration done!")

# ===== 2026-03-30: 添加错题错误原因分析字段 =====
def add_mistake_analysis():
    """给wrong_questions表添加mistake_analysis字段"""
    from sqlalchemy import inspect
    conn = engine.connect()
    insp = inspect(engine)
    cols = [c["name"] for c in insp.get_columns("wrong_questions")]
    if "mistake_analysis" in cols:
        print("[SKIP] wrong_questions.mistake_analysis - already exists")
        conn.close()
        return
    try:
        conn.execute(text("ALTER TABLE wrong_questions ADD COLUMN mistake_analysis TEXT DEFAULT ''"))
        conn.commit()
        print("[OK] wrong_questions.mistake_analysis - added")
    except Exception as e:
        conn.rollback()
        print(f"[WARN] wrong_questions.mistake_analysis - {e}")
    finally:
        conn.close()

add_mistake_analysis()
print("Mistake analysis migration done!")

# ===== 2026-04-04: 创建错题重做历史表 =====
print("\n--- Creating wrong_question_redo_history table ---")

def create_redo_history_table():
    """创建错题重做历史记录表"""
    redo_history_sql = [
        """CREATE TABLE IF NOT EXISTS wrong_question_redo_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            wrong_question_id INTEGER NOT NULL REFERENCES wrong_questions(id) ON DELETE CASCADE,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            explanation TEXT DEFAULT '',
            redo_answer TEXT DEFAULT '',
            redo_answer_image_url VARCHAR(500) DEFAULT '',
            is_correct BOOLEAN DEFAULT 0,
            ai_analysis TEXT DEFAULT '',
            weakness_found TEXT DEFAULT '[]',
            guidance TEXT DEFAULT '',
            encouragement TEXT DEFAULT '',
            explanation_quality VARCHAR(20) DEFAULT '',
            explanation_feedback TEXT DEFAULT '',
            study_duration_seconds INTEGER DEFAULT 0,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )""",
        """CREATE INDEX IF NOT EXISTS idx_wqrh_question ON wrong_question_redo_history(wrong_question_id)""",
        """CREATE INDEX IF NOT EXISTS idx_wqrh_user ON wrong_question_redo_history(user_id)""",
        """CREATE INDEX IF NOT EXISTS idx_wqrh_created ON wrong_question_redo_history(created_at)""",
    ]
    with engine.connect() as conn:
        for sql in redo_history_sql:
            try:
                conn.execute(text(sql))
                conn.commit()
            except Exception as e:
                conn.rollback()
                print(f"[WARN] {e}")
    print("[OK] wrong_question_redo_history table created or already exists.")

create_redo_history_table()
print("Redo history table migration done!")

# ===== 2026-04-13: 英语播放器 - 用户表添加腾讯云ASR密钥 + 字幕缓存表 =====
print("\n--- English Player: Adding Tencent ASR fields and subtitle_cache table ---")

def add_asr_fields_and_table():
    """给users表添加腾讯云ASR密钥字段，创建subtitle_cache表"""
    with engine.connect() as conn:
        # 1. 添加 tencent_secret_id 字段
        cols = [row[1] for row in conn.execute(text("PRAGMA table_info(users)")).fetchall()]
        if "tencent_secret_id" not in cols:
            conn.execute(text("ALTER TABLE users ADD COLUMN tencent_secret_id VARCHAR(255) DEFAULT ''"))
            conn.commit()
            print("[OK] users.tencent_secret_id - added")
        else:
            print("[OK] users.tencent_secret_id - already exists")

        # 2. 添加 tencent_secret_key 字段
        cols = [row[1] for row in conn.execute(text("PRAGMA table_info(users)")).fetchall()]
        if "tencent_secret_key" not in cols:
            conn.execute(text("ALTER TABLE users ADD COLUMN tencent_secret_key VARCHAR(255) DEFAULT ''"))
            conn.commit()
            print("[OK] users.tencent_secret_key - added")
        else:
            print("[OK] users.tencent_secret_key - already exists")

    # 3. 创建 subtitle_cache 表
    subtitle_cache_sql = [
        """CREATE TABLE IF NOT EXISTS subtitle_cache (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            file_hash VARCHAR(16) NOT NULL UNIQUE,
            file_name VARCHAR(255) DEFAULT '',
            file_size BIGINT DEFAULT 0,
            duration REAL DEFAULT 0.0,
            subtitle_json JSON DEFAULT '{}',
            created_by INTEGER REFERENCES users(id),
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )""",
        """CREATE INDEX IF NOT EXISTS idx_subtitle_cache_hash ON subtitle_cache(file_hash)""",
    ]
    with engine.connect() as conn:
        for sql in subtitle_cache_sql:
            try:
                conn.execute(text(sql))
                conn.commit()
            except Exception as e:
                conn.rollback()
                print(f"[WARN] subtitle_cache - {e}")
    print("[OK] subtitle_cache table created or already exists.")

add_asr_fields_and_table()
print("English Player migration done!")

# ===== 2026-04-13: 英语播放器 - 生词本表 =====
print("\n--- English Player: Adding word_book table ---")

def add_word_book_table():
    """创建生词本表"""
    word_book_sql = [
        """CREATE TABLE IF NOT EXISTS word_book (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            word VARCHAR(100) NOT NULL,
            phonetic VARCHAR(100) DEFAULT '',
            translation TEXT DEFAULT '',
            context TEXT DEFAULT '',
            video_hash VARCHAR(16) DEFAULT '',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )""",
        """CREATE INDEX IF NOT EXISTS idx_word_book_user ON word_book(user_id)""",
        """CREATE UNIQUE INDEX IF NOT EXISTS idx_word_book_user_word ON word_book(user_id, word)""",
    ]
    with engine.connect() as conn:
        for sql in word_book_sql:
            try:
                conn.execute(text(sql))
                conn.commit()
            except Exception as e:
                conn.rollback()
                print(f"[WARN] word_book - {e}")
    print("[OK] word_book table created or already exists.")

add_word_book_table()
print("Word book migration done!")

# ===== 2026-04-17: 艾宾浩斯遗忘曲线复习系统 =====
print("\n--- Ebbinghaus Review: Adding review_complete/last_review_date fields + daily_reviews table ---")

def add_ebbinghaus_review_fields_and_table():
    """给wrong_questions添加review_complete和last_review_date字段，创建daily_reviews表"""
    from sqlalchemy import inspect
    
    # 1. 添加 review_complete 字段
    with engine.connect() as conn:
        cols = [row[1] for row in conn.execute(text("PRAGMA table_info(wrong_questions)")).fetchall()]
        if "review_complete" not in cols:
            conn.execute(text("ALTER TABLE wrong_questions ADD COLUMN review_complete BOOLEAN DEFAULT 0"))
            conn.commit()
            print("[OK] wrong_questions.review_complete - added")
        else:
            print("[OK] wrong_questions.review_complete - already exists")
        
        # 2. 添加 last_review_date 字段
        cols = [row[1] for row in conn.execute(text("PRAGMA table_info(wrong_questions)")).fetchall()]
        if "last_review_date" not in cols:
            conn.execute(text("ALTER TABLE wrong_questions ADD COLUMN last_review_date DATETIME"))
            conn.commit()
            print("[OK] wrong_questions.last_review_date - added")
        else:
            print("[OK] wrong_questions.last_review_date - already exists")
    
    # 3. 创建 daily_reviews 表
    daily_reviews_sql = [
        """CREATE TABLE IF NOT EXISTS daily_reviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            wrong_question_id INTEGER NOT NULL REFERENCES wrong_questions(id) ON DELETE CASCADE,
            subject_id INTEGER REFERENCES subjects(id),
            review_date VARCHAR(10) NOT NULL,
            is_completed BOOLEAN DEFAULT 0,
            completed_at DATETIME
        )""",
        """CREATE UNIQUE INDEX IF NOT EXISTS idx_daily_review_unique ON daily_reviews(user_id, wrong_question_id, review_date)""",
        """CREATE INDEX IF NOT EXISTS idx_daily_review_user_date ON daily_reviews(user_id, review_date)""",
    ]
    with engine.connect() as conn:
        for sql in daily_reviews_sql:
            try:
                conn.execute(text(sql))
                conn.commit()
            except Exception as e:
                conn.rollback()
                print(f"[WARN] daily_reviews - {e}")
    print("[OK] daily_reviews table created or already exists.")
    
    # 4. 添加索引（如果不存在）
    index_sqls = [
        "CREATE INDEX IF NOT EXISTS idx_next_review_date ON wrong_questions(next_review_date)",
        "CREATE INDEX IF NOT EXISTS idx_wq_created_at ON wrong_questions(created_at)",
    ]
    with engine.connect() as conn:
        for sql in index_sqls:
            try:
                conn.execute(text(sql))
                conn.commit()
                print(f"[OK] Index created: {sql.split('idx_')[1].split(' ')[0]}")
            except Exception as e:
                conn.rollback()
                print(f"[WARN] Index - {e}")
    
    # 5. 回填：为现有错题设置review_complete（is_mastered=True的标记完成）
    with engine.connect() as conn:
        try:
            result = conn.execute(text(
                "UPDATE wrong_questions SET review_complete = 1 WHERE is_mastered = 1 AND review_complete = 0"
            ))
            conn.commit()
            print(f"[OK] Backfilled review_complete for {result.rowcount} mastered questions")
        except Exception as e:
            conn.rollback()
            print(f"[WARN] Backfill review_complete - {e}")

add_ebbinghaus_review_fields_and_table()
print("Ebbinghaus review migration done!")

# ===== 2026-04-17: 用户表添加艾宾浩斯复习每日上限设置 =====
print("\n--- Adding review_daily_limit to users table ---")

def add_review_daily_limit():
    """给users表添加review_daily_limit字段"""
    with engine.connect() as conn:
        cols = [row[1] for row in conn.execute(text("PRAGMA table_info(users)")).fetchall()]
        if "review_daily_limit" not in cols:
            conn.execute(text("ALTER TABLE users ADD COLUMN review_daily_limit INTEGER DEFAULT 0"))
            conn.commit()
            print("[OK] users.review_daily_limit - added")
        else:
            print("[OK] users.review_daily_limit - already exists")

add_review_daily_limit()
print("Review daily limit migration done!")
