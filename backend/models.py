from sqlalchemy import Column, Integer, String, DateTime, Text, ForeignKey, Boolean, Float, Index, BigInteger, JSON
from sqlalchemy.orm import relationship
from database import Base
from datetime import datetime

# 用户表（管理员和学生）
class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    password = Column(String(255), nullable=False)
    name = Column(String(50), nullable=False, default="")
    real_name = Column(String(50), default="")  # 真实姓名
    role = Column(String(20), default="student")  # admin / student / parent / teacher
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.now)
    
    # Sprint 12: 引导和学习偏好
    onboarding_completed = Column(Boolean, default=False)
    grade = Column(String(20), default="")  # 如 "七年级"
    semester = Column(String(20), default="")  # 如 "上学期"
    learning_preference = Column(String(20), default="learn_first")  # learn_first/practice_first/review_first

    # Sprint 13: 学习角色系统
    level = Column(Integer, default=1)            # 等级 1-50
    experience = Column(Integer, default=0)       # 当前经验值
    title = Column(String(50), default="初学者")  # 称号
    total_study_minutes = Column(Integer, default=0)  # 累计学习分钟数
    total_quiz_count = Column(Integer, default=0)     # 累计答题数
    total_feynman_count = Column(Integer, default=0)  # 累计费曼笔记数

    # AI辅助配置
    ai_api_key = Column(String(255), default="")      # 用户个人的AI API Key
    ai_provider = Column(String(30), default="")      # 用户选择的AI provider: deepseek/qwen/hunyuan
    ai_model = Column(String(50), default="")         # 用户选择的模型名
    vision_api_key = Column(String(255), default="")   # 视觉模型API Key（Qwen-VL等）
    vision_model = Column(String(50), default="")      # 视觉模型名（qwen3-vl-flash/qwen3-vl-plus）

    # 语音识别（ASR）配置（用于英语播放器字幕生成）
    asr_provider = Column(String(30), default="")  # tencent/baidu/xfyun/aliyun/groq
    asr_api_key = Column(String(255), default="")  # API Key（百度/阿里云/Groq用）
    asr_api_secret = Column(String(255), default="")  # API Secret（腾讯云/讯飞用）

    # 艾宾浩斯复习设置
    review_daily_limit = Column(Integer, default=0)  # 每科每日复习上限，0=使用默认值(工作日10/周末15)

    # 用户状态: pending(待激活) / active(已激活) / disabled(已禁用)
    status = Column(String(20), default="active")

    # 翻译模式: local(本地翻译) / cloud(云翻译)
    translation_mode = Column(String(20), default="cloud")

    # 用户邮箱(用于注册和激活通知)
    email = Column(String(100), default="")

    # cascade="all, delete-orphan"：删除用户时自动级联删除所有关联记录
    feynman_records = relationship("FeynmanRecord", back_populates="user", cascade="all, delete-orphan")
    wrong_questions = relationship("WrongQuestion", back_populates="user", cascade="all, delete-orphan")
    review_schedules = relationship("ReviewSchedule", back_populates="user", cascade="all, delete-orphan")
    study_logs = relationship("StudyLog", back_populates="user", cascade="all, delete-orphan")
    activities = relationship("UserActivity", back_populates="user", cascade="all, delete-orphan")
    daily_reviews = relationship("DailyReview", back_populates="user", cascade="all, delete-orphan")

# 科目表
class Subject(Base):
    __tablename__ = "subjects"
    
    id = Column(Integer, primary_key=True, index=True)
    stage = Column(String(20), default="primary")  # primary=小学 middle=中学 high=高中
    name = Column(String(50), nullable=False)
    description = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.now)
    
    knowledge_points = relationship("KnowledgePoint", back_populates="subject")
    learning_materials = relationship("LearningMaterial", back_populates="subject")

