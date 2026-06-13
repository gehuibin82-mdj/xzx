"""
题库管理 API 模块（Sprint 5 重构 + 增强）
路径：/questions/（管理端） + /quiz/start + /quiz/submit（学生端）
功能：题目CRUD、批量导入（JSON+CSV+Excel）、Excel模板下载、随机出题、推荐出题、提交判分、错题自动入错题本
"""
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, Form
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from typing import Optional, List
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func, Integer
from collections import defaultdict
import random
import uuid
import csv
import io
from datetime import datetime, timedelta

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

import models
from database import get_db
from auth import get_current_user, require_admin
from audit import log_audit, ACTIONS

router = APIRouter(tags=["题库管理"])

# 题型常量
VALID_QUESTION_TYPES = ("single_choice", "multi_choice", "true_false", "fill_blank", "calculation")


# ==================== Pydantic Schemas ====================

# --- 管理端 ---

class OptionCreate(BaseModel):
    option_key: str = Field(..., description="选项标识：A/B/C/D")
    option_text: str = Field(..., description="选项内容")
    is_correct: bool = Field(default=False, description="是否为正确答案")


class QuestionCreate(BaseModel):
    subject_id: int = Field(..., description="科目ID")
    knowledge_point_id: Optional[int] = Field(None, description="知识点ID（可选）")
    question_type: str = Field("single_choice", description="题型：single_choice/multi_choice/true_false/fill_blank/calculation")
    question_text: str = Field(..., description="题目内容")
    difficulty: int = Field(3, ge=1, le=5, description="难度1-5")
    explanation: Optional[str] = Field("", description="解析")
    fill_answer: Optional[str] = Field("", description="填空题/计算题答案（fill_blank/calculation类型使用）")
    image_url: Optional[str] = Field("", description="题目图片URL")
    tags: Optional[str] = Field("", description="标签，逗号分隔")
    options: Optional[List[OptionCreate]] = Field(None, description="选项列表（填空题可省略）")


class QuestionUpdate(BaseModel):
    knowledge_point_id: Optional[int] = None
    question_type: Optional[str] = None
    question_text: Optional[str] = None
    difficulty: Optional[int] = Field(None, ge=1, le=5)
    explanation: Optional[str] = None
    fill_answer: Optional[str] = None
    image_url: Optional[str] = None
    tags: Optional[str] = None
    is_active: Optional[bool] = None
    options: Optional[List[OptionCreate]] = None


class BatchImportItem(BaseModel):
    subject_id: int
    knowledge_point_id: Optional[int] = None
    question_type: str = "single_choice"
    question_text: str
    difficulty: int = 3
    explanation: str = ""
    fill_answer: str = ""
    tags: str = ""
    options: Optional[List[OptionCreate]] = None


# --- 学生端 ---

class QuizStartRequest(BaseModel):
    subject_id: int = Field(..., description="科目ID")
    knowledge_point_id: Optional[int] = Field(None, description="知识点ID（单个，可选，兼容旧版）")
    knowledge_point_ids: Optional[List[int]] = Field(None, description="知识点ID列表（多选，优先于 knowledge_point_id）")
    question_type: Optional[str] = Field(None, description="题型筛选（可选）")
    difficulty: Optional[int] = Field(None, ge=1, le=5, description="难度筛选（可选）")
    count: int = Field(10, ge=1, le=50, description="出题数量")
    mode: str = Field("random", description="出题模式：random/weak/review/wrong")


class AnswerItem(BaseModel):
    question_id: int
    user_answer: str = Field(..., description="用户答案，如 A 或 A,B（多选）或填空内容")
    time_spent_seconds: Optional[int] = Field(0, description="答题用时（秒）")
    thinking: Optional[str] = Field(None, description="用户答题思路")


class QuizSubmitRequest(BaseModel):
    quiz_session_id: str = Field(..., description="练习session ID")
    answers: List[AnswerItem] = Field(..., description="答案列表")


# ==================== 管理端接口 ====================

@router.post("/questions/")
def create_question(data: QuestionCreate, db: Session = Depends(get_db), admin=Depends(require_admin)):
    """创建题目（含选项），需要管理员权限"""
    # 验证科目是否存在
    subject = db.query(models.Subject).filter(models.Subject.id == data.subject_id).first()
    if not subject:
        raise HTTPException(status_code=404, detail="科目不存在")

    # 验证知识点是否存在（如果指定了的话）
    if data.knowledge_point_id:
        kp = db.query(models.KnowledgePoint).filter(models.KnowledgePoint.id == data.knowledge_point_id).first()
        if not kp:
            raise HTTPException(status_code=404, detail="知识点不存在")
        # 验证知识点必须属于该科目
        if kp.subject_id != data.subject_id:
            raise HTTPException(status_code=400, detail=f"知识点「{kp.title}」不属于科目「{subject.name}」，请选择正确的知识点")

    # 验证题型合法性
    if data.question_type not in VALID_QUESTION_TYPES:
        raise HTTPException(status_code=400, detail=f"无效的题型，可选：{VALID_QUESTION_TYPES}")

    # 验证选项
    _validate_options_for_type(data.question_type, data.options, data.fill_answer)

    # 填空题/计算题：从 options 中提取 fill_answer（如果未直接提供）
    effective_fill_answer = data.fill_answer or ""
    if data.question_type in ("fill_blank", "calculation") and not effective_fill_answer and data.options:
        correct_opt = next((o for o in data.options if o.is_correct), None)
        if correct_opt:
            effective_fill_answer = correct_opt.option_text

    question = models.Question(
        subject_id=data.subject_id,
        knowledge_point_id=data.knowledge_point_id,
        question_type=data.question_type,
        question_text=data.question_text,
        difficulty=data.difficulty,
        explanation=data.explanation or "",
        fill_answer=effective_fill_answer,
        image_url=data.image_url or "",
        tags=data.tags or "",
        created_by=admin.id,
    )
    db.add(question)
    db.flush()  # 获取 question.id

    # 添加选项（如果有）
    if data.options:
        for idx, opt in enumerate(data.options):
            option = models.QuestionOption(
                question_id=question.id,
                option_key=opt.option_key.upper(),
                option_text=opt.option_text,
                is_correct=opt.is_correct,
                sort_order=idx,
            )
            db.add(option)

    db.commit()
    db.refresh(question)
    # 审计日志
    log_audit(db, admin.id, admin.username, ACTIONS["QUESTION_CREATE"], "question", question.id,
              f"创建题目: {question.question_text[:50]}...")
    return _question_to_dict(question, include_answer=True)


