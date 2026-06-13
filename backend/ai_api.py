"""
AI辅助 API 路由
提供错题AI解析、学习助手对话、视觉识别等功能
"""
import os
import re
import time
import json
import uuid
import logging
import threading
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from pydantic import BaseModel, Field
from typing import Optional, List

import auth
import models
from database import get_db
from sqlalchemy.orm import Session
from ai_service import ai_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/ai", tags=["AI辅助"])


class WrongQuestionAnalyzeRequest(BaseModel):
    """错题解析请求"""
    question_text: str = Field(default="", description="题目内容")
    image_url: str = Field(default="", description="题目图片URL（已上传到服务器的路径）")
    subject: str = Field(default="", description="科目（数学/语文/英语等）")
    user_answer: str = Field(default="", description="学生答案")
    correct_answer: str = Field(default="", description="正确答案")


class WrongQuestionAnalyzeResponse(BaseModel):
    """错题解析响应"""
    solution_hints: List[str] = Field(default=[], description="解题思路提示")
    difficulty_points: List[str] = Field(default=[], description="解题难点")
    mistake_points: List[str] = Field(default=[], description="易错点")
    mistake_analysis: str = Field(default="", description="错误原因分析")
    analysis: str = Field(default="", description="解析文本")
    stage: str = Field(default="", description="匹配到的学段代码(primary/middle/high)")
    subject_id: int = Field(default=0, description="匹配到的科目ID")
    knowledge_point_id: int = Field(default=0, description="匹配到的知识点ID")
    exam_tags: List[str] = Field(default=[], description="考点标签")
    question_text: str = Field(default="", description="识别出的题目文本")
    my_answer: str = Field(default="", description="识别出的学生答案")
    correct_answer: str = Field(default="", description="识别出的正确答案")
    success: bool = Field(default=True, description="是否成功")
    error_message: str = Field(default="", description="错误信息")


class AIConfigCheckResponse(BaseModel):
    """AI配置检查响应"""
    configured: bool = Field(..., description="是否已配置")
    provider: str = Field(..., description="当前Provider")
    model: str = Field(..., description="当前模型")


class UserAISettingRequest(BaseModel):
    """用户AI设置请求"""
    ai_api_key: str = Field(default="", description="API Key")
    ai_provider: str = Field(default="deepseek", description="AI Provider: deepseek/qwen/hunyuan")
    ai_model: str = Field(default="", description="模型名称")


class UserAISettingResponse(BaseModel):
    """用户AI设置响应"""
    ai_api_key_masked: str = Field(default="", description="API Key（脱敏）")
    ai_provider: str = Field(default="", description="AI Provider")
    ai_model: str = Field(default="", description="模型名称")
    global_configured: bool = Field(default=False, description="系统全局是否配置了AI")
    global_provider: str = Field(default="", description="系统全局Provider")


@router.get("/config-check", response_model=AIConfigCheckResponse)
def check_ai_config(
    current_user: models.User = Depends(auth.get_current_user)
):
    """检查AI是否已配置（优先用户配置，其次全局配置）"""
    from config import settings
    provider = current_user.ai_provider or settings.AI_PROVIDER
    model = current_user.ai_model or settings.AI_MODEL
    api_key = current_user.ai_api_key or settings.AI_API_KEY
    return AIConfigCheckResponse(
        configured=bool(api_key),
        provider=provider,
        model=model
    )


@router.get("/user-settings", response_model=UserAISettingResponse)
def get_user_ai_settings(
    current_user: models.User = Depends(auth.get_current_user)
):
    """获取用户AI设置"""
    from config import settings
    # 脱敏显示API Key
    key = current_user.ai_api_key or ""
    if key and len(key) > 8:
        masked = key[:4] + "****" + key[-4:]
    else:
        masked = key

    return UserAISettingResponse(
        ai_api_key_masked=masked,
        ai_provider=current_user.ai_provider or "",
        ai_model=current_user.ai_model or "",
        global_configured=bool(settings.AI_API_KEY),
        global_provider=settings.AI_PROVIDER
    )