# 知识点表
class KnowledgePoint(Base):
    __tablename__ = "knowledge_points"
    
    id = Column(Integer, primary_key=True, index=True)
    subject_id = Column(Integer, ForeignKey("subjects.id"))
    title = Column(String(200), nullable=False)
    content = Column(Text, nullable=False)
    difficulty = Column(Integer, default=3)  # 1-5难度
    tags = Column(String(200), default="")
    sort_order = Column(Integer, default=None)  # 自定义排序序号
    created_at = Column(DateTime, default=datetime.now)
    
    # Sprint 12: 年级学期筛选
    grade = Column(String(20), default="")  # 年级
    semester = Column(String(20), default="")  # 学期
    
    # Sprint 15: 文件上传功能
    file_url = Column(String(500), default="")  # 文件URL或路径
    file_name = Column(String(200), default="")  # 原始文件名
    file_type = Column(String(50), default="")  # 文件类型（pdf, doc, image等）
    file_size = Column(Integer, default=0)  # 文件大小（字节）
    description = Column(Text, default="")  # 资料描述
    
    # Sprint 14: 学习路径 - 前置知识点（JSON数组格式，如 "[33,34]"）
    prerequisite_ids = Column(Text, default="[]")
    
    subject = relationship("Subject", back_populates="knowledge_points")
    feynman_records = relationship("FeynmanRecord", back_populates="knowledge_point")
    wrong_questions = relationship("WrongQuestion", back_populates="knowledge_point")
    review_schedules = relationship("ReviewSchedule", back_populates="knowledge_point")

# 学习资料表
class LearningMaterial(Base):
    __tablename__ = "learning_materials"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False)
    description = Column(Text, default="")
    tags = Column(String(200), default="")
    grade = Column(String(20), default="")
    semester = Column(String(20), default="")
    subject_id = Column(Integer, ForeignKey("subjects.id"))
    file_url = Column(String(500), default="")
    file_name = Column(String(200), default="")
    file_type = Column(String(50), default="")
    file_size = Column(Integer, default=0)
    cover_url = Column(String(500), default="")
    created_at = Column(DateTime, default=datetime.now)

    subject = relationship("Subject", back_populates="learning_materials")

# 费曼学习记录表
class FeynmanRecord(Base):
    __tablename__ = "feynman_records"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    knowledge_point_id = Column(Integer, ForeignKey("knowledge_points.id"))
    step = Column(Integer, default=1)  # 1-4 对应费曼四步
    explanation = Column(Text, nullable=False)
    weak_points = Column(Text, default="")  # 薄弱点记录
    self_score = Column(Integer, default=0)
    is_mastered = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.now)
    
    user = relationship("User", back_populates="feynman_records")
    knowledge_point = relationship("KnowledgePoint", back_populates="feynman_records")

# 错题表
class WrongQuestion(Base):
    __tablename__ = "wrong_questions"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    subject_id = Column(Integer, ForeignKey("subjects.id"), nullable=True)  # 科目ID（没选知识点时也能按科目分类）
    knowledge_point_id = Column(Integer, ForeignKey("knowledge_points.id"), nullable=True)
    knowledge_point_ids = Column(Text, default="[]")     # 多知识点关联，JSON数组格式如 "[1,2,3]"
    question = Column(Text, nullable=False, default="")      # 题目内容
    image_url = Column(String(500), default="")              # 题目图片路径
    image_description = Column(Text, default="")             # 题目配图描述（AI识别）
    my_answer = Column(Text, default="")                     # 我的答案
    my_answer_image_url = Column(String(500), default="")   # 我的答案图片
    correct_answer = Column(Text, default="")                # 正确答案
    correct_answer_image_url = Column(String(500), default="")  # 正确答案图片
    analysis = Column(Text, default="")                      # 解析
    difficulty_points = Column(Text, default="[]")           # 解题难点，JSON数组格式如 "[\"图像三段分析\",\"时间换算\"]"
    mistake_points = Column(Text, default="[]")              # 易错点，JSON数组格式如 "[\"速度计算错误\",\"漏解\"]"
    solution_hints = Column(Text, default="[]")              # 解题思路提示，JSON数组格式如 "[\"先求斜率得速度\",\"分类讨论\"]"
    exam_tags = Column(Text, default="[]")                   # 考点标签，JSON数组格式如 "[\"选择题\",\"易错点\"]"
    mistake_analysis = Column(Text, default="")               # 错误原因分析（AI生成，解释学生为什么做错）
    is_mastered = Column(Boolean, default=False)
    status = Column(String(20), default="unmastered")
    next_review_date = Column(DateTime, nullable=True)  # 遗忘曲线下次复习日期
    review_count = Column(Integer, default=0)            # 已复习次数
    review_complete = Column(Boolean, default=False)      # 艾宾浩斯5轮复习是否完成
    last_review_date = Column(DateTime, nullable=True)    # 上次复习日期
    easiness_factor = Column(Float, default=2.5)          # SM-2 记忆难度因子
    consecutive_correct = Column(Integer, default=0)      # SM-2 连续正确次数
    current_interval = Column(Integer, default=1)         # SM-2 当前间隔天数
    # 费曼学习法 - 重做相关字段
    redo_answer = Column(Text, default="")               # 学生本次重做的答案
    redo_answer_image_url = Column(String(500), default="")  # 重做答案图片
    redo_explanation = Column(Text, default="")           # 学生口头讲解/解题思路说明（费曼输出）
    redo_count = Column(Integer, default=0)              # 重做次数
    redo_at = Column(DateTime, nullable=True)             # 最近一次重做时间
    redo_ai_analysis = Column(Text, default="")          # AI对重做的分析结果（JSON格式）
    created_at = Column(DateTime, default=datetime.now)
    
    user = relationship("User", back_populates="wrong_questions")
    knowledge_point = relationship("KnowledgePoint", back_populates="wrong_questions")
    subject = relationship("Subject", foreign_keys=[subject_id])