@router.get("/questions/")
def list_questions(
    subject_id: Optional[int] = Query(None, description="科目ID筛选"),
    knowledge_point_id: Optional[int] = Query(None, description="知识点ID筛选"),
    question_type: Optional[str] = Query(None, description="题型筛选"),
    difficulty: Optional[int] = Query(None, ge=1, le=5, description="难度筛选"),
    is_active: Optional[bool] = Query(None, description="是否启用"),
    keyword: Optional[str] = Query(None, description="关键词搜索（题目内容）"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    admin=Depends(require_admin),
):
    """题目列表（管理端，支持筛选分页，含答案）"""
    query = db.query(models.Question).options(
        joinedload(models.Question.knowledge_point),
        joinedload(models.Question.subject),
        joinedload(models.Question.options),
    )

    if subject_id is not None:
        query = query.filter(models.Question.subject_id == subject_id)
    if knowledge_point_id is not None:
        query = query.filter(models.Question.knowledge_point_id == knowledge_point_id)
    if question_type is not None:
        query = query.filter(models.Question.question_type == question_type)
    if difficulty is not None:
        query = query.filter(models.Question.difficulty == difficulty)
    if is_active is not None:
        query = query.filter(models.Question.is_active == is_active)
    if keyword:
        query = query.filter(models.Question.question_text.ilike(f"%{keyword}%"))

    total = query.count()
    questions = query.order_by(models.Question.id.desc()).offset((page - 1) * page_size).limit(page_size).all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [_question_to_dict(q, include_answer=True) for q in questions],
    }


# 注意：静态路径路由必须在动态路径 /questions/{question_id} 之前注册，避免路径参数吞噬
@router.get("/questions/import-template")
def download_import_template(
    db: Session = Depends(get_db),
    admin=Depends(require_admin),
):
    """下载 Excel 导入模板（含示例数据）"""
    wb = Workbook()
    ws = wb.active
    ws.title = "题目导入模板"

    # 表头样式
    header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=11)
    thin_border = Border(
        left=Side(style="thin"),
        right=Side(style="thin"),
        top=Side(style="thin"),
        bottom=Side(style="thin"),
    )

    headers = [
        "学段", "科目", "知识点", "题型",
        "题目内容", "难度(1-5)", "解析", "标签",
        "选项A", "选项B", "选项C", "选项D", "选项E", "选项F",
        "正确答案"
    ]
    for col_idx, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_idx, value=header)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = thin_border

    # 示例数据（用实际存在的科目）
    examples = [
        ["初中", "历史", "秦统一中国", "单选", "秦始皇统一六国是在哪一年？", 3, "公元前221年，秦王嬴政灭六国统一天下", "期中考试",
         "公元前230年", "公元前221年", "公元前210年", "公元前206年", "", "B"],
        ["初中", "历史", "秦统一中国", "多选", "以下哪些是秦朝巩固统一的措施？（多选）", 4, "秦朝采取了一系列巩固统一的措施", "单元测试",
         "统一文字", "统一度量衡", "推行郡县制", "分封诸侯", "", "A,B,C"],
        ["初中", "数学", "一元一次方程", "判断", "方程 x+1=0 的解是 x=1", 2, "实际解是 x=-1", "课堂练习",
         "正确", "错误", "", "", "", "B"],
        ["初中", "英语", "一般过去时", "填空", "She ___ (go) to school yesterday.", 2, "go 的过去式是 went", "基础练习",
         "", "", "", "", "", "went"],
    ]
    for row_idx, row_data in enumerate(examples, 2):
        for col_idx, value in enumerate(row_data, 1):
            cell = ws.cell(row=row_idx, column=col_idx, value=value)
            cell.border = thin_border
            cell.alignment = Alignment(vertical="center", wrap_text=True)

    # 说明 sheet
    ws2 = wb.create_sheet("填写说明")
    instructions = [
        ["字段", "说明", "必填", "示例"],
        ["学段", "小学/初中/高中", "是", "初中"],
        ["科目", "该学段下的科目名称", "是", "历史"],
        ["知识点", "关联的知识点标题（需已存在于系统中）", "否", "秦统一中国"],
        ["题型", "单选/多选/判断/填空/计算", "是", "单选"],
        ["题目内容", "题目正文，支持LaTeX公式（$x^2$）", "是", "秦始皇统一六国是在哪一年？"],
        ["难度(1-5)", "1入门 2简单 3中等 4困难 5挑战", "否(默认3)", "3"],
        ["解析", "题目解析（可选）", "否", "公元前221年..."],
        ["标签", "逗号分隔的标签（可选）", "否", "期中考试"],
        ["选项A-F", "选项内容，判断题无需填写（自动生成）", "选择题必填", "公元前221年"],
        ["正确答案", "单选填A/B/C/D；多选填A,B,C；填空题填答案文本", "是", "B"],
    ]
    for row_idx, row_data in enumerate(instructions):
        for col_idx, value in enumerate(row_data, 1):
            cell = ws2.cell(row=row_idx + 1, column=col_idx, value=value)
            cell.border = thin_border
            if row_idx == 0:
                cell.fill = header_fill
                cell.font = header_font

    # 列宽
    ws.column_dimensions['A'].width = 10
    ws.column_dimensions['B'].width = 10
    ws.column_dimensions['C'].width = 16
    ws.column_dimensions['D'].width = 10
    ws.column_dimensions['E'].width = 40
    ws.column_dimensions['F'].width = 12
    ws.column_dimensions['G'].width = 30
    ws.column_dimensions['H'].width = 14
    for col in "IJKLMNO":
        ws.column_dimensions[col].width = 18
    ws.column_dimensions['P'].width = 14

    # 输出到内存
    output = io.BytesIO()
    wb.save(output)
    output.seek(0)

    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=question_import_template.xlsx"},
    )


@router.get("/questions/{question_id}")
def get_question(question_id: int, db: Session = Depends(get_db), admin=Depends(require_admin)):
    """题目详情（管理端，含答案）"""
    question = db.query(models.Question).options(
        joinedload(models.Question.options),
        joinedload(models.Question.knowledge_point),
        joinedload(models.Question.subject),
    ).filter(models.Question.id == question_id).first()
    if not question:
        raise HTTPException(status_code=404, detail="题目不存在")
    return _question_to_dict(question, include_answer=True)


@router.put("/questions/{question_id}")
def update_question(question_id: int, data: QuestionUpdate, db: Session = Depends(get_db), admin=Depends(require_admin)):
    """更新题目"""
    question = db.query(models.Question).filter(models.Question.id == question_id).first()
    if not question:
        raise HTTPException(status_code=404, detail="题目不存在")

    # 验证知识点和科目匹配（如果同时提供了 subject_id 和 knowledge_point_id）
    effective_subject_id = data.subject_id if data.subject_id is not None else question.subject_id
    if data.knowledge_point_id is not None and data.knowledge_point_id:
        kp = db.query(models.KnowledgePoint).filter(models.KnowledgePoint.id == data.knowledge_point_id).first()
        if not kp:
            raise HTTPException(status_code=404, detail="知识点不存在")
        if kp.subject_id != effective_subject_id:
            sub = db.query(models.Subject).filter(models.Subject.id == effective_subject_id).first()
            raise HTTPException(status_code=400, detail=f"知识点「{kp.title}」不属于科目「{sub.name if sub else ''}」")

    # 更新字段
    update_fields = data.model_dump(exclude_unset=True, exclude={"options"})
    for field, value in update_fields.items():
        setattr(question, field, value)

    # 如果传了选项，重建选项列表
    if data.options is not None:
        db.query(models.QuestionOption).filter(models.QuestionOption.question_id == question_id).delete()
        for idx, opt in enumerate(data.options):
            option = models.QuestionOption(
                question_id=question.id,
                option_key=opt.option_key.upper(),
                option_text=opt.option_text,
                is_correct=opt.is_correct,
                sort_order=idx,
            )
            db.add(option)

    db.commit()
    db.refresh(question)
    # 审计日志
    log_audit(db, admin.id, admin.username, ACTIONS["QUESTION_UPDATE"], "question", question.id,
              f"更新题目ID: {question_id}")
    return _question_to_dict(question, include_answer=True)


