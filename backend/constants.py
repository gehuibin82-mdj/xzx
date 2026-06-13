"""
统一常量定义模块
集中管理全项目共享的常量，避免重复定义和硬编码
"""

# ========== 学段映射 ==========
# 代码 -> 中文
STAGE_LABELS = {
    "primary": "小学",
    "middle": "初中",
    "high": "高中",
}

# 中文 -> 代码（反向映射）
STAGE_CODE_MAP = {
    "小学": "primary",
    "初中": "middle",
    "高中": "high",
}

# 各学段的固定科目配置（不允许随意新增）
STAGE_SUBJECTS = {
    "primary": ["语文", "数学", "英语", "道德与法治", "科学"],
    "middle":  ["语文", "数学", "英语", "物理", "化学", "生物", "历史", "地理", "道德与法治"],
    "high":    ["语文", "数学", "英语", "物理", "化学", "生物", "历史", "地理", "政治"],
}

# ========== 艾宾浩斯遗忘曲线间隔表（v5）==========
# 第N次完成后的复习间隔天数（5轮后完成）
EBBINGHAUS_INTERVAL_DAYS = [3, 7, 14, 30]

# ========== SM-2 间隔重复算法配置 ==========
SM2_MIN_EASINESS = 1.3
SM2_DEFAULT_EASINESS = 2.5
SM2_QUALITY_LABELS = {
    0: "完全忘了",
    1: "有印象但错了",
    2: "想了一会儿才对",
    3: "比较轻松",
    4: "秒答",
}
SM2_MASTERY_THRESHOLD = 5  # consecutive_correct 达到此值且 quality>=3 视为掌握

# ========== 艾宾浩斯每日复习上限 ==========
# 工作日/周末 每科上限
EBBINGHAUS_DAILY_LIMIT_WEEKDAY = 5
EBBINGHAUS_DAILY_LIMIT_WEEKEND = 5

# ========== 登录安全配置 ==========
MAX_LOGIN_ATTEMPTS = 5           # 连续失败阈值
LOGIN_LOCK_DURATION_SECONDS = 300  # 锁定时长：5分钟

# ========== 密码强度要求 ==========
PASSWORD_MIN_LENGTH = 8

# ========== 用户角色列表 ==========
VALID_ROLES = {"student", "admin", "parent", "teacher"}

# ========== 文件上传配置 ==========
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp"}
