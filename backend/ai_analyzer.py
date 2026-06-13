"""
AI学习报告分析模块
提供学习数据的AI分析功能，生成综合性评价报告
"""
import io
import json
from typing import Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime, timedelta

import models
import database
import auth
from ai_service import ai_service
from config import settings

router = APIRouter(prefix="/api/ai", tags=["AI学习分析"])




class StudyReportAnalyzeResponse:
    """学习报告AI分析响应"""

    def __init__(
        self,
        success: bool = True,
        analysis: str = "",
        problems: List = None,
        solutions: List = None,
        recommendations: List = None,
        study_plan: Dict = None,
        efficiency_score: float = 0.0,
        key_points: List = None
    ):
        self.success = success
        self.analysis = analysis
        self.problems = problems or []
        self.solutions = solutions or []
        self.recommendations = recommendations or []
        self.study_plan = study_plan or {"daily": "", "weekly": "", "monthly": ""}
        self.efficiency_score = efficiency_score
        self.key_points = key_points or []

    def to_dict(self):
        return {
            "success": self.success,
            "analysis": self.analysis,
            "problems": self.problems,
            "solutions": self.solutions,
            "recommendations": self.recommendations,
            "study_plan": self.study_plan,
            "efficiency_score": self.efficiency_score,
            "key_points": self.key_points
        }

    def to_html(self) -> str:
        """将分析结果转换为格式化的HTML，用于前端v-html渲染"""
        if not self.success:
            return f'<div class="ai-error">{self.analysis}</div>'

        html = '<div class="ai-report">'

        # 综合分析
        if self.analysis:
            html += f'''
<div class="report-section">
    <h4>📊 综合分析</h4>
    <div class="section-content">{''.join(f'<p>{line}</p>' for line in self.analysis.split(chr(10)) if line.strip())}</div>
</div>'''

        # 主要问题
        if self.problems:
            html += '<div class="report-section"><h4>❌ 主要问题</h4><ul class="problem-list">'
            for i, problem in enumerate(self.problems, 1):
                html += f'<li>{problem}</li>'
            html += '</ul></div>'

        # 解决方案
        if self.solutions:
            html += '<div class="report-section"><h4>💡 解决方案</h4><ul class="solution-list">'
            for i, solution in enumerate(self.solutions, 1):
                html += f'<li>{solution}</li>'
            html += '</ul></div>'

        # 学习建议
        if self.recommendations:
            html += '<div class="report-section"><h4>📝 学习建议</h4><ul class="recommend-list">'
            for rec in self.recommendations:
                html += f'<li>{rec}</li>'
            html += '</ul></div>'

        # 学习计划
        if self.study_plan:
            html += '<div class="report-section"><h4>📅 学习计划</h4><div class="plan-list">'
            if self.study_plan.get('daily') or self.study_plan.get('每日'):
                html += f'<div class="plan-item"><strong>每日：</strong>{self.study_plan.get("daily") or self.study_plan.get("每日", "")}</div>'
            if self.study_plan.get('weekly') or self.study_plan.get('每周'):
                html += f'<div class="plan-item"><strong>每周：</strong>{self.study_plan.get("weekly") or self.study_plan.get("每周", "")}</div>'
            if self.study_plan.get('monthly') or self.study_plan.get('每月'):
                html += f'<div class="plan-item"><strong>每月：</strong>{self.study_plan.get("monthly") or self.study_plan.get("每月", "")}</div>'
            html += '</div></div>'

        # 效率评分
        if self.efficiency_score:
            score_desc = ""
            if self.efficiency_score >= 0.9:
                score_desc = "优秀"
            elif self.efficiency_score >= 0.7:
                score_desc = "良好"
            elif self.efficiency_score >= 0.5:
                score_desc = "中等"
            else:
                score_desc = "待提升"
            html += f'''<div class="report-section">
    <h4>📈 效率评分</h4>
    <div class="score-display">
        <span class="score-value">{self.efficiency_score:.1f}</span>
        <span class="score-desc">/ 1.0 ({score_desc})</span>
    </div>
</div>'''

        # 重点关注
        if self.key_points:
            html += '<div class="report-section"><h4>⚠️ 重点关注</h4><div class="key-points">'
            for kp in self.key_points:
                html += f'<span class="key-point-tag">{kp}</span>'
            html += '</div></div>'

        html += '</div>'
        return html


