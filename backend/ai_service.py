"""
AI服务统一入口
提供错题解析、学习助手对话等功能
支持用户级配置优先，全局配置兜底
"""
import json
from typing import Optional
from ai_providers import get_provider, AIAnalysisResult
from config import settings


class AIService:
    """AI服务类"""
    
    def __init__(self):
        self._providers_cache = {}  # 按key+provider缓存，避免重复创建
    
    def _get_provider(self, api_key: str = None, provider_name: str = None, model_name: str = None):
        """
        获取或初始化AI Provider
        
        优先级：参数传入 > settings配置
        """
        key = api_key or settings.AI_API_KEY
        name = provider_name or settings.AI_PROVIDER
        model = model_name or settings.AI_MODEL
        
        if not key:
            raise ValueError(f"AI API Key未配置，请在个人中心设置或设置环境变量 {settings.AI_API_KEY_ENV}")
        
        cache_key = f"{name}:{key[:8]}:{model}"
        if cache_key not in self._providers_cache:
            self._providers_cache[cache_key] = get_provider(
                provider_name=name,
                api_key=key,
                model=model
            )
        
        return self._providers_cache[cache_key]
    
    def get_provider_for_user(self, user):
        """根据用户配置获取Provider"""
        api_key = user.ai_api_key or settings.AI_API_KEY
        provider_name = user.ai_provider or settings.AI_PROVIDER
        model_name = user.ai_model or settings.AI_MODEL
        return self._get_provider(api_key, provider_name, model_name)
    
    async def analyze_wrong_question(
        self,
        question_text: str,
        subject: str = "",
        user_answer: str = "",
        correct_answer: str = "",
        user=None
    ) -> AIAnalysisResult:
        """
        AI解析错题
        
        Args:
            question_text: 题目内容
            subject: 科目
            user_answer: 学生答案
            correct_answer: 正确答案
            user: 当前用户对象（可选，用于获取用户级配置）
        
        Returns:
            AIAnalysisResult: 解析结果
        """
        if user:
            provider = self.get_provider_for_user(user)
        else:
            provider = self._get_provider()
        
        return await provider.analyze_wrong_question(
            question_text=question_text,
            subject=subject,
            user_answer=user_answer,
            correct_answer=correct_answer
        )
    
    def is_configured(self, user=None) -> bool:
        """检查AI是否已配置"""
        if user and user.ai_api_key:
            return True
        return bool(settings.AI_API_KEY)

    async def analyze_redo(
        self,
        question_text: str,
        correct_answer: str,
        student_redo_answer: str,
        original_wrong_answer: str = "",
        subject: str = "",
        knowledge_points: list = None,
        solution_hints: list = None,
        difficulty_points: list = None,
        mistake_points: list = None,
        analysis: str = "",
        student_explanation: str = "",
        user=None
    ) -> dict:
        """
        AI分析错题重做：费曼学习法输出验证环节。
        不仅对比答案，还要评估学生的讲解质量——能否给别人讲明白才是真懂了。

        Args:
            question_text: 题目内容
            correct_answer: 正确答案
            student_redo_answer: 学生本次重做的答案
            original_wrong_answer: 原始错误答案（可选）
            subject: 科目
            knowledge_points: 关联知识点列表
            solution_hints: 原有的解题思路
            difficulty_points: 原有的难点
            mistake_points: 原有的易错点
            analysis: 原有解析
            student_explanation: 学生的费曼讲解内容
            user: 当前用户对象

        Returns:
            dict: {
                is_correct: bool,
                analysis: str,
                weakness_found: list,
                guidance: str,
                encouragement: str,
                explanation_quality: str,   # 讲解质量评价
                explanation_feedback: str   # 讲解改进建议
            }
        """
        if user:
            provider = self.get_provider_for_user(user)
        else:
            provider = self._get_provider()

        # 构建分析 prompt
        kp_str = ""
        if knowledge_points:
            kp_str = "\n【相关知识点】\n" + "、".join(knowledge_points)

        hints_str = ""
        if solution_hints:
            hints_str = "\n【解题思路提示】\n" + "\n".join(f"- {h}" for h in solution_hints)

        diff_str = ""
        if difficulty_points:
            diff_str = "\n【解题难点】\n" + "\n".join(f"- {d}" for d in difficulty_points)

        mistake_str = ""
        if mistake_points:
            mistake_str = "\n【易错点】\n" + "\n".join(f"- {m}" for m in mistake_points)

        original_str = ""
        if original_wrong_answer:
            original_str = f"\n【原始错误答案】\n{original_wrong_answer}\n"

        existing_analysis = ""
        if analysis:
            existing_analysis = f"\n【参考解析】\n{analysis}\n"

        explanation_str = ""
        if student_explanation:
            explanation_str = f"\n【学生的费曼讲解】\n{student_explanation}\n（请评估ta的讲解质量：能不能给别人讲明白？核心思路讲清楚了吗？）"
        else:
            explanation_str = "\n【注意】学生没有写讲解内容，无法评估理解深度。"

        # 判断是否有正确答案
        has_correct_answer = bool(correct_answer and correct_answer.strip())
        
        # 根据是否有正确答案，构建不同的提示
        if has_correct_answer:
            answer_section = f"""【正确答案】
{correct_answer}"""
            answer_check_instruction = """
1. is_correct: 判断重做答案是否正确（或基本正确，允许表述方式不同但核心思路正确）"""
        else:
            answer_section = """【正确答案】
（暂未填写，请根据学生的讲解和解题过程评估ta的理解程度）"""
            answer_check_instruction = """
1. is_correct: 由于没有标准答案，请根据学生的讲解是否逻辑清晰、步骤完整来判断ta是否真正理解了这道题。
   - 如果讲解过程清晰、思路正确，可以判定为正确（true）
   - 如果讲解有明显错误或逻辑混乱，判定为错误（false）
   - 如果无法判断，可以给一个保守的判定（false），并在analysis中说明原因"""
        
        prompt = f"""你是一位温柔耐心的{subject or '学科'}老师，学生正在用费曼学习法复习一道之前做错的题。

费曼学习法的核心是"能不能给别人讲明白"。学生已经：看懂了解题思路 → 重新做了一遍 → 把这道题讲给别人听。请你仔细评估ta的学习成果。

【题目】
{question_text}
{kp_str}
{answer_section}
{original_str}
【学生本次重做答案】
{student_redo_answer}
{explanation_str}
{hints_str}
{diff_str}
{mistake_str}
{existing_analysis}

请按以下JSON格式输出分析结果：
{{
    "is_correct": true或false,
    "analysis": "详细的分析内容（200-300字）",
    "weakness_found": ["具体薄弱环节1", "具体薄弱环节2", "具体薄弱环节3"],
    "guidance": "详细的学习建议（100-200字）",
    "encouragement": "鼓励学生的一句话",
    "explanation_quality": "优秀/良好/一般/待加强",
    "explanation_feedback": "对讲解的评价和改进建议（50-100字）"
}}

请严格按照以下要求输出：
{answer_check_instruction}

2. analysis（最重要，200-300字，这是学生最需要看的部分）：
   - 如果答对了或讲解清晰：具体分析"你做对了是因为你掌握了xxx知识点/方法"，指出进步在哪里
   - 如果答错了或讲解有问题：必须明确指出"你错在了哪里"、"正确思路应该是什么"，比如：
     * "你的答案A是错的，这道题应该先xxx再xxx，你遗漏了xxx这一步"
     * "你选择了B，但正确答案是C。原因是你混淆了xxx概念，xxx和xxx的区别是..."
     * "你的计算过程在xxx步骤出错了，正确应该是xxx"
   - 不要只说"答错了"或"还需努力"这种空话，必须给出具体的、有信息量的分析
   - 用"你"来称呼学生，语气亲切但有指导性

3. weakness_found（2-3个，要具体，不要泛泛而谈）：
   - 不要写"对xxx理解不够"这种模糊的话
   - 要写具体的、可操作的问题，比如"混淆了一元一次方程和一元二次方程的解法"、"没有注意到题目中'至少'这个关键词"、"代数变形时符号处理有误"
   - 格式：["具体问题1", "具体问题2"]

4. guidance（100-200字，这是学生后续学习的关键指引）：
   - 必须明确告诉学生下一步该做什么
   - 推荐具体的知识点或题目类型来巩固
   - 可以建议类似的练习方向
   - 如果有相关知识点（从上面的信息中获取），明确写出来
   - 格式参考："建议你接下来：1. 复习xxx知识点的xxx方法... 2. 做几道类似xxx的题目来巩固... 3. 注意xxx这类题目中xxx的规律..."

5. encouragement: 一句温暖具体的话，适合中小学生

6. explanation_quality: 评估讲解质量（优秀=逻辑清晰核心突出/良好=基本讲清/一般=有遗漏/待加强=没抓住重点）

7. explanation_feedback: 50-100字，具体反馈哪里讲得好、哪里可以补充；如果没讲就鼓励ta下次试着讲一讲

8. 输出必须是合法的JSON格式，不要包含其他内容"""

        try:
            response = await provider.chat([
                {"role": "system", "content": "你是一位擅长费曼学习法、温柔耐心的教师。用JSON格式输出分析结果。"},
                {"role": "user", "content": prompt}
            ])

            # 解析 JSON 响应
            json_str = response.strip()
            if json_str.startswith("```"):
                lines = json_str.split("\n")
                json_lines = []
                in_block = False
                for line in lines:
                    if line.strip().startswith("```"):
                        if in_block:
                            break
                        in_block = True
                        continue
                    if in_block:
                        json_lines.append(line)
                json_str = "\n".join(json_lines)

            result = json.loads(json_str)

            return {
                "is_correct": bool(result.get("is_correct", False)),
                "analysis": result.get("analysis", ""),
                "weakness_found": result.get("weakness_found", []),
                "guidance": result.get("guidance", ""),
                "encouragement": result.get("encouragement", ""),
                "explanation_quality": result.get("explanation_quality", ""),
                "explanation_feedback": result.get("explanation_feedback", "")
            }

        except json.JSONDecodeError:
            return {
                "is_correct": False,
                "analysis": f"AI分析（原始回复）：{response}",
                "weakness_found": [],
                "guidance": "建议重新复习相关知识点，再做一次",
                "encouragement": "继续加油，每次尝试都是进步！",
                "explanation_quality": "",
                "explanation_feedback": ""
            }
    
    async def translate(
        self,
        text: str,
        source_lang: str = "en",
        target_lang: str = "zh",
        user=None
    ) -> str:
        """
        翻译文本
        
        Args:
            text: 待翻译文本
            source_lang: 源语言（默认英语）
            target_lang: 目标语言（默认中文）
            user: 当前用户对象（可选，用于获取用户级配置）
        
        Returns:
            str: 翻译结果
        """
        if user:
            provider = self.get_provider_for_user(user)
        else:
            provider = self._get_provider()
        
        return await provider.translate(text, source_lang, target_lang)
    
    async def translate_batch(
        self,
        texts: list,
        source_lang: str = "en",
        target_lang: str = "zh",
        user=None
    ) -> list:
        """
        批量翻译文本（使用OPUS-MT模型）
        """
        if not texts:
            return []

        try:
            import asyncio
            from opus_translation import opus_translation_service

            print(f"[翻译] 开始翻译 {len(texts)} 条文本, 模型就绪: {opus_translation_service.is_ready}", flush=True)
            translations = await asyncio.get_event_loop().run_in_executor(
                None,
                opus_translation_service.translate_batch,
                texts
            )
            print(f"[翻译] OPUS-MT翻译完成: {len(texts)} 条, 结果: {list(zip(texts[:3], translations[:3]))}", flush=True)
            return translations
        except Exception as e:
            print(f"[翻译] OPUS-MT翻译异常: {e}")
            import traceback
            traceback.print_exc()
            return texts


# 全局AI服务实例
ai_service = AIService()
