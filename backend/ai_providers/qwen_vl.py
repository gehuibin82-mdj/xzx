"""
Qwen-VL 视觉识别 Provider
用于识别错题图片中的题目、公式、答案等内容
支持阿里云百炼平台 Qwen3-VL 系列模型
"""
import json
import httpx
from typing import Optional


# ===== 统一识别提示词（三种模式共用） =====
# 模式1 单图一键识别：直接使用本提示词
# 模式2 双图分离识别：函数内部在前方追加"图1是题目，图2是学生答案"的说明
# 模式3 单图智能分离：函数内部在前方追加"请区分打印体题目和手写答案"的说明
RECOGNIZE_PROMPT = """你是一位专业的试卷识别助手。请仔细识别图片中的错题内容。

请先判断图片内容类型：
- 只有题目（打印体或工整手写），没有学生作答痕迹 → 识别题目内容，user_answer和correct_answer填""
- 同时有题目和学生手写答案 → 自动区分题目和答案
- 有红笔批改或对号标记 → 将批改内容识别为正确答案

按以下JSON格式输出：
{
    "question_text": "题目完整内容（数学/物理/化学公式用LaTeX格式，如$x^2+2x-3=0$、$F=ma$、$2H_2O$）",
    "image_description": "配图描述（简洁描述图形/图表/电路图的外观结构、标注、符号，不含任何分析推理，200字以内）",
    "user_answer": "学生手写的错误答案（只识别学生写的实际内容，不分析对错）",
    "correct_answer": "标准答案（仅当图片中有红笔批改/印刷答案时识别填写；图片中无标准答案则填""）",
    "analysis": "错误原因简要分析（仅在能区分出学生答案时填写；无法区分则填空字符串）",
    "subject_guess": "科目名称",
    "knowledge_point_guess": "知识点名称",
    "question_type": "选择题/填空题/判断题/解答题/计算题/作图题/证明题",
    "exam_tags": ["考点标签1", "考点标签2"]
}

严格要求：
1. question_text 只包含题目本身，不混入学生答案或分析
2. image_description 只描述视觉元素（形状、结构、标注、符号），禁止写入任何分析、推理或解题思路，控制在200字以内
3. correct_answer 只填写图片中已有的标准答案（如红笔批改、印刷答案），如果图片中没有标准答案则填""
4. user_answer 只填写学生实际手写的内容，不要添加任何分析
5. 所有公式必须用LaTeX格式（$...$包裹）
6. exam_tags给出2-3个具体考点标签，不要泛泛的标签
7. 只输出JSON，不要任何其他内容"""


class QwenVLProvider:
    """通义千问视觉模型 - 识别错题图片"""

    API_BASE = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    DEFAULT_MODEL = "qwen3-vl-flash"

    def __init__(self, api_key: str, model: str = ""):
        self.api_key = api_key
        self.model = model or self.DEFAULT_MODEL

    async def recognize_wrong_question(
        self,
        image_path: str
    ) -> dict:
        """
        识别错题图片，返回结构化信息（题目/答案/科目/知识点）

        Args:
            image_path: 本地图片文件路径

        Returns:
            dict: {
                "question_text": str,
                "user_answer": str,
                "correct_answer": str,
                "subject_guess": str,
                "knowledge_point_guess": str,
                "question_type": str,
                "exam_tags": list[str]
            }
        """
        import base64

        # 读取图片并转base64（本地文件无公网URL）
        with open(image_path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode()

        # 推断MIME类型
        ext = image_path.lower().split(".")[-1]
        mime_map = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp", "gif": "image/gif"}
        mime = mime_map.get(ext, "image/jpeg")

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:{mime};base64,{b64}"}
                        },
                        {
                            "type": "text",
                            "text": RECOGNIZE_PROMPT
                        }
                    ]
                }
            ],
            "temperature": 0.1,  # 低温度，保证识别稳定性
            "max_tokens": 4000  # 增加token限制，避免截断
        }

        async with httpx.AsyncClient(timeout=300.0) as client:
            response = await client.post(
                f"{self.API_BASE}/chat/completions",
                headers=headers,
                json=payload
            )
            response.raise_for_status()
            data = response.json()

            content = data["choices"][0]["message"].get("content") or ""
            return self._parse_response(content)

    def _parse_response(self, response: str) -> dict:
        """解析Qwen-VL返回的JSON"""
        def extract_fields(data: dict) -> dict:
            return {
                "question_text": data.get("question_text", ""),
                "image_description": data.get("image_description", ""),
                "user_answer": data.get("user_answer", ""),
                "correct_answer": data.get("correct_answer", ""),
                "analysis": data.get("analysis", ""),
                "subject_guess": data.get("subject_guess", ""),
                "knowledge_point_guess": data.get("knowledge_point_guess", ""),
                "question_type": data.get("question_type", ""),
                "exam_tags": data.get("exam_tags", [])
            }

        try:
            content = response.strip()
            # AI可能包裹在markdown代码块中
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()

            data = json.loads(content)

            # 如果 question_text 本身是嵌套的JSON字符串，再次解析
            if isinstance(data.get("question_text"), str):
                inner_text = data.get("question_text", "").strip()
                if inner_text.startswith("{") and inner_text.endswith("}"):
                    try:
                        inner_data = json.loads(inner_text)
                        data = inner_data
                    except json.JSONDecodeError:
                        pass

            return extract_fields(data)
        except (json.JSONDecodeError, KeyError, IndexError) as e:
            # 解析失败，返回空结构
            return {
                "question_text": response.strip() if response else "",
                "image_description": "",
                "user_answer": "",
                "correct_answer": "",
                "analysis": "",
                "subject_guess": "",
                "knowledge_point_guess": "",
                "question_type": "",
                "exam_tags": [],
                "parse_error": str(e)
            }


