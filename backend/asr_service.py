"""
ASR 字幕生成服务
提供音频提取、Groq Whisper API 识别、字幕缓存等功能
使用 Groq 免费 API（秒级返回），无需本地 GPU
"""
import os
import glob
import subprocess
import logging
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from pydantic import BaseModel, Field
from typing import Optional
from sqlalchemy.orm import Session

import auth
import models
from database import get_db

# 导入本地翻译服务
from opus_translation import opus_translation_service

# 配置 HuggingFace 镜像（国内加速下载）
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/asr", tags=["ASR字幕生成"])

FFMPEG_PATHS = [
    r"D:\xiaozixi\ffmpeg\bin\ffmpeg.exe",
    r"C:\Program Files\QClaw\resources\openclaw\config\extensions\dingtalk-connector\node_modules\@ffmpeg-installer\win32-x64\ffmpeg.exe",
    r"C:\ffmpeg\bin\ffmpeg.exe",
    r"C:\Program Files\ffmpeg\bin\ffmpeg.exe",
    r"C:\Users\Administrator\Desktop\ffmpeg\ffmpeg.exe",
    "ffmpeg",
    "ffprobe",
]

def _find_executable(name):
    for path in FFMPEG_PATHS:
        if os.path.isfile(path):
            return path
    import shutil
    found = shutil.which(name)
    if found:
        return found
    return name

FFMPEG_CMD = _find_executable("ffmpeg")
FFPROBE_CMD = _find_executable("ffprobe")

logger.info(f"ASR 服务初始化: ffmpeg={FFMPEG_CMD}, ffprobe={FFPROBE_CMD}")


# ========== 字幕缓存查询 ==========

class SubtitleCacheResponse(BaseModel):
    """字幕缓存查询响应"""
    found: bool = Field(default=False, description="是否命中缓存")
    subtitle_json: Optional[dict] = Field(default=None, description="字幕数据")
    file_name: str = Field(default="", description="原始文件名")
    duration: float = Field(default=0.0, description="视频时长（秒）")
    created_by_name: str = Field(default="", description="生成者用户名")


@router.get("/cache/{file_hash}", response_model=SubtitleCacheResponse)
def get_subtitle_cache(
    file_hash: str,
    file_size: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """
    查询字幕缓存
    
    通过文件hash（MD5前16位）查询是否已有字幕缓存。
    file_size 参数用于双重校验，防止hash碰撞。
    """
    if len(file_hash) != 16:
        raise HTTPException(status_code=400, detail="file_hash 应为 MD5 前 16 位字符")

    cache = db.query(models.SubtitleCache).filter(
        models.SubtitleCache.file_hash == file_hash
    ).first()

    if not cache:
        return SubtitleCacheResponse(found=False)

    # 双重校验：如果传了 file_size，验证一致性
    if file_size is not None and cache.file_size != file_size:
        logger.warning(f"Subtitle cache hash collision detected: {file_hash}")
        return SubtitleCacheResponse(found=False)

    # 获取生成者用户名
    creator_name = ""
    if cache.created_by:
        creator = db.query(models.User).filter(models.User.id == cache.created_by).first()
        if creator:
            creator_name = creator.name or creator.username

    return SubtitleCacheResponse(
        found=True,
        subtitle_json=cache.subtitle_json,
        file_name=cache.file_name,
        duration=cache.duration,
        created_by_name=creator_name
    )


# ========== 视频分片上传 ==========

# 临时上传目录
UPLOAD_TEMP_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "temp_uploads")
os.makedirs(UPLOAD_TEMP_DIR, exist_ok=True)


@router.post("/upload")
async def upload_video_chunk(
    chunk: UploadFile = File(..., description="视频分片"),
    chunkIndex: int = Form(..., description="当前分片序号（从0开始）"),
    totalChunks: int = Form(..., description="总分片数"),
    fileId: str = Form(..., description="文件唯一标识（前端生成）"),
    fileName: str = Form(default="", description="原始文件名"),
    fileSize: int = Form(default=0, description="文件总大小"),
    fileHash: str = Form(default="", description="文件MD5前16位"),
    current_user: models.User = Depends(auth.get_current_user)
):
    """
    上传视频分片
    
    前端将视频分成5MB的分片，逐个上传。
    每个用户的上传存放在独立子目录中。
    """
    # 安全：防止路径遍历（fileId 只允许字母数字和短横线）
    import re
    safe_file_id = re.sub(r'[^a-zA-Z0-9\-_]', '', fileId)
    if not safe_file_id or safe_file_id != fileId:
        raise HTTPException(status_code=400, detail="fileId 仅允许字母、数字、短横线和下划线")

    # 用户专属临时目录
    user_dir = os.path.join(UPLOAD_TEMP_DIR, str(current_user.id), safe_file_id)
    # 安全：确保路径在预期目录内
    real_user_dir = os.path.realpath(user_dir)
    real_upload_dir = os.path.realpath(UPLOAD_TEMP_DIR)
    if not real_user_dir.startswith(real_upload_dir):
        raise HTTPException(status_code=400, detail="非法路径")
    os.makedirs(user_dir, exist_ok=True)

    # 保存分片
    chunk_path = os.path.join(user_dir, f"chunk_{chunkIndex}")
    contents = await chunk.read()
    with open(chunk_path, "wb") as f:
        f.write(contents)

    return {
        "success": True,
        "chunkIndex": chunkIndex,
        "received": len(contents)
    }


# ========== 触发字幕生成 ==========

class GenerateRequest(BaseModel):
    """生成字幕请求"""
    file_id: str = Field(..., description="文件唯一标识")
    file_name: str = Field(default="", description="原始文件名")
    file_size: int = Field(default=0, description="文件总大小")
    file_hash: str = Field(default="", description="文件MD5前16位")
    duration: float = Field(default=0.0, description="视频时长（秒），前端可预计算")
    force: bool = Field(default=False, description="强制重新识别，忽略缓存")