# 遗忘曲线复习计划表
class ReviewSchedule(Base):
    __tablename__ = "review_schedules"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    knowledge_point_id = Column(Integer, ForeignKey("knowledge_points.id"))
    next_review_date = Column(DateTime, nullable=False)
    review_count = Column(Integer, default=0)
    memory_strength = Column(Float, default=1.0)
    is_completed = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.now)
    
    user = relationship("User", back_populates="review_schedules")
    knowledge_point = relationship("KnowledgePoint", back_populates="review_schedules")

# 学习记录表
class StudyLog(Base):
    __tablename__ = "study_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    study_date = Column(DateTime, default=datetime.now)
    duration_minutes = Column(Integer, default=0)
    content = Column(Text, default="")
    
    user = relationship("User", back_populates="study_logs")

# 用户活动记录（打卡）
class UserActivity(Base):
    __tablename__ = "user_activities"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    activity_type = Column(String(50), nullable=False)  # login, review, feynman, wrong_question
    activity_date = Column(DateTime, default=datetime.now)
    created_at = Column(DateTime, default=datetime.now)
    
    # 关联
    user = relationship("User", back_populates="activities")
    
    # 索引
    __table_args__ = (
        # 为查询用户某天的活动创建复合索引
        Index('idx_user_activities_user_date', 'user_id', 'activity_date'),
        # 为按活动类型筛选创建索引
        Index('idx_user_activities_type', 'activity_type'),
    )

# ===== Sprint 1 新增表 =====

# 课程表
class Schedule(Base):
    __tablename__ = "schedules"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    subject_name = Column(String(100), nullable=False)
    day_of_week = Column(Integer, nullable=False)   # 0=周一 … 6=周日
    start_time = Column(String(10), nullable=False)  # "08:00"
    end_time = Column(String(10), nullable=False)    # "09:00"
    color = Column(String(20), default="#1a6b3a")
    created_at = Column(DateTime, default=datetime.now)

# 打卡记录
class CheckinRecord(Base):
    __tablename__ = "checkin_records"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    checkin_date = Column(String(10), nullable=False)   # "2026-03-24"
    streak_days = Column(Integer, default=1, nullable=False)  # 打卡时的连续天数（预计算）
    note = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.now)

    __table_args__ = (
        Index('idx_checkin_user_date', 'user_id', 'checkin_date'),
    )

# 成就定义
class Achievement(Base):
    __tablename__ = "achievements"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(50), unique=True, nullable=False)   # "FIRST_FEYNMAN"
    name = Column(String(100), nullable=False)
    description = Column(Text, default="")
    icon = Column(String(10), default="🏅")
    condition_json = Column(Text, default="{}")