@router.put("/user-settings")
def save_user_ai_settings(
    req: UserAISettingRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """保存用户AI设置"""
    # 如果传了空key但有旧key，保留旧key（前端脱敏回传的情况）
    if req.ai_api_key and "****" not in req.ai_api_key:
        current_user.ai_api_key = req.ai_api_key.strip()
    # 如果传了空provider或model，清空（用全局配置）
    current_user.ai_provider = req.ai_provider.strip() if req.ai_provider else ""
    current_user.ai_model = req.ai_model.strip() if req.ai_model else ""
    
    db.commit()
    return {"success": True, "message": "AI设置已保存"}


@router.post("/test-connection")
async def test_ai_connection(
    current_user: models.User = Depends(auth.get_current_user)
):
    """测试AI连接是否正常"""
    from config import settings
    api_key = current_user.ai_api_key or settings.AI_API_KEY
    provider_name = current_user.ai_provider or settings.AI_PROVIDER
    model_name = current_user.ai_model or settings.AI_MODEL
    
    if not api_key:
        raise HTTPException(status_code=400, detail="请先设置API Key")
    
    try:
        from ai_providers import get_provider
        provider = get_provider(provider_name, api_key, model_name)
        reply = await provider.chat([
            {"role": "user", "content": "请回复两个字：正常"}
        ])
        return {"success": True, "message": f"AI连接正常，回复：{reply}"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"连接失败: {str(e)}")


@router.post("/analyze-wrong-question", response_model=WrongQuestionAnalyzeResponse)
async def analyze_wrong_question(
    req: WrongQuestionAnalyzeRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """
    AI解析错题
    
    根据题目内容/图片、学生答案、正确答案，自动生成：
    - 解题思路提示
    - 解题难点分析
    - 易错点提示
    - 详细解析
    - 科目/知识点匹配（如果有图片URL）
    """
    from config import settings as cfg

    # 检查AI是否已配置（优先用户配置，其次全局配置）
    if not ai_service.is_configured(current_user):
        raise HTTPException(
            status_code=503,
            detail="AI服务未配置，请在个人中心设置AI API Key"
        )

    effective_question_text = req.question_text
    original_question_text = req.question_text  # 保存原始题目文本（纯题目）
    stage = ""
    subject_id = 0
    knowledge_point_id = 0
    exam_tags = []
    recognized_my_answer = ""
    recognized_correct_answer = ""
    image_description = ""  # 保存图片描述

    # 如果有图片URL但没有题目文本，用视觉模型识别
    if req.image_url and (not req.question_text or len(req.question_text) < 5):
        vision_key = current_user.vision_api_key or cfg.VISION_API_KEY
        if vision_key:
            try:
                # 将image_url转为本地文件路径
                local_path = os.path.join(cfg.BASE_DIR, req.image_url.lstrip("/"))
                if os.path.exists(local_path):
                    vision_model = current_user.vision_model or "qwen3-vl-flash"
                    from ai_providers.qwen_vl import QwenVLProvider
                    vl_provider = QwenVLProvider(api_key=vision_key, model=vision_model)
                    recognize_result = await vl_provider.recognize_wrong_question(local_path)

                    if recognize_result.get("question_text"):
                        effective_question_text = recognize_result["question_text"]
                        original_question_text = recognize_result["question_text"]  # 保存纯题目
                    if recognize_result.get("image_description"):
                        image_description = recognize_result["image_description"]  # 保存图片描述
                        # 为Deepseek创建包含图片描述的有效问题文本
                        effective_question_text = f"{effective_question_text}\n\n【图片描述】：{image_description}"
                    recognized_my_answer = recognize_result.get("user_answer", "")
                    recognized_correct_answer = recognize_result.get("correct_answer", "")

                    # 学生答案与正确答案去重：如果AI误将正确答案识别为学生答案，清空学生答案
                    if recognized_my_answer and recognized_correct_answer:
                        if recognized_my_answer.strip() == recognized_correct_answer.strip():
                            recognized_my_answer = ""

                    # 匹配学段、科目和知识点
                    stage = _fuzzy_match_grade_level(db, recognize_result.get("grade_level_guess", ""))
                    subject_id = _fuzzy_match_subject(db, recognize_result.get("subject_guess", ""))
                    knowledge_point_id = _fuzzy_match_knowledge_point(db, recognize_result.get("knowledge_point_guess", ""))
                    exam_tags = recognize_result.get("exam_tags", [])
            except Exception as e:
                import logging
                logging.getLogger(__name__).warning(f"Vision recognition failed: {e}")

    # 如果仍然没有题目文本，返回空结果
    if not effective_question_text:
        return WrongQuestionAnalyzeResponse(
            success=False,
            error_message="题目内容为空，无法解析"
        )

    # 如果没有通过图片识别到学段/科目/知识点，尝试从文本中推断
    if not stage or subject_id == 0 or knowledge_point_id == 0:
        try:
            # 调用AI推断学段、科目和知识点
            from ai_providers import get_provider
            provider = get_provider(
                current_user.ai_provider or cfg.AI_PROVIDER,
                current_user.ai_api_key or cfg.AI_API_KEY,
                current_user.ai_model or cfg.AI_MODEL
            )
            infer_prompt = f"""根据以下题目内容，推断学段、科目和知识点：
题目：{effective_question_text[:500]}

请以JSON格式返回：
{{"grade_level_guess": "学段", "subject_guess": "科目名称", "knowledge_point_guess": "知识点名称", "exam_tags": ["考点1", "考点2"]}}

学段可选：小学、初中、高中
科目可选：数学、物理、化学、生物、语文、英语、历史、道德与法治
只返回JSON，不要其他内容。"""
            infer_reply = await provider.chat([{"role": "user", "content": infer_prompt}])
            import json
            import re
            json_match = re.search(r'\{[^}]+\}', infer_reply)
            if json_match:
                infer_data = json.loads(json_match.group())
                if not stage:
                    stage = _fuzzy_match_grade_level(db, infer_data.get("grade_level_guess", ""))
                if subject_id == 0:
                    subject_id = _fuzzy_match_subject(db, infer_data.get("subject_guess", ""))
                if knowledge_point_id == 0:
                    knowledge_point_id = _fuzzy_match_knowledge_point(db, infer_data.get("knowledge_point_guess", ""))
                if not exam_tags:
                    exam_tags = infer_data.get("exam_tags", [])
        except Exception as e:
            import logging
            logging.getLogger(__name__).warning(f"Grade/Subject/KP inference failed: {e}")

    try:
        result = await ai_service.analyze_wrong_question(
            question_text=effective_question_text,
            subject=req.subject,
            user_answer=req.user_answer,
            correct_answer=req.correct_answer,
            user=current_user  # 传入用户，优先用用户配置
        )

        return WrongQuestionAnalyzeResponse(
            solution_hints=result.solution_hints,
            difficulty_points=result.difficulty_points,
            mistake_points=result.mistake_points,
            mistake_analysis=result.mistake_analysis,
            analysis=result.analysis,
            stage=stage,
            subject_id=subject_id,
            knowledge_point_id=knowledge_point_id,
            exam_tags=exam_tags,
            question_text=original_question_text,  # 返回纯题目文本
            my_answer=recognized_my_answer,
            correct_answer=recognized_correct_answer or result.correct_answer or "",
            success=result.success,
            error_message=result.error_message
        )

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"AI解析失败: {str(e)}"
        )


# ========== 错题重做AI分析 ==========

class RedoAnalyzeRequest(BaseModel):
    """错题重做分析请求"""
    wrong_question_id: int = Field(..., description="错题ID")
    student_redo_answer: str = Field(..., description="学生本次重做的答案", min_length=1)
    student_explanation: str = Field(default="", description="学生口头讲解/解题思路说明（费曼输出）")


@router.post("/analyze-redo")
async def analyze_redo_answer(
    req: RedoAnalyzeRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """
    AI分析错题重做结果（费曼学习法 - 输出验证环节）

    接收学生重做答案和讲解，与正确答案对比：
    - 判断对错
    - 分析思路偏差
    - 找出薄弱环节
    - 给出引导建议
    """
    if not ai_service.is_configured(current_user):
        raise HTTPException(
            status_code=503,
            detail="AI服务未配置，请在个人中心设置AI API Key"
        )

    # 查询错题
    wq = db.query(models.WrongQuestion).filter(
        models.WrongQuestion.id == req.wrong_question_id
    ).first()
    if not wq:
        raise HTTPException(status_code=404, detail="错题不存在")
    if wq.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="无权操作他人的错题")

    # 获取科目名
    subject_name = ""
    if wq.subject:
        subject_name = wq.subject.name
    elif wq.knowledge_point and wq.knowledge_point.subject:
        subject_name = wq.knowledge_point.subject.name

    # 获取知识点标题列表
    kp_titles = []
    if wq.knowledge_point:
        kp_titles.append(wq.knowledge_point.title)
    if wq.knowledge_point_ids:
        try:
            kp_ids = json.loads(wq.knowledge_point_ids)
            extra_kps = db.query(models.KnowledgePoint.title).filter(
                models.KnowledgePoint.id.in_(kp_ids)
            ).all()
            for kp in extra_kps:
                if kp.title not in kp_titles:
                    kp_titles.append(kp.title)
        except (json.JSONDecodeError, TypeError):
            pass

    # 解析 JSON 数组字段
    def _parse_json_array(val):
        if not val:
            return []
        try:
            result = json.loads(val)
            return result if isinstance(result, list) else []
        except (json.JSONDecodeError, TypeError):
            return []

    try:
        # 如果错题有图片但无文字，先用视觉模型识别
        effective_question = wq.question or ""
        effective_correct = wq.correct_answer or ""
        if not effective_question and wq.image_url:
            effective_question = await _recognize_question_image(current_user, wq.image_url)
        if not effective_correct and wq.correct_answer_image_url:
            ca_result = await _recognize_question_image(current_user, wq.correct_answer_image_url)
            if ca_result:
                effective_correct = ca_result

        result = await ai_service.analyze_redo(
            question_text=effective_question,
            correct_answer=effective_correct,
            student_redo_answer=req.student_redo_answer,
            original_wrong_answer=wq.my_answer or "",
            subject=subject_name,
            knowledge_points=kp_titles,
            solution_hints=_parse_json_array(wq.solution_hints),
            difficulty_points=_parse_json_array(wq.difficulty_points),
            mistake_points=_parse_json_array(wq.mistake_points),
            analysis=wq.analysis or "",
            user=current_user
        )

        return {
            "success": True,
            "wrong_question_id": wq.id,
            "is_correct": result["is_correct"],
            "analysis": result["analysis"],
            "weakness_found": result["weakness_found"],
            "guidance": result["guidance"],
            "encouragement": result["encouragement"]
        }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"AI分析失败: {str(e)}"
        )


