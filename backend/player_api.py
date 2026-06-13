"""
本地英语播放器公开 API（无需登录）
路径前缀：/api/player/
"""
import sqlite3
import os
import re
import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/player", tags=["本地英语播放器"])

# ========== ECDICT 数据库 ==========
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ecdict.db")


def _get_ecdict() -> sqlite3.Connection:
    """复用全局 ECDICT 连接"""
    from word_api import get_ecdict
    return get_ecdict()


EXCHANGE_LABELS = {
    "p": "过去式", "d": "过去分词", "i": "现在分词",
    "3": "第三人称单数", "s": "名词复数", "r": "比较级",
    "t": "最高级", "0": "原形", "1": "词类", "2": "词类2",
}

def _build_grammar(pos: str, exchange: str) -> str:
    lines = []
    if pos:
        lines.append(f"词性: {pos}")
    if exchange:
        variants = []
        for part in exchange.split("/"):
            colon_idx = part.find(":")
            if colon_idx > 0:
                key = part[:colon_idx]
                val = part[colon_idx + 1:]
                if val and re.match(r'^[a-z]+(-[a-z]+)*$', val, re.IGNORECASE):
                    label = EXCHANGE_LABELS.get(key, key)
                    variants.append(f"{label}: {val}")
        if variants:
            lines.append("变形: " + "、".join(variants))
    return "\n".join(lines)


# ========== API 端点 ==========

@router.get("/word/{word}")
async def lookup_word(word: str):
    """查词（本地 ECDICT，无需登录）"""
    word = word.strip().lower()
    if not word or len(word) > 100:
        raise HTTPException(status_code=400, detail="无效单词")

    try:
        conn = _get_ecdict()
        row = conn.execute(
            "SELECT word, phonetic, definition, translation, pos, "
            "bnc, frq, exchange, detail, audio "
            "FROM words WHERE word = ? COLLATE NOCASE LIMIT 1",
            (word,)
        ).fetchone()
        if row:
            d = dict(row)
            return {
                "word": d["word"],
                "phonetic": d.get("phonetic") or "",
                "definition": (d.get("definition") or "")[:2000],
                "translation": (d.get("translation") or "")[:2000],
                "pos": d.get("pos") or "",
                "bnc": d.get("bnc") or 0,
                "frq": d.get("frq") or 0,
                "exchange": d.get("exchange") or "",
                "detail": (d.get("detail") or "")[:500],
                "audio": d.get("audio") or "",
                "grammar": _build_grammar(d.get("pos", ""), d.get("exchange", "")),
            }
    except Exception as e:
        logger.error(f"查词失败: {e}")

    raise HTTPException(status_code=404, detail=f"未找到单词: {word}")


class TranslateRequest(BaseModel):
    text: str


@router.post("/translate")
async def translate_text(req: TranslateRequest):
    """翻译句子（本地 NLLB-200 模型，无需登录）"""
    if not req.text or not req.text.strip():
        return {"translation": ""}
    try:
        from opus_translation import opus_translation_service
        result = opus_translation_service.translate_pipeline(req.text.strip())
        return {"translation": result}
    except Exception as e:
        logger.warning(f"翻译失败: {e}")
        return {"translation": req.text.strip()}
