"""
英语单词查询 API 模块
路径前缀：/api/word/
功能：本地 ECDICT 词库查词 + 腾讯云语音转字幕
"""
import sqlite3
import os
import re
import logging
from typing import Optional, List

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
import httpx

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/word", tags=["英语学习"])

# ========== ECDICT 数据库初始化 ==========
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ecdict.db")
_ecdict_conn: Optional[sqlite3.Connection] = None


def get_ecdict() -> sqlite3.Connection:
    """获取 ECDICT 数据库连接（懒加载，线程安全）"""
    global _ecdict_conn
    if _ecdict_conn is None:
        if not os.path.exists(DB_PATH):
            raise RuntimeError(f"ECDICT 数据库不存在: {DB_PATH}")
        _ecdict_conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        _ecdict_conn.execute("PRAGMA cache_size = -64000")
        _ecdict_conn.row_factory = sqlite3.Row
        logger.info(f"ECDICT 数据库已加载: {DB_PATH}")
    return _ecdict_conn


# ========== Pydantic 模型 ==========

class WordResponse(BaseModel):
    word: str
    phonetic: str = ""
    definition: str = ""
    translation: str = ""
    pos: str = ""
    collins: int = 0
    oxford: int = 0
    tag: str = ""
    bnc: Optional[int] = 0
    frq: Optional[int] = 0
    exchange: str = ""
    detail: str = ""
    audio: str = ""
    example: str = ""
    examples: str = ""
    grammar: str = ""
    source: str = "ecdict"


INAPPROPRIATE_WORDS = [
    "fuck", "shit", "damn", "ass", "bitch", "bastard", "crap", "dick",
    "piss", "slut", "whore", "cock", "pussy", "nigger", "nigga", "retard",
    "kill", "murder", "rape", "suicide", "drug", "cocaine", "heroin",
    "porn", "nude", "naked", "sex", "sexual", "orgasm", "erotic",
    "prostitute", "masturbat", "orgasm", "fetish", "hentai",
    "idiot", "moron", "stupid", "dumb", "loser", "trash",
    "racist", "racism", "bigot", "hate", "nazi",
    "drunk", "alcohol", "beer", "wine", "vodka", "whisky", "liquor",
    "smoke", "cigarette", "tobacco", "cigar",
    "gamble", "casino", "betting",
    "violence", "violent", "abuse", "abused", "torture", "weapon",
    "gun", "bomb", "terror", "terrorist",
]


def is_appropriate_sentence(text: str) -> bool:
    lower = text.lower()
    return not any(w in lower for w in INAPPROPRIATE_WORDS)


def filter_examples(examples_str: str, max_count: int = 5) -> str:
    if not examples_str:
        return ""
    pairs = examples_str.split("\n\n")
    filtered = []
    for pair in pairs:
        if is_appropriate_sentence(pair):
            filtered.append(pair)
        if len(filtered) >= max_count:
            break
    return "\n\n".join(filtered)


EXCHANGE_LABELS = {
    "p": "过去式", "d": "过去分词", "i": "现在分词",
    "3": "第三人称单数", "s": "名词复数", "r": "比较级",
    "t": "最高级", "0": "原形", "1": "词类", "2": "词类2",
}

TAG_LABELS = {
    "zk": "中考", "gk": "高考", "cet4": "四级", "cet6": "六级",
    "ielts": "雅思", "toefl": "托福", "gre": "GRE",
}


def build_grammar_info(pos: str, exchange: str, tag: str) -> str:
    lines = []
    if pos:
        lines.append(f"词性: {pos}")
    if tag:
        tag_parts = tag.strip().split()
        labels = []
        for t in tag_parts:
            labels.append(TAG_LABELS.get(t, t))
        lines.append(f"考试等级: {'、'.join(labels)}")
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
            lines.append("词形变化: " + "、".join(variants))
    return "\n".join(lines)


# ========== 核心查词函数 ==========