# 用户已解锁成就
class UserAchievement(Base):
    __tablename__ = "user_achievements"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    achievement_id = Column(Integer, ForeignKey("achievements.id"))
    unlocked_at = Column(DateTime, default=datetime.now)

# 自习计时记录
class StudySession(Base):
    __tablename__ = "study_sessions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    subject_id = Column(Integer, ForeignKey("subjects.id"), nullable=True)
    start_time = Column(DateTime, nullable=False, default=datetime.now)
    end_time = Column(DateTime, nullable=True)
    duration_seconds = Column(Integer, default=0)
    session_type = Column(String(20), default="free")   # feynman / review / free
    created_at = Column(DateTime, default=datetime.now)


# ===== Sprint 5 新增表：题库系统 =====

# 题目表
class Question(Base):
    __tablename__ = "questions"

    id = Column(Integer, primary_key=True, index=True)
    knowledge_point_id = Column(Integer, ForeignKey("knowledge_points.id"), nullable=True)
    subject_id = Column(Integer, ForeignKey("subjects.id"))
    question_type = Column(String(20), nullable=False, default="single_choice")  # single_choice/multi_choice/true_false/fill_blank
    question_text = Column(Text, nullable=False)
    difficulty = Column(Integer, default=3)  # 1-5
    explanation = Column(Text, default="")
    fill_answer = Column(Text, default="")       # 填空题正确答案（fill_blank 类型使用）
    image_url = Column(String(500), default="")  # 题目图片路径
    tags = Column(String(500), default="")
    sort_order = Column(Integer, default=None)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.now)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)

    # 关联
    subject = relationship("Subject")
    knowledge_point = relationship("KnowledgePoint")
    options = relationship("QuestionOption", back_populates="question", cascade="all, delete-orphan", order_by="QuestionOption.sort_order")
    quiz_records = relationship("UserQuizRecord", back_populates="question")

    # 索引
    __table_args__ = (
        Index('idx_questions_subject', 'subject_id'),
        Index('idx_questions_kp', 'knowledge_point_id'),
        Index('idx_questions_type', 'question_type'),
        Index('idx_questions_active', 'is_active'),
    )


# 题目选项表（支持单选/多选共用）
class QuestionOption(Base):
    __tablename__ = "question_options"

    id = Column(Integer, primary_key=True, index=True)
    question_id = Column(Integer, ForeignKey("questions.id", ondelete="CASCADE"))
    option_key = Column(String(10), nullable=False)  # A/B/C/D
    option_text = Column(Text, nullable=False)
    is_correct = Column(Boolean, default=False)
    sort_order = Column(Integer, default=0)

    # 关联
    question = relationship("Question", back_populates="options")

    __table_args__ = (
        Index('idx_options_question', 'question_id'),
    )


# 用户答题记录表
class UserQuizRecord(Base):
    __tablename__ = "user_quiz_records"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    question_id = Column(Integer, ForeignKey("questions.id"))
    user_answer = Column(Text, default="")       # 用户提交的答案
    is_correct = Column(Boolean, default=False)
    time_spent_seconds = Column(Integer, default=0)
    quiz_session_id = Column(String(50), default="")  # 同一次练习的session标识
    thinking = Column(Text, nullable=True, comment="用户答题思路")
    created_at = Column(DateTime, default=datetime.now)

    # 关联
    user = relationship("User")
    question = relationship("Question", back_populates="quiz_records")

    __table_args__ = (
        Index('idx_quiz_records_user', 'user_id'),
        Index('idx_quiz_records_session', 'quiz_session_id'),
        Index('idx_quiz_records_user_question', 'user_id', 'question_id'),
    )


# ===== Sprint 7 新增表：社交化与多角色 =====

