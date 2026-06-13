"""
AI Provider 抽象基类
定义统一的AI服务接口，支持多厂商切换
"""
from abc import ABC, abstractmethod
from typing import Dict, List, Optional
from pydantic import BaseModel


class AIAnalysisResult(BaseModel):
    """AI解析结果统一格式"""
    solution_hints: List[str]      # 解题思路提示
    difficulty_points: List[str]   # 解题难点
    mistake_points: List[str]      # 易错点
    mistake_analysis: str = ""     # 错误原因分析（为什么做错了）
    analysis: str                  # 解析文本
    correct_answer: str = ""       # AI推断的正确答案
    success: bool = True
    error_message: str = ""


class AIBaseProvider(ABC):
    """AI Provider抽象基类"""
    
    def __init__(self, api_key: str, model: str = "", **kwargs):
        self.api_key = api_key
        self.model = model
        self.extra_config = kwargs
    
    @abstractmethod
    async def analyze_wrong_question(
        self,
        question_text: str,
        subject: str = "",
        user_answer: str = "",
        correct_answer: str = ""
    ) -> AIAnalysisResult:
        """
        解析错题，生成解题思路、难点、易错点
        
        Args:
            question_text: 题目内容
            subject: 科目（数学/语文/英语等）
            user_answer: 学生答案
            correct_answer: 正确答案
        
        Returns:
            AIAnalysisResult: 统一格式的解析结果
        """
        raise NotImplementedError(f"{self.__class__.__name__} 未实现 analyze_wrong_question 方法")
    
    @abstractmethod
    async def chat(self, messages: List[Dict[str, str]], **kwargs) -> str:
        """
        通用对话接口
        
        Args:
            messages: 消息列表 [{"role": "user", "content": "..."}]
        
        Returns:
            str: AI回复内容
        """
        raise NotImplementedError(f"{self.__class__.__name__} 未实现 chat 方法")
    
    async def translate(self, text: str, source_lang: str = "en", target_lang: str = "zh") -> str:
        """
        翻译接口
        
        Args:
            text: 待翻译文本
            source_lang: 源语言（默认英语）
            target_lang: 目标语言（默认中文）
        
        Returns:
            str: 翻译结果
        """
        lang_map = {
            "en": "英语",
            "zh": "中文",
            "jp": "日语",
            "kr": "韩语"
        }
        source_name = lang_map.get(source_lang, source_lang)
        target_name = lang_map.get(target_lang, target_lang)
        
        prompt = f"""请将以下{source_name}文本翻译成{target_name}，只返回翻译结果，不要添加任何其他说明：

{text}
"""
        
        try:
            result = await self.chat([{"role": "user", "content": prompt}])
            return result.strip()
        except Exception as e:
            print(f"翻译失败: {e}")
            return text  # 翻译失败返回原文
    
    def _build_analysis_prompt(
        self,
        question_text: str,
        subject: str = "",
        user_answer: str = "",
        correct_answer: str = ""
    ) -> str:
        """构建错题解析的Prompt（直接分析，给出完整解析）"""
        prompt = f"""你是一位经验丰富的{subject or '学科'}老师，请对以下错题进行详细解析。

【题目】
{question_text}
"""
        if user_answer:
            prompt += f"【学生的答案】\n{user_answer}\n\n"
        else:
            prompt += "【学生的答案】\n学生未作答（完全不会做，空白交卷）\n\n"
        
        if correct_answer:
            prompt += f"【正确答案】\n{correct_answer}\n\n"
        else:
            prompt += "【正确答案】\n未提供\n\n"

        prompt += """请按以下JSON格式输出分析结果：
{
    "solution_hints": ["解题步骤1", "解题步骤2", "解题步骤3"],
    "difficulty_points": ["难点1", "难点2"],
    "mistake_points": ["易错点1", "易错点2"],
    "mistake_analysis": "分析学生为什么做错（100-150字）",
    "analysis": "详细解析（200-400字，包含完整的解题过程和关键公式）",
    "correct_answer": "正确答案（如果能推断出，给出简洁的正确答案；无法推断则留空）"
}

关键要求：
1. solution_hints: 3-5个解题步骤提示，清晰明了
2. difficulty_points: 2-3个难点，指出这道题的难点所在
3. mistake_points: 2-3个易错点，指出常见错误
4. mistake_analysis: 100-150字，分析学生为什么做错。如果学生未作答，说明学生对相关知识点完全不会，需要从零开始学习
5. analysis: 200-400字详细解析，包含完整解题过程、关键公式和最终答案
6. correct_answer: 如果正确答案未提供，请根据题目推断出正确答案；如果已提供则直接使用
7. 输出必须是合法的JSON格式，不要包含其他内容"""

        return prompt
