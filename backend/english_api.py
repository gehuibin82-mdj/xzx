import os
import json
import tempfile
import subprocess
import logging
from fastapi import APIRouter, Request, Depends, HTTPException
from sqlalchemy.orm import Session
import database
import models
import auth

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/english", tags=["english"])


@router.post("/repeat-eval")
async def repeat_eval(
    request: Request,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    original_text = ""
    audio_path = None

    content_type = request.headers.get("content-type", "")

    if "multipart/form-data" in content_type:
        form = await request.form()
        original_text = form.get("original_text", "")
        audio_file = form.get("audio")
        if not audio_file:
            raise HTTPException(400, "缺少录音文件")
        suffix = ".webm"
        if hasattr(audio_file, 'filename') and audio_file.filename:
            fn = audio_file.filename.lower()
            if fn.endswith('.mp3'): suffix = '.mp3'
            elif fn.endswith('.wav'): suffix = '.wav'
            elif fn.endswith('.ogg'): suffix = '.ogg'
            elif fn.endswith('.m4a'): suffix = '.m4a'
            elif fn.endswith('.aac'): suffix = '.aac'
            elif fn.endswith('.3gp'): suffix = '.3gp'
            elif fn.endswith('.mp4'): suffix = '.mp4'
        content = await audio_file.read()
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
        tmp.write(content)
        tmp.close()
        audio_path = tmp.name
    else:
        raise HTTPException(400, "请使用 multipart/form-data 上传")

    if not original_text:
        if audio_path and os.path.exists(audio_path):
            os.unlink(audio_path)
        raise HTTPException(400, "缺少原句文本")

    try:
        recognized_text = await _asr_recognize(audio_path, current_user, original_text)
        result = await _ai_eval(original_text, recognized_text, current_user)
        return result
    finally:
        if audio_path and os.path.exists(audio_path):
            os.unlink(audio_path)


async def _asr_recognize(audio_path: str, user: models.User, original_text: str = "") -> str:
    import httpx
    import base64
    from config import settings

    converted = _convert_for_whisper(audio_path)
    use_path = converted or audio_path

    api_key = user.vision_api_key or user.asr_api_key or settings.AI_API_KEY
    provider = user.asr_provider or "qwen"

    if provider == "qwen" and api_key:
        url = "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        with open(use_path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode()
        ext = os.path.splitext(use_path)[1].lstrip('.') or "wav"
        fmt = "wav" if ext in ("wav",) else "mp3" if ext in ("mp3",) else "webm"
        messages = []
        if original_text:
            messages.append({"role": "system", "content": [{"type": "text", "text": f"ASR context: {original_text}"}]})
        messages.append({"role": "user", "content": [{"type": "input_audio", "input_audio": {"data": f"data:audio/{fmt};base64,{b64}", "format": fmt}}]})
        payload = {"model": "qwen3-asr-flash", "messages": messages, "stream": False, "asr_options": {"enable_itn": False}}
        if converted:
            try: os.unlink(converted)
            except: pass
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(url, headers=headers, json=payload)
        if resp.status_code == 200:
            rj = resp.json()
            return rj.get("choices", [{}])[0].get("message", {}).get("content", "").strip()
        logger.warning(f"Qwen ASR failed: {resp.status_code} {resp.text[:200]}")

    elif provider == "groq" and api_key:
        url = "https://api.groq.com/openai/v1/audio/transcriptions"
        headers = {"Authorization": f"Bearer {api_key}"}
        mime = "audio/wav" if converted else "audio/webm"
        with open(use_path, "rb") as f:
            files = {"file": (os.path.basename(use_path), f, mime)}
            data = {"model": "whisper-large-v3", "language": "en", "temperature": 0.0}
            if original_text:
                data["prompt"] = original_text
            async with httpx.AsyncClient(timeout=60) as client:
                resp = await client.post(url, headers=headers, files=files, data=data)
        if converted:
            try: os.unlink(converted)
            except: pass
        if resp.status_code == 200:
            rj = resp.json()
            return rj.get("text", "").strip()
        logger.warning(f"Groq ASR failed: {resp.status_code} {resp.text[:200]}")

    try:
        from asr_service import _call_local_whisper
        segments = await _call_local_whisper(use_path, "small")
        if converted:
            try: os.unlink(converted)
            except: pass
        return " ".join(s.get("text", "") for s in segments).strip()
    except Exception as e:
        logger.warning(f"Local whisper failed: {e}")

    if converted:
        try: os.unlink(converted)
        except: pass
    return ""


def _convert_for_whisper(audio_path: str) -> str | None:
    from asr_service import FFMPEG_CMD
    if not FFMPEG_CMD:
        return None
    out = audio_path + "_16k.wav"
    cmd = [
        FFMPEG_CMD, '-i', audio_path,
        '-ar', '16000',
        '-ac', '1',
        '-y',
        out
    ]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if r.returncode == 0 and os.path.exists(out):
            return out
    except Exception as e:
        logger.warning(f"ffmpeg convert failed: {e}")
    return None


async def _ai_eval(original_text: str, recognized_text: str, user: models.User) -> dict:
    if not recognized_text.strip():
        words = original_text.split()
        diff = [{"word": w, "status": "missing"} for w in words]
        return {"score": 0, "recognized": "", "diff": diff, "overall_tip": "未检测到语音，请重试"}

    from config import settings
    from ai_providers import get_provider

    provider_name = user.ai_provider or settings.AI_PROVIDER
    api_key = user.ai_api_key or settings.AI_API_KEY
    model = user.ai_model or settings.AI_MODEL

    if provider_name == "deepseek" and "reasoner" in model.lower():
        model = "deepseek-chat"

    if not api_key:
        return {"score": 0, "recognized": recognized_text, "diff": [], "overall_tip": "AI未配置，无法评分"}

    provider = get_provider(provider_name, api_key, model)

    prompt = f"""你是英语发音评测老师。对比原句和学生说的句子，给出评分和发音指导。

原句：{original_text}
学生说的：{recognized_text}

请严格返回JSON（不要markdown代码块）：
{{
  "score": 85,
  "recognized": "学生说的文本（修正后）",
  "diff": [
    {{"word": "How", "status": "correct"}},
    {{"word": "are", "status": "missing", "tip": "发音/ɑː/，类似中文'啊'的长音"}},
    {{"word": "doing", "status": "wrong", "said": "do", "tip": "发音/ˈduːɪŋ/，'度-印'，注意/ɪŋ/尾音别漏"}}
  ],
  "liaisons": [
    {{"words": "how are", "tip": "连读/haʊwɑː/，'豪-哇'，两词连在一起读"}},
    {{"words": "doing today", "tip": "连读/duːɪŋtəˈdeɪ/，'度印-特-呆'，doing尾音直连today"}}
  ],
  "overall_tip": "总体建议"
}}

规则：
- score: 0-100，根据匹配度评分
- diff: 逐词对比原句，status为correct/wrong/missing/extra
- correct: 读对了
- wrong: 学生读错了，said填学生实际读的词，tip填发音纠正（音标+中文谐音）
- missing: 学生漏读了，tip填该词发音要点（音标+中文谐音）
- extra: 学生多读了
- liaisons: 原句中存在连读的相邻词，words填连读的词组，tip填连读发音指导（音标+中文谐音）。没有连读则返回空数组
- tip格式要求：必须包含国际音标和中文谐音，如"发音/ˈhæpi/，类似'嗨皮'"，让中国学生能直观理解
- 如果学生说的完全为空，score=0，所有词标missing"""

    messages = [
        {"role": "system", "content": "你是英语发音评测老师，只返回JSON，不要任何其他文字。"},
        {"role": "user", "content": prompt}
    ]

    try:
        content = await provider.chat(messages, temperature=0.3)
        content = content.strip()
        if content.startswith("```"):
            content = content.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
        result = json.loads(content)
        return {
            "score": result.get("score", 0),
            "recognized": result.get("recognized", recognized_text),
            "diff": result.get("diff", []),
            "liaisons": result.get("liaisons", []),
            "overall_tip": result.get("overall_tip", "")
        }
    except (json.JSONDecodeError, Exception) as e:
        logger.error(f"AI eval parse failed: {e}, content: {content[:200] if 'content' in dir() else 'N/A'}")
        return {
            "score": 50,
            "recognized": recognized_text,
            "diff": [],
            "overall_tip": "评分解析失败，请重试"
        }