def lookup_word_db(word: str) -> Optional[dict]:
    """本地 ECDICT 数据库查词（毫秒级）"""
    try:
        conn = get_ecdict()
        row = conn.execute(
            "SELECT word, phonetic, definition, translation, pos, bnc, frq, exchange, detail, audio "
            "FROM words WHERE word = ? COLLATE NOCASE LIMIT 1",
            (word.strip().lower(),)
        ).fetchone()
        if row:
            d = dict(row)
            d.setdefault("bnc", 0)
            d.setdefault("frq", 0)
            if d.get("bnc") is None:
                d["bnc"] = 0
            if d.get("frq") is None:
                d["frq"] = 0
            return d
    except Exception as e:
        logger.error(f"ECDICT 查询失败: {e}")
    return None


async def lookup_word_online(word: str) -> Optional[dict]:
    """免费 dictionaryapi.dev 在线查词（兜底）"""
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(
                f"https://api.dictionaryapi.dev/api/v2/entries/en/{word.strip()}"
            )
            if resp.status_code == 200:
                data = resp.json()
                if data and len(data) > 0:
                    entry = data[0]
                    phonetic = entry.get("phonetic", "")
                    if not phonetic and entry.get("phonetics"):
                        for p in entry["phonetics"]:
                            if p.get("text"):
                                phonetic = p["text"]
                                break
                    meanings = entry.get("meanings", [])
                    definitions = ""
                    pos_list = []
                    examples = []
                    for m in meanings[:3]:
                        part = m.get("partOfSpeech", "")
                        pos_list.append(part)
                        for d in m.get("definitions", [])[:3]:
                            definitions += f"[{part}] {d.get('definition', '')}\n"
                            if d.get("example") and len(examples) < 5:
                                examples.append(d["example"])
                    audio_url = ""
                    if entry.get("phonetics"):
                        for p in entry["phonetics"]:
                            if p.get("audio"):
                                audio_url = p["audio"]
                                break
                    return {
                        "word": word,
                        "phonetic": phonetic,
                        "definition": definitions.strip(),
                        "translation": "",
                        "pos": ", ".join(pos_list),
                        "bnc": 0,
                        "frq": 0,
                        "exchange": "",
                        "audio": audio_url,
                        "source": "dictionaryapi",
                        "example": examples[0] if examples else "",
                        "examples": "\n".join(examples)
                    }
    except Exception as e:
        logger.warning(f"Online lookup failed: {e}")
    return None


async def lookup_examples_youdao(word: str) -> str:
    """从有道词典获取双语例句（国内可访问）"""
    try:
        async with httpx.AsyncClient(timeout=4.0) as client:
            resp = await client.get(
                "https://dict.youdao.com/jsonapi",
                params={"jsonversion": "2", "q": word.strip(), "le": "en"}
            )
            if resp.status_code == 200:
                data = resp.json()
                results = []
                blng = data.get("blng_sents_part", {})
                pairs = blng.get("sentence-pair", [])
                for p in pairs[:5]:
                    eng = p.get("sentence", "").strip()
                    chn = p.get("sentence-translation", "").strip()
                    if eng and chn:
                        results.append(f"{eng}\n{chn}")
                if results:
                    return "\n\n".join(results)
                collins_entries = data.get("collins", {}).get("collins_entries", [])
                for ce in collins_entries:
                    entries = ce.get("entries", {}).get("entry", [])
                    for entry in entries:
                        tran_entries = entry.get("tran_entry", [])
                        for te in tran_entries:
                            sents = te.get("exam_sents", {}).get("sent", [])
                            for s in sents[:3]:
                                eng = s.get("eng_sent", "").strip()
                                chn = s.get("chn_sent", "").strip()
                                if eng and chn:
                                    results.append(f"{eng}\n{chn}")
                    if results:
                        return "\n\n".join(results[:5])
    except Exception as e:
        logger.warning(f"Youdao example lookup failed: {e}")
    return ""


# ========== 腾讯云 ASR 类 ==========