class ChatRequest(BaseModel):
    """AI对话请求"""
    message: str = Field(..., description="用户消息", min_length=1)
    context: Optional[List[dict]] = Field(default=None, description="上下文消息")
    wrong_question_id: Optional[int] = Field(default=None, description="错题ID（可选，用于引导式对话）")


class ChatResponse(BaseModel):
    """AI对话响应"""
    reply: str = Field(..., description="AI回复")
    success: bool = Field(default=True, description="是否成功")
    should_save: bool = Field(default=False, description="是否应该保存错题（对话结束）")


class AppealChatRequest(BaseModel):
    """AI申辩对话请求"""
    message: str = Field(..., description="学生申辩消息", min_length=1)
    context: Optional[List[dict]] = Field(default=None, description="对话历史上下文")
    wrong_question_id: int = Field(..., description="错题ID")
    ai_judgment: dict = Field(default_factory=dict, description="AI评判结果（原始评判）")


class AppealChatResponse(BaseModel):
    """AI申辩对话响应"""
    reply: str = Field(..., description="AI回复")
    success: bool = Field(default=True, description="是否成功")
    judgment_updated: Optional[dict] = Field(default=None, description="更新后的评判结果（如果学生说服了AI）")


@router.post("/chat", response_model=ChatResponse)
async def ai_chat(
    req: ChatRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """
    AI学习助手对话

    学生可以向AI提问学习相关问题
    """
    if not ai_service.is_configured(current_user):
        raise HTTPException(
            status_code=503,
            detail="AI服务未配置，请在个人中心设置AI API Key"
        )

    try:
        provider = ai_service.get_provider_for_user(current_user)

        messages = [{"role": "system", "content": "你是一位耐心的学习助手，专门帮助中小学生解答学习问题。回答要简洁易懂，适合学生理解。"}]

        if req.context:
            messages.extend(req.context)

        messages.append({"role": "user", "content": req.message})

        reply = await provider.chat(messages)

        return ChatResponse(reply=reply, success=True)

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI对话失败: {str(e)}")


@router.post("/guided-chat")
async def guided_chat(
    req: ChatRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """
    AI引导式对话（针对错题）

    AI作为老师，通过提问引导学生理解题目
    根据学生回答动态调整引导策略
    """
    if not ai_service.is_configured(current_user):
        raise HTTPException(
            status_code=503,
            detail="AI服务未配置，请在个人中心设置AI API Key"
        )

    # 获取错题信息
    wrong_question = None
    if req.wrong_question_id:
        wrong_question = db.query(models.WrongQuestion).filter(
            models.WrongQuestion.id == req.wrong_question_id,
            models.WrongQuestion.user_id == current_user.id
        ).first()

    try:
        provider = ai_service.get_provider_for_user(current_user)

        # 如果错题有图片但无文字题目，先用视觉模型识别
        question_text = ""
        correct_answer_text = ""
        if wrong_question:
            question_text = wrong_question.question or ""
            correct_answer_text = wrong_question.correct_answer or ""
            if not question_text and wrong_question.image_url:
                question_text = await _recognize_question_image(current_user, wrong_question.image_url)
            if not correct_answer_text and wrong_question.correct_answer_image_url:
                ca_result = await _recognize_question_image(current_user, wrong_question.correct_answer_image_url)
                if ca_result:
                    correct_answer_text = ca_result

        # 构建系统提示（苏格拉底式引导老师）
        system_prompt = """你是一位耐心的老师，正在用苏格拉底式提问引导学生理解错题。

你的教学方式：
1. 一次只问一个问题
2. 根据学生回答调整引导策略
3. 用"你觉得"、"是不是"、"能不能想到"等引导语
4. 鼓励学生思考，不要直接给答案
5. 当学生理解关键点时，给予肯定和鼓励
6. 循序渐进，从简单问题开始
7. 如果学生多次答不上来，可以给一点提示，但不要直接给答案
8. 当学生理解透彻时，说"很好，你现在理解了这道题的关键"来结束对话
9. 引导学生关注核心概念和解题方法，帮助他们建立正确的解题思路

记住：你的目标是让学生自己发现答案，而不是直接告诉他！

【格式要求 - 非常重要】
- 所有数学公式、表达式必须用LaTeX格式输出，用 $...$ 包裹行内公式，用 $$...$$ 包裹独立公式
- 例如：面积 $S=\\frac{1}{2}ah$，方程 $x^2+2x-3=0$
- 矩阵用 $$\\begin{pmatrix}...\\end{pmatrix}$$ 或 $$\\begin{bmatrix}...\\end{bmatrix}$$
- 希腊字母用 $\\alpha,\\beta,\\gamma$，角度用 $45^\\circ$
- 几何符号：$\\angle ABC$, $\\triangle ABC$, $\\perp$, $\\parallel$
- 严禁使用 Unicode 数学符号（如 ²³√等）代替LaTeX，必须用 $x^2$, $\\sqrt{3}$ 等"""

        messages = [{"role": "system", "content": system_prompt}]

        # 添加错题背景信息
        if wrong_question:
            context = f"""
【题目】{question_text or '（图片题目）'}
【学生的答案】{wrong_question.my_answer or '未知'}
【正确答案】{correct_answer_text or '未知'}

你现在的任务是引导学生理解为什么ta的答案错了，以及如何找到正确答案。
从"你觉得这道题在问什么？"开始提问。
"""
            messages.append({"role": "system", "content": context})

        # 添加对话历史
        if req.context:
            messages.extend(req.context)

        # 添加当前学生消息
        messages.append({"role": "user", "content": req.message})

        reply = await provider.chat(messages)

        # 检查是否应该结束对话（AI说"你现在理解了"）
        should_save = "你现在理解了" in reply or "理解透彻" in reply

        return {
            "reply": reply,
            "success": True,
            "should_save": should_save
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI对话失败: {str(e)}")


@router.post("/appeal-chat", response_model=AppealChatResponse)
async def appeal_chat(
    req: AppealChatRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """
    AI申辩对话（学生对评判结果进行辩论）

    当学生认为AI评判不公或存在错误时，可以与AI进行申辩：
    - 学生提出自己的理由和证据
    - AI重新审视原始评判，如果合理则修正结论
    - 支持多轮对话，直到达成共识
    """
    if not ai_service.is_configured(current_user):
        raise HTTPException(
            status_code=503,
            detail="AI服务未配置，请在个人中心设置AI API Key"
        )

    # 查询错题
    wrong_question = db.query(models.WrongQuestion).filter(
        models.WrongQuestion.id == req.wrong_question_id,
        models.WrongQuestion.user_id == current_user.id
    ).first()
    if not wrong_question:
        raise HTTPException(status_code=404, detail="错题不存在")

    try:
        provider = ai_service.get_provider_for_user(current_user)

        # 如果错题有图片但无文字题目，先用视觉模型识别
        question_text = wrong_question.question or ""
        correct_answer_text = wrong_question.correct_answer or ""
        if not question_text and wrong_question.image_url:
            question_text = await _recognize_question_image(current_user, wrong_question.image_url)
        if not correct_answer_text and wrong_question.correct_answer_image_url:
            ca_result = await _recognize_question_image(current_user, wrong_question.correct_answer_image_url)
            if ca_result:
                correct_answer_text = ca_result

        # 构建系统提示（公正的评审老师角色）
        system_prompt = """你是一位公正、开放、善于倾听的老师。

你的职责：学生正在对你的AI评判结果进行申辩。你需要：

**核心原则：**
1. **认真倾听**：学生的每一个观点都值得仔细考虑
2. **承认错误**：如果你的评判确实有问题，大方承认并修正
3. **坚持原则**：如果学生说得不对，用具体证据温和地指出
4. **促进理解**：无论最终结果如何，都要帮学生真正理解知识点

**处理申辩的流程：**
1. 仔细阅读学生的申辩理由
2. 对照题目、正确答案、学生答案重新分析
3. 如果学生的理由成立 → 承认之前的判断有误，更新评判结果
4. 如果学生的理由部分成立 → 肯定合理的部分，解释仍需改进的部分
5. 如果学生的理由不成立 → 用具体的、有说服力的例子说明为什么

**重要提醒：**
- AI不是100%正确的，学生可能发现你遗漏的角度
- 不要为了"面子"坚持错误判断
- 用"你说得对，我重新看了..."这样的语气来修正
- 最终目标不是"谁赢谁输"，而是让学生真正学会

**输出格式（每条回复）：**
- 先回应学生的观点（肯定/讨论/纠正）
- 然后给出你经过思考后的新判断
- 如果你改变了原有评判，在回复末尾标注 [JUDGMENT_UPDATED] 并简要说明变更内容"""

        messages = [{"role": "system", "content": system_prompt}]

        # 构建申辩上下文信息（包含完整的评判背景）
        judgment = req.ai_judgment or {}
        appeal_context = f"""【申辩背景 - 原始AI评判结果】

📌 题目：{question_text or '（图片题目）'}
✅ 正确答案：{correct_answer_text or '未填写'}
❌ 学生原始错误答案：{wrong_question.my_answer or '未知'}
📝 学生本次重做答案：{wrong_question.redo_answer or '未知'}
💬 学生的费曼讲解：{wrong_question.redo_explanation or '无'}

【我的原始评判】
- 判定是否正确：{'✅ 正确' if judgment.get('is_correct') else '❌ 需要改进'}
- 详细分析：{judgment.get('analysis', '')}
- 薄弱环节：{', '.join(judgment.get('weakness_found', []) or ['无'])}
- 讲解质量：{judgment.get('explanation_quality', '--')}
- 学习建议：{judgment.get('guidance', '')}

现在学生要对这个评判进行申辩。请以公正的态度听取ta的意见。"""
        messages.append({"role": "system", "content": appeal_context})

        # 添加对话历史
        if req.context:
            messages.extend(req.context)

        # 添加当前学生消息
        messages.append({"role": "user", "content": req.message})

        reply = await provider.chat(messages)

        # 检查是否需要更新评判结果
        judgment_updated = None
        if "[JUDGMENT_UPDATED]" in reply:
            # AI同意修改评判，构建更新的评判对象
            # 基于原评判，标记为经申辩修正
            judgment_updated = {
                **judgment,
                "is_appealed": True,
                "appeal_note": "经申辩后AI修正了评判结论",
                "appeal_reply": reply.replace("[JUDGMENT_UPDATED]", "").strip()
            }
            # 如果原来判定为错误，申辩成功后改为正确
            if not judgment.get("is_correct"):
                judgment_updated["is_correct"] = True
                judgment_updated["analysis"] = f"[申辩修正] {judgment_updated.get('appeal_reply', '')}\n\n原分析：{judgment.get('analysis', '')}"

        return {
            "reply": reply,
            "success": True,
            "judgment_updated": judgment_updated
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI申辩对话失败: {str(e)}")


# ========== 视觉模型设置 ==========

class VisionSettingResponse(BaseModel):
    """视觉模型设置响应"""
    vision_api_key_masked: str = Field(default="", description="视觉模型API Key（脱敏）")
    vision_model: str = Field(default="", description="视觉模型名称")
    vision_configured: bool = Field(default=False, description="是否已配置视觉模型")


class VisionSettingRequest(BaseModel):
    """视觉模型设置请求"""
    vision_api_key: str = Field(default="", description="视觉模型API Key")
    vision_model: str = Field(default="", description="视觉模型名称（qwen3-vl-flash/qwen3-vl-plus）")


@router.get("/vision-settings", response_model=VisionSettingResponse)
def get_vision_settings(
    current_user: models.User = Depends(auth.get_current_user)
):
    """获取用户视觉模型设置"""
    from config import settings
    key = current_user.vision_api_key or ""
    if key and len(key) > 8:
        masked = key[:4] + "****" + key[-4:]
    else:
        masked = key

    global_key = settings.VISION_API_KEY
    return VisionSettingResponse(
        vision_api_key_masked=masked,
        vision_model=current_user.vision_model or "",
        vision_configured=bool(current_user.vision_api_key or global_key)
    )


@router.put("/vision-settings")
def save_vision_settings(
    req: VisionSettingRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """保存用户视觉模型设置"""
    if req.vision_api_key and "****" not in req.vision_api_key:
        current_user.vision_api_key = req.vision_api_key.strip()
    current_user.vision_model = req.vision_model.strip() if req.vision_model else ""
    db.commit()
    return {"success": True, "message": "视觉模型设置已保存"}


@router.post("/test-vision-connection")
async def test_vision_connection(
    current_user: models.User = Depends(auth.get_current_user)
):
    """测试视觉模型连接"""
    from config import settings
    api_key = current_user.vision_api_key or settings.VISION_API_KEY
    model = current_user.vision_model or "qwen3-vl-flash"

    if not api_key:
        raise HTTPException(status_code=400, detail="请先设置视觉模型API Key")

    try:
        from ai_providers.qwen_vl import QwenVLProvider
        provider = QwenVLProvider(api_key=api_key, model=model)
        # 发一个简单的文本测试请求（不传图片，验证API Key有效性）
        async with __import__("httpx").AsyncClient(timeout=15.0) as client:
            headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
            payload = {
                "model": model,
                "messages": [{"role": "user", "content": "hi"}],
                "max_tokens": 5
            }
            resp = await client.post(
                f"{provider.API_BASE}/chat/completions",
                headers=headers, json=payload
            )
            resp.raise_for_status()
        return {"success": True, "message": f"视觉模型连接正常（{model}）"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"视觉模型连接失败: {str(e)}")


# ========== 全自动识别+解析 ==========

@router.post("/recognize-and-analyze")
async def recognize_and_analyze(
    file: UploadFile = File(..., description="错题图片文件"),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """
    全自动识别+解析错题图片（不保存，返回数据供前端展示和编辑）

    流程：保存图片 -> Qwen-VL识别 -> 匹配科目知识点 -> DeepSeek解析 -> 返回完整数据
    """
    import time as _time
    start = _time.time()

    # 1. 获取视觉模型配置
    from config import settings
    vision_key = current_user.vision_api_key or settings.VISION_API_KEY
    if not vision_key:
        raise HTTPException(
            status_code=503,
            detail="未配置视觉模型API Key，请在个人中心AI设置中配置"
        )
    vision_model = current_user.vision_model or "qwen3-vl-flash"

    # 2. 保存上传的图片
    if file.content_type not in {"image/jpeg", "image/png", "image/gif", "image/webp"}:
        raise HTTPException(status_code=400, detail="只支持 JPG/PNG/GIF/WEBP 格式")

    contents = await file.read()
    if len(contents) > 20 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="图片不能超过20MB")

    upload_dir = os.path.join(settings.UPLOAD_DIR, str(current_user.id))
    os.makedirs(upload_dir, exist_ok=True)
    # 安全：basename 防止路径遍历，白名单扩展名
    safe_ext = os.path.splitext(os.path.basename(file.filename or "image.jpg"))[1] or ".jpg"
    if safe_ext.lower() not in ['.jpg', '.jpeg', '.png', '.gif', '.webp']:
        safe_ext = ".jpg"
    filename = f"{uuid.uuid4().hex}{safe_ext}"
    save_path = os.path.join(upload_dir, filename)

    with open(save_path, "wb") as f:
        f.write(contents)

    image_url = f"/uploads/{current_user.id}/{filename}"

    # 3. Qwen-VL 识别图片
    try:
        from ai_providers.qwen_vl import QwenVLProvider
        vl_provider = QwenVLProvider(api_key=vision_key, model=vision_model)
        recognize_result = await vl_provider.recognize_wrong_question(save_path)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"图片识别失败: {str(e)}")

    recognize_ms = int((_time.time() - start) * 1000)

    # 4. 模糊匹配科目和知识点
    subject_id = _fuzzy_match_subject(db, recognize_result.get("subject_guess", ""))
    kp_id = _fuzzy_match_knowledge_point(db, recognize_result.get("knowledge_point_guess", ""))

    # 5. DeepSeek 解析（如果配置了文本模型）
    analysis_result = {
        "analysis": "",
        "solution_hints": [],
        "difficulty_points": [],
        "mistake_points": []
    }
    analyze_ms = 0

    # 学生答案与正确答案去重：如果Qwen-VL误将正确答案识别为学生答案，清空学生答案
    recognized_user_answer = recognize_result.get("user_answer", "")
    recognized_correct_answer = recognize_result.get("correct_answer", "")
    if recognized_user_answer and recognized_correct_answer:
        if recognized_user_answer.strip() == recognized_correct_answer.strip():
            recognized_user_answer = ""  # AI误识别，学生答案应为空

    if ai_service.is_configured(current_user) and recognize_result.get("question_text"):
        try:
            analysis_start = _time.time()
            result = await ai_service.analyze_wrong_question(
                question_text=recognize_result["question_text"],
                subject=recognize_result.get("subject_guess", ""),
                user_answer=recognized_user_answer,
                correct_answer=recognized_correct_answer,
                user=current_user
            )
            analysis_result = {
                "analysis": result.analysis,
                "solution_hints": result.solution_hints,
                "difficulty_points": result.difficulty_points,
                "mistake_points": result.mistake_points,
            }
            analyze_ms = int((_time.time() - analysis_start) * 1000)
        except Exception:
            pass  # 解析失败不影响识别结果返回

    return {
        "success": True,
        "image_url": image_url,
        "subject_guess": recognize_result.get("subject_guess", ""),
        "subject_id": subject_id,
        "knowledge_point_guess": recognize_result.get("knowledge_point_guess", ""),
        "knowledge_point_id": kp_id,
        "question_text": recognize_result.get("question_text", ""),
        "image_description": recognize_result.get("image_description", ""),
        "my_answer": recognized_user_answer,
        "correct_answer": recognized_correct_answer,
        "question_type": recognize_result.get("question_type", ""),
        "exam_tags": recognize_result.get("exam_tags", []),
        "analysis": analysis_result["analysis"],
        "solution_hints": analysis_result["solution_hints"],
        "difficulty_points": analysis_result["difficulty_points"],
        "mistake_points": analysis_result["mistake_points"],
        "recognize_ms": recognize_ms,
        "analyze_ms": analyze_ms,
    }


@router.post("/recognize-answer-image")
async def recognize_answer_image(
    file: UploadFile = File(..., description="学生答案图片文件"),
    current_user: models.User = Depends(auth.get_current_user)
):
    """
    识别学生答案图片，返回答案文本
    用于错题重做时识别学生的作答内容
    """
    from config import settings
    from ai_providers.qwen_vl import recognize_answer_image as do_recognize

    # 检查视觉模型配置
    vision_key = current_user.vision_api_key or settings.VISION_API_KEY
    if not vision_key:
        raise HTTPException(
            status_code=503,
            detail="未配置视觉模型API Key，请在个人中心AI设置中配置"
        )
    vision_model = current_user.vision_model or "qwen3-vl-flash"

    # 检查文件类型
    if file.content_type not in {"image/jpeg", "image/png", "image/gif", "image/webp"}:
        raise HTTPException(status_code=400, detail="只支持 JPG/PNG/GIF/WEBP 格式")

    # 读取文件
    contents = await file.read()
    if len(contents) > 20 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="图片不能超过20MB")

    # 保存到临时文件
    upload_dir = os.path.join(settings.UPLOAD_DIR, str(current_user.id))
    os.makedirs(upload_dir, exist_ok=True)
    safe_ext = os.path.splitext(os.path.basename(file.filename or "image.jpg"))[1] or ".jpg"
    if safe_ext.lower() not in ['.jpg', '.jpeg', '.png', '.gif', '.webp']:
        safe_ext = ".jpg"
    filename = f"{uuid.uuid4().hex}{safe_ext}"
    save_path = os.path.join(upload_dir, filename)

    with open(save_path, "wb") as f:
        f.write(contents)

    # 识别
    try:
        answer_text = await do_recognize(vision_key, save_path, vision_model)
        return {
            "success": True,
            "answer_text": answer_text,
            "image_url": f"/uploads/{current_user.id}/{filename}"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"图片识别失败: {str(e)}")


@router.post("/recognize-single-image-all")
async def recognize_single_image_all(
    file: UploadFile = File(..., description="包含题目和答案的图片文件"),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """
    从一张图片中同时识别题目和学生答案（智能分离）

    适用场景：学生上传一张包含题目和自己手写答案的图片
    AI 会自动识别：
    - 题目内容（打印/手写的题目）
    - 学生答案（手写的解答过程和答案）
    - 正确答案（如果能从题目推断）
    - 错因分析
    """
    import time as _time
    from config import settings
    from ai_providers.qwen_vl import recognize_single_image_question_answer

    start = _time.time()

    # 检查视觉模型配置
    vision_key = current_user.vision_api_key or settings.VISION_API_KEY
    if not vision_key:
        raise HTTPException(
            status_code=503,
            detail="未配置视觉模型API Key，请在个人中心AI设置中配置"
        )
    vision_model = current_user.vision_model or "qwen3-vl-flash"

    # 检查文件类型
    if file.content_type not in {"image/jpeg", "image/png", "image/gif", "image/webp"}:
        raise HTTPException(status_code=400, detail="只支持 JPG/PNG/GIF/WEBP 格式")

    # 读取文件
    contents = await file.read()
    if len(contents) > 20 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="图片不能超过20MB")

    # 保存图片
    upload_dir = os.path.join(settings.UPLOAD_DIR, str(current_user.id))
    os.makedirs(upload_dir, exist_ok=True)
    safe_ext = os.path.splitext(os.path.basename(file.filename or "image.jpg"))[1] or ".jpg"
    if safe_ext.lower() not in ['.jpg', '.jpeg', '.png', '.gif', '.webp']:
        safe_ext = ".jpg"
    filename = f"{uuid.uuid4().hex}{safe_ext}"
    save_path = os.path.join(upload_dir, filename)
    with open(save_path, "wb") as f:
        f.write(contents)
    image_url = f"/uploads/{current_user.id}/{filename}"

    # AI 识别（分离题目和答案）
    try:
        recognize_result = await recognize_single_image_question_answer(vision_key, save_path, vision_model)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"图片识别失败: {str(e)}")

    recognize_ms = int((_time.time() - start) * 1000)

    # 模糊匹配科目和知识点
    subject_id = _fuzzy_match_subject(db, recognize_result.get("subject_guess", ""))
    kp_id = _fuzzy_match_knowledge_point(db, recognize_result.get("knowledge_point_guess", ""))

    # 学生答案与正确答案去重：如果AI误将正确答案识别为学生答案，清空学生答案
    recognized_user_answer = recognize_result.get("user_answer", "")
    recognized_correct_answer = recognize_result.get("correct_answer", "")
    if recognized_user_answer and recognized_correct_answer:
        if recognized_user_answer.strip() == recognized_correct_answer.strip():
            recognized_user_answer = ""

    return {
        "success": True,
        "image_url": image_url,
        "question": recognize_result.get("question_text", ""),
        "image_description": recognize_result.get("image_description", ""),
        "my_answer": recognized_user_answer,
        "correct_answer": recognized_correct_answer,
        "analysis": recognize_result.get("analysis", ""),
        "subject_id": subject_id,
        "knowledge_point_id": kp_id,
        "subject_guess": recognize_result.get("subject_guess", ""),
        "knowledge_point_guess": recognize_result.get("knowledge_point_guess", ""),
        "question_type": recognize_result.get("question_type", ""),
        "exam_tags": recognize_result.get("exam_tags", []),
        "recognize_ms": recognize_ms,
    }


@router.post("/recognize-question-and-answer")
async def recognize_question_and_answer(
    question_image: UploadFile = File(..., description="题目图片文件"),
    answer_image: UploadFile = File(..., description="学生答案图片文件"),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """
    同时识别题目图片和学生答案图片，返回完整数据

    用于添加错题时上传两张图片：一张题目，一张学生答案
    AI 会同时识别两张图片，理解哪个是题目，哪个是学生答案
    """
    import time as _time
    from config import settings
    from ai_providers.qwen_vl import recognize_multi_images

    start = _time.time()

    # 检查视觉模型配置
    vision_key = current_user.vision_api_key or settings.VISION_API_KEY
    if not vision_key:
        raise HTTPException(
            status_code=503,
            detail="未配置视觉模型API Key，请在个人中心AI设置中配置"
        )
    vision_model = current_user.vision_model or "qwen3-vl-flash"

    # 检查文件类型
    for f, name in [(question_image, "题目"), (answer_image, "答案")]:
        if f.content_type not in {"image/jpeg", "image/png", "image/gif", "image/webp"}:
            raise HTTPException(status_code=400, detail=f"{name}图片只支持 JPG/PNG/GIF/WEBP 格式")

    # 保存题目图片
    q_contents = await question_image.read()
    if len(q_contents) > 20 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="题目图片不能超过20MB")

    upload_dir = os.path.join(settings.UPLOAD_DIR, str(current_user.id))
    os.makedirs(upload_dir, exist_ok=True)

    q_safe_ext = os.path.splitext(os.path.basename(question_image.filename or "image.jpg"))[1] or ".jpg"
    if q_safe_ext.lower() not in ['.jpg', '.jpeg', '.png', '.gif', '.webp']:
        q_safe_ext = ".jpg"
    q_filename = f"{uuid.uuid4().hex}{q_safe_ext}"
    q_save_path = os.path.join(upload_dir, q_filename)
    with open(q_save_path, "wb") as f:
        f.write(q_contents)
    question_image_url = f"/uploads/{current_user.id}/{q_filename}"

    # 保存答案图片
    a_contents = await answer_image.read()
    if len(a_contents) > 20 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="答案图片不能超过20MB")

    a_safe_ext = os.path.splitext(os.path.basename(answer_image.filename or "image.jpg"))[1] or ".jpg"
    if a_safe_ext.lower() not in ['.jpg', '.jpeg', '.png', '.gif', '.webp']:
        a_safe_ext = ".jpg"
    a_filename = f"{uuid.uuid4().hex}{a_safe_ext}"
    a_save_path = os.path.join(upload_dir, a_filename)
    with open(a_save_path, "wb") as f:
        f.write(a_contents)
    answer_image_url = f"/uploads/{current_user.id}/{a_filename}"

    # AI 多图片识别（只识别文字）
    try:
        recognize_result = await recognize_multi_images(vision_key, q_save_path, a_save_path, vision_model)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"图片识别失败: {str(e)}")

    recognize_ms = int((_time.time() - start) * 1000)

    # 模糊匹配科目和知识点
    subject_id = _fuzzy_match_subject(db, recognize_result.get("subject_guess", ""))
    kp_id = _fuzzy_match_knowledge_point(db, recognize_result.get("knowledge_point_guess", ""))

    # 学生答案与正确答案去重：如果AI误将正确答案识别为学生答案，清空学生答案
    recognized_user_answer = recognize_result.get("user_answer", "")
    recognized_correct_answer = recognize_result.get("correct_answer", "")
    if recognized_user_answer and recognized_correct_answer:
        if recognized_user_answer.strip() == recognized_correct_answer.strip():
            recognized_user_answer = ""

    # DeepSeek 深度分析（如果配置了文本模型）
    analysis_result = {
        "analysis": "",
        "solution_hints": [],
        "difficulty_points": [],
        "mistake_points": [],
        "mistake_analysis": ""
    }
    analyze_ms = 0
    analysis_error = ""

    if ai_service.is_configured(current_user) and recognize_result.get("question_text"):
        try:
            analysis_start = _time.time()
            result = await ai_service.analyze_wrong_question(
                question_text=recognize_result["question_text"],
                subject=recognize_result.get("subject_guess", ""),
                user_answer=recognized_user_answer,
                correct_answer=recognized_correct_answer,
                user=current_user
            )
            analysis_result = {
                "analysis": result.analysis,
                "solution_hints": result.solution_hints,
                "difficulty_points": result.difficulty_points,
                "mistake_points": result.mistake_points,
                "mistake_analysis": result.mistake_analysis,
            }
            analyze_ms = int((_time.time() - analysis_start) * 1000)
        except Exception as e:
            import logging
            logging.getLogger(__name__).warning(f"AI分析失败: {e}")
            analysis_error = str(e)
    else:
        if not ai_service.is_configured(current_user):
            analysis_error = "未配置文本AI服务(DeepSeek/Qwen)，无法生成深度分析"

    return {
        "success": True,
        "image_url": question_image_url,
        "my_answer_image_url": answer_image_url,
        "subject_guess": recognize_result.get("subject_guess", ""),
        "subject_id": subject_id,
        "knowledge_point_guess": recognize_result.get("knowledge_point_guess", ""),
        "knowledge_point_id": kp_id,
        "question_text": recognize_result.get("question_text", ""),
        "image_description": recognize_result.get("image_description", ""),
        "my_answer": recognized_user_answer,
        "correct_answer": recognized_correct_answer,
        "question_type": recognize_result.get("question_type", ""),
        "exam_tags": recognize_result.get("exam_tags", []),
        # DeepSeek分析字段
        "analysis": analysis_result["analysis"],
        "solution_hints": analysis_result["solution_hints"],
        "difficulty_points": analysis_result["difficulty_points"],
        "mistake_points": analysis_result["mistake_points"],
        "mistake_analysis": analysis_result.get("mistake_analysis", ""),
        "recognize_ms": recognize_ms,
        "analyze_ms": analyze_ms,
        "analysis_error": analysis_error,
    }


async def _recognize_question_image(current_user, image_url: str) -> str:
    """
    用视觉模型识别题目图片，返回题目文本。
    仅在题目文字为空但图片存在时调用。
    """
    from config import settings as cfg
    vision_key = current_user.vision_api_key or cfg.VISION_API_KEY
    if not vision_key:
        return ""
    vision_model = current_user.vision_model or "qwen3-vl-flash"
    try:
        local_path = os.path.join(cfg.BASE_DIR, image_url.lstrip("/"))
        if not os.path.exists(local_path):
            return ""
        from ai_providers.qwen_vl import QwenVLProvider
        vl_provider = QwenVLProvider(api_key=vision_key, model=vision_model)
        result = await vl_provider.recognize_wrong_question(local_path)
        return result.get("question_text", "")
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"guided-chat vision recognition failed: {e}")
        return ""


