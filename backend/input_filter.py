"""
输入内容过滤模块
XSS/SQL注入防护，敏感词过滤

使用方法：
    from input_filter import sanitize_input, sanitize_html_content

    # 清理用户输入（标题、昵称等短文本）
    clean_title = sanitize_input(user_input)

    # 清理HTML内容（帖子正文、评论等富文本）
    clean_content = sanitize_html_content(user_html)
"""
import re
import html as html_module


# ========== XSS 防护 ==========

# 危险的HTML标签和属性黑名单
DANGEROUS_TAGS = re.compile(
    r'<\s*/?\s*(script|iframe|object|embed|applet|form|input|style|link|meta|base)[^>]*>',
    re.IGNORECASE
)

# JavaScript 事件处理器属性
DANGEROUS_EVENT_ATTRS = re.compile(
    r'\s+on\w+\s*=\s*["\']?[^"\'>]*["\']?',
    re.IGNORECASE
)

# javascript: 和 vbscript: 协议
DANGEROUS_PROTOCOLS = re.compile(
    r'(javascript|vbscript|data)\s*:',
    re.IGNORECASE
)

# HTML 注释（可能包含条件注释攻击）
HTML_COMMENTS = re.compile(r'<!--.*?-->', re.DOTALL)


def sanitize_input(text: str) -> str:
    """
    清理用户输入，防止XSS攻击。
    适用于：标题、昵称、搜索关键词等短文本。

    处理：
    1. 移除所有HTML标签
    2. 移除危险协议
    3. HTML实体编码特殊字符
    """
    if not text:
        return ""

    # 移除危险协议
    text = DANGEROUS_PROTOCOLS.sub('', text)

    # 移除所有HTML标签
    text = re.sub(r'<[^>]+>', '', text)

    # HTML实体编码（防止绕过）
    text = html_module.escape(text, quote=True)

    return text.strip()


def sanitize_html_content(text: str) -> str:
    """
    清理富文本内容，保留基本格式但移除危险元素。
    适用于：帖子正文、评论等需要保留基本格式的文本。

    保留的标签：<p>, <br>, <b>, <strong>, <i>, <em>, <u>, <s>, <a>,
              <ul>, <ol>, <li>, <h1>-<h6>, <blockquote>, <pre>, <code>,
              <img>, <span>, <div>

    处理：
    1. 移除危险标签（script, iframe, form, input等）
    2. 移除事件处理器属性（onclick, onerror等）
    3. 移除危险协议链接
    4. 移除HTML注释
    """
    if not text:
        return ""

    # 移除HTML注释
    text = HTML_COMMENTS.sub('', text)

    # 移除危险标签
    text = DANGEROUS_TAGS.sub('', text)

    # 移除事件处理器属性
    text = DANGEROUS_EVENT_ATTRS.sub('', text)

    # 移除危险协议（在href和src属性中）
    def clean_dangerous_protocol(match):
        prefix = match.group(1)
        protocol = match.group(2)
        # 只保留 http/https/相对路径
        if protocol.lower() in ('http', 'https', ''):
            return match.group(0)
        return f'{prefix}="#"'
    text = re.sub(
        r'((?:href|src)\s*=\s*["\'])(javascript|vbscript|data)(:[^"\'>]*)',
        clean_dangerous_protocol,
        text,
        flags=re.IGNORECASE
    )

    return text.strip()


# ========== SQL 注入防护 ==========

# 常见SQL注入关键词
SQL_INJECTION_PATTERNS = [
    re.compile(r"(\b(union\s+(all\s+)?select)\b)", re.IGNORECASE),
    re.compile(r"(\b(drop|alter|truncate|delete\s+from|insert\s+into|update\s+.+\s+set)\b\s)", re.IGNORECASE),
    re.compile(r"(\b(exec|execute|xp_cmdshell|sp_)\b)", re.IGNORECASE),
    re.compile(r"('--|;--|/\*|\*/|;\s*$)", re.IGNORECASE),
    re.compile(r"(\b(or|and)\s+\d+\s*=\s*\d+)", re.IGNORECASE),
    re.compile(r"(\bor\b\s+['\"].*['\"]\s*=\s*['\"])", re.IGNORECASE),
    re.compile(r"(\band\b\s+['\"].*['\"]\s*=\s*['\"])", re.IGNORECASE),
]


def check_sql_injection(text: str) -> bool:
    """
    检查文本是否可能包含SQL注入。
    返回 True 表示检测到可疑内容。

    注意：这是辅助检测，不能替代参数化查询。
    SQLAlchemy 的 ORM 已经提供了参数化查询保护。
    """
    if not text:
        return False

    for pattern in SQL_INJECTION_PATTERNS:
        if pattern.search(text):
            return True
    return False


# ========== 敏感词过滤 ==========

# 常见敏感词列表（可根据需要扩展）
SENSITIVE_WORDS = [
    # 可以在这里添加需要过滤的敏感词
]


def filter_sensitive_words(text: str, replacement: str = "***") -> str:
    """
    过滤敏感词。
    
    参数:
        text: 待过滤文本
        replacement: 替换字符，默认 ***
    """
    if not text or not SENSITIVE_WORDS:
        return text

    for word in SENSITIVE_WORDS:
        if word in text:
            text = text.replace(word, replacement)

    return text


# ========== 综合清理函数 ==========

def clean_user_input(text: str, allow_html: bool = False) -> str:
    """
    综合清理用户输入。
    
    参数:
        text: 用户输入文本
        allow_html: 是否允许HTML（帖子正文等设为True）
    
    返回:
        清理后的安全文本
    """
    if not text:
        return ""

    if allow_html:
        text = sanitize_html_content(text)
    else:
        text = sanitize_input(text)

    text = filter_sensitive_words(text)

    return text