# 亲子绑定关系
class ParentChildBinding(Base):
    __tablename__ = "parent_child_bindings"
    id = Column(Integer, primary_key=True, index=True)
    parent_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    child_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    invite_code = Column(String(20), unique=True, nullable=False)
    status = Column(String(20), default="active")  # active/unbound
    created_at = Column(DateTime, default=datetime.now)
    __table_args__ = (
        Index('idx_pcb_parent', 'parent_id'),
        Index('idx_pcb_child', 'child_id'),
        Index('idx_pcb_invite', 'invite_code'),
    )

# 班级表
class Class(Base):
    __tablename__ = "classes"
    id = Column(Integer, primary_key=True, index=True)
    teacher_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    name = Column(String(100), nullable=False)
    grade = Column(String(20), default="")  # 如"三年级"
    description = Column(Text, default="")
    invite_code = Column(String(20), unique=True)  # 学生加入班级的邀请码
    created_at = Column(DateTime, default=datetime.now)
    __table_args__ = (
        Index('idx_class_teacher', 'teacher_id'),
    )

# 班级成员
class ClassMember(Base):
    __tablename__ = "class_members"
    id = Column(Integer, primary_key=True, index=True)
    class_id = Column(Integer, ForeignKey("classes.id", ondelete="CASCADE"))
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    role = Column(String(20), default="student")  # teacher/student
    joined_at = Column(DateTime, default=datetime.now)
    __table_args__ = (
        Index('idx_cm_class', 'class_id'),
        Index('idx_cm_user', 'user_id'),
    )

# 社区帖子
class CommunityPost(Base):
    __tablename__ = "community_posts"
    id = Column(Integer, primary_key=True, index=True)
    author_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    title = Column(String(200), nullable=False)
    content = Column(Text, nullable=False)
    knowledge_point_id = Column(Integer, ForeignKey("knowledge_points.id"), nullable=True)
    subject_id = Column(Integer, ForeignKey("subjects.id"), nullable=True)
    likes_count = Column(Integer, default=0)
    comments_count = Column(Integer, default=0)
    is_pinned = Column(Boolean, default=False)  # 是否置顶
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)
    __table_args__ = (
        Index('idx_post_author', 'author_id'),
        Index('idx_post_subject', 'subject_id'),
    )

# 社区评论
class CommunityComment(Base):
    __tablename__ = "community_comments"
    id = Column(Integer, primary_key=True, index=True)
    post_id = Column(Integer, ForeignKey("community_posts.id", ondelete="CASCADE"))
    author_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.now)
    __table_args__ = (
        Index('idx_comment_post', 'post_id'),
        Index('idx_comment_author', 'author_id'),
    )

# 帖子点赞
class PostLike(Base):
    __tablename__ = "post_likes"
    id = Column(Integer, primary_key=True, index=True)
    post_id = Column(Integer, ForeignKey("community_posts.id", ondelete="CASCADE"))
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    created_at = Column(DateTime, default=datetime.now)
    __table_args__ = (
        Index('idx_like_post_user', 'post_id', 'user_id', unique=True),
    )

# 学习任务（教师布置）
class StudyTask(Base):
    __tablename__ = "study_tasks"
    id = Column(Integer, primary_key=True, index=True)
    class_id = Column(Integer, ForeignKey("classes.id", ondelete="CASCADE"))
    teacher_id = Column(Integer, ForeignKey("users.id"))
    title = Column(String(200), nullable=False)
    description = Column(Text, default="")
    knowledge_point_ids = Column(Text, default="[]")  # JSON数组
    deadline = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.now)
    __table_args__ = (
        Index('idx_task_class', 'class_id'),
    )

# 学习任务完成记录
class TaskCompletion(Base):
    __tablename__ = "task_completions"
    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(Integer, ForeignKey("study_tasks.id", ondelete="CASCADE"))
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    status = Column(String(20), default="pending")  # pending/completed
    completed_at = Column(DateTime, nullable=True)
    __table_args__ = (
        Index('idx_tc_task', 'task_id'),
        Index('idx_tc_user', 'user_id'),
    )