def _fuzzy_match_grade_level(db: Session, grade_level_name: str) -> str:
    """根据AI识别的学段名返回学段代码"""
    if not grade_level_name:
        return ""

    grade_level_name = grade_level_name.strip()

    # 关键词映射到 stage 代码
    stage_map = {
        "小学": "primary",
        "初中": "middle", "中学": "middle",
        "高中": "high",
    }

    for keyword, stage_code in stage_map.items():
        if keyword in grade_level_name:
            return stage_code

    return ""


def _fuzzy_match_subject(db: Session, subject_name: str) -> int:
    """根据AI识别的科目名模糊匹配数据库科目ID"""
    if not subject_name:
        return 0

    subject_name = subject_name.strip().replace("初中", "").replace("高中", "").replace("小学", "")

    # 直接匹配
    sub = db.query(models.Subject.id).filter(models.Subject.name == subject_name).first()
    if sub:
        return sub.id

    # 模糊匹配（科目名包含关键词）
    sub = db.query(models.Subject.id).filter(
        models.Subject.name.contains(subject_name)
    ).first()
    if sub:
        return sub.id

    # 关键词映射（AI可能返回的名称 -> 数据库中的名称）
    aliases = {
        "道法": "道德与法治", "政治": "道德与法治",
        "物理": "物理", "化学": "化学", "生物": "生物",
        "历史": "历史", "语文": "语文", "数学": "数学",
        "英语": "英语", "地理": "地理",
    }
    for alias, real_name in aliases.items():
        if alias in subject_name or subject_name in alias:
            sub = db.query(models.Subject.id).filter(models.Subject.name == real_name).first()
            if sub:
                return sub.id