class TencentASR:
    def __init__(self):
        self.secret_id = ""
        self.secret_key = ""
        self.app_id = ""

    def configure(self, secret_id: str, secret_key: str, app_id: str = ""):
        self.secret_id = secret_id
        self.secret_key = secret_key
        self.app_id = app_id
        logger.info(f"腾讯云 ASR 已配置 (AppId: {app_id or '未设置'})")

    def is_configured(self) -> bool:
        return bool(self.secret_id and self.secret_key)


tencent_asr = TencentASR()


# ========== API 端点 ==========
# ⚠️ 重要路由顺序规则（FastAPI 按声明顺序匹配）：
# 1. 所有静态路径（含斜杠的）必须放在 /{word} 之前
# 2. /{word} 本身必须放在最后
# 3. /{word}/simple 在 /{word} 之前

# ----- 腾讯云 ASR 相关 -----
@router.get("/asr/status")
async def asr_status():
    """检查腾讯云 ASR 配置状态"""
    return {"configured": tencent_asr.is_configured()}


@router.post("/asr/configure")
async def configure_asr(secret_id: str = Query(...), secret_key: str = Query(...), app_id: str = Query("")):
    """配置腾讯云密钥"""
    tencent_asr.configure(secret_id, secret_key, app_id)
    return {"status": "ok", "message": "腾讯云 ASR 已配置"}


@router.post("/asr/transcribe")
async def transcribe_audio(
    audio_url: str = Query(...),
    language: str = Query("zh-CN")
):
    """语音转字幕（调用腾讯云 ASR）"""
    if not tencent_asr.is_configured():
        raise HTTPException(status_code=400, detail="腾讯云 ASR 未配置，请先 POST /api/word/asr/configure")
    return {
        "status": "todo",
        "message": "腾讯云 ASR 对接开发中，需提供音频文件路径",
        "audio_url": audio_url,
        "language": language
    }


