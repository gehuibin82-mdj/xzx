"""
学习报告PDF生成模块
使用reportlab库生成可打印的学习报告PDF
"""
import os
import io
from datetime import datetime
from typing import Dict, List, Optional, Any
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm, mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from fastapi import HTTPException
from sqlalchemy.orm import Session
import models
import database


class ReportPDFGenerator:
    """学习报告PDF生成器"""
    
    def __init__(self):
        self.styles = getSampleStyleSheet()
        self._setup_custom_styles()
    
    def _setup_custom_styles(self):
        """设置自定义样式"""
        # 标题样式
        self.styles.add(ParagraphStyle(
            name='TitleStyle',
            parent=self.styles['Title'],
            fontSize=24,
            spaceAfter=30,
            textColor=colors.HexColor('#2C3E50'),
            alignment=TA_CENTER
        ))
        
        # 副标题样式
        self.styles.add(ParagraphStyle(
            name='SubtitleStyle',
            parent=self.styles['Heading2'],
            fontSize=16,
            spaceBefore=10,
            spaceAfter=15,
            textColor=colors.HexColor('#3498DB'),
            alignment=TA_LEFT
        ))
        
        # 正文样式
        self.styles.add(ParagraphStyle(
            name='BodyStyle',
            parent=self.styles['Normal'],
            fontSize=11,
            leading=14,
            spaceAfter=6,
            textColor=colors.HexColor('#2C3E50')
        ))
        
        # 强调文本样式
        self.styles.add(ParagraphStyle(
            name='EmphasisStyle',
            parent=self.styles['Normal'],
            fontSize=11,
            leading=14,
            spaceAfter=6,
            textColor=colors.HexColor('#E74C3C'),
            backColor=colors.HexColor('#FDEDEC'),
            borderPadding=5,
            borderWidth=1,
            borderColor=colors.HexColor('#F5B7B1')
        ))
        
        # 小标题样式
        self.styles.add(ParagraphStyle(
            name='SmallTitleStyle',
            parent=self.styles['Heading3'],
            fontSize=14,
            spaceBefore=15,
            spaceAfter=10,
            textColor=colors.HexColor('#2980B9')
        ))
        
        # 页脚样式
        self.styles.add(ParagraphStyle(
            name='FooterStyle',
            parent=self.styles['Normal'],
            fontSize=9,
            textColor=colors.gray,
            alignment=TA_CENTER
        ))
    
    def _create_header(self, user_name: str, period: str) -> List:
        """创建报告头部"""
        elements = []
        
        # 报告标题
        period_name = {
            "day": "每日",
            "week": "每周", 
            "weekly": "每周",
            "month": "每月",
            "monthly": "每月"
        }.get(period, "学习")
        
        title = f"{user_name}同学{period_name}学习报告"
        elements.append(Paragraph(title, self.styles['TitleStyle']))
        
        # 生成日期
        current_date = datetime.now().strftime("%Y年%m月%d日 %H:%M")
        elements.append(Paragraph(f"报告生成时间: {current_date}", self.styles['BodyStyle']))
        elements.append(Spacer(1, 20))
        
        return elements
    
    def _create_student_info_section(self, user: models.User) -> List:
        """创建学生信息部分"""
        elements = []
        
        elements.append(Paragraph("学生信息", self.styles['SubtitleStyle']))
        
        info_data = [
            ["姓名", user.real_name or user.username or user.name or "未填写"],
            ["年级", user.grade or "未填写"],
            ["学期", user.semester or "未填写"],
            ["学习偏好", self._get_learning_preference_text(user.learning_preference)],
            ["当前等级", f"Lv.{user.level}"],
            ["累计学习", f"{user.total_study_minutes}分钟"],
            ["累计答题", f"{user.total_quiz_count}题"],
            ["累计费曼笔记", f"{user.total_feynman_count}篇"]
        ]
        
        # 创建表格
        table = Table(info_data, colWidths=[4*cm, 10*cm])
        table.setStyle(TableStyle([
            ('GRID', (0, 0), (-1, -1), 0.5, colors.lightgrey),
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#F8F9FA')),
            ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
        ]))
        
        elements.append(table)
        elements.append(Spacer(1, 20))
        
        return elements
    
    def _get_learning_preference_text(self, preference: str) -> str:
        """获取学习偏好文本"""
        preferences = {
            "learn_first": "先学习后练习",
            "practice_first": "先练习后学习",
            "review_first": "先复习再学习"
        }
        return preferences.get(preference, "未设置")
    
    def _create_stats_section(self, stats: Dict) -> List:
        """创建学习数据统计部分"""
        elements = []
        
        elements.append(Paragraph("学习数据统计", self.styles['SubtitleStyle']))
        
        # 主要统计数据
        main_stats = [
            ["新增错题数", f"{stats.get('wrong_questions_count', 0)} 题"],
            ["重做次数", f"{stats.get('redo_count', 0)} 次"],
            ["费曼笔记数", f"{stats.get('feynman_count', 0)} 篇"],
            ["AI评判次数", f"{stats.get('ai_judgment_count', 0)} 次"],
            ["已掌握错题", f"{stats.get('mastered_count', 0)} 题"],
            ["总复习时长", f"{stats.get('total_review_time', 0)} 分钟"]
        ]
        
        # 创建统计数据表格
        table = Table(main_stats, colWidths=[6*cm, 8*cm])
        table.setStyle(TableStyle([
            ('GRID', (0, 0), (-1, -1), 0.5, colors.lightgrey),
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#3498DB')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#F8F9FA')),
            ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 11),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
        ]))
        
        elements.append(table)
        elements.append(Spacer(1, 20))
        
        return elements
    
    def _create_ai_analysis_section(self, analysis_result: Dict) -> List:
        """创建AI分析报告部分"""
        elements = []
        
        elements.append(Paragraph("AI学习分析报告", self.styles['SubtitleStyle']))
        
        # 学习效率评分
        efficiency_score = analysis_result.get('efficiency_score', 0.0)
        score_text = f"学习效率评分: {efficiency_score:.2f}/1.0"
        score_color = colors.green if efficiency_score >= 0.7 else colors.orange if efficiency_score >= 0.5 else colors.red
        
        elements.append(Paragraph(score_text, ParagraphStyle(
            name='ScoreStyle',
            parent=self.styles['BodyStyle'],
            fontSize=12,
            textColor=score_color,
            alignment=TA_CENTER
        )))
        elements.append(Spacer(1, 10))
        
        # 综合学习分析
        analysis_text = analysis_result.get('analysis', '')
        if analysis_text:
            elements.append(Paragraph("综合学习分析", self.styles['SmallTitleStyle']))
            elements.append(Paragraph(analysis_text, self.styles['BodyStyle']))
            elements.append(Spacer(1, 15))
        
        # 问题清单
        problems = analysis_result.get('problems', [])
        if problems:
            elements.append(Paragraph("问题清单", self.styles['SmallTitleStyle']))
            for i, problem in enumerate(problems, 1):
                elements.append(Paragraph(f"{i}. {problem}", self.styles['BodyStyle']))
            elements.append(Spacer(1, 15))
        
        # 解决方案
        solutions = analysis_result.get('solutions', [])
        if solutions:
            elements.append(Paragraph("解决方案", self.styles['SmallTitleStyle']))
            for i, solution in enumerate(solutions, 1):
                elements.append(Paragraph(f"{i}. {solution}", self.styles['BodyStyle']))
            elements.append(Spacer(1, 15))
        
        # 学习建议
        recommendations = analysis_result.get('recommendations', [])
        if recommendations:
            elements.append(Paragraph("学习建议", self.styles['SmallTitleStyle']))
            for i, recommendation in enumerate(recommendations, 1):
                elements.append(Paragraph(f"{i}. {recommendation}", self.styles['BodyStyle']))
            elements.append(Spacer(1, 15))
        
        # 学习计划
        study_plan = analysis_result.get('study_plan', {})
        if study_plan:
            elements.append(Paragraph("未来学习规划", self.styles['SmallTitleStyle']))
            
            daily_plan = study_plan.get('daily', '')
            weekly_plan = study_plan.get('weekly', '')
            monthly_plan = study_plan.get('monthly', '')
            
            if daily_plan:
                elements.append(Paragraph("每日计划:", ParagraphStyle(
                    name='PlanTitleStyle',
                    parent=self.styles['BodyStyle'],
                    fontSize=11,
                    textColor=colors.HexColor('#27AE60')
                )))
                elements.append(Paragraph(daily_plan, self.styles['BodyStyle']))
                elements.append(Spacer(1, 8))
            
            if weekly_plan:
                elements.append(Paragraph("每周计划:", ParagraphStyle(
                    name='PlanTitleStyle',
                    parent=self.styles['BodyStyle'],
                    fontSize=11,
                    textColor=colors.HexColor('#2980B9')
                )))
                elements.append(Paragraph(weekly_plan, self.styles['BodyStyle']))
                elements.append(Spacer(1, 8))
            
            if monthly_plan:
                elements.append(Paragraph("每月目标:", ParagraphStyle(
                    name='PlanTitleStyle',
                    parent=self.styles['BodyStyle'],
                    fontSize=11,
                    textColor=colors.HexColor('#8E44AD')
                )))
                elements.append(Paragraph(monthly_plan, self.styles['BodyStyle']))
                elements.append(Spacer(1, 15))
        
        # 鼓励话语
        encouragement = analysis_result.get('encouragement', '')
        if encouragement:
            elements.append(Paragraph("鼓励话语", self.styles['SmallTitleStyle']))
            elements.append(Paragraph(encouragement, ParagraphStyle(
                name='EncouragementStyle',
                parent=self.styles['BodyStyle'],
                fontSize=12,
                textColor=colors.HexColor('#E67E22'),
                alignment=TA_CENTER,
                backColor=colors.HexColor('#FEF9E7'),
                borderPadding=10,
                borderWidth=1,
                borderColor=colors.HexColor('#FAD7A0')
            )))
        
        return elements
    
    def _create_footer(self, current_page: int, page_count: int) -> List:
        """创建页脚"""
        elements = []
        elements.append(Spacer(1, 20))
        elements.append(Paragraph(f"第 {current_page} 页 / 共 {page_count} 页", self.styles['FooterStyle']))
        elements.append(Paragraph("小紫希自习平台 - 让学习更高效", self.styles['FooterStyle']))
        return elements
    
    def generate_report_pdf(
        self,
        user: models.User,
        period: str,
        stats: Dict,
        analysis_result: Dict,
        weak_points: List = None,
        knowledge_points: List = None
    ) -> bytes:
        """
        生成学习报告PDF
        
        Args:
            user: 用户对象
            period: 统计周期
            stats: 统计数据
            analysis_result: AI分析结果
            weak_points: 薄弱知识点列表
            knowledge_points: 知识点统计列表
            
        Returns:
            bytes: PDF文件字节流
        """
        # 创建内存缓冲区
        buffer = io.BytesIO()
        
        # 创建PDF文档
        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            rightMargin=2*cm,
            leftMargin=2*cm,
            topMargin=2*cm,
            bottomMargin=2*cm
        )
        
        # 构建文档内容
        elements = []
        
        # 1. 报告头部
        elements.extend(self._create_header(user.real_name or user.username, period))
        
        # 2. 学生信息部分
        elements.extend(self._create_student_info_section(user))
        
        # 3. 学习数据统计部分
        elements.extend(self._create_stats_section(stats))
        
        # 4. 如果内容过多，添加分页
        if len(elements) > 40:  # 估计值
            elements.append(PageBreak())
        
        # 5. AI分析报告部分
        elements.extend(self._create_ai_analysis_section(analysis_result))
        
        # 6. 如果有薄弱知识点，添加额外部分
        if weak_points and len(weak_points) > 0:
            elements.append(PageBreak())
            elements.append(Paragraph("薄弱知识点分析", self.styles['SubtitleStyle']))
            
            for i, point in enumerate(weak_points[:20], 1):  # 最多显示20个
                if isinstance(point, dict):
                    title = point.get('title', '未知知识点')
                    wrong_count = point.get('wrong_count', 0)
                    elements.append(Paragraph(f"{i}. {title} - 错题 {wrong_count} 道", self.styles['BodyStyle']))
                else:
                    elements.append(Paragraph(f"{i}. {point}", self.styles['BodyStyle']))
            
            elements.append(Spacer(1, 20))
        
        # 生成PDF
        doc.build(elements, onFirstPage=lambda canvas, doc: self._add_page_footer(canvas, doc, 1),
                           onLaterPages=lambda canvas, doc: self._add_page_footer(canvas, doc, doc.page))
        
        # 获取PDF字节流
        pdf_bytes = buffer.getvalue()
        buffer.close()
        
        return pdf_bytes
    
    def _add_page_footer(self, canvas, doc, page_num):
        """添加页脚到每一页"""
        canvas.saveState()
        
        # 页脚文本
        footer_text = f"第 {page_num} 页 / 小紫希自习平台"
        canvas.setFont('Helvetica', 9)
        canvas.setFillColor(colors.gray)
        
        # 在页面底部居中显示页脚
        canvas.drawCentredString(doc.pagesize[0] / 2, 1*cm, footer_text)
        
        canvas.restoreState()


