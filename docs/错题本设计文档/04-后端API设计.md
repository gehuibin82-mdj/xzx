# 后端API设计文档

## 一、技术栈
- **框架**：Python Flask
- **数据库**：MySQL (mysql-connector-python)
- **AI集成**：通义千问3 API、DeepSeek API
- **图片处理**：PIL/Pillow
- **JSON处理**：内置json模块

## 二、项目结构
```
app.py                    # 主应用文件
ai_handler.py             # AI调用处理
database.py               # 数据库操作
config.py                 # 配置文件
requirements.txt          # 依赖列表
static/                   # 静态文件
templates/                # 模板文件（可选）
```

## 三、API接口设计

### 3.1 错题管理接口

#### 1. 获取错题列表
```
GET /api/wrong-questions
参数：
- page: 页码 (默认1)
- limit: 每页数量 (默认20)
- subject: 科目筛选
- status: 状态筛选 (未掌握/已掌握)
- search: 关键词搜索

响应：
{
    "code": 200,
    "message": "success",
    "data": {
        "total": 25,
        "page": 1,
        "limit": 20,
        "questions": [
            {
                "id": 1,
                "subject": "数学",
                "question_text": "题目内容...",
                "difficulty": "中等",
                "status": "未掌握",
                "next_review": "2026-04-03 10:00:00",
                "review_count": 2,
                "create_time": "2026-04-01 09:00:00"
            }
        ]
    }
}
```

#### 2. 添加错题
```
POST /api/wrong-questions
Content-Type: multipart/form-data

参数：
- image: 图片文件 (必需)
- subject: 科目 (必需)
- difficulty: 难度 (可选)
- use_ai: 是否使用AI分析 (默认true)

响应：
{
    "code": 200,
    "message": "错题添加成功",
    "data": {
        "id": 1,
        "question_text": "AI识别的题目文字",
        "knowledge_points": ["知识点1", "知识点2"],
        "solution": "解题思路...",
        "difficulty_points": "易错点分析..."
    }
}
```

#### 3. 获取单个错题详情
```
GET /api/wrong-questions/<int:id>

响应：
{
    "code": 200,
    "data": {
        "id": 1,
        "subject": "数学",
        "question_image": "base64编码的图片或图片URL",
        "question_text": "题目内容...",
        "knowledge_points": ["二次函数", "最值问题"],
        "solution": "解题步骤...",
        "difficulty_points": "易错点...",
        "status": "未掌握",
        "difficulty": "中等",
        "create_time": "2026-04-01 09:00:00",
        "next_review": "2026-04-03 10:00:00",
        "review_count": 2,
        "reviews": [
            {
                "id": 1,
                "review_time": "2026-04-01 10:00:00",
                "result": "未掌握"
            }
        ]
    }
}
```

#### 4. 更新错题
```
PUT /api/wrong-questions/<int:id>
Content-Type: application/json

参数：
- subject: 科目 (可选)
- question_text: 题目文字 (可选)
- knowledge_points: 知识点 (可选)
- solution: 解题思路 (可选)
- difficulty_points: 易错点 (可选)
- status: 状态 (可选)
- difficulty: 难度 (可选)

响应：
{
    "code": 200,
    "message": "更新成功"
}
```

#### 5. 删除错题
```
DELETE /api/wrong-questions/<int:id>

响应：
{
    "code": 200,
    "message": "删除成功"
}
```

### 3.2 复习管理接口

#### 1. 获取今日复习任务
```
GET /api/today-review

响应：
{
    "code": 200,
    "data": {
        "count": 3,
        "questions": [
            {
                "id": 1,
                "subject": "数学",
                "question_text": "题目...",
                "review_count": 2,
                "last_review_time": "2026-04-01"
            }
        ]
    }
}
```