# 通知消息
class Notification(Base):
    __tablename__ = "notifications"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    type = Column(String(20), nullable=False)  # system/achievement/social/reminder
    title = Column(String(200), nullable=False)
    content = Column(Text, default="")
    is_read = Column(Boolean, default=False)
    related_id = Column(Integer, nullable=True)  # 关联的业务ID
    related_type = Column(String(50), default="")  # achievement/post/task
    created_at = Column(DateTime, default=datetime.now)
    __table_args__ = (
        Index('idx_notif_user', 'user_id'),
        Index('idx_notif_read', 'user_id', 'is_read'),
    )

# 学习提醒设置（家长设置）
class StudyReminder(Base):
    __tablename__ = "study_reminders"
    id = Column(Integer, primary_key=True, index=True)
    child_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    parent_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    daily_target_minutes = Column(Integer, default=60)
    reminder_time = Column(String(10), default="20:00")
    is_enabled = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.now)
    __table_args__ = (
        Index('idx_reminder_child', 'child_id'),
    )


# ==================== 考试系统 ====================

class Exam(Base):
    """考试/试卷表"""
    __tablename__ = "exams"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False)
    description = Column(Text, default="")
    creator_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    subject_id = Column(Integer, ForeignKey("subjects.id"))
    duration_minutes = Column(Integer, default=30)
    total_score = Column(Integer, default=100)
    pass_score = Column(Integer, default=60)
    question_count = Column(Integer, default=0)
    is_published = Column(Boolean, default=False)
    is_active = Column(Boolean, default=True)
    deadline = Column(DateTime, nullable=True)  # 作业截止时间
    allow_resubmit = Column(Boolean, default=False)  # 是否允许重做
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)
    creator = relationship("User")
    subject = relationship("Subject")
    exam_questions = relationship("ExamQuestion", back_populates="exam", cascade="all, delete-orphan")
    exam_records = relationship("ExamRecord", back_populates="exam", cascade="all, delete-orphan")
    __table_args__ = (
        Index('idx_exam_subject', 'subject_id'),
        Index('idx_exam_creator', 'creator_id'),
    )


class ExamQuestion(Base):
    """考试题目关联表（试卷中的每道题及其分值）"""
    __tablename__ = "exam_questions"
    id = Column(Integer, primary_key=True, index=True)
    exam_id = Column(Integer, ForeignKey("exams.id", ondelete="CASCADE"))
    question_id = Column(Integer, ForeignKey("questions.id", ondelete="CASCADE"))
    score = Column(Integer, default=5)
    sort_order = Column(Integer, default=0)
    exam = relationship("Exam", back_populates="exam_questions")
    question = relationship("Question")
    __table_args__ = (
        Index('idx_eq_exam', 'exam_id'),
        Index('idx_eq_question', 'question_id'),
    )


class ExamRecord(Base):
    """考试记录表（每次考试的结果）"""
    __tablename__ = "exam_records"
    id = Column(Integer, primary_key=True, index=True)
    exam_id = Column(Integer, ForeignKey("exams.id", ondelete="CASCADE"))
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    score = Column(Integer, default=0)
    total_score = Column(Integer, default=100)
    correct_count = Column(Integer, default=0)
    total_count = Column(Integer, default=0)
    time_spent_seconds = Column(Integer, default=0)
    is_passed = Column(Boolean, default=False)
    is_submitted = Column(Boolean, default=False)
    started_at = Column(DateTime, nullable=True)
    submitted_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.now)
    exam = relationship("Exam", back_populates="exam_records")
    user = relationship("User")
    answers = relationship("ExamAnswer", back_populates="record", cascade="all, delete-orphan")
    __table_args__ = (
        Index('idx_er_exam', 'exam_id'),
        Index('idx_er_user', 'user_id'),
        Index('idx_er_exam_user', 'exam_id', 'user_id'),
    )


class ExamAnswer(Base):
    """考试答题记录表（每道题的答案）"""
    __tablename__ = "exam_answers"
    id = Column(Integer, primary_key=True, index=True)
    record_id = Column(Integer, ForeignKey("exam_records.id", ondelete="CASCADE"))
    question_id = Column(Integer, ForeignKey("questions.id"))
    user_answer = Column(Text, default="")
    is_correct = Column(Boolean, default=False)
    score = Column(Integer, default=0)
    time_spent_seconds = Column(Integer, default=0)
    record = relationship("ExamRecord", back_populates="answers")
    question = relationship("Question")
    __table_args__ = (
        Index('idx_ea_record', 'record_id'),
    )