# ========== 翻译 API (OPUS-MT 本地翻译) ==========

class TranslateRequest(BaseModel):
    """翻译请求"""
    texts: List[str] = Field(..., description="待翻译文本列表")
    source_lang: str = Field(default="en", description="源语言（默认英语）")
    target_lang: str = Field(default="zh", description="目标语言（默认中文）")


class TranslateResponse(BaseModel):
    """翻译响应"""
    translations: List[str] = Field(..., description="翻译结果列表")
    success: bool = Field(default=True, description="是否成功")
    error_message: str = Field(default="", description="错误信息")


@router.post("/translate", response_model=TranslateResponse)
def translate_texts(req: TranslateRequest):
    """
    批量翻译文本（英语播放器字幕翻译等场景）
    使用本地 NLLB-200 模型翻译，无需 AI API Key
    """
    if not req.texts:
        return TranslateResponse(translations=[], success=True)

    try:
        from opus_translation import opus_translation_service
        translations = opus_translation_service.translate_batch(req.texts)
        print(f"[翻译API] 翻译完成: {list(zip(req.texts[:3], translations[:3]))}", flush=True)
        return TranslateResponse(translations=translations, success=True)
    except Exception as e:
        print(f"[翻译API] 翻译异常: {e}", flush=True)
        import traceback
        traceback.print_exc()
        return TranslateResponse(
            translations=req.texts,
            success=False,
            error_message=str(e)
        )