def build_study_report_prompt(
    user_id: int,
    period: str,
    stats: Dict,
    weak_points: List,
    knowledge_points: List,
    user_name: str = "同学"
) -> str:
    """
    构建学习报告AI分析的Prompt
    """
    period_names = {
        "daily": "今日",
        "week": "本周",
        "weekly": "本周",
        "month": "本月",
        "monthly": "本月",
        "day": "今日"
    }
    period_name = period_names.get(period, "本期")

    # 格式化统计数据
    stats_summary = f"""
【一、学习数据统计】
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
• 统计周期：{period_name}
• 新增错题数：{stats.get('wrong_questions_count', 0)} 题
• 重做练习次数：{stats.get('redo_count', 0)} 次
• 费曼笔记数：{stats.get('feynman_count', 0)} 篇
• AI评判次数：{stats.get('ai_judgment_count', 0)} 次
• 已掌握错题：{stats.get('mastered_count', 0)} 题
• 总复习时长：{stats.get('total_review_time', 0)} 分钟
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

    # 格式化完整错题详情
    wrong_questions_detail = ""
    ai_judgments = stats.get('ai_judgments', [])
    unmastered_kps = []

    if ai_judgments:
        sorted_judgments = sorted(
            ai_judgments,
            key=lambda x: x.get('created_date', ''),
            reverse=False
        )

        # 月报数据截断：只取最近的错题，避免prompt过大导致AI响应被截断
        max_questions = 30 if period in ('month', 'monthly') else len(sorted_judgments)
        truncated_judgments = sorted_judgments[-max_questions:] if len(sorted_judgments) > max_questions else sorted_judgments
        if len(sorted_judgments) > max_questions:
            truncated_note = f"\n（注：共 {len(sorted_judgments)} 道错题，为避免数据过长仅展示最近 {max_questions} 道）\n"
        else:
            truncated_note = ""

        wrong_questions_detail = f"""
【二、错题详情（共 {len(sorted_judgments)} 道{truncated_note.strip() if truncated_note else ''}）】
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""
        for i, wq in enumerate(truncated_judgments, 1):
            subject = wq.get('subject', '')
            kp = wq.get('knowledge_point', '')
            date = wq.get('created_date', '')
            question = wq.get('question', '')
            my_answer = wq.get('my_answer', '')
            correct_answer = wq.get('correct_answer', '')
            analysis_text = wq.get('analysis', '')
            is_mastered = wq.get('is_mastered', False)
            is_correct = wq.get('is_correct', None)
            weakness_found = wq.get('weakness_found', [])
            difficulty_points = wq.get('difficulty_points', [])
            ai_analysis = wq.get('ai_analysis', '')

            if is_mastered:
                status = "✅ 已掌握"
            elif is_correct:
                status = "✅ 重做正确"
            else:
                status = "❌ 未掌握"

            wrong_questions_detail += f"""
【第{i}题】{subject} - {kp}
📅 日期：{date} | 状态：{status}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📝 题目：{question[:800] if question else '（无题目内容）'}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
❌ 你的答案：{my_answer[:300] if my_answer else '（未作答）'}
✅ 正确答案：{correct_answer[:300] if correct_answer else '（无标准答案）'}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📖 题目解析：{analysis_text[:400] if analysis_text else '（无解析）'}
"""
            if difficulty_points:
                dp_str = '、'.join(difficulty_points) if isinstance(difficulty_points, list) else str(difficulty_points)
                wrong_questions_detail += f"⚠️ 解题难点：{dp_str}\n"

            if weakness_found:
                wf_str = '、'.join(weakness_found) if isinstance(weakness_found, list) else str(weakness_found)
                wrong_questions_detail += f"🔴 薄弱环节：{wf_str}\n"

            if ai_analysis:
                wrong_questions_detail += f"🤖 AI评判：{ai_analysis[:400]}\n"

            wrong_questions_detail += "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"

            if not is_mastered and kp:
                unmastered_kps.append({
                    "knowledge_point": kp,
                    "subject": subject,
                    "weakness_found": weakness_found
                })

    unmastered_summary = ""
    if unmastered_kps:
        unmastered_summary = """
【三、❌ 未能掌握的知识点清单】
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""
        for i, item in enumerate(unmastered_kps[:15], 1):
            kp = item.get('knowledge_point', '')
            subject = item.get('subject', '')
            weakness = item.get('weakness_found', [])
            weakness_str = '、'.join(weakness) if isinstance(weakness, list) else str(weakness)
            unmastered_summary += f"{i}. {subject} - {kp}\n   具体薄弱环节：{weakness_str}\n"
        unmastered_summary += "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"

    weak_summary = ""
    if weak_points:
        weak_summary = """
