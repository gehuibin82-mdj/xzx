from sqlalchemy import Column, Integer, String, DateTime, Text, ForeignKey, Boolean, Float, Index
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
    role = Column(String(20), default="student")  # admin 或 student
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.now)
    
    # cascade="all, delete-orphan"：删除用户时自动级联删除所有关联记录
    feynman_records = relationship("FeynmanRecord", back_populates="user", cascade="all, delete-orphan")
    wrong_questions = relationship("WrongQuestion", back_populates="user", cascade="all, delete-orphan")
    review_schedules = relationship("ReviewSchedule", back_populates="user", cascade="all, delete-orphan")
    study_logs = relationship("StudyLog", back_populates="user", cascade="all, delete-orphan")
    activities = relationship("UserActivity", back_populates="user", cascade="all, delete-orphan")

# 科目表
class Subject(Base):
    __tablename__ = "subjects"
    
    id = Column(Integer, primary_key=True, index=True)
    stage = Column(String(20), default="primary")  # primary=小学 middle=中学 high=高中
    name = Column(String(50), nullable=False)
    description = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.now)
    
    knowledge_points = relationship("KnowledgePoint", back_populates="subject")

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
    
    subject = relationship("Subject", back_populates="knowledge_points")
    feynman_records = relationship("FeynmanRecord", back_populates="knowledge_point")
    wrong_questions = relationship("WrongQuestion", back_populates="knowledge_point")
    review_schedules = relationship("ReviewSchedule", back_populates="knowledge_point")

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
    knowledge_point_id = Column(Integer, ForeignKey("knowledge_points.id"), nullable=True)
    question = Column(Text, nullable=False, default="")      # 题目内容
    image_url = Column(String(500), default="")              # 题目图片路径
    my_answer = Column(Text, default="")                     # 我的答案
    correct_answer = Column(Text, default="")                # 正确答案
    analysis = Column(Text, default="")                      # 解析
    is_mastered = Column(Boolean, default=False)
    status = Column(String(20), default="unmastered")
    created_at = Column(DateTime, default=datetime.now)
    
    user = relationship("User", back_populates="wrong_questions")
    knowledge_point = relationship("KnowledgePoint", back_populates="wrong_questions")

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