@router.post("/translate-zh-en", response_model=TranslateResponse)
def translate_zh_to_en(req: TranslateRequest):
    """
    批量翻译中文文本为英文（中文视频字幕翻译）
    使用本地 NLLB-200 模型翻译
    """
    if not req.texts:
        return TranslateResponse(translations=[], success=True)

    try:
        from opus_translation import opus_translation_service
        translations = opus_translation_service.translate_zh_to_en_batch(req.texts)
        print(f"[翻译API zh→en] 翻译完成: {list(zip(req.texts[:3], translations[:3]))}", flush=True)
        return TranslateResponse(translations=translations, success=True)
    except Exception as e:
        print(f"[翻译API zh→en] 翻译异常: {e}", flush=True)
        return TranslateResponse(
            translations=req.texts,
            success=False,
            error_message=str(e)
        )


def _fuzzy_match_knowledge_point(db: Session, kp_name: str) -> int:
    """根据AI识别的知识点名模糊匹配数据库知识点ID"""
    if not kp_name:
        return 0

    kp_name = kp_name.strip()

    # 直接匹配
    kp = db.query(models.KnowledgePoint.id).filter(models.KnowledgePoint.title == kp_name).first()
    if kp:
        return kp.id

    # 模糊匹配（知识点标题包含关键词）
    kp = db.query(models.KnowledgePoint.id).filter(
        models.KnowledgePoint.title.contains(kp_name)
    ).first()
    if kp:
        return kp.id

    # 反向模糊匹配（知识点标题包含在识别结果中）
    kp = db.query(models.KnowledgePoint.id).filter(
        models.KnowledgePoint.title.in_([kp_name])
    ).first()
    if kp:
        return kp.id

    # 最后：用 like 反向匹配（知识点标题是识别结果的子串）
    kp = db.query(models.KnowledgePoint.id).filter(
        models.KnowledgePoint.title.contains(kp_name.split('、')[0].split('，')[0][:10])
    ).first()
    if kp:
        return kp.id

    return 0