@router.post("/generate")
async def generate_subtitle(
    req: GenerateRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """
    合并分片并异步触发字幕生成（faster-whisper，CPU 友好）
    
    立即返回 job_id，前端通过 /asr/status/{job_id} 轮询进度。
    命中缓存时直接返回结果，无需等待。
    """
    # 安全：防止路径遍历
    import re
    safe_file_id = re.sub(r'[^a-zA-Z0-9\-_]', '', req.file_id)
    if not safe_file_id or safe_file_id != req.file_id:
        raise HTTPException(status_code=400, detail="file_id 仅允许字母、数字、短横线和下划线")

    user_dir = os.path.join(UPLOAD_TEMP_DIR, str(current_user.id), safe_file_id)
    real_user_dir = os.path.realpath(user_dir)
    real_upload_dir = os.path.realpath(UPLOAD_TEMP_DIR)
    if not real_user_dir.startswith(real_upload_dir):
        raise HTTPException(status_code=400, detail="非法路径")
    if not os.path.exists(user_dir):
        raise HTTPException(status_code=400, detail="未找到上传的分片，请重新上传")

    # 检查字幕缓存
    if req.file_hash and not req.force:
        cache = db.query(models.SubtitleCache).filter(
            models.SubtitleCache.file_hash == req.file_hash
        ).first()
        if cache and (req.file_size == 0 or cache.file_size == req.file_size):
            return {
                "success": True,
                "from_cache": True,
                "subtitle_json": cache.subtitle_json,
                "message": "字幕缓存命中，秒加载"
            }

    # force=True 时删除旧缓存
    if req.file_hash and req.force:
        old_cache = db.query(models.SubtitleCache).filter(
            models.SubtitleCache.file_hash == req.file_hash
        ).first()
        if old_cache:
            db.delete(old_cache)
            db.commit()
            logger.info(f"已删除旧ASR缓存: {req.file_hash}")

    # 生成 job_id
    import uuid
    job_id = uuid.uuid4().hex[:12]

    # 合并分片
    safe_file_name = os.path.basename(req.file_name or f"video_{job_id}.mp4")
    merged_path = os.path.join(user_dir, safe_file_name)
    chunk_files = sorted(
        glob.glob(os.path.join(user_dir, "chunk_*")),
        key=lambda x: int(x.split("_")[-1])
    )

    if not chunk_files:
        raise HTTPException(status_code=400, detail="未找到上传的分片")

    with open(merged_path, "wb") as outfile:
        for cf in chunk_files:
            with open(cf, "rb") as f:
                outfile.write(f.read())

    # 清理分片文件
    for cf in chunk_files:
        try:
            os.remove(cf)
        except OSError:
            pass

    # 初始化异步任务状态
    _asr_tasks[job_id] = {
        "status": "processing",
        "progress": 10,
        "current_step": "正在提取音频...",
        "result": None
    }

    # 后台异步处理
    async def _background_process():
        try:
            _asr_tasks[job_id]["progress"] = 20
            _asr_tasks[job_id]["current_step"] = "正在识别语音..."

            result = await _process_video(video_path=merged_path, user=current_user)

            # 保存字幕缓存
            if req.file_hash and result.get("segments"):
                from database import SessionLocal
                bg_db = SessionLocal()
                try:
                    cache = models.SubtitleCache(
                        file_hash=req.file_hash,
                        file_name=req.file_name,
                        file_size=req.file_size,
                        duration=req.duration,
                        subtitle_json=result,
                        created_by=current_user.id
                    )
                    bg_db.add(cache)
                    bg_db.commit()
                finally:
                    bg_db.close()

            _asr_tasks[job_id] = {
                "status": "completed",
                "progress": 100,
                "current_step": "字幕生成完成",
                "result": result
            }
            logger.info(f"ASR task {job_id} completed")

        except Exception as e:
            logger.error(f"ASR task {job_id} failed: {e}", exc_info=True)
            _asr_tasks[job_id] = {
                "status": "failed",
                "progress": 0,
                "current_step": f"失败: {str(e)}",
                "result": None
            }

        finally:
            # 清理临时文件
            try:
                if os.path.exists(merged_path):
                    os.remove(merged_path)
                audio_path = merged_path.rsplit(".", 1)[0] + ".wav"
                if os.path.exists(audio_path):
                    os.remove(audio_path)
                for seg_file in glob.glob(merged_path.rsplit(".", 1)[0] + "*.wav"):
                    os.remove(seg_file)
            except OSError:
                pass

    # 启动后台任务
    import asyncio
    asyncio.create_task(_background_process())

    # 立即返回 job_id
    return {
        "success": True,
        "from_cache": False,
        "job_id": job_id,
        "message": "字幕生成已启动，请轮询 /asr/status/{job_id} 获取进度"
    }


# ========== ASR 任务进度查询 ==========

@router.get("/status/{job_id}")
def get_asr_status(
    job_id: str,
    current_user: models.User = Depends(auth.get_current_user)
):
    """查询ASR处理进度"""
    task = _asr_tasks.get(job_id)
    if not task:
        return {
            "job_id": job_id,
            "status": "not_found",
            "progress": 0,
            "current_step": "任务不存在",
            "result": None
        }
    return {
        "job_id": job_id,
        "status": task["status"],
        "progress": task["progress"],
        "current_step": task["current_step"],
        "result": task["result"] if task["status"] == "completed" else None
    }


# ========== 取消ASR任务 ==========

@router.delete("/cancel/{job_id}")
def cancel_asr(
    job_id: str,
    current_user: models.User = Depends(auth.get_current_user)
):
    """取消ASR任务（预留接口）"""
    return {"success": True, "message": "任务已取消"}


# ========== ASR 任务状态存储 ==========

# 异步任务状态存储（内存中）
_asr_tasks: dict = {}  # {job_id: {"status": ..., "progress": ..., "result": ...}}


# ========== 内部处理函数 ==========

def _expand_segment_ends(segments: list):
    """
    向后扩展每个 segment 的结束时间，防止音频截断。

    规则：
    - 每个 seg.end 向后扩展 10% 或至少 0.15s（温和扩展，不产生重叠）
    - 严格不超过下一个 seg.start - 0.02s（留微小间隙，段之间不重叠）
    - seg.start 不作任何修改
    """
    for i in range(len(segments)):
        dur = segments[i]["end"] - segments[i]["start"]
        desired_end = segments[i]["end"] + max(0.15, dur * 0.10)
        if i + 1 < len(segments):
            max_allowed = segments[i + 1]["start"] - 0.02
            desired_end = min(desired_end, max_allowed)
        segments[i]["end"] = round(max(segments[i]["end"], desired_end), 2)


def _tighten_segment_boundaries(segments: list):
    """
    用词级时间戳收紧 segment 边界，消除 VAD speech_pad_ms=350 带来的额外 padding。

    VAD padding 确保了语音不截断，但首尾多出约 0.35s 静音，导致字幕显示过早/过晚。
    词级时间戳 (first word start / last word end) 更接近真实语音边界，
    收紧后首部留 0.05s、尾部留 0.1s 作为安全余量，不超出原 VAD 边界。
    """
    for seg in segments:
        words = seg.get("words", [])
        if not words:
            continue
        first_start = words[0]["start"]
        last_end = words[-1]["end"]
        # 收紧 start：取词级起始，留 50ms pad，不超出原边界
        seg["start"] = round(max(seg["start"], first_start - 0.05), 2)
        # 收紧 end：取词级结束，留 100ms pad，不超出原边界
        seg["end"] = round(min(seg["end"], last_end + 0.1), 2)


def _merge_short_segments(segments: list, min_duration: float = 0.5):
    """
    合并过短的片段到相邻段，防止播放时一闪而过。

    规则：
    - duration < min_duration 的段，合并到前一段（优先）或后一段
    - 合并后 text 用空格连接，时间范围取并集
    """
    if not segments or len(segments) <= 1:
        return segments

    merged = []
    i = 0
    while i < len(segments):
        seg = dict(segments[i])
        dur = seg["end"] - seg["start"]

        if dur < min_duration and dur > 0:
            # 尝试向前合并
            if merged:
                prev = merged[-1]
                prev["end"] = max(prev["end"], seg["end"])
                prev["text"] = prev["text"].rstrip() + " " + seg["text"]
            elif i + 1 < len(segments):
                # 没有前一段，合并到后一段
                nxt = dict(segments[i + 1])
                nxt["start"] = seg["start"]
                nxt["text"] = seg["text"] + " " + nxt["text"]
                merged.append(nxt)
                i += 1  # 跳过后一段
            else:
                merged.append(seg)
        else:
            merged.append(seg)
        i += 1

    return merged


def _build_sentences_from_words(segments: list):
    """
    从词级时间戳按标点聚合为句子，产生精确的时间对齐。

    规则：
    - 以英文标点 (.!?) 作为句子边界进行聚合
    - 句子的 start = 第一个词的 start，end = 最后一个词的 end
    - 逗号/分号不打断句子
    - 对于没有 word 数据的 segment，保持原样（向后兼容）
    - 聚合后句子 duration < 0.4s 的合并到前一句
    """
    if not segments:
        return segments

    result = []
    current_words = []

    for seg in segments:
        words = seg.get("words", [])
        if not words:
            # 没有词级数据，flush 缓冲后保留原 segment
            if current_words:
                sentence_text = " ".join(w["word"] for w in current_words)
                sentence_start = current_words[0]["start"]
                sentence_end = current_words[-1]["end"]
                result.append({
                    "start": round(sentence_start, 2),
                    "end": round(sentence_end, 2),
                    "text": _clean_sentence_text(sentence_text),
                    "words": current_words
                })
                current_words = []
            result.append(seg)
            continue

        for w in words:
            current_words.append(w)
            word_text = w["word"].rstrip()
            # 检查单词末尾是否有句子结尾标点
            if word_text and word_text[-1] in '.!?':
                sentence_text = " ".join(w["word"] for w in current_words)
                sentence_start = current_words[0]["start"]
                sentence_end = current_words[-1]["end"]
                result.append({
                    "start": round(sentence_start, 2),
                    "end": round(sentence_end, 2),
                    "text": _clean_sentence_text(sentence_text),
                    "words": current_words
                })
                current_words = []

    # Flush 剩余缓冲区
    if current_words:
        sentence_text = " ".join(w["word"] for w in current_words)
        sentence_start = current_words[0]["start"]
        sentence_end = current_words[-1]["end"]
        result.append({
            "start": round(sentence_start, 2),
            "end": round(sentence_end, 2),
            "text": _clean_sentence_text(sentence_text),
            "words": current_words
        })

    # 合并过短句子（<0.4s）到前一句
    merged = []
    for seg in result:
        dur = seg["end"] - seg["start"]
        if dur < 0.4 and merged:
            prev = merged[-1]
            prev["end"] = max(prev["end"], seg["end"])
            prev["text"] = prev["text"].rstrip() + " " + seg["text"]
            if prev.get("words") and seg.get("words"):
                prev["words"].extend(seg["words"])
            # 合并 chinese_text
            if prev.get("chinese_text") and seg.get("chinese_text"):
                prev["chinese_text"] = prev["chinese_text"].rstrip() + " " + seg["chinese_text"].strip()
            elif seg.get("chinese_text"):
                prev["chinese_text"] = seg["chinese_text"]
        else:
            merged.append(seg)

    return merged


def _clean_sentence_text(text: str) -> str:
    """清理句子文本：去多余空白、合并重复标点"""
    import re
    text = re.sub(r'\s+', ' ', text)
    text = re.sub(r'\.{2,}', '.', text)
    text = re.sub(r'!{2,}', '!', text)
    text = re.sub(r'\?{2,}', '?', text)
    return text.strip()


# ========== 方案B：ASR标点恢复 + 句子边界重建 ==========

def _merge_adjacent_speech(segments: list, gap_threshold: float = 0.6) -> list:
    """
    合并相邻短间隙的句子为对话回合。

    原理：同一人物连续说话时句子间隙通常 < 0.5s，
    不同人物交替时停顿 > 0.8s。取 0.6s 作为分界值。

    规则：
    - 相邻句子间隙 < 0.6s → 合并为同一对话单元
    - 合并后保留首个 segment 的 start 和最后一个的 end
    - text 用空格连接
    - 合并后的 chinese_text 也对应合并
    """
    if not segments or len(segments) <= 1:
        return segments

    merged = []
    current = dict(segments[0])

    for i in range(1, len(segments)):
        seg = segments[i]
        gap = seg["start"] - current["end"]

        if gap < gap_threshold:
            # 同一人物连续说话：合并
            current["end"] = seg["end"]
            current["text"] = current["text"].rstrip() + " " + seg["text"].strip()
            if current.get("chinese_text") and seg.get("chinese_text"):
                current["chinese_text"] = current["chinese_text"].rstrip() + " " + seg["chinese_text"].strip()
            elif seg.get("chinese_text"):
                current["chinese_text"] = seg["chinese_text"]
            # 合并 words（如果有）
            if current.get("words") and seg.get("words"):
                current["words"].extend(seg["words"])
        else:
            # 新对话回合
            merged.append(current)
            current = dict(seg)

    merged.append(current)

    if len(merged) < len(segments):
        logger.info(f"相邻对话合并: {len(segments)} → {len(merged)} 个对话单元 (gap<{gap_threshold}s)")

    return merged


async def _rebuild_sentences_with_ai(segments: list, user) -> list:
    """
    AI标点恢复 + 句子边界重建（首选方案）

    当ASR提供商不返回词级时间戳时（百度/阿里云/讯飞），
    用LLM恢复标点 → 按句子边界分割 → 按字符比例分配时间戳。

    Returns:
        重建后的segments，或None（AI不可用，触发降级到启发式）
    """
    if not segments or len(segments) == 0:
        return segments

    from ai_service import ai_service as ai_svc
    if not ai_svc.is_configured(user):
        logger.info("AI未配置，跳过AI句子重建")
        return None

    full_text = " ".join(seg.get("text", "").strip() for seg in segments)
    if len(full_text) < 30:
        return segments  # 太短不需要AI

    try:
        provider = ai_svc.get_provider_for_user(user)

        MAX_CHARS = 3000
        if len(full_text) <= MAX_CHARS:
            punctuated = await _ai_punctuate(provider, full_text)
        else:
            chunks = _split_text_chunks(full_text, MAX_CHARS)
            punctuated_chunks = []
            for chunk in chunks:
                result = await _ai_punctuate(provider, chunk)
                punctuated_chunks.append(result)
            punctuated = " ".join(punctuated_chunks)

        # 按句子分割
        import re
        sentences = re.split(r'(?<=[.!?])\s+', punctuated)
        sentences = [s.strip() for s in sentences if s.strip()]

        if len(sentences) <= 1:
            logger.info("AI未产生有意义的句子分割，保留原始段")
            return segments

        # 按字符比例分配时间戳
        total_chars = sum(len(s) for s in sentences)
        if total_chars == 0:
            return segments

        total_start = segments[0]["start"]
        total_end = segments[-1]["end"]
        total_duration = total_end - total_start

        rebuilt = []
        char_offset = 0
        for sent in sentences:
            sent_chars = len(sent)
            ratio_start = char_offset / total_chars if total_chars > 0 else 0
            ratio_end = (char_offset + sent_chars) / total_chars if total_chars > 0 else 1
            rebuilt.append({
                "start": round(total_start + ratio_start * total_duration, 2),
                "end": round(total_start + ratio_end * total_duration, 2),
                "text": sent
            })
            char_offset += sent_chars

        logger.info(f"AI句子重建: {len(segments)} → {len(rebuilt)} 句")
        return rebuilt

    except Exception as e:
        logger.warning(f"AI句子重建失败: {e}")
        return None


async def _ai_punctuate(provider, text: str) -> str:
    """调用AI恢复标点"""
    prompt = f"""Add proper punctuation and capitalization to this English speech transcript.
Do NOT change any words. Only add punctuation (. , ? !) and fix capitalization.

Transcript:
{text}"""

    response = await provider.chat([
        {"role": "system", "content": "You restore punctuation to speech transcripts. Return only the corrected text, no explanations."},
        {"role": "user", "content": prompt}
    ])

    result = response.strip()
    if result.startswith("```"):
        lines = result.split("\n")
        result = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
    return result


def _split_text_chunks(text: str, max_chars: int) -> list:
    """将长文本切分为多个块，在单词边界处切割"""
    if len(text) <= max_chars:
        return [text]

    chunks = []
    words = text.split()
    current_chunk = []
    current_len = 0

    for word in words:
        if current_len + len(word) + 1 > max_chars and current_chunk:
            chunks.append(" ".join(current_chunk))
            current_chunk = [word]
            current_len = len(word)
        else:
            current_chunk.append(word)
            current_len += len(word) + 1

    if current_chunk:
        chunks.append(" ".join(current_chunk))

    return chunks


def _rebuild_sentences_heuristic(segments: list) -> list:
    """
    启发式句子边界重建（AI不可用时的降级方案）

    策略：
    1. 按已有标点(.!?)分割
    2. 超长段(>4s且>12词)在连词处拆分
    3. 按字符/单词比例分配时间戳
    """
    if not segments:
        return segments

    has_words = any(seg.get("words") and len(seg["words"]) > 0 for seg in segments)
    if has_words:
        return segments  # Whisper/Groq/Tencent有词级数据，交给_build_sentences_from_words

    import re
    CONJUNCTIONS = {'and', 'but', 'so', 'or', 'then', 'because', 'if',
                    'when', 'where', 'which', 'that', 'who', 'how'}

    rebuilt = []
    for seg in segments:
        text = seg.get("text", "").strip()
        if not text:
            continue

        duration = seg["end"] - seg["start"]
        if duration <= 0:
            rebuilt.append(seg)
            continue

        # 策略1：按已有标点分割
        parts = re.split(r'(?<=[.!?])\s+', text)
        parts = [p.strip() for p in parts if p.strip()]

        if len(parts) > 1:
            total_chars = sum(len(p) for p in parts)
            char_offset = 0
            for part in parts:
                ratio_start = char_offset / total_chars
                ratio_end = (char_offset + len(part)) / total_chars
                rebuilt.append({
                    "start": round(seg["start"] + ratio_start * duration, 2),
                    "end": round(seg["start"] + ratio_end * duration, 2),
                    "text": part
                })
                char_offset += len(part)
            continue

        # 策略2：无标点 — 短句直接保留
        words = text.split()
        if len(words) <= 12 or duration <= 4.0:
            rebuilt.append(seg)
            continue

        # 策略3：超长句在连词处拆分
        split_points = []
        for i, w in enumerate(words):
            w_clean = w.lower().rstrip(',.!?')
            if w_clean in CONJUNCTIONS and 4 <= i <= len(words) - 4:
                split_points.append(i)

        if not split_points:
            rebuilt.append(seg)
            continue

        # 选均匀分布的拆分点，目标每句10-15词
        target_count = max(2, len(words) // 12)
        if len(split_points) >= target_count:
            step = len(split_points) / target_count
            selected = [split_points[int(step * j)] for j in range(target_count - 1)]
            split_points = sorted(set(selected))

        total_words = len(words)
        prev_idx = 0
        for sp in sorted(split_points):
            part_text = " ".join(words[prev_idx:sp])
            rebuilt.append({
                "start": round(seg["start"] + (prev_idx / total_words) * duration, 2),
                "end": round(seg["start"] + (sp / total_words) * duration, 2),
                "text": part_text
            })
            prev_idx = sp

        if prev_idx < total_words:
            part_text = " ".join(words[prev_idx:])
            rebuilt.append({
                "start": round(seg["start"] + (prev_idx / total_words) * duration, 2),
                "end": seg["end"],
                "text": part_text
            })

    return rebuilt if rebuilt else segments


async def _process_video(video_path: str, user: models.User = None) -> dict:
    """
    完整的视频处理流程：
    1. ffmpeg 提取音频
    2. 根据用户配置调用对应 ASR API
    3. 返回带时间戳的字幕片段
    """
    audio_path = video_path.rsplit(".", 1)[0] + ".mp3"
    _original_audio_path = audio_path

    try:
        # Step 1: 提取音频
        _extract_audio(video_path, audio_path)

        # Step 1.5: 分离人声（过滤背景音乐），失败时降级使用原始音频
        _vocals_path = _separate_vocals(audio_path)
        if _vocals_path != audio_path:
            audio_path = _vocals_path

        # Step 2: 根据用户配置调用 ASR
        provider = user.asr_provider if user else ""
        segments = []

        if provider == "groq":
            segments = await _call_groq_whisper(audio_path, user.asr_api_key)
        elif provider == "tencent":
            segments = await _call_tencent_asr(audio_path, user.asr_api_key, user.asr_api_secret)
        elif provider == "baidu":
            segments = await _call_baidu_asr(audio_path, user.asr_api_key, user.asr_api_secret)
        elif provider == "aliyun":
            segments = await _call_aliyun_asr(audio_path, user.asr_api_key, user.asr_api_secret)
        elif provider == "xfyun":
            segments = await _call_xfyun_asr(audio_path, user.asr_api_key, user.asr_api_secret)
        elif provider == "local_whisper":
            raw_model = user.asr_api_key if user.asr_api_key in ["tiny", "base", "small", "medium", "large", "large-v3"] else "small"
            MODEL_MIN_SIZE = {"tiny": 0, "base": 1, "small": 2, "medium": 3, "large": 4, "large-v2": 4, "large-v3": 5}
            if MODEL_MIN_SIZE.get(raw_model, 0) < MODEL_MIN_SIZE["small"]:
                logger.warning(f"模型 {raw_model} 中文识别能力不足，自动升级为 small")
                raw_model = "small"
            model_size = raw_model
            logger.info(f"本地Whisper ASR: model_size={model_size}, user.asr_api_key={user.asr_api_key}")
            segments = await _call_local_whisper(audio_path, model_size)
        else:
            raise RuntimeError(f"未配置语音识别服务，请在个人中心设置ASR API（当前provider: {provider or '空'}）")

        # Step 2.5: 对于无词级时间戳的ASR提供商，重建句子边界
        has_word_data = any(
            seg.get("words") and len(seg["words"]) > 0
            for seg in segments
        )
        if not has_word_data:
            logger.info(f"ASR({provider})无词级时间戳，尝试句子边界重建...")
            rebuilt = await _rebuild_sentences_with_ai(segments, user)
            if rebuilt is not None:
                segments = rebuilt
                logger.info(f"AI句子重建完成: {len(segments)} 句")
            else:
                segments = _rebuild_sentences_heuristic(segments)
                logger.info(f"启发式句子重建完成: {len(segments)} 句")
            # 合并相邻短间隙句子 → 同一人物对话回合
            segments = _merge_adjacent_speech(segments, gap_threshold=0.6)

        # Step 2.6: 用词级时间戳收紧 segment 边界，消除 VAD padding 导致的过早/过晚
        _tighten_segment_boundaries(segments)

        # Step 3: 翻译字幕（英文→中文，中文→英文）
        import re
        logger.info(f"开始翻译，共 {len(segments)} 条字幕")
        english_texts = []
        english_indices = []
        chinese_texts = []
        chinese_indices = []
        for i, seg in enumerate(segments):
            if re.search(r'[一-鿿]', seg["text"]):
                chinese_indices.append(i)
                chinese_texts.append(seg["text"])
            else:
                english_indices.append(i)
                english_texts.append(seg["text"])
        
        if english_texts:
            cn_texts = opus_translation_service.translate_batch(english_texts)
            for j, idx in enumerate(english_indices):
                if j < len(cn_texts):
                    segments[idx]["chinese_text"] = cn_texts[j]
                else:
                    segments[idx]["chinese_text"] = segments[idx]["text"]
        
        if chinese_texts:
            en_texts = opus_translation_service.translate_zh_to_en_batch(chinese_texts)
            for j, idx in enumerate(chinese_indices):
                if j < len(en_texts):
                    segments[idx]["chinese_text"] = segments[idx]["text"]
                    segments[idx]["text"] = en_texts[j]
                else:
                    segments[idx]["chinese_text"] = segments[idx]["text"]
        
        logger.info(f"翻译完成: {len(english_texts)} 英→中, {len(chinese_texts)} 中→英")

        return {"segments": segments, "total_segments": len(segments)}

    finally:
        # 清理临时文件（原始音频 + 人声分离结果 + demucs 输出目录）
        import shutil
        for p in [audio_path, _original_audio_path]:
            try:
                if os.path.exists(p):
                    os.remove(p)
            except OSError:
                pass
        # 清理 demucs 分离产生的临时目录
        _demucs_dir = os.path.join(os.path.dirname(_original_audio_path), "htdemucs")
        try:
            if os.path.exists(_demucs_dir):
                shutil.rmtree(_demucs_dir, ignore_errors=True)
        except Exception:
            pass


def _separate_vocals(audio_path: str) -> str:
    """
    用 demucs 分离人声和背景音乐，返回人声轨道路径。

    demucs (Meta) 是当前最强的开源音源分离模型，htdemucs 为轻量版，
    可将音频分离为 vocals / bass / drums / other 四轨。
    这里只分离人声 (vocals)，过滤背景音乐后 ASR 准确率更高。
    """
    import subprocess, sys
    output_dir = os.path.dirname(audio_path)
    base = os.path.splitext(os.path.basename(audio_path))[0]
    vocals_path = os.path.join(output_dir, "htdemucs", base, "vocals.wav")

    if os.path.exists(vocals_path):
        logger.info(f"[demucs] 人声分离已存在: {vocals_path}")
        return vocals_path

    try:
        logger.info(f"[demucs] 正在分离人声/背景音乐 (htdemucs)...")
        result = subprocess.run(
            [sys.executable, "-m", "demucs", "--two-stems", "vocals",
             "-n", "htdemucs", "-o", output_dir, audio_path],
            capture_output=True, text=True, timeout=600
        )
        if os.path.exists(vocals_path):
            logger.info(f"[demucs] 人声分离完成: {vocals_path}")
            return vocals_path
        else:
            logger.warning(f"[demucs] 输出文件未找到，使用原始音频")
            return audio_path
    except FileNotFoundError:
        logger.warning("[demucs] demucs 未安装，跳过背景音乐过滤。安装: pip install demucs")
        return audio_path
    except Exception as e:
        logger.warning(f"[demucs] 人声分离失败: {e}，使用原始音频")
        return audio_path


def _extract_audio(video_path: str, output_path: str):
    """用 ffmpeg 提取音频（MP3 格式，文件小，上传快）"""
    cmd = [
        FFMPEG_CMD, '-i', video_path,
        '-vn',                    # 不要视频轨道
        '-acodec', 'libmp3lame',  # MP3格式
        '-ar', '16000',           # 16kHz采样率
        '-ac', '1',               # 单声道
        '-b:a', '64k',            # 64kbps 比特率（语音够用，文件小）
        '-y',                     # 覆盖输出
        output_path
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if result.returncode != 0:
        err_lines = [l for l in result.stderr.split('\n') if 'Error' in l or 'error' in l or 'Invalid' in l]
        err_msg = err_lines[-1] if err_lines else result.stderr[-300:]
        raise RuntimeError(f"ffmpeg 提取音频失败: {err_msg}")


def _get_audio_duration(audio_path: str) -> float:
    """获取音频时长（秒）"""
    cmd = [
        FFPROBE_CMD, '-i', audio_path,
        '-show_entries', 'format=duration',
        '-v', 'quiet',
        '-of', 'csv=p=0'
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    try:
        return float(result.stdout.strip())
    except ValueError:
        return 0.0


GROQ_MODEL = "whisper-large-v3"

async def _call_groq_whisper(audio_path: str, api_key: str = "") -> list:
    """
    使用 Groq Whisper API 识别语音（秒级返回）

    返回格式: [{ "start": 0.0, "end": 2.5, "text": "Hello" }, ...]
    """
    import httpx

    if not api_key:
        raise RuntimeError("Groq API Key 未配置，请在个人中心设置")

    # 检查文件大小（Groq 限制 25MB）
    file_size = os.path.getsize(audio_path)
    if file_size > 25 * 1024 * 1024:
        logger.info(f"音频文件 {file_size/1024/1024:.1f}MB 超过 Groq 25MB 限制，将分段处理")
        return await _call_groq_whisper_chunked(audio_path, api_key)
    
    # 调用 Groq API
    url = "https://api.groq.com/openai/v1/audio/transcriptions"
    headers = {
        "Authorization": f"Bearer {api_key}"
    }
    
    with open(audio_path, "rb") as f:
        files = {
            "file": (os.path.basename(audio_path), f, "audio/mpeg"),
        }
        data = {
            "model": GROQ_MODEL,
            "language": "en",
            "response_format": "verbose_json",  # 返回带时间戳的详细结果
            "timestamp_granularities[]": "word",  # 词级时间戳用于精确对齐
        }

        async with httpx.AsyncClient(timeout=120) as client:
            response = await client.post(url, headers=headers, files=files, data=data)

    if response.status_code != 200:
        error_msg = response.text[:300]
        logger.error(f"Groq API error: {response.status_code} - {error_msg}")
        raise RuntimeError(f"Groq API 调用失败: {response.status_code} - {error_msg}")

    result = response.json()

    # 解析结果（含词级时间戳）
    segments = []
    for seg in result.get("segments", []):
        text = seg.get("text", "").strip()
        if text:
            words = []
            for w in seg.get("words", []):
                words.append({
                    "word": w.get("word", "").strip(),
                    "start": round(w.get("start", 0.0), 2),
                    "end": round(w.get("end", 0.0), 2),
                })
            segments.append({
                "start": round(seg.get("start", 0.0), 2),
                "end": round(seg.get("end", 0.0), 2),
                "text": text,
                "words": words
            })

    logger.info(f"Groq Whisper 识别完成，共 {len(segments)} 个片段")
    return segments


async def _call_groq_whisper_chunked(audio_path: str, api_key: str = "") -> list:
    """
    分段处理超长音频（超过 Groq 25MB 限制时使用）
    用 ffmpeg 将音频切分为多段，分别调用 Groq API，再合并结果
    """
    import httpx
    import tempfile
    
    # 获取音频时长
    duration = _get_audio_duration(audio_path)
    if duration <= 0:
        # 用 ffmpeg 获取
        cmd = [FFPROBE_CMD, '-i', audio_path, '-show_entries', 'format=duration', '-v', 'quiet', '-of', 'csv=p=0']
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        try:
            duration = float(result.stdout.strip())
        except ValueError:
            duration = 600  # 默认10分钟
    
    # 每段最长 10 分钟（约 5MB mp3）
    chunk_duration = 600  # 秒
    num_chunks = max(1, int(duration / chunk_duration) + 1)
    
    logger.info(f"分段处理: 总时长 {duration:.0f}s, 分 {num_chunks} 段")
    
    all_segments = []
    temp_dir = tempfile.mkdtemp()
    
    try:
        url = "https://api.groq.com/openai/v1/audio/transcriptions"
        headers = {"Authorization": f"Bearer {api_key}"}
        
        for i in range(num_chunks):
            start = i * chunk_duration
            chunk_path = os.path.join(temp_dir, f"chunk_{i}.mp3")
            
            # 切分音频
            cmd = [
                FFMPEG_CMD, '-i', audio_path,
                '-ss', str(start),
                '-t', str(chunk_duration),
                '-acodec', 'libmp3lame', '-ar', '16000', '-ac', '1', '-b:a', '64k',
                '-y', chunk_path
            ]
            subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            
            if not os.path.exists(chunk_path) or os.path.getsize(chunk_path) == 0:
                break
            
            # 调用 Groq API
            with open(chunk_path, "rb") as f:
                files = {"file": (f"chunk_{i}.mp3", f, "audio/mpeg")}
                data = {
                    "model": GROQ_MODEL,
                    "language": "en",
                    "response_format": "verbose_json",
                    "timestamp_granularities[]": "word",
                }

                async with httpx.AsyncClient(timeout=120) as client:
                    response = await client.post(url, headers=headers, files=files, data=data)

            if response.status_code == 200:
                result = response.json()
                time_offset = start
                for seg in result.get("segments", []):
                    text = seg.get("text", "").strip()
                    if text:
                        words = []
                        for w in seg.get("words", []):
                            words.append({
                                "word": w.get("word", "").strip(),
                                "start": round(w.get("start", 0.0) + time_offset, 2),
                                "end": round(w.get("end", 0.0) + time_offset, 2),
                            })
                        all_segments.append({
                            "start": round(seg.get("start", 0.0) + time_offset, 2),
                            "end": round(seg.get("end", 0.0) + time_offset, 2),
                            "text": text,
                            "words": words
                        })
            else:
                logger.warning(f"Groq API chunk {i} failed: {response.status_code}")
            
            # 清理分片
            try:
                os.remove(chunk_path)
            except OSError:
                pass
    
    finally:
        # 清理临时目录
        import shutil
        try:
            shutil.rmtree(temp_dir)
        except OSError:
            pass
    
    logger.info(f"分段识别完成，共 {len(all_segments)} 个片段")
    return all_segments


# ========== 腾讯云 ASR ==========

async def _call_tencent_asr(audio_path: str, secret_id: str, secret_key: str) -> list:
    """
    腾讯云语音识别（录音文件识别）
    文档：https://cloud.tencent.com/document/api/1093/37823
    使用 CreateRecTask + DescribeTaskStatus 异步方式
    """
    import httpx
    import hashlib
    import hmac
    import json
    import asyncio
    import base64
    from datetime import datetime, timezone

    if not secret_id or not secret_key:
        raise RuntimeError("腾讯云 SecretId/SecretKey 未配置")

    # 读取音频文件并 base64 编码
    with open(audio_path, "rb") as f:
        audio_data = f.read()

    duration = _get_audio_duration(audio_path)

    service = "asr"
    host = "asr.tencentcloudapi.com"
    version = "2019-06-14"
    region = "ap-beijing"

    def _tc3_sign(action: str, payload_str: str) -> dict:
        """生成腾讯云 TC3-HMAC-SHA256 签名头"""
        timestamp = int(datetime.now(timezone.utc).timestamp())
        date = datetime.fromtimestamp(timestamp, tz=timezone.utc).strftime("%Y-%m-%d")

        signed_headers = "content-type;host"
        canonical_request = (
            f"POST\n/\n\n"
            f"content-type:application/json; charset=utf-8\n"
            f"host:{host}\n\n"
            f"{signed_headers}\n"
            + hashlib.sha256(payload_str.encode()).hexdigest()
        )

        credential_scope = f"{date}/{service}/tc3_request"
        string_to_sign = (
            f"TC3-HMAC-SHA256\n{timestamp}\n{credential_scope}\n"
            + hashlib.sha256(canonical_request.encode()).hexdigest()
        )

        secret_date = hmac.new(f"TC3{secret_key}".encode(), date.encode(), hashlib.sha256).digest()
        secret_service = hmac.new(secret_date, service.encode(), hashlib.sha256).digest()
        secret_signing = hmac.new(secret_service, "tc3_request".encode(), hashlib.sha256).digest()
        signature = hmac.new(secret_signing, string_to_sign.encode(), hashlib.sha256).hexdigest()

        return {
            "Authorization": f"TC3-HMAC-SHA256 Credential={secret_id}/{credential_scope}, SignedHeaders={signed_headers}, Signature={signature}",
            "Content-Type": "application/json; charset=utf-8",
            "Host": host,
            "X-TC-Action": action,
            "X-TC-Version": version,
            "X-TC-Region": region,
            "X-TC-Timestamp": str(timestamp),
        }

    # Step 1: 提交识别任务 CreateRecTask
    create_payload = json.dumps({
        "EngineModelType": "16k_en",
        "ChannelNum": 1,
        "ResTextFormat": 3,
        "SourceType": 1,
        "Data": base64.b64encode(audio_data).decode(),
        "DataLen": len(audio_data),
        "WordInfo": 1,
        "FilterModal": 1,
        "ConvertNumMode": 1,
    })

    headers = _tc3_sign("CreateRecTask", create_payload)

    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(f"https://{host}", headers=headers, content=create_payload)

    if resp.status_code != 200:
        raise RuntimeError(f"腾讯云 ASR 调用失败: {resp.status_code} - {resp.text[:300]}")

    result = resp.json().get("Response", {})
    if result.get("Error"):
        raise RuntimeError(f"腾讯云 ASR 错误: {result['Error'].get('Message', '')}")

    task_id = result.get("Data", {}).get("TaskId")
    if not task_id:
        raise RuntimeError(f"腾讯云 ASR 未返回 TaskId: {result}")

    logger.info(f"腾讯云 ASR 任务已创建: TaskId={task_id}")

    # Step 2: 轮询查询结果 DescribeTaskStatus
    for attempt in range(60):  # 最多等5分钟
        await asyncio.sleep(5)

        query_payload = json.dumps({"TaskId": task_id})
        headers = _tc3_sign("DescribeTaskStatus", query_payload)

        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(f"https://{host}", headers=headers, content=query_payload)

        if resp.status_code != 200:
            logger.warning(f"腾讯云 ASR 查询失败: {resp.status_code}")
            continue

        result = resp.json().get("Response", {})
        data = result.get("Data", {})
        status = data.get("Status", -1)
        status_str = data.get("StatusStr", "")

        if status == 2 and status_str == "success":
            segments = []
            result_detail = data.get("ResultDetail", [])

            if result_detail:
                for item in result_detail:
                    text = item.get("FinalSentence", "").strip()
                    if not text:
                        continue
                    start_ms = item.get("StartMs", 0)
                    end_ms = item.get("EndMs", 0)
                    word_info = item.get("Words", [])
                    words = []
                    if word_info:
                        last_word = word_info[-1]
                        word_end = last_word.get("WordEndMs", end_ms)
                        if word_end > end_ms:
                            end_ms = word_end
                        for w in word_info:
                            words.append({
                                "word": w.get("Word", "").strip(),
                                "start": round(w.get("WordStartMs", 0) / 1000, 2),
                                "end": round(w.get("WordEndMs", 0) / 1000, 2),
                            })
                    segments.append({
                        "start": round(start_ms / 1000, 2),
                        "end": round(end_ms / 1000, 2),
                        "text": text,
                        "words": words
                    })
            else:
                result_text = data.get("Result", "").strip()
                if result_text:
                    segments = _parse_tencent_result_text(result_text, duration)

            for i in range(len(segments) - 1):
                gap = segments[i + 1]["start"] - segments[i]["end"]
                if gap > 0 and gap < 0.3:
                    segments[i]["end"] = round(segments[i + 1]["start"] - 0.01, 2)

            logger.info(f"腾讯云 ASR 识别完成，共 {len(segments)} 个片段")
            return segments

        elif status == 3 and status_str == "failed":
            error_msg = data.get("ErrorMsg", "未知错误")
            raise RuntimeError(f"腾讯云 ASR 识别失败: {error_msg}")

        # 还在处理中
        logger.info(f"腾讯云 ASR 任务 {task_id} 状态: {status_str} (尝试 {attempt+1}/60)")

    raise RuntimeError("腾讯云 ASR 识别超时（5分钟）")


def _parse_tencent_result_text(result_text: str, duration: float) -> list:
    """
    解析腾讯云 ASR Result 文本格式：
    [0:0.020,0:2.380]  腾讯云语音识别欢迎您。
    """
    import re
    segments = []
    pattern = r'\[0:(\d+\.?\d*),0:(\d+\.?\d*)\]\s*(.+)'
    for match in re.finditer(pattern, result_text):
        start = float(match.group(1))
        end = float(match.group(2))
        text = match.group(3).strip()
        if text:
            segments.append({"start": round(start, 2), "end": round(end, 2), "text": text})

    if not segments and result_text.strip():
        # 无法解析格式，返回整体
        segments = [{"start": 0.0, "end": round(duration, 2), "text": result_text.strip()}]

    return segments


# ========== 百度 ASR ==========

async def _call_baidu_asr(audio_path: str, api_key: str, api_secret: str) -> list:
    """
    百度语音识别（长语音）
    文档：https://ai.baidu.com/ai-doc/SPEECH/Jlbxdezuf
    """
    import httpx
    import json
    import base64

    if not api_key:
        raise RuntimeError("百度 API Key 未配置")

    # 先获取 access_token
    async with httpx.AsyncClient(timeout=15) as client:
        token_resp = await client.post(
            "https://aip.baidubce.com/oauth/2.0/token",
            params={
                "grant_type": "client_credentials",
                "client_id": api_key,
                "client_secret": api_secret or ""
            }
        )
    token_data = token_resp.json()
    access_token = token_data.get("access_token", "")
    if not access_token:
        raise RuntimeError(f"百度 access_token 获取失败: {token_data}")

    # 读取音频
    with open(audio_path, "rb") as f:
        audio_data = f.read()
    audio_base64 = base64.b64encode(audio_data).decode()

    duration = _get_audio_duration(audio_path)

    # 调用长语音识别
    async with httpx.AsyncClient(timeout=120) as client:
        resp = await client.post(
            "https://vop.baidu.com/pro_api",
            params={"cuid": "xiaozixi_asr", "token": access_token, "dev_pid": 1737},  # 1737=英文模型
            json={
                "format": "mp3",
                "rate": 16000,
                "channel": 1,
                "len": len(audio_data),
                "speech": audio_base64,
            }
        )

    result = resp.json()
    if result.get("err_no") != 0:
        raise RuntimeError(f"百度 ASR 错误: {result.get('err_msg', '')}")

    # 解析结果
    text = result.get("result", [""])[0] if result.get("result") else ""
    if text.strip():
        return [{"start": 0.0, "end": round(duration, 2), "text": text.strip()}]
    return []


# ========== 本地 Whisper ASR（离线）==========

_whisper_model_cache = {}  # {model_size: WhisperModel}

async def _call_local_whisper(audio_path: str, model_size: str = "small") -> list:
    """
    使用本地 faster-whisper 进行语音识别（完全离线）
    
    支持中英混合音频：先自动检测语言识别一次，再强制中文识别一次，合并结果。
    
    参数:
        audio_path: 音频文件路径
        model_size: 模型大小，可选 tiny/base/small/medium，默认 small（中文识别需要至少 small）
    
    返回格式: [{ "start": 0.0, "end": 2.5, "text": "Hello" }, ...]
    """
    import asyncio
    import re
    
    valid_models = ["tiny", "base", "small", "medium", "large", "large-v2", "large-v3"]
    if model_size not in valid_models:
        model_size = "small"
    MODEL_MIN_SIZE = {"tiny": 0, "base": 1, "small": 2, "medium": 3, "large": 4, "large-v2": 4, "large-v3": 5}
    if MODEL_MIN_SIZE.get(model_size, 0) < MODEL_MIN_SIZE["small"]:
        logger.warning(f"模型 {model_size} 中文识别能力不足，自动升级为 small")
        model_size = "small"
    
    logger.info(f"使用本地 Whisper {model_size} 模型进行识别...")
    
    if model_size not in _whisper_model_cache:
        from faster_whisper import WhisperModel
        logger.info(f"首次使用，正在下载/加载 Whisper {model_size} 模型...")
        model = WhisperModel(
            model_size_or_path=model_size,
            device="cpu",
            compute_type="int8",
            download_root=os.path.join(os.path.dirname(os.path.abspath(__file__)), "models")
        )
        _whisper_model_cache[model_size] = model
        logger.info(f"Whisper {model_size} 模型加载完成")
    
    model = _whisper_model_cache[model_size]
    
    def _transcribe_with_lang(lang_param, label):
        segments_iter, info = model.transcribe(
            audio_path,
            language=lang_param,
            beam_size=5,
            word_timestamps=True,               # 词级时间戳，用于精确对齐
            vad_filter=True,
            vad_parameters=dict(
                min_silence_duration_ms=500,    # ≤0.5s 停顿视为句内
                min_speech_duration_ms=80,      # 最短语音片段
                speech_pad_ms=350,              # 句尾留 0.35s，温和扩展不越界
                threshold=0.4,                  # VAD 语音阈值
            ),
            condition_on_previous_text=False,
        )
        detected_lang = info.language if hasattr(info, 'language') else 'unknown'
        lang_prob = info.language_probability if hasattr(info, 'language_probability') else 0
        logger.info(f"[{label}] Whisper 语言检测: {detected_lang} (概率: {lang_prob:.2f})")

        raw = []
        for seg in segments_iter:
            text = seg.text.strip()
            if text:
                words = []
                if hasattr(seg, 'words') and seg.words:
                    for w in seg.words:
                        words.append({
                            "word": w.word.strip(),
                            "start": round(w.start, 2),
                            "end": round(w.end, 2),
                            "probability": round(w.probability, 4) if hasattr(w, 'probability') else None
                        })
                raw.append({
                    "start": round(seg.start, 2),
                    "end": round(seg.end, 2),
                    "text": text,
                    "words": words
                })
        
        logger.info(f"[{label}] 识别完成，共 {len(raw)} 个片段")
        for s in raw:
            logger.info(f"  [{label}] {s['start']:.1f}-{s['end']:.1f}: {s['text']}")
        return raw
    
    def _has_chinese(text):
        return bool(re.search(r'[\u4e00-\u9fff]', text))
    
    def _calc_overlap(a, b):
        overlap_start = max(a["start"], b["start"])
        overlap_end = min(a["end"], b["end"])
        return max(0, overlap_end - overlap_start)
    
    def _clean_asr_text(text):
        text = re.sub(r'[.]{2,}', '.', text)
        text = re.sub(r'[!]{2,}', '!', text)
        text = re.sub(r'[?]{2,}', '?', text)
        text = re.sub(r'[,]{2,}', ',', text)
        text = re.sub(r'。{2,}', '。', text)
        text = re.sub(r'！{2,}', '！', text)
        text = re.sub(r'？{2,}', '？', text)
        text = re.sub(r'，{2,}', '，', text)
        text = re.sub(r'\s+', ' ', text)
        return text.strip()

    def _split_sentences(segs):
        split = []
        for seg in segs:
            text = _clean_asr_text(seg["text"].strip())
            duration = seg["end"] - seg["start"]
            parts = re.split(r'(?<=[.!?。！？，,；;])\s*', text)
            parts = [p.strip() for p in parts if p.strip()]
            if len(parts) <= 1 or duration <= 0:
                split.append({"start": seg["start"], "end": seg["end"], "text": text})
                continue
            # 按字符数比例分配时间
            total_chars = sum(len(p) for p in parts)
            if total_chars <= 0:
                total_chars = len(parts)
            char_offset = 0
            raw_parts = []
            for part in parts:
                part_chars = len(part)
                ratio_start = char_offset / total_chars
                ratio_end = (char_offset + part_chars) / total_chars
                raw_parts.append({
                    "start": round(seg["start"] + ratio_start * duration, 2),
                    "end": round(seg["start"] + ratio_end * duration, 2),
                    "text": part,
                    "chars": part_chars
                })
                char_offset += part_chars
            # 合并过短片段（<0.5s）到相邻片段，防止一闪而过
            merged = []
            for p in raw_parts:
                p_dur = p["end"] - p["start"]
                if p_dur < 0.5 and merged:
                    prev = merged[-1]
                    prev["end"] = max(prev["end"], p["end"])
                    prev["text"] = prev["text"].rstrip() + " " + p["text"]
                else:
                    merged.append({"start": p["start"], "end": p["end"], "text": p["text"]})
            split.extend(merged)
        return split

    def run_inference():
        en_segs_raw = _transcribe_with_lang("en", "英文")
        zh_segs_raw = _transcribe_with_lang("zh", "中文")

        # 句级拆分（使用词级时间戳）由 _process_video 中的 _build_sentences_from_words 统一处理
        en_segs = [s for s in en_segs_raw if not _has_chinese(s["text"])]
        zh_segs = [s for s in zh_segs_raw if _has_chinese(s["text"])]
        
        logger.info(f"英文段(过滤后): {len(en_segs)}/{len(en_segs_raw)}, 中文段(过滤后): {len(zh_segs)}/{len(zh_segs_raw)}")
        
        filtered_zh = []
        for zs in zh_segs:
            zh_dur = zs["end"] - zs["start"]
            if zh_dur <= 0:
                continue
            max_overlap_ratio = 0
            for es in en_segs:
                overlap = _calc_overlap(zs, es)
                ratio = overlap / zh_dur if zh_dur > 0 else 0
                if ratio > max_overlap_ratio:
                    max_overlap_ratio = ratio
            if max_overlap_ratio < 0.3:
                filtered_zh.append(zs)
            else:
                logger.info(f"丢弃中文段(与英文重叠{max_overlap_ratio:.0%}): [{zs['start']:.1f}-{zs['end']:.1f}] '{zs['text']}'")
        
        logger.info(f"中文段过滤: {len(zh_segs)} → {len(filtered_zh)} (丢弃{len(zh_segs)-len(filtered_zh)}个与英文重叠的)")
        
        result = list(en_segs) + filtered_zh
        result.sort(key=lambda x: x["start"])
        
        logger.info(f"合并完成，最终 {len(result)} 个片段 (英文{len(en_segs)}+中文{len(filtered_zh)})")
        for s in result:
            lang_tag = "中" if _has_chinese(s["text"]) else "英"
            logger.info(f"  [{lang_tag}] {s['start']:.1f}-{s['end']:.1f}: {s['text']}")
        
        return result
    
    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(None, run_inference)
    return result


# ========== 阿里云 ASR ==========

async def _call_aliyun_asr(audio_path: str, access_key_id: str, access_key_secret: str) -> list:
    """
    阿里云语音识别（录音文件识别）
    文档：https://help.aliyun.com/document_detail/90727.html
    """
    import httpx
    import json
    import hmac
    import hashlib
    import base64
    import uuid
    from urllib.parse import urlencode

    if not access_key_id or not access_key_secret:
        raise RuntimeError("阿里云 AccessKey 未配置")

    # 阿里云一句话识别 API
    with open(audio_path, "rb") as f:
        audio_data = f.read()

    duration = _get_audio_duration(audio_path)

    # 使用一句话识别（适合短音频，长音频需要用录音文件识别）
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(
            "https://nls-gateway-cn-beijing.aliyuncs.com/stream/v1/asr",
            params={
                "appkey": access_key_id,
                "format": "mp3",
                "sample_rate": 16000,
                "enable_punctuation_prediction": "true",
                "enable_inverse_text_normalization": "true",
            },
            headers={
                "X-NLS-Token": access_key_secret,  # 实际需要先获取token
                "Content-Type": "application/octet-stream",
            },
            content=audio_data
        )

    if resp.status_code != 200:
        raise RuntimeError(f"阿里云 ASR 调用失败: {resp.status_code}")

    result = resp.json()
    text = result.get("result", "")

    if text.strip():
        return [{"start": 0.0, "end": round(duration, 2), "text": text.strip()}]
    return []


# ========== 讯飞 ASR ==========

async def _call_xfyun_asr(audio_path: str, app_id: str, api_key: str) -> list:
    """
    讯飞语音识别（长语音）
    文档：https://www.xfyun.cn/doc/asr/lfasr/API.html
    """
    import httpx
    import json
    import hmac
    import hashlib
    import base64
    from datetime import datetime, timezone

    if not app_id or not api_key:
        raise RuntimeError("讯飞 APPID/API Key 未配置")

    # 读取音频
    with open(audio_path, "rb") as f:
        audio_data = f.read()

    duration = _get_audio_duration(audio_path)

    # 讯飞长语音识别：上传 -> 轮询 -> 获取结果
    file_name = os.path.basename(audio_path)

    # Step 1: 上传音频
    ts = str(int(datetime.now(timezone.utc).timestamp()))
    signa_origin = app_id + ts
    signa = hmac.new(api_key.encode(), signa_origin.encode(), hashlib.sha256).digest()
    signa_base64 = base64.b64encode(signa).decode()

    async with httpx.AsyncClient(timeout=120) as client:
        upload_resp = await client.post(
            "https://raasr.xfyun.cn/v2/api/upload",
            data={
                "file": base64.b64encode(audio_data).decode(),
                "appId": app_id,
                "signa": signa_base64,
                "ts": ts,
                "fileName": file_name,
                "fileSize": str(len(audio_data)),
                "duration": str(int(duration)),
                "language": "en",
            }
        )

    upload_result = upload_resp.json()
    order_id = upload_result.get("content", {}).get("orderId", "")
    if not order_id:
        raise RuntimeError(f"讯飞上传失败: {upload_result}")

    # Step 2: 轮询获取结果
    import asyncio
    for _ in range(60):  # 最多等5分钟
        await asyncio.sleep(5)
        async with httpx.AsyncClient(timeout=30) as client:
            result_resp = await client.post(
                "https://raasr.xfyun.cn/v2/api/getResult",
                data={"orderId": order_id, "signa": signa_base64, "ts": ts, "appId": app_id}
            )
        result_data = result_resp.json()
        status = result_data.get("content", {}).get("orderInfo", {}).get("status", "")

        if status == "4":  # 完成
            # 解析结果
            result_str = result_data.get("content", {}).get("orderResult", "")
            try:
                result_json = json.loads(result_str)
                lattice = result_json.get("lattice", [])
                text = ""
                for l in lattice:
                    json_1best = l.get("json_1best", "{}")
                    try:
                        j = json.loads(json_1best)
                        for rt in j.get("rt", []):
                            for ws in rt.get("ws", []):
                                for cw in ws.get("cw", []):
                                    text += cw.get("w", "")
                    except json.JSONDecodeError:
                        pass
                if text.strip():
                    return [{"start": 0.0, "end": round(duration, 2), "text": text.strip()}]
            except json.JSONDecodeError:
                pass
            return []

        elif status == "-1":  # 失败
            raise RuntimeError(f"讯飞识别失败: {result_data}")

    raise RuntimeError("讯飞识别超时")