@router.delete("/questions/{question_id}")
def delete_question(question_id: int, db: Session = Depends(get_db), admin=Depends(require_admin)):
    """软删除题目（设置 is_active=False）"""
    question = db.query(models.Question).filter(models.Question.id == question_id).first()
    if not question:
        raise HTTPException(status_code=404, detail="题目不存在")
    question.is_active = False
    db.commit()
    # 审计日志
    log_audit(db, admin.id, admin.username, ACTIONS["QUESTION_DELETE"], "question", question_id,
              f"禁用题目ID: {question_id}")
    return {"message": "题目已禁用", "id": question_id}


@router.post("/questions/batch-import")
def batch_import_questions(
    data: List[BatchImportItem],
    db: Session = Depends(get_db),
    admin=Depends(require_admin),
):
    """批量导入题目（JSON数组），需要管理员权限"""
    success_count = 0
    error_list = []

    for idx, item in enumerate(data):
        try:
            _import_single_question(db, admin.id, item.question_type, item.subject_id,
                                     item.knowledge_point_id, item.question_text,
                                     item.difficulty, item.explanation, item.fill_answer,
                                     item.tags, item.options)
            success_count += 1
        except HTTPException as e:
            error_list.append({"index": idx, "error": e.detail})
        except Exception as e:
            error_list.append({"index": idx, "error": str(e)})

    db.commit()
    # 审计日志
    log_audit(db, admin.id, admin.username, ACTIONS["QUESTION_BATCH_IMPORT"], "question", None,
              f"JSON批量导入题目: 成功{success_count}条, 失败{len(error_list)}条")
    return {
        "message": f"导入完成：成功 {success_count} 条，失败 {len(error_list)} 条",
        "success_count": success_count,
        "error_count": len(error_list),
        "errors": error_list,
    }


@router.post("/questions/batch-import-csv")
def batch_import_csv(
    file: UploadFile = File(..., description="CSV文件"),
    db: Session = Depends(get_db),
    admin=Depends(require_admin),
):
    """
    批量导入题目（CSV格式）
    CSV列顺序：subject_id, knowledge_point_id, question_type, question_text, difficulty, explanation, tags, option_A, option_B, option_C, option_D, correct_answer
    correct_answer 格式：A / A,B / A;对,B;错（选项key和选项内容用;分隔）
    fill_blank 类型：correct_answer 列直接写填空答案，无需选项列
    """
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="仅支持 CSV 格式文件")

    try:
        content = file.file.read().decode("utf-8-sig")  # 处理 BOM
    except UnicodeDecodeError:
        content = file.file.read().decode("gbk")

    reader = csv.reader(io.StringIO(content))
    rows = list(reader)

    if len(rows) < 2:
        raise HTTPException(status_code=400, detail="CSV文件为空或只有标题行")

    # 跳过标题行
    header = rows[0]
    data_rows = rows[1:]

    success_count = 0
    error_list = []

    for idx, row in enumerate(data_rows):
        try:
            if len(row) < 6:
                error_list.append({"row": idx + 2, "error": f"列数不足（需至少6列，实际{len(row)}列）"})
                continue

            subject_id = int(row[0].strip())
            knowledge_point_id = int(row[1].strip()) if row[1].strip() else None
            question_type = row[2].strip().lower()
            question_text = row[3].strip()
            difficulty = int(row[4].strip()) if row[4].strip() else 3
            explanation = row[5].strip() if len(row) > 5 else ""

            # 标签（第7列，index=6）
            tags = row[6].strip() if len(row) > 6 else ""

            # 解析选项和正确答案
            options = None
            fill_answer = ""
            if question_type in ("fill_blank", "calculation"):
                fill_answer = row[11].strip() if len(row) > 11 else ""
                if not fill_answer:
                    # 兜底：看有没有选项列，用选项列的最后值
                    fill_answer = row[-1].strip()
            else:
                # 选择题/判断题：解析选项
                options = []
                option_keys = ["A", "B", "C", "D", "E", "F"]
                correct_answer_str = row[11].strip() if len(row) > 11 else ""

                for oi, key in enumerate(option_keys):
                    col_idx = 7 + oi  # A=7, B=8, C=9, D=10
                    if col_idx < len(row) and row[col_idx].strip():
                        # 支持格式："选项内容" 或 "key;选项内容"
                        opt_text = row[col_idx].strip()
                        if ";" in opt_text:
                            parts = opt_text.split(";", 1)
                            opt_key = parts[0].strip().upper()
                            opt_text = parts[1].strip()
                        else:
                            opt_key = key

                        is_correct = False
                        # 判断正确答案：支持 "A" 或 "A,B" 或 "A;对,B;错" 格式
                        if correct_answer_str:
                            if ";" in correct_answer_str:
                                # "A;对,B;错" 格式
                                correct_keys = [c.strip().split(";")[0].strip().upper() for c in correct_answer_str.split(",")]
                            else:
                                correct_keys = [k.strip().upper() for k in correct_answer_str.split(",")]
                            is_correct = opt_key in correct_keys

                        options.append(OptionCreate(
                            option_key=opt_key,
                            option_text=opt_text,
                            is_correct=is_correct,
                        ))

            _import_single_question(db, admin.id, question_type, subject_id,
                                     knowledge_point_id, question_text,
                                     difficulty, explanation, fill_answer,
                                     tags, options)
            success_count += 1

        except HTTPException as e:
            error_list.append({"row": idx + 2, "error": e.detail})
        except Exception as e:
            error_list.append({"row": idx + 2, "error": str(e)})

    db.commit()
    # 审计日志
    log_audit(db, admin.id, admin.username, ACTIONS["QUESTION_BATCH_IMPORT"], "question", None,
              f"CSV批量导入题目: 成功{success_count}条, 失败{len(error_list)}条")
    return {
        "message": f"CSV导入完成：成功 {success_count} 条，失败 {len(error_list)} 条",
        "success_count": success_count,
        "error_count": len(error_list),
        "errors": error_list,
    }