# 全局PDF生成器实例
pdf_generator = ReportPDFGenerator()


def generate_study_report_pdf(
    user_id: int,
    period: str,
    stats: Dict,
    analysis_result: Dict,
    weak_points: List = None,
    knowledge_points: List = None,
    db: Session = None
) -> bytes:
    """
    生成学习报告PDF的便捷函数
    
    Args:
        user_id: 用户ID
        period: 统计周期
        stats: 统计数据
        analysis_result: AI分析结果
        weak_points: 薄弱知识点列表
        knowledge_points: 知识点统计列表
        db: 数据库会话（可选）
        
    Returns:
        bytes: PDF文件字节流
    """
    try:
        # 获取用户信息
        user = None
        if db is not None:
            user = db.query(models.User).filter(models.User.id == user_id).first()
        
        # 如果无法从数据库获取用户信息，创建临时用户对象
        if not user:
            # 创建临时用户对象，使用默认值
            from sqlalchemy.ext.declarative import declarative_base
            Base = declarative_base()
            
            class TempUser:
                id = user_id
                username = f"用户{user_id}"
                name = f"用户{user_id}"
                real_name = f"学生{user_id}"
                grade = "未设置"
                semester = "未设置"
                learning_preference = "learn_first"
                level = 1
                total_study_minutes = 0
                total_quiz_count = 0
                total_feynman_count = 0
            
            user = TempUser()
        
        # 生成PDF
        pdf_bytes = pdf_generator.generate_report_pdf(
            user=user,
            period=period,
            stats=stats,
            analysis_result=analysis_result,
            weak_points=weak_points,
            knowledge_points=knowledge_points
        )
        
        return pdf_bytes
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"生成PDF失败: {str(e)}")


def save_pdf_to_file(pdf_bytes: bytes, filename: str = None) -> str:
    """
    将PDF字节流保存到文件
    
    Args:
        pdf_bytes: PDF字节流
        filename: 文件名（可选）
        
    Returns:
        str: 文件路径
    """
    if filename is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"study_report_{timestamp}.pdf"
    
    # 确保uploads目录存在
    upload_dir = os.path.join(os.path.dirname(__file__), "uploads", "reports")
    os.makedirs(upload_dir, exist_ok=True)
    
    filepath = os.path.join(upload_dir, filename)
    
    with open(filepath, 'wb') as f:
        f.write(pdf_bytes)
    
    return filepath