#### 2. 创建复习记录
```
POST /api/reviews
Content-Type: application/json

参数：
- question_id: 错题ID (必需)
- review_method: 复习方法 (费曼学习法/错题重做)
- feynman_step1: 第一步理解 (可选)
- feynman_step2: 第二步讲解 (可选)
- feynman_step3: 第三步检查 (可选)
- feynman_step4: 第四步简化 (可选)
- result: 复习结果 (掌握/未掌握)

响应：
{
    "code": 200,
    "message": "复习记录创建成功",
    "data": {
        "id": 1,
        "next_review": "2026-04-05 10:00:00",
        "ai_feedback": "AI评价内容..."
    }
}
```

#### 3. 获取复习记录
```
GET /api/reviews?question_id=<int>&page=1&limit=10

响应：
{
    "code": 200,
    "data": {
        "total": 5,
        "reviews": [
            {
                "id": 1,
                "review_time": "2026-04-01 10:00:00",
                "review_method": "费曼学习法",
                "result": "未掌握",
                "ai_feedback": "AI反馈..."
            }
        ]
    }
}
```

### 3.3 AI分析接口

#### 1. 分析图片中的题目
```
POST /api/ai/analyze-image
Content-Type: multipart/form-data

参数：
- image: 图片文件 (必需)
- subject: 科目 (可选，帮助AI更准确分析)

响应：
{
    "code": 200,
    "data": {
        "question_text": "识别出的题目文字",
        "knowledge_points": ["知识点1", "知识点2"],
        "solution": "解题思路和步骤",
        "difficulty_points": "难点和易错点",
        "estimated_difficulty": "中等"
    }
}
```

#### 2. 评价费曼学习讲解
```
POST /api/ai/evaluate-explanation
Content-Type: application/json

参数：
- question_text: 题目内容 (必需)
- student_explanation: 学生讲解 (必需)
- subject: 科目 (可选)

响应：
{
    "code": 200,
    "data": {
        "feedback": "讲解评价内容...",
        "score": 85,
        "improvement_suggestions": ["建议1", "建议2"],
        "understanding_level": "良好"
    }
}
```

#### 3. 获取知识点分析
```
POST /api/ai/analyze-knowledge
Content-Type: application/json

参数：
- question_text: 题目内容 (必需)
- student_answer: 学生答案 (可选)
- correct_answer: 正确答案 (可选)

响应：
{
    "code": 200,
    "data": {
        "related_points": ["知识点1", "知识点2"],
        "mastery_analysis": "掌握情况分析...",
        "learning_suggestions": "学习建议..."
    }
}
```

### 3.4 统计接口

#### 1. 获取总体统计
```
GET /api/stats/overview

响应：
{
    "code": 200,
    "data": {
        "total_questions": 25,
        "mastered_count": 8,
        "mastered_percentage": 32,
        "avg_review_count": 2.3,
        "avg_mastery_days": 5.2,
        "today_review_count": 3
    }
}
```

#### 2. 获取科目分布
```
GET /api/stats/subject-distribution

响应：
{
    "code": 200,
    "data": {
        "数学": {"count": 12, "percentage": 40, "mastered": 4},
        "语文": {"count": 8, "percentage": 32, "mastered": 3},
        "英语": {"count": 5, "percentage": 28, "mastered": 1}
    }
}
```

#### 3. 获取学习趋势
```
GET /api/stats/trend?days=7

响应：
{
    "code": 200,
    "data": {
        "dates": ["2026-03-25", "2026-03-26", ...],
        "new_questions": [2, 3, 1, 4, 2, 3, 1],
        "review_completed": [5, 4, 6, 3, 5, 4, 6],
        "mastered_questions": [1, 2, 1, 3, 2, 1, 2]
    }
}
```

#### 4. 获取知识点分析
```
GET /api/stats/knowledge-analysis

响应：
{
    "code": 200,
    "data": [
        {
            "point_name": "导数应用",
            "total_questions": 10,
            "wrong_count": 6,
            "mastery_rate": 40,
            "avg_review_count": 3.2
        }
    ]
}
```

## 四、数据库操作类设计