# 识别学生答案图片的Prompt
RECOGNIZE_ANSWER_PROMPT = """你是一位专业的试卷识别助手。请识别这张学生作答图片中的答案内容。

只需要识别学生的答案内容，按以下JSON格式输出：
{
    "answer_text": "学生写的答案内容（数学/物理/化学公式用LaTeX格式，如$x^2+2x-3=0$、$F=ma$、$2H_2+O_2=2H_2O$）"
}

严格要求：
1. 所有公式必须用LaTeX格式（$...$包裹），包括上下标、分数、根号、希腊字母
2. 化学方程式下标用_，如$H_2O$，分数用\\frac{}{}，根号用\\sqrt{}
3. 只输出JSON，不要任何其他内容
4. 如果是计算题，识别完整的计算过程
5. 如果是解答题，识别完整的解答内容"""


async def recognize_answer_image(api_key: str, image_path: str, model: str = "qwen3-vl-flash") -> str:
    """
    识别学生答案图片，返回答案文本

    Args:
        api_key: API Key
        image_path: 本地图片文件路径
        model: 模型名称

    Returns:
        str: 识别出的答案文本
    """
    import base64

    # 读取图片并转base64
    with open(image_path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode()

    # 推断MIME类型
    ext = image_path.lower().split(".")[-1]
    mime_map = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp", "gif": "image/gif"}
    mime = mime_map.get(ext, "image/jpeg")

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    payload = {
        "model": model,
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:{mime};base64,{b64}"}
                    },
                    {
                        "type": "text",
                        "text": RECOGNIZE_ANSWER_PROMPT
                    }
                ]
            }
        ],
        "temperature": 0.1,
        "max_tokens": 2000
    }

    async with httpx.AsyncClient(timeout=60.0) as client:
        response = await client.post(
            f"https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
            headers=headers,
            json=payload
        )
        response.raise_for_status()
        data = response.json()

        content = data["choices"][0]["message"].get("content") or ""
        try:
            # 清理可能的markdown代码块
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()

            result = json.loads(content)
            return result.get("answer_text", "")
        except (json.JSONDecodeError, KeyError):
            # 解析失败，返回原始内容
            return content.strip()


# 智能分离识别的Prompt
RECOGNIZE_SINGLE_SEPARATE_PROMPT = """请识别这张图片中的内容，区分题目和学生答案：
- 题目：通常是印刷体，包含问题描述、图表、表格等
- 学生答案：通常是手写体，包含计算过程、作答内容

按以下JSON格式输出：
{
    "question_text": "题目内容（数学/物理/化学公式用LaTeX格式）",
    "image_description": "配图描述（简洁描述图形/图表的外观结构、标注、符号，200字以内）",
    "user_answer": "学生手写的答案内容",
    "correct_answer": "",
    "analysis": "",
    "subject_guess": "科目名称",
    "knowledge_point_guess": "知识点名称",
    "question_type": "题目类型",
    "exam_tags": ["考点标签1", "考点标签2"]
}

严格要求：
1. 只输出JSON，不要任何其他内容
2. 所有公式必须用LaTeX格式（$...$包裹）
3. 准确区分题目和学生答案"""


async def recognize_single_image_question_answer(api_key: str, image_path: str, model: str = "qwen3-vl-flash") -> dict:
    """
    从一张图片中同时识别题目和学生答案（智能分离）

    Args:
        api_key: API Key
        image_path: 本地图片文件路径
        model: 模型名称

    Returns:
        dict: 识别结果
    """
    import base64

    # 读取图片并转base64
    with open(image_path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode()

    # 推断MIME类型
    ext = image_path.lower().split(".")[-1]
    mime_map = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp", "gif": "image/gif"}
    mime = mime_map.get(ext, "image/jpeg")

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    payload = {
        "model": model,
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:{mime};base64,{b64}"}
                    },
                    {
                        "type": "text",
                        "text": RECOGNIZE_SINGLE_SEPARATE_PROMPT
                    }
                ]
            }
        ],
        "temperature": 0.1,
        "max_tokens": 4000
    }

    async with httpx.AsyncClient(timeout=120.0) as client:
        response = await client.post(
            f"https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
            headers=headers,
            json=payload
        )
        response.raise_for_status()
        data = response.json()

        content = data["choices"][0]["message"].get("content") or ""
        try:
            # 清理可能的markdown代码块
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()

            result = json.loads(content)
            return {
                "question_text": result.get("question_text", ""),
                "image_description": result.get("image_description", ""),
                "user_answer": result.get("user_answer", ""),
                "correct_answer": result.get("correct_answer", ""),
                "analysis": result.get("analysis", ""),
                "subject_guess": result.get("subject_guess", ""),
                "knowledge_point_guess": result.get("knowledge_point_guess", ""),
                "question_type": result.get("question_type", ""),
                "exam_tags": result.get("exam_tags", [])
            }
        except (json.JSONDecodeError, KeyError) as e:
            import logging
            logging.getLogger(__name__).error(f"解析失败: {e}")
            return {
                "question_text": "AI识别失败，请手动填写",
                "image_description": "",
                "user_answer": "",
                "correct_answer": "",
                "analysis": "",
                "subject_guess": "",
                "knowledge_point_guess": "",
                "question_type": "",
                "exam_tags": []
            }