【四、薄弱知识点分析】
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""
        for i, point in enumerate(weak_points[:15], 1):
            if isinstance(point, dict):
                title = point.get('title', '未知知识点')
                wrong_count = point.get('wrong_count', 0)
                weak_summary += f"{i}. {title} - 错题 {wrong_count} 道\n"
            else:
                weak_summary += f"{i}. {point}\n"
        weak_summary += "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"

    kp_summary = ""
    if knowledge_points:
        kp_summary = """
【五、知识点掌握情况】
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""
        for kp in knowledge_points[:15]:
            title = kp.get('title', '未知')
            subject = kp.get('subject_name', '')
            wrong_count = kp.get('wrong_count', 0)
            redo_count = kp.get('redo_count', 0)
            feynman_count = kp.get('feynman_count', 0)
            mastered = kp.get('mastered', False)
            status = "✅ 已掌握" if mastered else "📝 学习中"
            kp_summary += f"• {subject} - {title}\n  错题 {wrong_count} 道 | 重做 {redo_count} 次 | 费曼 {feynman_count} 篇 | {status}\n"
        kp_summary += "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"

    prompt = f"""你是一位资深教育分析师，正在为学生"{user_name}"生成一份客观、真实、详细的{period_name}学习分析报告。

【重要原则】
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
1. 所有分析必须基于上述提供的真实数据，禁止虚构内容
2. 必须完整分析每一道错题，找出知识薄弱点
3. 分析要具体、有深度，避免空泛的套话
4. 不需要鼓励话，只需要客观真实的分析
5. 重点关注学生反复出错的知识点和题型
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

{stats_summary}{wrong_questions_detail}{unmastered_summary}{weak_summary}{kp_summary}

【JSON格式要求】
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
1. 只返回JSON格式，不要添加任何额外文本、注释或说明
2. 确保JSON格式完全正确，包括所有引号、逗号和括号
3. 确保所有字段完整，特别是"综合分析"、"主要问题"、"解决方案"、"学习建议"、"学习计划"、"效率评分"和"重点关注"
4. "效率评分"必须是0.0到1.0之间的数值
5. "主要问题"、"解决方案"、"学习建议"和"重点关注"必须是数组
6. "学习计划"必须是包含"每日"、"每周"、"每月"字段的对象
7. 确保JSON不被截断，完整返回所有内容
8. 不要在JSON前后添加任何标记或分隔符
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

请严格按照以下JSON格式输出分析报告：

{{
    "综合分析": "详细分析学习情况，重点说明错题暴露的问题、知识掌握程度、学习行为特点，不少于300字",
    "主要问题": [
        "问题1：具体描述（包括科目、知识点、错误类型、具体表现）",
        "问题2：具体描述",
        "问题3：具体描述"
    ],
    "解决方案": [
        "针对问题1的具体解决方案，包含具体方法和操作步骤",
        "针对问题2的具体解决方案",
        "针对问题3的具体解决方案"
    ],
    "学习建议": [
        "建议1：具体可执行的建议，包含时间安排",
        "建议2：具体可执行的建议"
    ],
    "学习计划": {{
        "每日": "具体到时间段和学习内容，例如：周一至周五每天晚7-8点复习数学错题",
        "每周": "本周重点目标和任务，例如：本周完成二次函数所有错题的费曼笔记",
        "每月": "本月学习目标和预期成果，例如：本月彻底掌握一元二次方程所有题型"
    }},
    "效率评分": 0.75,
    "重点关注": ["需要重点加强的知识点1", "需要重点加强的知识点2"]
}}