### 4.1 Database类
```python
class Database:
    def __init__(self, config):
        self.connection = mysql.connector.connect(**config)
        self.cursor = self.connection.cursor(dictionary=True)
    
    def get_wrong_questions(self, filters=None, page=1, limit=20):
        """获取错题列表"""
        pass
    
    def add_wrong_question(self, data):
        """添加错题"""
        pass
    
    def update_wrong_question(self, question_id, data):
        """更新错题"""
        pass
    
    def delete_wrong_question(self, question_id):
        """删除错题"""
        pass
    
    def add_review_record(self, data):
        """添加复习记录"""
        pass
    
    def get_today_review_tasks(self):
        """获取今日复习任务"""
        pass
    
    def get_statistics(self):
        """获取统计数据"""
        pass
```

### 4.2 AIHandler类
```python
class AIHandler:
    def __init__(self, qianwen_api_key, deepseek_api_key):
        self.qianwen_api_key = qianwen_api_key
        self.deepseek_api_key = deepseek_api_key
    
    def analyze_image(self, image_data, subject=None):
        """分析图片中的题目"""
        # 调用通义千问3或DeepSeek API
        pass
    
    def evaluate_explanation(self, question_text, explanation, subject=None):
        """评价学生讲解"""
        pass
    
    def analyze_knowledge_points(self, question_text, student_answer=None):
        """分析知识点"""
        pass
```

## 五、配置管理

### 5.1 config.py
```python
import os

class Config:
    # MySQL配置
    MYSQL_HOST = 'localhost'
    MYSQL_PORT = 3306
    MYSQL_USER = 'root'
    MYSQL_PASSWORD = 'your_password'
    MYSQL_DATABASE = 'wrong_question_db'
    
    # AI API配置
    QIANWEN_API_KEY = os.getenv('QIANWEN_API_KEY', '')
    DEEPSEEK_API_KEY = os.getenv('DEEPSEEK_API_KEY', '')
    
    # 应用配置
    SECRET_KEY = 'your_secret_key'
    UPLOAD_FOLDER = 'uploads'
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB
    
    # 遗忘曲线配置
    REVIEW_INTERVALS = [1, 2, 4, 7, 15, 30]  # 天
    
    @classmethod
    def get_mysql_config(cls):
        return {
            'host': cls.MYSQL_HOST,
            'port': cls.MYSQL_PORT,
            'user': cls.MYSQL_USER,
            'password': cls.MYSQL_PASSWORD,
            'database': cls.MYSQL_DATABASE
        }
```

## 六、错误处理

### 6.1 错误码定义
```python
ERROR_CODES = {
    200: '成功',
    400: '请求参数错误',
    401: '未授权',
    404: '资源不存在',
    500: '服务器内部错误',
    501: 'AI服务不可用',
    502: '数据库错误'
}
```

### 6.2 统一响应格式
```python
def make_response(code=200, message=None, data=None):
    if message is None:
        message = ERROR_CODES.get(code, '未知错误')
    
    return {
        'code': code,
        'message': message,
        'data': data
    }
```

## 七、安全考虑

### 7.1 输入验证
- 所有API参数都需要验证
- 防止SQL注入
- 文件上传类型和大小限制

### 7.2 错误信息
- 生产环境隐藏详细错误信息
- 记录错误日志
- 友好的错误提示

### 7.3 性能优化
- 数据库连接池
- 图片压缩处理
- API响应缓存

## 八、部署说明

### 8.1 环境要求
```bash
# Python 3.8+
# MySQL 5.7+
```

### 8.2 安装依赖
```bash
pip install -r requirements.txt
```

### 8.3 启动应用
```bash
# 开发模式
python app.py

# 生产模式 (使用gunicorn)
gunicorn -w 4 -b 0.0.0.0:5000 app:app
```

### 8.4 环境变量配置
```bash
export QIANWEN_API_KEY=your_key
export DEEPSEEK_API_KEY=your_key
export FLASK_ENV=production
```

---
*设计时间：2026年4月1日*
*版本：1.0*