# 双图识别的前缀
RECOGNIZE_MULTI_PREFIX = """以下是2张图片：
- 图1：题目图片
- 图2：学生答案图片

请仔细识别图1的题目内容和图2的学生作答内容，区分清楚。

"""


async def recognize_multi_images(api_key: str, question_image_path: str, answer_image_path: str, model: str = "qwen3-vl-flash") -> dict:
    """
    同时识别题目图片和学生答案图片，并生成AI分析（一步到位）

    Args:
        api_key: API Key
        question_image_path: 题目图片本地路径
        answer_image_path: 答案图片本地路径
        model: 模型名称

    Returns:
        dict: 识别结果 + AI分析
    """
    import base64

    def image_to_base64(path: str) -> tuple:
        with open(path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode()
        ext = path.lower().split(".")[-1]
        mime_map = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp", "gif": "image/gif"}
        return b64, mime_map.get(ext, "image/jpeg")

    q_b64, q_mime = image_to_base64(question_image_path)
    a_b64, a_mime = image_to_base64(answer_image_path)

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    payload = {
        "model": model,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "第一张图片是题目："},
                    {"type": "image_url", "image_url": {"url": f"data:{q_mime};base64,{q_b64}"}},
                    {"type": "text", "text": "第二张图片是学生的答案："},
                    {"type": "image_url", "image_url": {"url": f"data:{a_mime};base64,{a_b64}"}},
                    {"type": "text", "text": RECOGNIZE_MULTI_PREFIX + RECOGNIZE_PROMPT}
                ]
            }
        ],
        "temperature": 0.1,
        "max_tokens": 4000  # 增加token限制，避免截断  # 只识别文字，不需要太多token
    }

    async with httpx.AsyncClient(timeout=120.0) as client:  # 增加超时时间到120秒
        response = await client.post(
            "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
            headers=headers,
            json=payload
        )
        response.raise_for_status()
        data = response.json()

        content = data["choices"][0]["message"].get("content") or ""
        # 解析JSON
        try:
            # 清理可能的markdown代码块包裹
            cleaned_content = content.strip()
            if "```json" in cleaned_content:
                cleaned_content = cleaned_content.split("```json")[1].split("```")[0].strip()
            elif "```" in cleaned_content:
                cleaned_content = cleaned_content.split("```")[1].split("```")[0].strip()
            
            # 尝试提取JSON（可能前后有其他文本）
            if cleaned_content.startswith("{"):
                json_str = cleaned_content
            else:
                # 尝试找到第一个{和最后一个}
                start = cleaned_content.find("{")
                end = cleaned_content.rfind("}") + 1
                if start != -1 and end > start:
                    json_str = cleaned_content[start:end]
                else:
                    json_str = cleaned_content
            
            result = json.loads(json_str)
            
            # 如果 question_text 本身是嵌套的JSON字符串，再次解析
            if isinstance(result.get("question_text"), str):
                inner_text = result.get("question_text", "").strip()
                if inner_text.startswith("{") and inner_text.endswith("}"):
                    try:
                        inner_data = json.loads(inner_text)
                        result = inner_data
                    except json.JSONDecodeError:
                        pass
            
            # 验证必需字段
            if not result.get("question_text"):
                raise ValueError("缺少question_text字段")
            
            return {
                "question_text": result.get("question_text", ""),
                "image_description": result.get("image_description", ""),
                "user_answer": result.get("user_answer", ""),
                "correct_answer": result.get("correct_answer", ""),
                "analysis": result.get("analysis", ""),
                "subject_guess": result.get("subject_guess", ""),
                "knowledge_point_guess": result.get("knowledge_point_guess", ""),
                "question_type": result.get("question_type", ""),
                "exam_tags": result.get("exam_tags", []),
            }
        except (json.JSONDecodeError, KeyError, ValueError) as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"JSON解析失败: {e}")
            logger.error(f"原始内容: {content[:500]}")
            
            # 尝试从原始内容中提取有用信息
            return {
                "question_text": "AI识别失败，请手动填写。原始输出：" + content[:200],
                "image_description": "",
                "user_answer": "",
                "correct_answer": "",
                "analysis": "",
                "subject_guess": "",
                "knowledge_point_guess": "",
                "question_type": "",
                "exam_tags": [],
                "parse_error": str(e)
            }