@router.post("/questions/batch-import-excel")
def batch_import_excel(
    file: UploadFile = File(..., description="Excel文件(.xlsx)"),
    db: Session = Depends(get_db),
    admin=Depends(require_admin),
):
    """
    批量导入题目（Excel/xlsx格式）
    Excel列顺序（首行为表头）：
      学段 | 科目 | 知识点(可选) | 题型 | 题目内容 | 难度(1-5) | 解析 | 标签 | 选项A | 选项B | 选项C | 选项D | 选项E | 选项F | 正确答案

    正确答案格式：A / A,B（多选）/ 填空答案（填空题）
    学段：小学/初中/高中
    题型：单选/多选/判断/填空/计算
    """
    if not (file.filename and file.filename.endswith((".xlsx", ".xls"))):
        raise HTTPException(status_code=400, detail="仅支持 .xlsx 格式文件")

    try:
        content = file.file.read()
        wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Excel文件读取失败: {str(e)}")

    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))

    if len(rows) < 2:
        raise HTTPException(status_code=400, detail="Excel文件为空或只有标题行")

    # 学段映射
    stage_map = {"小学": "primary", "初中": "middle", "高中": "high"}
    # 题型映射
    type_map = {"单选": "single_choice", "单选题": "single_choice",
                "多选": "multi_choice", "多选题": "multi_choice",
                "判断": "true_false", "判断题": "true_false",
                "填空": "fill_blank", "填空题": "fill_blank",
                "计算": "calculation", "计算题": "calculation"}

    # 跳过标题行
    data_rows = rows[1:]
    success_count = 0
    error_list = []

    for idx, row in enumerate(data_rows):
        try:
            if len(row) < 5:
                error_list.append({"row": idx + 2, "error": f"列数不足（需至少5列，实际{len(row)}列）"})
                continue

            # 解析学段+科目 → subject_id
            stage_text = str(row[0] or "").strip()
            subject_name = str(row[1] or "").strip()
            if not stage_text or not subject_name:
                error_list.append({"row": idx + 2, "error": "学段和科目不能为空"})
                continue

            stage_code = stage_map.get(stage_text)
            if not stage_code:
                error_list.append({"row": idx + 2, "error": f"学段不识别: {stage_text}（应为：小学/初中/高中）"})
                continue

            subject = db.query(models.Subject).filter(
                models.Subject.stage == stage_code,
                models.Subject.name == subject_name,
            ).first()
            if not subject:
                error_list.append({"row": idx + 2, "error": f"科目不存在: {stage_text}-{subject_name}"})
                continue

            # 知识点（可选，第3列）
            kp_text = str(row[2] or "").strip()
            knowledge_point_id = None
            if kp_text:
                kp = db.query(models.KnowledgePoint).filter(
                    models.KnowledgePoint.subject_id == subject.id,
                    models.KnowledgePoint.title == kp_text,
                ).first()
                if kp:
                    knowledge_point_id = kp.id

            # 题型（第4列）
            q_type_text = str(row[3] or "").strip()
            question_type = type_map.get(q_type_text, q_type_text.lower())
            if question_type not in VALID_QUESTION_TYPES:
                error_list.append({"row": idx + 2, "error": f"题型不识别: {q_type_text}（应为：单选/多选/判断/填空/计算）"})
                continue

            # 题目内容（第5列）
            question_text = str(row[4] or "").strip()
            if not question_text:
                error_list.append({"row": idx + 2, "error": "题目内容不能为空"})
                continue

            # 难度（第6列）
            difficulty = 3
            if len(row) > 5 and row[5]:
                try:
                    difficulty = int(row[5])
                except:
                    difficulty = 3
            difficulty = max(1, min(5, difficulty))

            # 解析（第7列）
            explanation = str(row[6] or "").strip() if len(row) > 6 else ""

            # 标签（第8列）
            tags = str(row[7] or "").strip() if len(row) > 7 else ""

            # 选项和正确答案
            options = None
            fill_answer = ""
            # 选项A-F在第9-14列（index 8-13）
            option_keys = ["A", "B", "C", "D", "E", "F"]
            # 正确答案在最后一列（index 15，即第16列），或第15列
            correct_col = len(row) - 1 if len(row) > 15 else 14
            correct_answer_str = str(row[correct_col] or "").strip() if len(row) > correct_col else ""

            if question_type in ("fill_blank", "calculation"):
                fill_answer = correct_answer_str
            else:
                options = []
                for oi, key in enumerate(option_keys):
                    col_idx = 8 + oi  # index 8=A, 9=B, ...
                    if col_idx < len(row) and row[col_idx] and str(row[col_idx]).strip():
                        opt_text = str(row[col_idx]).strip()
                        is_correct = False
                        if correct_answer_str:
                            correct_keys = [k.strip().upper() for k in correct_answer_str.replace("，", ",").split(",")]
                            is_correct = key in correct_keys
                        options.append(OptionCreate(
                            option_key=key,
                            option_text=opt_text,
                            is_correct=is_correct,
                        ))

                # 判断题如果没有选项，自动生成
                if question_type == "true_false" and not options:
                    options = [
                        OptionCreate(option_key="A", option_text="正确", is_correct=correct_answer_str.upper() == "A"),
                        OptionCreate(option_key="B", option_text="错误", is_correct=correct_answer_str.upper() == "B"),
                    ]

            _import_single_question(db, admin.id, question_type, subject.id,
                                     knowledge_point_id, question_text,
                                     difficulty, explanation, fill_answer,
                                     tags, options)
            success_count += 1

        except HTTPException as e:
            error_list.append({"row": idx + 2, "error": e.detail})
        except Exception as e:
            error_list.append({"row": idx + 2, "error": str(e)})

    wb.close()
    db.commit()
    log_audit(db, admin.id, admin.username, ACTIONS["QUESTION_BATCH_IMPORT"], "question", None,
              f"Excel批量导入题目: 成功{success_count}条, 失败{len(error_list)}条")
    return {
        "message": f"Excel导入完成：成功 {success_count} 条，失败 {len(error_list)} 条",
        "success_count": success_count,
        "error_count": len(error_list),
        "errors": error_list,
    }


# ==================== 学生端接口 ====================