**内容要求**：
- 主要问题必须基于真实错题数据，问题描述要包含具体知识点和错误类型
- 解决方案要与问题一一对应，具有可操作性
- 学习计划要具体，包含时间分配和内容安排
- 效率评分要客观合理，使用0.0-1.0之间的数值
- 综合分析不少于300字，详细分析学习情况
"""
    return prompt


async def analyze_study_report_with_ai(
    user_id: int,
    period: str,
    stats: Dict,
    weak_points: List,
    knowledge_points: List,
    current_user: models.User = None
) -> StudyReportAnalyzeResponse:
    """使用AI分析学习报告"""
    if not ai_service.is_configured(current_user):
        return StudyReportAnalyzeResponse(
            success=False,
            analysis="AI服务未配置，无法生成分析报告。请在个人中心设置AI API Key。",
            recommendations=["请先配置AI服务以获取个性化学习分析"],
            efficiency_score=0.0,
            key_points=["配置AI服务"]
        )

    try:
        user_name = current_user.username if current_user else "同学"
        prompt = build_study_report_prompt(
            user_id=user_id,
            period=period,
            stats=stats,
            weak_points=weak_points,
            knowledge_points=knowledge_points,
            user_name=user_name
        )

        provider = ai_service.get_provider_for_user(current_user)

        response = await provider.chat(
            [
                {
                    "role": "system",
                    "content": "你是一位资深教育分析师，擅长客观分析学生学习数据并给出专业建议。请严格按照JSON格式输出，确保JSON格式正确，特别是字符串要正确终止。"
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            max_tokens=8000
        )

        # 增强的JSON解析函数
        def parse_ai_response(response_text):
            json_str = response_text.strip()
            
            # 1. 移除代码块标记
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
            
            # 2. 清理字符串
            json_str = json_str.strip()
            
            # 3. 移除可能的前缀和后缀文本
            # 移除JSON前后的任何非JSON文本
            import re
            # 尝试找到JSON的开始和结束位置
            json_match = re.search(r'\{[\s\S]*\}', json_str)
            if json_match:
                json_str = json_match.group(0)
            
            # 4. 查找JSON边界
            first_brace = json_str.find('{')
            last_brace = json_str.rfind('}')
            
            if first_brace != -1 and last_brace != -1:
                # 提取JSON部分
                possible_json = json_str[first_brace:last_brace+1]
                
                # 尝试多种解析方法
                parsing_methods = [
                    ("直接解析", lambda x: json.loads(x)),
                    ("移除注释后解析", lambda x: json.loads(re.sub(r'//.*$', '', re.sub(r'/\*.*?\*/', '', x, flags=re.DOTALL), flags=re.MULTILINE))),
                    ("修复引号问题后解析", lambda x: json.loads(x[:quotes[-1]] + x[quotes[-1]+1:] if (quotes := [m.start() for m in re.finditer('"', x)]) and len(quotes) % 2 != 0 else x)),
                    ("移除多余空白后解析", lambda x: json.loads(re.sub(r'\s+', ' ', x))),
                    ("修复转义字符后解析", lambda x: json.loads(x.replace('\\"', '"').replace('\\n', '\n'))),
                ]
                
                for method_name, method_func in parsing_methods:
                    try:
                        result = method_func(possible_json)
                        print(f"JSON解析成功: {method_name}")
                        return result
                    except json.JSONDecodeError as e:
                        print(f"{method_name}失败: {str(e)}")
                        continue
            
            # 尝试直接解析整个字符串
            try:
                result = json.loads(json_str)
                print("直接解析整个字符串成功")
                return result
            except json.JSONDecodeError as e:
                print(f"直接解析整个字符串失败: {str(e)}")
            
            # 最后尝试: 清理所有非JSON字符后解析
            try:
                # 只保留JSON相关的字符
                cleaned_json = re.sub(r'[^\{\}\[\]\",:0-9a-zA-Z\s]', '', json_str)
                result = json.loads(cleaned_json)
                print("清理非JSON字符后解析成功")
                return result
            except json.JSONDecodeError as e:
                print(f"清理非JSON字符后解析失败: {str(e)}")
            
            return None
        
        # 解析AI响应
        result = parse_ai_response(response)
        
        if not result:
            # 打印错误信息和AI返回的内容，以便调试
            print(f"JSON解析错误: 无法解析AI返回的内容")
            print(f"AI返回的内容: {response[:500]}..." if len(response) > 500 else f"AI返回的内容: {response}")
            # 创建默认分析结果 - success=False 让前端能正确识别失败
            return StudyReportAnalyzeResponse(
                success=False,
                analysis="AI分析结果格式异常，JSON解析失败。请尝试重新分析，或检查AI服务配置。",
                problems=["AI返回的JSON格式不正确"],
                solutions=["请重新点击AI分析按钮", "如果问题持续，请检查AI服务配置"],
                recommendations=["稍后重试AI分析"],
                study_plan={"daily": "", "weekly": "", "monthly": ""},
                efficiency_score=0.0,
                key_points=["AI分析格式异常"]
            )

        # 统一study_plan的中英文key（AI可能返回中文key"每日/每周/每月"或英文key"daily/weekly/monthly"）
        raw_study_plan = result.get("学习计划", result.get("study_plan", {"daily": "", "weekly": "", "monthly": ""}))
        normalized_study_plan = {
            "daily": raw_study_plan.get("daily") or raw_study_plan.get("每日", ""),
            "weekly": raw_study_plan.get("weekly") or raw_study_plan.get("每周", ""),
            "monthly": raw_study_plan.get("monthly") or raw_study_plan.get("每月", "")
        }

        return StudyReportAnalyzeResponse(
            analysis=result.get("综合分析", result.get("analysis", "")),
            problems=result.get("主要问题", result.get("problems", [])),
            solutions=result.get("解决方案", result.get("solutions", [])),
            recommendations=result.get("学习建议", result.get("recommendations", [])),
            study_plan=normalized_study_plan,
            efficiency_score=result.get("效率评分", result.get("efficiency_score", 0.0)),
            key_points=result.get("重点关注", result.get("key_points", []))
        )

    except json.JSONDecodeError as e:
        return StudyReportAnalyzeResponse(
            success=False,
            analysis=f"AI分析结果格式异常：{str(e)}",
            recommendations=["请检查AI服务配置"],
            efficiency_score=0.0,
            key_points=[]
        )
    except Exception as e:
        return StudyReportAnalyzeResponse(
            success=False,
            analysis=f"AI分析失败：{str(e)}",
            recommendations=["请检查网络连接和AI服务配置"],
            efficiency_score=0.0,
            key_points=[]
        )


from pydantic import BaseModel
from typing import Optional

class StudyReportAnalyzeRequest(BaseModel):
    period: str = "day"
    stats: dict
    knowledge_points: list = []


@router.post("/analyze-custom-report")
async def analyze_custom_study_report(
    request: StudyReportAnalyzeRequest,
    current_user: models.User = Depends(auth.get_current_user)
):
    try:
        ai_result = await analyze_study_report_with_ai(
            user_id=current_user.id,
            period=request.period,
            stats=request.stats,
            weak_points=[],
            knowledge_points=request.knowledge_points or [],
            current_user=current_user
        )

        return {
            "code": 200 if ai_result.success else 500,
            "message": "自定义学习分析成功" if ai_result.success else "自定义分析失败",
            "data": ai_result.to_dict()
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"自定义学习分析失败: {str(e)}")


@router.post("/analyze-report")
async def analyze_study_report_api(
    req: StudyReportAnalyzeRequest,
    current_user: models.User = Depends(auth.get_current_user)
):
    try:
        weak_points = []
        if req.knowledge_points:
            for kp in req.knowledge_points:
                if isinstance(kp, dict):
                    wrong_count = kp.get('wrong_count', 0)
                    mastered = kp.get('mastered', False)
                    if wrong_count >= 3 and not mastered:
                        weak_points.append(kp)

        ai_result = await analyze_study_report_with_ai(
            user_id=current_user.id,
            period=req.period,
            stats=req.stats,
            weak_points=weak_points,
            knowledge_points=req.knowledge_points,
            current_user=current_user
        )

        return {
            "code": 200 if ai_result.success else 500,
            "message": "AI分析成功" if ai_result.success else "AI分析失败",
            "data": ai_result.to_dict(),
            "ai_analysis_html": ai_result.to_html()  # 添加HTML格式供前端渲染
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI学习分析失败: {str(e)}")


from fastapi.responses import StreamingResponse
import report_generator


@router.get("/report/{report_id}/pdf")
async def generate_report_pdf(
    report_id: str,
    period: str = "day",
    date: Optional[str] = None,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    try:
        from wrong_question_report import get_date_range

        start_time, end_time, date_prefixes, date_range = get_date_range(period, date)
        user_id = current_user.id

        wrong_questions = []
        for prefix in date_prefixes:
            wqs = db.query(models.WrongQuestion).filter(
                models.WrongQuestion.user_id == user_id,
                models.WrongQuestion.created_at.like(f"{prefix}%")
            ).all()
            wrong_questions.extend(wqs)

        wrong_questions_count = len(wrong_questions)

        redo_count = sum(wq.redo_count or 0 for wq in wrong_questions)

        feynman_count = 0
        for prefix in date_prefixes:
            count = db.query(models.FeynmanRecord).filter(
                models.FeynmanRecord.user_id == user_id,
                models.FeynmanRecord.created_at.like(f"{prefix}%")
            ).count()
            feynman_count += count

        ai_judgment_count = 0
        ai_judgments = []
        for wq in wrong_questions:
            if wq.redo_ai_analysis and wq.redo_ai_analysis.strip():
                ai_judgment_count += 1

        mastered_count = sum(1 for wq in wrong_questions if wq.is_mastered)

        total_review_time = sum((wq.redo_count or 0) * 5 for wq in wrong_questions)

        stats = {
            "wrong_questions_count": wrong_questions_count,
            "redo_count": redo_count,
            "feynman_count": feynman_count,
            "ai_judgment_count": ai_judgment_count,
            "mastered_count": mastered_count,
            "total_review_time": total_review_time,
            "ai_judgments": ai_judgments
        }

        weak_points = []
        knowledge_points = []

        ai_result = await analyze_study_report_with_ai(
            user_id=user_id,
            period=period,
            stats=stats,
            weak_points=weak_points,
            knowledge_points=knowledge_points,
            current_user=current_user
        )

        from report_generator import pdf_generator
        pdf_bytes = pdf_generator.generate_report_pdf(
            user=current_user,
            period=period,
            stats=stats,
            analysis_result=ai_result.to_dict(),
            weak_points=weak_points,
            knowledge_points=knowledge_points
        )

        return StreamingResponse(
            io.BytesIO(pdf_bytes),
            media_type="application/pdf",
            headers={
                "Content-Disposition": f"attachment; filename=study_report_{period}_{datetime.now().strftime('%Y%m%d')}.pdf"
            }
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"生成PDF失败: {str(e)}")


@router.post("/generate-report-pdf")
async def generate_study_report_pdf_api(
    req: StudyReportAnalyzeRequest,
    current_user: models.User = Depends(auth.get_current_user)
):
    try:
        weak_points = []
        if req.knowledge_points:
            for kp in req.knowledge_points:
                if isinstance(kp, dict):
                    wrong_count = kp.get('wrong_count', 0)
                    mastered = kp.get('mastered', False)
                    if wrong_count >= 3 and not mastered:
                        weak_points.append(kp)

        ai_result = await analyze_study_report_with_ai(
            user_id=current_user.id,
            period=req.period,
            stats=req.stats,
            weak_points=weak_points,
            knowledge_points=req.knowledge_points,
            current_user=current_user
        )

        from report_generator import pdf_generator
        pdf_bytes = pdf_generator.generate_report_pdf(
            user=current_user,
            period=req.period,
            stats=req.stats,
            analysis_result=ai_result.to_dict(),
            weak_points=weak_points,
            knowledge_points=req.knowledge_points
        )

        return StreamingResponse(
            io.BytesIO(pdf_bytes),
            media_type="application/pdf",
            headers={
                "Content-Disposition": f"attachment; filename=study_report_{req.period}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
            }
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"生成PDF失败: {str(e)}")