# ASR 使用 Whisper 本地识别，无需云端密钥配置


# ========== ASR 语音识别设置 ==========

class ASRSettingResponse(BaseModel):
    """ASR设置响应"""
    asr_provider: str = Field(default="", description="ASR服务商: tencent/baidu/xfyun/aliyun/groq")
    asr_api_key_masked: str = Field(default="", description="API Key（脱敏）")
    asr_api_secret_masked: str = Field(default="", description="API Secret（脱敏）")
    asr_configured: bool = Field(default=False, description="是否已配置")


class ASRSettingRequest(BaseModel):
    """ASR设置请求"""
    asr_provider: str = Field(default="", description="ASR服务商: tencent/baidu/xfyun/aliyun/groq")
    asr_api_key: str = Field(default="", description="API Key（百度/阿里云/Groq用）")
    asr_api_secret: str = Field(default="", description="API Secret（腾讯云/讯飞用）")


def _mask_key(key: str) -> str:
    """脱敏显示密钥"""
    if not key:
        return ""
    if len(key) > 8:
        return key[:4] + "****" + key[-4:]
    return key


@router.get("/asr-settings", response_model=ASRSettingResponse)
def get_asr_settings(
    current_user: models.User = Depends(auth.get_current_user)
):
    """获取用户ASR语音识别设置"""
    provider = current_user.asr_provider or ""
    key = current_user.asr_api_key or ""
    secret = current_user.asr_api_secret or ""
    return ASRSettingResponse(
        asr_provider=provider,
        asr_api_key_masked=_mask_key(key),
        asr_api_secret_masked=_mask_key(secret),
        asr_configured=bool(provider and (key or secret))
    )