# ----- 词库管理与工具 -----
@router.get("/stats")
async def word_stats():
    """词库统计"""
    try:
        conn = get_ecdict()
        total = conn.execute("SELECT COUNT(*) FROM words").fetchone()[0]
        with_frq = conn.execute("SELECT COUNT(*) FROM words WHERE frq > 0").fetchone()[0]
        sample = conn.execute(
            "SELECT word, phonetic, translation, frq FROM words WHERE frq > 0 ORDER BY frq LIMIT 5"
        ).fetchall()
        return {
            "total": total,
            "with_frequency": with_frq,
            "db_path": DB_PATH,
            "db_size_mb": round(os.path.getsize(DB_PATH) / 1024 / 1024, 1),
            "top_words": [dict(r) for r in sample]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/health")
async def health_check():
    """健康检查"""
    try:
        conn = get_ecdict()
        conn.execute("SELECT 1").fetchone()
        return {"status": "healthy", "db": "connected"}
    except Exception as e:
        return {"status": "unhealthy", "error": str(e)}


@router.get("/random/from-frq")
async def random_word(min_frq: int = Query(0), max_frq: int = Query(5000)):
    """随机返回一个常用词"""
    conn = get_ecdict()
    row = conn.execute(
        "SELECT word, phonetic, translation, frq FROM words "
        "WHERE frq BETWEEN ? AND ? ORDER BY RANDOM() LIMIT 1",
        (min_frq, max_frq)
    ).fetchone()
    if row:
        return dict(row)
    raise HTTPException(status_code=404, detail="未找到")


@router.post("/batch")
async def lookup_batch(words: List[str], online: bool = Query(False)):
    """批量查词（最多50个）"""
    if len(words) > 50:
        raise HTTPException(status_code=400, detail="最多50个单词")
    results = []
    for w in words:
        w = w.strip().lower()
        if not w:
            continue
        r = lookup_word_db(w)
        if r:
            results.append(WordResponse(**r, source="ecdict"))
        elif online:
            online_r = await lookup_word_online(w)
            if online_r:
                results.append(WordResponse(**online_r))
    return {"results": results, "total": len(results)}


# ----- 单词查询（/{word} 必须放最后）-----
@router.get("/{word}/simple")
async def lookup_word_simple(word: str):
    """简化版查词（适合字幕点击弹窗）"""
    word = word.strip().lower()
    result = lookup_word_db(word)
    if result:
        trans = result.get("translation", "")
        first_line = trans.split("\n")[0] if trans else ""
        return {
            "word": result["word"],
            "phonetic": result.get("phonetic", ""),
            "translation": first_line,
            "frq": result.get("frq", 0),
            "audio": result.get("audio", ""),
        }
    result = await lookup_word_online(word)
    if result:
        return {
            "word": result["word"],
            "phonetic": result.get("phonetic", ""),
            "translation": result.get("definition", "")[:100],
            "frq": 0,
            "audio": "",
        }
    raise HTTPException(status_code=404, detail=f"未找到: {word}")


@router.get("/{word}", response_model=WordResponse)
async def lookup_word(word: str, online: bool = Query(True)):
    """
    查单词（完整版）
    - 优先本地 ECDICT：毫秒级，含英汉翻译
    - 在线补充例句和音频（并行请求，超时快速返回）
    """
    word = word.strip().lower()
    if not word or len(word) > 100:
        raise HTTPException(status_code=400, detail="无效单词")
    result = lookup_word_db(word)
    if result:
        if result.get("definition") and len(result["definition"]) > 2000:
            result["definition"] = result["definition"][:2000] + "..."
        if result.get("translation") and len(result["translation"]) > 2000:
            result["translation"] = result["translation"][:2000] + "..."
        if result.get("detail") and len(result["detail"]) > 2000:
            result["detail"] = result["detail"][:2000] + "..."
        result["example"] = ""
        result["examples"] = ""
        result["grammar"] = build_grammar_info(
            result.get("pos", ""), result.get("exchange", ""), result.get("tag", "")
        )
        result["source"] = "ecdict"
        if online:
            import asyncio
            online_task = asyncio.create_task(lookup_word_online(word))
            youdao_task = asyncio.create_task(lookup_examples_youdao(word))
            done, pending = await asyncio.wait(
                [online_task, youdao_task],
                timeout=4.0,
                return_when=asyncio.ALL_COMPLETED
            )
            for task in pending:
                task.cancel()
            try:
                online_result = online_task.result() if online_task in done else None
            except Exception:
                online_result = None
            try:
                youdao_examples = youdao_task.result() if youdao_task in done else ""
            except Exception:
                youdao_examples = ""
            if online_result:
                if online_result.get("example"):
                    result["example"] = online_result["example"]
                if online_result.get("examples"):
                    result["examples"] = online_result["examples"]
                if online_result.get("definition") and not result.get("definition"):
                    result["definition"] = online_result["definition"]
                if online_result.get("audio"):
                    result["audio"] = online_result["audio"]
            if youdao_examples:
                if not result.get("example"):
                    first_line = youdao_examples.split("\n")[0] if youdao_examples else ""
                    result["example"] = first_line
                if result.get("examples"):
                    result["examples"] = result["examples"] + "\n" + youdao_examples
                else:
                    result["examples"] = youdao_examples
        result["examples"] = filter_examples(result.get("examples", ""))
        if result["examples"] and not result.get("example"):
            result["example"] = result["examples"].split("\n")[0]
        return WordResponse(**result)
    result = await lookup_word_online(word)
    if result:
        return WordResponse(**result)
    raise HTTPException(status_code=404, detail=f"未找到单词: {word}")


class SentenceTranslateRequest(BaseModel):
    sentence: str


@router.post("/translate-sentence")
async def translate_sentence_local(req: SentenceTranslateRequest):
    from opus_translation import opus_translation_service
    try:
        result = opus_translation_service.translate_pipeline(req.sentence)
        return {"translation": result, "source": "nllb200"}
    except Exception as e:
        logger.warning(f"本地翻译失败: {e}")
        return {"translation": req.sentence, "source": "fallback"}