# ===== Sprint 12 新增表：每日任务 =====

class DailyTask(Base):
    """每日学习任务表"""
    __tablename__ = "daily_tasks"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    task_type = Column(String(50), nullable=False)  # review/practice/checkin/learn_new
    task_title = Column(String(200), nullable=False)
    task_detail = Column(Text, default="")  # JSON格式的详细信息
    estimated_minutes = Column(Integer, default=0)
    is_completed = Column(Boolean, default=False)
    completed_at = Column(DateTime, nullable=True)
    task_date = Column(String(10), nullable=False)  # "2026-03-27"
    sort_order = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.now)

    __table_args__ = (
        Index('idx_daily_task_user_date', 'user_id', 'task_date'),
        {'extend_existing': True}
    )


# ===== Sprint 13: 学习角色系统 =====

# 经验值记录表
class ExperienceLog(Base):
    __tablename__ = "experience_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    exp_change = Column(Integer, nullable=False)     # 经验值变化（正数=获得，负数=扣除）
    reason = Column(String(100), nullable=False)     # 原因：quiz_correct, feynman_create, study_minutes, checkin, review_complete 等
    detail = Column(Text, default="")                # 详细描述
    level_after = Column(Integer, default=1)         # 操作后等级
    created_at = Column(DateTime, default=datetime.now)

    user = relationship("User")

    __table_args__ = (
        Index('idx_exp_logs_user', 'user_id'),
        Index('idx_exp_logs_date', 'created_at'),
    )


# ===== Sprint 14: 自适应出题系统 =====

# 科目难度等级表
class UserDifficultyLevel(Base):
    __tablename__ = "user_difficulty_levels"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    subject_id = Column(Integer, ForeignKey("subjects.id"), nullable=False)
    difficulty_level = Column(Integer, default=3)  # 1-5，初始3
    consecutive_correct = Column(Integer, default=0)  # 连续答对次数
    consecutive_wrong = Column(Integer, default=0)    # 连续答错次数
    updated_at = Column(DateTime, default=datetime.now)

    user = relationship("User")
    subject = relationship("Subject")

    __table_args__ = (
        Index('idx_udl_user_subject', 'user_id', 'subject_id', unique=True),
    )





# ===== Sprint 14: 学习助手 + 学习目标 =====

# 助手建议已处理记录
class AssistantSuggestionDismissed(Base):
    __tablename__ = "assistant_suggestion_dismissed"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    suggestion_type = Column(String(50), nullable=False)  # review/weak/achievement/checkin/rest
    target_id = Column(Integer, default=0)  # 关联ID（如知识点ID）
    created_at = Column(DateTime, default=datetime.now)

    __table_args__ = (
        Index('idx_asd_user_type', 'user_id', 'suggestion_type'),
    )


# 学习目标表
class LearningGoal(Base):
    __tablename__ = "learning_goals"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    goal_type = Column(String(20), default="daily")  # daily/weekly
    target_minutes = Column(Integer, default=30)        # 每日学习分钟数
    target_questions = Column(Integer, default=20)      # 每日练习题数
    target_reviews = Column(Integer, default=5)         # 每日复习知识点数
    target_new_kp = Column(Integer, default=2)          # 每周新学知识点数（仅weekly）
    target_accuracy = Column(Integer, default=70)       # 每周目标正确率（仅weekly）
    updated_at = Column(DateTime, default=datetime.now)

    __table_args__ = (
        Index('idx_lg_user_type', 'user_id', 'goal_type', unique=True),
    )


# ===== 费曼学习历史记录 =====