@router.put("/asr-settings")
def save_asr_settings(
    req: ASRSettingRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """保存用户ASR语音识别设置"""
    current_user.asr_provider = req.asr_provider.strip() if req.asr_provider else ""
    if req.asr_api_key and "****" not in req.asr_api_key:
        current_user.asr_api_key = req.asr_api_key.strip()
    if req.asr_api_secret and "****" not in req.asr_api_secret:
        current_user.asr_api_secret = req.asr_api_secret.strip()
    db.commit()
    return {"success": True, "message": "语音识别设置已保存"}


@router.post("/test-asr-connection")
async def test_asr_connection(
    current_user: models.User = Depends(auth.get_current_user)
):
    """测试ASR语音识别连接"""
    import httpx

    provider = current_user.asr_provider
    api_key = current_user.asr_api_key or ""
    api_secret = current_user.asr_api_secret or ""

    if not provider:
        raise HTTPException(status_code=400, detail="请先选择语音识别服务商")

    try:
        if provider == "groq":
            if not api_key:
                raise HTTPException(status_code=400, detail="请先设置Groq API Key")
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.get(
                    "https://api.groq.com/openai/v1/models",
                    headers={"Authorization": f"Bearer {api_key}"}
                )
                if resp.status_code != 200:
                    raise RuntimeError(f"Groq API 返回 {resp.status_code}")
            return {"success": True, "message": "Groq API 连接正常"}

        elif provider == "tencent":
            if not api_key or not api_secret:
                raise HTTPException(status_code=400, detail="请先设置腾讯云 SecretId 和 SecretKey")
            # 简单验证：调用腾讯云 DescribeInstances 接口
            # 这里只验证 key 格式，实际调用在 asr_service.py 中
            return {"success": True, "message": "腾讯云配置已保存（使用时验证）"}

        elif provider == "baidu":
            if not api_key:
                raise HTTPException(status_code=400, detail="请先设置百度 API Key")
            return {"success": True, "message": "百度语音配置已保存（使用时验证）"}

        elif provider == "aliyun":
            if not api_key:
                raise HTTPException(status_code=400, detail="请先设置阿里云 AccessKey")
            return {"success": True, "message": "阿里云配置已保存（使用时验证）"}

        elif provider == "xfyun":
            if not api_key or not api_secret:
                raise HTTPException(status_code=400, detail="请先设置讯飞 APPID 和 API Key")
            return {"success": True, "message": "讯飞配置已保存（使用时验证）"}

        else:
            raise HTTPException(status_code=400, detail=f"不支持的服务商: {provider}")

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"连接测试失败: {str(e)}")

# ============================================================
# 薄弱知识点分析接口
# ============================================================
from pydantic import BaseModel
from typing import List, Optional

class WeakPointItem(BaseModel):
    knowledge_point_id: int
    knowledge_point_name: str
    subject_name: str
    wrong_count: int
    mastered_count: int
    mastery_rate: float

class WeakPointsResponse(BaseModel):
    weak_points: List[WeakPointItem]

@router.post("/{user_id}/weak-points", response_model=WeakPointsResponse)
async def get_weak_points(
    user_id: int,
    current_user = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """
    获取学生的薄弱知识点列表，按未掌握错题数降序排列。
    对应前端 AIController.vue 的薄弱点分析功能。
    """
    # 仅分析当前用户自己的数据
    if current_user.id != user_id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="无权查看他人数据")

    # 查询未掌握的错题（包含知识点）
    wqs = db.query(models.WrongQuestion).filter(
        models.WrongQuestion.user_id == user_id,
        models.WrongQuestion.is_mastered == False,
        models.WrongQuestion.knowledge_point_id.isnot(None)
    ).all()

    # 按知识点分组统计
    kp_stats: dict[int, dict] = {}
    for wq in wqs:
        kp_id = wq.knowledge_point_id
        if kp_id not in kp_stats:
            kp_stats[kp_id] = {"wrong_count": 0, "mastered_count": 0, "kp_name": "", "subject_name": ""}
        kp_stats[kp_id]["wrong_count"] += 1

        # 尝试从关系加载
        if wq.knowledge_point:
            kp_stats[kp_id]["kp_name"] = wq.knowledge_point.title
        if wq.subject:
            kp_stats[kp_id]["subject_name"] = wq.subject.name

    # 查询各知识点的已掌握错题数
    for kp_id in kp_stats:
        mastered = db.query(models.WrongQuestion).filter(
            models.WrongQuestion.user_id == user_id,
            models.WrongQuestion.knowledge_point_id == kp_id,
            models.WrongQuestion.is_mastered == True
        ).count()
        kp_stats[kp_id]["mastered_count"] = mastered

    # 转换为列表并计算掌握率
    result = []
    for kp_id, stats in kp_stats.items():
        total = stats["wrong_count"] + stats["mastered_count"]
        mastery_rate = round(stats["mastered_count"] / total, 2) if total > 0 else 0.0
        result.append(WeakPointItem(
            knowledge_point_id=kp_id,
            knowledge_point_name=stats["kp_name"] or f"知识点#{kp_id}",
            subject_name=stats["subject_name"],
            wrong_count=stats["wrong_count"],
            mastered_count=stats["mastered_count"],
            mastery_rate=mastery_rate
        ))

    # 按未掌握数降序
    result.sort(key=lambda x: x.wrong_count, reverse=True)

    return WeakPointsResponse(weak_points=result[:20])  # 最多返回20个