@router.post("/quiz/start")
def start_quiz(data: QuizStartRequest, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    """
    开始练习：从数据库按条件随机抽取题目
    - mode=random：纯随机
    - mode=weak：优先出用户错题关联知识点的题（薄弱知识点优先）
    - mode=review：优先出用户待复习知识点的题
    - 返回题目列表（不含答案和解析）
    - 生成 quiz_session_id
    """
    base_query = db.query(models.Question).filter(
        models.Question.is_active == True,
        models.Question.subject_id == data.subject_id,
    )

    # 按知识点筛选：优先使用 knowledge_point_ids（数组），兼容旧版 knowledge_point_id（单个）
    effective_kp_ids = data.knowledge_point_ids if data.knowledge_point_ids else (
        [data.knowledge_point_id] if data.knowledge_point_id else []
    )
    if effective_kp_ids:
        base_query = base_query.filter(models.Question.knowledge_point_id.in_(effective_kp_ids))

    # 按题型筛选
    if data.question_type:
        if data.question_type not in VALID_QUESTION_TYPES:
            raise HTTPException(status_code=400, detail=f"无效的题型，可选：{VALID_QUESTION_TYPES}")
        base_query = base_query.filter(models.Question.question_type == data.question_type)

    # 按难度筛选
    if data.difficulty:
        base_query = base_query.filter(models.Question.difficulty == data.difficulty)

    # === 推荐模式 ===
    priority_kp_ids = []
    if data.mode == "weak" and not effective_kp_ids:
        # 薄弱模式：查该用户错题最多的知识点ID
        weak_kps = db.query(
            models.WrongQuestion.knowledge_point_id,
            func.count(models.WrongQuestion.id).label("wrong_count"),
        ).filter(
            models.WrongQuestion.user_id == current_user.id,
            models.WrongQuestion.knowledge_point_id.isnot(None),
        ).group_by(
            models.WrongQuestion.knowledge_point_id,
        ).order_by(
            func.count(models.WrongQuestion.id).desc(),
        ).limit(10).all()

        priority_kp_ids = [kp.knowledge_point_id for kp in weak_kps]

    elif data.mode == "wrong":
        # 错题模式：从错题本中查询用户该科目下未掌握的错题，转换为出题格式
        wrong_records = db.query(models.WrongQuestion).filter(
            models.WrongQuestion.user_id == current_user.id,
            models.WrongQuestion.is_mastered == False,
            models.WrongQuestion.knowledge_point_id.isnot(None),
        ).all()

        # 过滤出属于所选科目的错题（通过知识点关联科目）
        if wrong_records:
            kp_ids_in_subject = set(wr.knowledge_point_id for wr in wrong_records)
            subject_kps = db.query(models.KnowledgePoint.id).filter(
                models.KnowledgePoint.id.in_(kp_ids_in_subject),
                models.KnowledgePoint.subject_id == data.subject_id,
            ).all()
            subject_kp_ids = set(kp.id for kp in subject_kps)

            filtered_wrongs = [wr for wr in wrong_records if wr.knowledge_point_id in subject_kp_ids]
        else:
            filtered_wrongs = []

        if not filtered_wrongs:
            raise HTTPException(status_code=404, detail="该科目暂无未掌握的错题，恭喜你！")

        random.shuffle(filtered_wrongs)
        sampled_wrongs = filtered_wrongs[:min(data.count, len(filtered_wrongs))]

        # 构造错题为 quiz 题目格式
        questions_out = []
        for wr in sampled_wrongs:
            q_dict = {
                "id": wr.id,
                "question_type": "single_choice",
                "question_text": wr.question or "",
                "difficulty": 0,
                "knowledge_point_id": wr.knowledge_point_id,
                "knowledge_point_title": None,
                "subject_id": data.subject_id,
                "image_url": wr.image_url or "",
                "hint": "此题来自你的错题本",
                "correct_answer": wr.correct_answer or "",
                "analysis": wr.analysis or "",
            }
            if wr.knowledge_point:
                q_dict["knowledge_point_title"] = wr.knowledge_point.title
            questions_out.append(q_dict)

        quiz_session_id = uuid.uuid4().hex[:16]
        return {"quiz_session_id": quiz_session_id, "questions": questions_out, "mode": "wrong"}

    elif data.mode == "review" and not effective_kp_ids:
        # 复习模式：查该用户近期需要复习的知识点ID
        review_kps = db.query(
            models.ReviewSchedule.knowledge_point_id,
        ).filter(
            models.ReviewSchedule.user_id == current_user.id,
            models.ReviewSchedule.is_completed == False,
            models.ReviewSchedule.next_review_date <= datetime.now(),
        ).order_by(
            models.ReviewSchedule.next_review_date.asc(),
        ).limit(10).all()

        priority_kp_ids = [kp.knowledge_point_id for kp in review_kps]

    # 获取题目
    if priority_kp_ids and data.mode != "random":
        # 有优先知识点：先取优先知识点的题，不足再从其他题补
        priority_questions = base_query.filter(
            models.Question.knowledge_point_id.in_(priority_kp_ids)
        ).all()

        other_questions = base_query.filter(
            ~models.Question.knowledge_point_id.in_(priority_kp_ids)
        ).all() if not effective_kp_ids else []

        random.shuffle(priority_questions)
        random.shuffle(other_questions)
        all_questions = priority_questions + other_questions
    else:
        # 纯随机模式
        all_questions = base_query.all()
        random.shuffle(all_questions)

    if not all_questions:
        raise HTTPException(status_code=404, detail=f"没有符合条件的题目（科目ID: {data.subject_id}，共0题），请选择其他科目")

    count = min(data.count, len(all_questions))
    sampled = all_questions[:count]

    # 生成 session ID
    quiz_session_id = uuid.uuid4().hex[:16]

    # 构造返回数据（不包含答案和解析！）
    questions_out = []
    for q in sampled:
        q_dict = {
            "id": q.id,
            "question_type": q.question_type,
            "question_text": q.question_text,
            "difficulty": q.difficulty,
            "knowledge_point_id": q.knowledge_point_id,
            "knowledge_point_title": q.knowledge_point.title if q.knowledge_point else None,
            "subject_id": q.subject_id,
            "image_url": q.image_url or "",
        }

        # 多选题标注提示
        if q.question_type == "multi_choice":
            q_dict["hint"] = "本题为多选题，可能有多个正确答案"

        # 填空题/计算题标注提示
        if q.question_type == "fill_blank":
            q_dict["hint"] = "本题为填空题，请将答案填写在空位处"
        if q.question_type == "calculation":
            q_dict["hint"] = "本题为计算题，请写出计算结果"

        # 选项：不标记 is_correct
        if q.options:
            q_dict["options"] = [
                {"option_key": o.option_key, "option_text": o.option_text}
                for o in q.options
            ]

        questions_out.append(q_dict)

    return {
        "quiz_session_id": quiz_session_id,
        "total": len(questions_out),
        "mode": data.mode,
        "questions": questions_out,
    }


@router.post("/quiz/submit")
def submit_quiz(data: QuizSubmitRequest, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    """
    提交答案：
    - 支持单选/多选/判断/填空四种题型的判分
    - 写入 UserQuizRecord
    - 答错的题自动写入 wrong_questions 表
    - 返回每题对错、正确答案、解析、总分、正确率
    """
    results = []
    correct_count = 0
    total_count = len(data.answers)

    for answer_item in data.answers:
        # 查询题目（含选项和知识点信息）
        question = db.query(models.Question).options(
            joinedload(models.Question.options),
            joinedload(models.Question.knowledge_point),
        ).filter(models.Question.id == answer_item.question_id).first()

        if not question:
            results.append({
                "question_id": answer_item.question_id,
                "is_correct": False,
                "error": "题目不存在",
            })
            continue

        # 根据题型判分
        user_answer = answer_item.user_answer.strip()
        is_correct, correct_answer_str = _judge_answer(question, user_answer)

        if is_correct:
            correct_count += 1

        # 写入答题记录
        record = models.UserQuizRecord(
            user_id=current_user.id,
            question_id=question.id,
            user_answer=user_answer,
            is_correct=is_correct,
            time_spent_seconds=answer_item.time_spent_seconds or 0,
            quiz_session_id=data.quiz_session_id,
            thinking=answer_item.thinking,
        )
        db.add(record)

        # 构造选项（不带 is_correct）
        options_out = [
            {"option_key": o.option_key, "option_text": o.option_text}
            for o in question.options
        ]

        result_item = {
            "question_id": question.id,
            "question_text": question.question_text,
            "question_type": question.question_type,
            "user_answer": user_answer,
            "correct_answer": correct_answer_str,
            "is_correct": is_correct,
            "explanation": question.explanation,
            "options": options_out,
            "difficulty": question.difficulty,
            "knowledge_point_id": question.knowledge_point_id,
            "knowledge_point_title": question.knowledge_point.title if question.knowledge_point else None,
            "thinking": answer_item.thinking,
            "image_url": question.image_url or "",
        }
        results.append(result_item)

        # 答错自动入错题本
        if not is_correct:
            _add_to_wrong_questions(db, current_user.id, question, user_answer)

    db.commit()

    # B1: 首次练习且正确率>=80%，自动创建复习计划
    if total_count > 0 and correct_count / total_count >= 0.8:
        kp_correct_map = {}  # knowledge_point_id -> 正确数
        kp_total_map = {}    # knowledge_point_id -> 总题数
        for result_item in results:
            if "knowledge_point_id" not in result_item or not result_item["knowledge_point_id"]:
                continue
            kpid = result_item["knowledge_point_id"]
            kp_total_map[kpid] = kp_total_map.get(kpid, 0) + 1
            if result_item.get("is_correct"):
                kp_correct_map[kpid] = kp_correct_map.get(kpid, 0) + 1
        for kpid, total in kp_total_map.items():
            if kp_correct_map.get(kpid, 0) / total >= 0.8:
                # 检查该知识点是否已有复习计划
                existing_review = db.query(models.ReviewSchedule).filter(
                    models.ReviewSchedule.user_id == current_user.id,
                    models.ReviewSchedule.knowledge_point_id == kpid,
                    models.ReviewSchedule.is_completed == False
                ).first()
                if not existing_review:
                    # 创建1天后复习的计划
                    new_review = models.ReviewSchedule(
                        user_id=current_user.id,
                        knowledge_point_id=kpid,
                        next_review_date=datetime.now() + timedelta(days=1),
                        review_count=0,
                        memory_strength=1.0,
                        is_completed=False
                    )
                    db.add(new_review)
        db.commit()

    return {
        "quiz_session_id": data.quiz_session_id,
        "total": total_count,
        "correct_count": correct_count,
        "accuracy": round(correct_count / total_count * 100, 1) if total_count > 0 else 0,
        "results": results,
    }


# ==================== 答题统计与历史 ====================

@router.get("/quiz/stats")
def get_quiz_stats(
    subject_id: Optional[int] = Query(None, description="科目ID筛选"),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """
    答题统计概览：
    - 总答题数、正确数、正确率、平均用时
    - 连续练习天数
    - 薄弱知识点 TOP 8（按知识点聚合正确率最低的）
    """
    base_filter = [models.UserQuizRecord.user_id == current_user.id]

    # 如果指定了科目，需要 JOIN questions 表筛选
    if subject_id is not None:
        stats_query = db.query(
            func.count(models.UserQuizRecord.id).label("total"),
            func.sum(func.cast(models.UserQuizRecord.is_correct, Integer)).label("correct"),
            func.avg(models.UserQuizRecord.time_spent_seconds).label("avg_time"),
        ).join(
            models.Question, models.UserQuizRecord.question_id == models.Question.id
        ).filter(
            *base_filter,
            models.Question.subject_id == subject_id,
        )
    else:
        stats_query = db.query(
            func.count(models.UserQuizRecord.id).label("total"),
            func.sum(func.cast(models.UserQuizRecord.is_correct, Integer)).label("correct"),
            func.avg(models.UserQuizRecord.time_spent_seconds).label("avg_time"),
        ).filter(*base_filter)

    row = stats_query.one()
    total_questions = row.total or 0
    correct_count = int(row.correct or 0)

    # 连续练习天数：查该用户每天最早的一条答题记录日期，从今天往前推算
    streak_days = _calc_quiz_streak(db, current_user.id, subject_id)

    # 薄弱知识点 TOP 8
    weak_kps = _get_weak_knowledge_points(db, current_user.id, subject_id, top_n=8)

    return {
        "total_questions": total_questions,
        "correct_count": correct_count,
        "accuracy": round(correct_count / total_questions * 100, 1) if total_questions > 0 else 0,
        "avg_time_seconds": round(float(row.avg_time), 1) if row.avg_time else 0,
        "streak_days": streak_days,
        "weak_knowledge_points": weak_kps,
    }


@router.get("/quiz/history")
def get_quiz_history(
    subject_id: Optional[int] = Query(None, description="科目ID筛选"),
    period: str = Query("all", description="时间范围：week/month/all"),
    include_details: bool = Query(False, description="是否包含每题详情"),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """
    练习历史（按 session 分组）
    - period: week=近7天, month=近30天, all=全部
    - 每个 session 展示：时间、科目、题数、正确数、正确率、平均用时
    """
    # 时间范围筛选
    base_filter = [models.UserQuizRecord.user_id == current_user.id]
    if period == "week":
        cutoff = datetime.now() - timedelta(days=7)
        base_filter.append(models.UserQuizRecord.created_at >= cutoff)
    elif period == "month":
        cutoff = datetime.now() - timedelta(days=30)
        base_filter.append(models.UserQuizRecord.created_at >= cutoff)

    # 获取所有 session 列表（去重 + 时间排序）
    session_query = db.query(
        models.UserQuizRecord.quiz_session_id,
        func.min(models.UserQuizRecord.created_at).label("session_time"),
        func.count(models.UserQuizRecord.id).label("total_questions"),
        func.sum(func.cast(models.UserQuizRecord.is_correct, Integer)).label("correct_count"),
        func.avg(models.UserQuizRecord.time_spent_seconds).label("avg_time"),
    ).filter(*base_filter).group_by(
        models.UserQuizRecord.quiz_session_id
    ).order_by(
        func.min(models.UserQuizRecord.created_at).desc()
    )

    if subject_id is not None:
        session_query = session_query.join(
            models.Question, models.UserQuizRecord.question_id == models.Question.id
        ).filter(models.Question.subject_id == subject_id)

    total_sessions = session_query.count()

    # 分页
    sessions = session_query.offset((page - 1) * page_size).limit(page_size).all()

    # 组装结果
    result_sessions = []
    for sess in sessions:
        # 获取该 session 的科目信息（取第一条记录对应的题目）
        first_record = db.query(models.UserQuizRecord).filter(
            models.UserQuizRecord.quiz_session_id == sess.quiz_session_id,
            models.UserQuizRecord.user_id == current_user.id,
        ).first()

        subj_name = None
        subj_id = None
        if first_record and first_record.question:
            subj_id = first_record.question.subject_id
            if first_record.question.subject:
                subj_name = first_record.question.subject.name

        session_dict = {
            "quiz_session_id": sess.quiz_session_id,
            "created_at": sess.session_time.isoformat() if sess.session_time else None,
            "subject_id": subj_id,
            "subject_name": subj_name,
            "total_questions": sess.total_questions,
            "correct_count": int(sess.correct_count or 0),
            "accuracy": round(int(sess.correct_count or 0) / sess.total_questions * 100, 1) if sess.total_questions > 0 else 0,
            "avg_time": round(float(sess.avg_time), 1) if sess.avg_time else 0,
        }

        # 可选：包含每题详情
        if include_details:
            details_query = db.query(models.UserQuizRecord).filter(
                models.UserQuizRecord.quiz_session_id == sess.quiz_session_id,
                models.UserQuizRecord.user_id == current_user.id,
            ).options(joinedload(models.UserQuizRecord.question))

            if subject_id is not None:
                details_query = details_query.join(
                    models.Question, models.UserQuizRecord.question_id == models.Question.id
                ).filter(models.Question.subject_id == subject_id)

            details = details_query.all()

            session_dict["details"] = [
                {
                    "question_id": d.question_id,
                    "question_text": d.question.question_text if d.question else "",
                    "is_correct": d.is_correct,
                    "user_answer": d.user_answer,
                    "time_spent_seconds": d.time_spent_seconds,
                }
                for d in details
            ]

        result_sessions.append(session_dict)

    return {
        "total": total_sessions,
        "page": page,
        "page_size": page_size,
        "sessions": result_sessions,
    }


# ==================== 辅助函数 ====================

def _validate_options_for_type(question_type: str, options: Optional[List[OptionCreate]], fill_answer: str = ""):
    """验证选项是否符合题型要求"""
    if question_type in ("single_choice", "multi_choice"):
        if not options:
            raise HTTPException(status_code=400, detail="选择题必须包含选项")
        correct_count = sum(1 for o in options if o.is_correct)
        if question_type == "single_choice" and correct_count != 1:
            raise HTTPException(status_code=400, detail="单选题必须有且仅有一个正确选项")
        if question_type == "multi_choice" and correct_count < 2:
            raise HTTPException(status_code=400, detail="多选题至少需要两个正确选项")
    elif question_type == "true_false":
        if not options:
            raise HTTPException(status_code=400, detail="判断题必须包含选项（如 A:正确 B:错误）")
        correct_count = sum(1 for o in options if o.is_correct)
        if correct_count != 1:
            raise HTTPException(status_code=400, detail="判断题必须有且仅有一个正确选项")
    elif question_type in ("fill_blank", "calculation"):
        # fill_answer 或 options 中正确选项文本 至少提供一个
        effective_answer = fill_answer
        if not effective_answer and options:
            correct_opt = next((o for o in options if o.is_correct), None)
            if correct_opt:
                effective_answer = correct_opt.option_text
        if not effective_answer:
            label = "计算题" if question_type == "calculation" else "填空题"
            raise HTTPException(status_code=400, detail=f"{label}必须提供正确答案（fill_answer 或 options 中标记正确选项）")


def _judge_answer(question: models.Question, user_answer: str):
    """
    根据题型判分
    返回: (is_correct: bool, correct_answer_display: str)
    """
    q_type = question.question_type

    if q_type == "fill_blank":
        # 填空题：忽略大小写和前后空格比对
        correct = question.fill_answer.strip()
        user = user_answer.strip()
        # 支持多个正确答案（用 | 分隔）
        possible_answers = [a.strip() for a in correct.split("|")]
        is_correct = user.lower() in [a.lower() for a in possible_answers]
        return is_correct, correct

    elif q_type == "true_false":
        # 判断题
        user_key = user_answer.strip().upper()
        correct_keys = [o.option_key.upper() for o in question.options if o.is_correct]
        if not correct_keys:
            return False, ""
        correct_str = correct_keys[0]  # 判断题只有一个正确答案
        return user_key == correct_str, correct_str

    else:
        # 单选/多选
        user_upper = user_answer.strip().upper()
        correct_keys = [o.option_key.upper() for o in question.options if o.is_correct]
        if not correct_keys:
            return False, ""

        correct_str = ",".join(sorted(correct_keys))

        # 先直接比对
        if user_upper == correct_str:
            return True, correct_str

        # 多选题兼容 "A,B" 和 "AB" 两种格式
        if q_type == "multi_choice":
            normalized_user = sorted(user_upper.replace(",", ""))
            normalized_correct = sorted("".join(correct_keys))
            if normalized_user == normalized_correct:
                return True, correct_str

        return False, correct_str


def _import_single_question(db: Session, admin_id: int, question_type: str,
                             subject_id: int, knowledge_point_id: Optional[int],
                             question_text: str, difficulty: int, explanation: str,
                             fill_answer: str, tags: str,
                             options: Optional[List[OptionCreate]]):
    """导入单道题目的通用逻辑"""
    # 验证科目
    subject = db.query(models.Subject).filter(models.Subject.id == subject_id).first()
    if not subject:
        raise HTTPException(status_code=404, detail=f"科目ID {subject_id} 不存在")

    # 验证知识点
    if knowledge_point_id:
        kp = db.query(models.KnowledgePoint).filter(models.KnowledgePoint.id == knowledge_point_id).first()
        if not kp:
            raise HTTPException(status_code=404, detail=f"知识点ID {knowledge_point_id} 不存在")
        # 验证知识点必须属于该科目
        if kp.subject_id != subject_id:
            raise HTTPException(status_code=400, detail=f"知识点「{kp.title}」不属于科目「{subject.name}」，请选择正确的知识点")

    # 验证题型
    if question_type not in VALID_QUESTION_TYPES:
        raise HTTPException(status_code=400, detail=f"无效的题型：{question_type}")

    # 验证选项（仅在提供了选项时验证）
    if options is not None:
        _validate_options_for_type(question_type, options, fill_answer)

    # 填空题/计算题：从 options 中提取 fill_answer
    effective_fill_answer = fill_answer
    if question_type in ("fill_blank", "calculation") and not effective_fill_answer and options:
        correct_opt = next((o for o in options if o.is_correct), None)
        if correct_opt:
            effective_fill_answer = correct_opt.option_text

    question = models.Question(
        subject_id=subject_id,
        knowledge_point_id=knowledge_point_id,
        question_type=question_type,
        question_text=question_text,
        difficulty=difficulty,
        explanation=explanation,
        fill_answer=effective_fill_answer,
        tags=tags,
        created_by=admin_id,
    )
    db.add(question)
    db.flush()

    if options:
        for idx, opt in enumerate(options):
            option = models.QuestionOption(
                question_id=question.id,
                option_key=opt.option_key.upper(),
                option_text=opt.option_text,
                is_correct=opt.is_correct,
                sort_order=idx,
            )
            db.add(option)


def _add_to_wrong_questions(db: Session, user_id: int, question: models.Question, user_answer: str):
    """
    将答错的题自动写入 wrong_questions 表
    同一用户对同一题目只记录一次
    """
    # 获取正确答案字符串（适配所有题型）
    if question.question_type in ("fill_blank", "calculation"):
        correct_answer_str = question.fill_answer
    else:
        correct_answer_str = ",".join([o.option_key for o in question.options if o.is_correct])

    # 检查是否已存在（按用户+题目内容+正确答案判断）
    existing = db.query(models.WrongQuestion).filter(
        models.WrongQuestion.user_id == user_id,
        models.WrongQuestion.question == question.question_text,
        models.WrongQuestion.correct_answer == correct_answer_str,
    ).first()

    if existing:
        return  # 已存在，不重复添加

    wrong = models.WrongQuestion(
        user_id=user_id,
        knowledge_point_id=question.knowledge_point_id,
        question=question.question_text,
        my_answer=user_answer,
        correct_answer=correct_answer_str,
        analysis=question.explanation,
        status="unmastered",
        is_mastered=False,
    )
    db.add(wrong)


def _question_to_dict(question: models.Question, include_answer: bool = False) -> dict:
    """将 Question ORM 对象转为字典"""
    result = {
        "id": question.id,
        "subject_id": question.subject_id,
        "knowledge_point_id": question.knowledge_point_id,
        "question_type": question.question_type,
        "question_text": question.question_text,
        "difficulty": question.difficulty,
        "explanation": question.explanation,
        "fill_answer": question.fill_answer if include_answer else "",
        "image_url": question.image_url or "",
        "tags": question.tags,
        "sort_order": question.sort_order,
        "is_active": question.is_active,
        "created_at": question.created_at.isoformat() if question.created_at else None,
        "created_by": question.created_by,
    }

    # 选项
    if question.options:
        if include_answer:
            result["options"] = [
                {
                    "option_key": o.option_key,
                    "option_text": o.option_text,
                    "is_correct": o.is_correct,
                    "sort_order": o.sort_order,
                }
                for o in question.options
            ]
        else:
            result["options"] = [
                {"option_key": o.option_key, "option_text": o.option_text}
                for o in question.options
            ]

    # 知识点标题
    if hasattr(question, "knowledge_point") and question.knowledge_point:
        result["knowledge_point_title"] = question.knowledge_point.title

    # 科目名
    if hasattr(question, "subject") and question.subject:
        result["subject_name"] = question.subject.name

    return result


def _calc_quiz_streak(db: Session, user_id: int, subject_id: Optional[int] = None) -> int:
    """
    计算用户连续练习天数（从今天往前推算）
    """
    from sqlalchemy import distinct

    # 查该用户每天有答题记录的日期（去重）
    query = db.query(
        func.date(models.UserQuizRecord.created_at).label("quiz_date"),
    ).filter(
        models.UserQuizRecord.user_id == user_id,
    )

    if subject_id is not None:
        query = query.join(
            models.Question, models.UserQuizRecord.question_id == models.Question.id
        ).filter(models.Question.subject_id == subject_id)

    query = query.group_by(
        func.date(models.UserQuizRecord.created_at)
    ).order_by(
        func.date(models.UserQuizRecord.created_at).desc()
    )

    quiz_dates = [row.quiz_date for row in query.all()]

    if not quiz_dates:
        return 0

    # 从今天开始往前推算连续天数
    streak = 0
    today = datetime.now().date()

    # 如果今天有记录，从今天开始算；否则从昨天开始
    check_date = today
    if check_date not in quiz_dates:
        check_date = today - timedelta(days=1)

    while True:
        if check_date in quiz_dates:
            streak += 1
            check_date -= timedelta(days=1)
        else:
            break

    return streak


def _get_weak_knowledge_points(db: Session, user_id: int, subject_id: Optional[int] = None, top_n: int = 8) -> list:
    """
    获取用户薄弱知识点 TOP N
    综合两个维度：
      1. 答题记录正确率（UserQuizRecord）
      2. 错题本未掌握数量（WrongQuestion）
    每个科目取 top_n 条，汇总返回按薄弱分数排序
    """
    # --- 维度1：答题记录正确率 ---
    quiz_query = db.query(
        models.Question.knowledge_point_id,
        models.Question.subject_id,
        func.count(models.UserQuizRecord.id).label("quiz_total"),
        func.sum(func.cast(models.UserQuizRecord.is_correct, Integer)).label("quiz_correct"),
    ).join(
        models.Question, models.UserQuizRecord.question_id == models.Question.id
    ).filter(
        models.UserQuizRecord.user_id == user_id,
        models.Question.knowledge_point_id.isnot(None),
    )
    if subject_id is not None:
        quiz_query = quiz_query.filter(models.Question.subject_id == subject_id)
    quiz_rows = quiz_query.group_by(
        models.Question.knowledge_point_id, models.Question.subject_id
    ).all()

    quiz_map = {}
    for r in quiz_rows:
        quiz_map[r.knowledge_point_id] = {
            "quiz_total": r.quiz_total,
            "quiz_correct": int(r.quiz_correct or 0),
            "subject_id": r.subject_id,
        }

    # --- 维度2：错题本未掌握数 ---
    wq_query = db.query(
        models.WrongQuestion.knowledge_point_id,
        func.count(models.WrongQuestion.id).label("wrong_total"),
        func.sum(func.cast(models.WrongQuestion.is_mastered, Integer)).label("mastered_count"),
    ).filter(
        models.WrongQuestion.user_id == user_id,
        models.WrongQuestion.knowledge_point_id.isnot(None),
    )
    wq_rows = wq_query.group_by(
        models.WrongQuestion.knowledge_point_id
    ).all()

    wq_map = {}
    for r in wq_rows:
        wq_map[r.knowledge_point_id] = {
            "wrong_total": r.wrong_total,
            "unmastered": r.wrong_total - int(r.mastered_count or 0),
        }

    # --- 合并计算薄弱分数 ---
    all_kp_ids = list(set(quiz_map.keys()) | set(wq_map.keys()))
    if not all_kp_ids:
        return []

    # 批量获取知识点及科目信息
    kps = db.query(models.KnowledgePoint).options(
        joinedload(models.KnowledgePoint.subject)
    ).filter(
        models.KnowledgePoint.id.in_(all_kp_ids)
    ).all()
    kp_info = {kp.id: kp for kp in kps}

    # 按科目分组
    subject_groups = defaultdict(list)

    for kp_id in all_kp_ids:
        kp = kp_info.get(kp_id)
        if not kp:
            continue
        sid = kp.subject_id if subject_id is None else subject_id

        qz = quiz_map.get(kp_id, {"quiz_total": 0, "quiz_correct": 0, "subject_id": sid})
        wq = wq_map.get(kp_id, {"wrong_total": 0, "unmastered": 0})

        # 薄弱分数 = 答题错误率 * 60% + 未掌握占比 * 40%
        quiz_rate = qz["quiz_total"] > 0
        error_rate = 1.0 - (qz["quiz_correct"] / qz["quiz_total"]) if quiz_rate else 0
        wq_rate = 1.0 if wq["wrong_total"] > 0 and wq["unmastered"] == wq["wrong_total"] else (wq["unmastered"] / wq["wrong_total"] if wq["wrong_total"] > 0 else 0)
        weak_score = round(error_rate * 0.6 + wq_rate * 0.4, 3)

        # 只要有错题或答题错误记录才纳入
        total_wrong = wq["unmastered"] + (qz["quiz_total"] - qz["quiz_correct"])
        if total_wrong <= 0:
            continue

        subject_groups[sid].append({
            "knowledge_point_id": kp_id,
            "knowledge_point_title": kp.title,
            "subject_name": kp.subject.name if kp.subject else "",
            "subject_id": sid,
            "quiz_total": qz["quiz_total"],
            "quiz_correct": qz["quiz_correct"],
            "wrong_total": wq["wrong_total"],
            "unmastered": wq["unmastered"],
            "weak_score": weak_score,
        })

    # 每个科目取 top_n
    result = []
    for sid, items in subject_groups.items():
        items.sort(key=lambda x: (-x["weak_score"], -x["unmastered"], -x["quiz_total"]))
        result.extend(items[:top_n])

    # 最终按薄弱分数降序
    result.sort(key=lambda x: (-x["weak_score"], -x["unmastered"]))
    return result[:top_n * 3]  # 最多返回 top_n*3 条（覆盖多科目）