class WrongQuestionRedoHistory(Base):
    """
    错题重做历史记录表
    
    记录学生每次费曼学习的完整过程：
    - 费曼讲解（第二步）
    - 重做答案（第三步）
    - AI评判结果（第四步）
    """
    __tablename__ = "wrong_question_redo_history"

    id = Column(Integer, primary_key=True, index=True)
    wrong_question_id = Column(Integer, ForeignKey("wrong_questions.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    
    # 费曼讲解内容
    explanation = Column(Text, default="")              # 学生讲解内容
    
    # 重做答案
    redo_answer = Column(Text, default="")              # 学生重做答案
    redo_answer_image_url = Column(String(500), default="")  # 重做答案图片
    
    # AI评判结果
    is_correct = Column(Boolean, default=False)         # AI判断是否正确
    ai_analysis = Column(Text, default="")               # AI详细分析（JSON格式）
    weakness_found = Column(Text, default="[]")          # 发现的薄弱点（JSON数组）
    guidance = Column(Text, default="")                  # AI学习建议
    encouragement = Column(Text, default="")             # AI鼓励语
    explanation_quality = Column(String(20), default="")  # 讲解质量评估
    explanation_feedback = Column(Text, default="")       # 讲解反馈
    
    # 学习时长（秒）
    study_duration_seconds = Column(Integer, default=0)  # 本次学习耗时
    
    created_at = Column(DateTime, default=datetime.now)

    # 关联
    wrong_question = relationship("WrongQuestion")
    user = relationship("User")

    __table_args__ = (
        Index('idx_wqrh_question', 'wrong_question_id'),
        Index('idx_wqrh_user', 'user_id'),
        Index('idx_wqrh_created', 'created_at'),
    )


# ===== 英语播放器：字幕缓存表 =====

class SubtitleCache(Base):
    """字幕缓存表 — 同一视频只调一次ASR，省钱省时"""
    __tablename__ = "subtitle_cache"

    id = Column(Integer, primary_key=True, index=True)
    file_hash = Column(String(16), unique=True, nullable=False, index=True)  # MD5前16位
    file_name = Column(String(255), default="")                               # 原始文件名
    file_size = Column(BigInteger, default=0)                                  # 字节数，辅助校验防碰撞
    duration = Column(Float, default=0.0)                                      # 视频时长（秒）
    subtitle_json = Column(JSON, default={})                                   # 字幕数据
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)       # 谁生成的
    created_at = Column(DateTime, default=datetime.now)

    # 关联
    creator = relationship("User")

    __table_args__ = (
        Index('idx_subtitle_cache_hash', 'file_hash'),
    )


# ===== 英语播放器：生词本 =====

class WordBook(Base):
    """生词本 — 播放器查词时收藏的单词"""
    __tablename__ = "word_book"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    word = Column(String(100), nullable=False)                    # 英文单词
    phonetic = Column(String(100), default="")                     # 音标
    translation = Column(Text, default="")                         # 中文释义
    context = Column(Text, default="")                             # 在哪句话里看到的
    video_hash = Column(String(16), default="")                    # 来源视频hash
    created_at = Column(DateTime, default=datetime.now)

    # 关联
    user = relationship("User")

    __table_args__ = (
        Index('idx_word_book_user', 'user_id'),
        Index('idx_word_book_user_word', 'user_id', 'word', unique=True),  # 同一用户不重复
    )


# ===== 艾宾浩斯遗忘曲线：每日复习快照表 =====

class DailyReview(Base):
    """每日复习快照表 — 记录每天的复习队列"""
    __tablename__ = "daily_reviews"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    wrong_question_id = Column(Integer, ForeignKey("wrong_questions.id", ondelete="CASCADE"), nullable=False)
    subject_id = Column(Integer, ForeignKey("subjects.id"), nullable=True)
    review_date = Column(String(10), nullable=False)  # "2026-04-17"
    is_completed = Column(Boolean, default=False)
    completed_at = Column(DateTime, nullable=True)

    # 关联
    user = relationship("User", back_populates="daily_reviews")
    wrong_question = relationship("WrongQuestion")
    subject = relationship("Subject", foreign_keys=[subject_id])

    __table_args__ = (
        # 唯一约束：同一用户同一错题同一天只出现一次
        Index('idx_daily_review_unique', 'user_id', 'wrong_question_id', 'review_date', unique=True),
        Index('idx_daily_review_user_date', 'user_id', 'review_date'),
    )









