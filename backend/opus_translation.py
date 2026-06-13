"""
NLLB-200 翻译服务
使用 facebook/nllb-200-distilled-600M 模型实现英↔中双向翻译
单一模型支持 en→zh 和 zh→en，通过语言代码 (eng_Latn / zho_Hans) 切换方向
流水线: 清洗 → 标点恢复 → 翻译 → 后处理
"""
import logging
import os
import re
import threading

logger = logging.getLogger(__name__)


class OPUSMTTranslationService:
    _instance = None
    _instance_lock = threading.Lock()

    def __new__(cls):
        with cls._instance_lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._initialized = False
            return cls._instance

    # NLLB-200 语言代码
    SRC_LANG = {"en": "eng_Latn", "zh": "zho_Hans"}
    TGT_LANG = {"en": "eng_Latn", "zh": "zho_Hans"}

    def __init__(self):
        if self._initialized:
            return
        self.model_id = "facebook/nllb-200-distilled-600M"
        self.model_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "nllb-200-distilled-600M")
        self.tokenizer = None
        self.model = None
        self.punctuation_model = None
        self.translation_cache = {}
        self._load_error = None
        self._initialized = True
        self._model_loaded = False
        self._punctuation_loaded = False
        self._punctuation_loading = False

    def _ensure_model_loaded(self):
        if self._model_loaded:
            return self.model is not None and self.tokenizer is not None
        try:
            from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

            # 优先本地路径，不存在则从 HuggingFace Hub 下载
            if os.path.exists(self.model_dir):
                load_from = self.model_dir
                print(f"[NLLB-200] 从本地加载模型: {load_from}", flush=True)
            else:
                load_from = self.model_id
                print(f"[NLLB-200] 正在从 HuggingFace 下载模型: {load_from}", flush=True)
                print(f"[NLLB-200] 模型大小约 2.4GB，首次下载需等待...", flush=True)

            self.tokenizer = AutoTokenizer.from_pretrained(load_from, src_lang=self.SRC_LANG["en"])
            self.model = AutoModelForSeq2SeqLM.from_pretrained(load_from)
            self._model_loaded = True

            # 保存到本地供下次使用
            if load_from != self.model_dir and not os.path.exists(self.model_dir):
                print(f"[NLLB-200] 保存模型到本地: {self.model_dir}", flush=True)
                self.tokenizer.save_pretrained(self.model_dir)
                self.model.save_pretrained(self.model_dir)

            print("[NLLB-200] 翻译模型加载完成", flush=True)
            return True
        except Exception as e:
            self._load_error = f"NLLB-200 模型加载失败: {e}"
            print(f"[NLLB-200] {self._load_error}", flush=True)
            self.tokenizer = None
            self.model = None
            self._model_loaded = True
            return False

    def _load_punctuation_model(self):
        if self._punctuation_loaded or self._punctuation_loading:
            return
        self._punctuation_loading = True
        try:
            print("[OPUS-MT] 正在加载标点恢复模型...", flush=True)
            from deepmultilingualpunctuation import PunctuationModel
            self.punctuation_model = PunctuationModel()
            print("[OPUS-MT] 标点恢复模型加载完成", flush=True)
        except Exception as e:
            print(f"[OPUS-MT] 标点恢复模型加载失败: {e}，将跳过标点恢复", flush=True)
            self.punctuation_model = None
        finally:
            self._punctuation_loaded = True
            self._punctuation_loading = False

    @property
    def is_ready(self):
        if not self._model_loaded:
            return False
        return self.model is not None and self.tokenizer is not None

    CONTRACTIONS = [
        (r"\bwhat['']s\b", "what is"),
        (r"\bwho['']s\b", "who is"),
        (r"\bwhere['']s\b", "where is"),
        (r"\bwhen['']s\b", "when is"),
        (r"\bhow['']s\b", "how is"),
        (r"\bthere['']s\b", "there is"),
        (r"\bhere['']s\b", "here is"),
        (r"\bthat['']s\b", "that is"),
        (r"\bit['']s\b", "it is"),
        (r"\bhe['']s\b", "he is"),
        (r"\bshe['']s\b", "she is"),
        (r"\blet['']s\b", "let us"),
        (r"\bi['']m\b", "I am"),
        (r"\bi['']ve\b", "I have"),
        (r"\bi['']ll\b", "I will"),
        (r"\bi['']d\b", "I would"),
        (r"\byou['']re\b", "you are"),
        (r"\byou['']ve\b", "you have"),
        (r"\byou['']ll\b", "you will"),
        (r"\byou['']d\b", "you would"),
        (r"\bwe['']re\b", "we are"),
        (r"\bwe['']ve\b", "we have"),
        (r"\bwe['']ll\b", "we will"),
        (r"\bwe['']d\b", "we would"),
        (r"\bthey['']re\b", "they are"),
        (r"\bthey['']ve\b", "they have"),
        (r"\bthey['']ll\b", "they will"),
        (r"\bthey['']d\b", "they would"),
        (r"\bhe['']ll\b", "he will"),
        (r"\bshe['']ll\b", "she will"),
        (r"\bit['']ll\b", "it will"),
        (r"\bhe['']d\b", "he would"),
        (r"\bshe['']d\b", "she would"),
        (r"\bit['']d\b", "it would"),
        (r"\bisn['']t\b", "is not"),
        (r"\baren['']t\b", "are not"),
        (r"\bwasn['']t\b", "was not"),
        (r"\bweren['']t\b", "were not"),
        (r"\bhasn['']t\b", "has not"),
        (r"\bhaven['']t\b", "have not"),
        (r"\bhadn['']t\b", "had not"),
        (r"\bdoesn['']t\b", "does not"),
        (r"\bdon['']t\b", "do not"),
        (r"\bdidn['']t\b", "did not"),
        (r"\bcan['']t\b", "cannot"),
        (r"\bcouldn['']t\b", "could not"),
        (r"\bwon['']t\b", "will not"),
        (r"\bwouldn['']t\b", "would not"),
        (r"\bshouldn['']t\b", "should not"),
        (r"\bmustn['']t\b", "must not"),
        (r"\bneedn['']t\b", "need not"),
        (r"\bshan['']t\b", "shall not"),
        (r"\bmightn['']t\b", "might not"),
        (r"\bain['']t\b", "am not"),
    ]

    def expand_contractions(self, text):
        if not text:
            return text
        for pattern, replacement in self.CONTRACTIONS:
            text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
        return text

    def clean_text(self, text):
        if not text:
            return text
        text = re.sub(r"\b(uh|um|ah|er|hmm)\b", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s+", " ", text)
        return text.strip()

    def fix_case(self, text):
        if not text:
            return text
        return text[0].upper() + text[1:] if len(text) > 1 else text.upper()

    def restore_punctuation(self, text):
        if not text:
            return text
        if not self._punctuation_loaded:
            self._load_punctuation_model()
        if not self.punctuation_model:
            return text
        try:
            return self.punctuation_model.restore_punctuation(text)
        except Exception:
            return text

    def smart_split(self, text, max_len=80):
        if not text:
            return []
        sentences = re.split(r'(?<=[.!?])\s+', text)
        result = []
        for s in sentences:
            s = s.strip()
            if not s:
                continue
            if len(s.split()) <= max_len:
                result.append(s)
            else:
                sub_sentences = re.split(r'(?<=,)\s+', s)
                current_chunk = ""
                for sub in sub_sentences:
                    if current_chunk and len((current_chunk + " " + sub).split()) > max_len:
                        result.append(current_chunk.strip())
                        current_chunk = sub
                    else:
                        current_chunk = (current_chunk + " " + sub).strip()
                if current_chunk.strip():
                    result.append(current_chunk.strip())
        return result if result else [text]

    def translate_sentence(self, text):
        """en → zh 翻译"""
        if not text:
            return text
        if not self._ensure_model_loaded():
            return text
        cache_key = text.strip().lower()
        if cache_key in self.translation_cache:
            return self.translation_cache[cache_key]
        try:
            self.tokenizer.src_lang = self.SRC_LANG["en"]
            inputs = self.tokenizer(text, return_tensors="pt", padding=True, max_length=512, truncation=True)
            tgt_token_id = self.tokenizer.convert_tokens_to_ids(self.TGT_LANG["zh"])
            translated = self.model.generate(
                **inputs,
                max_length=512,
                forced_bos_token_id=tgt_token_id,
            )
            result = self.tokenizer.decode(translated[0], skip_special_tokens=True)
            self.translation_cache[cache_key] = result
            return result
        except Exception as e:
            logger.error(f"翻译失败: {text}, 错误: {e}")
            return text

    def clean_translation(self, text):
        if not text:
            return text
        text = re.sub(r"[,，]{2,}", "，", text)
        text = re.sub(r"[.。]{2,}", "。", text)
        text = re.sub(r"[!！]{2,}", "！", text)
        text = re.sub(r"[?？]{2,}", "？", text)
        text = re.sub(r"([，。！？])\1+", r"\1", text)
        text = re.sub(r"^\s*[，,]\s*", "", text)
        text = re.sub(r"\s*[，,]\s*$", "", text)
        text = re.sub(r"\s+", "", text)
        if text and re.search(r'[\u4e00-\u9fff]', text):
            text = re.sub(r'\.$', '。', text)
            text = re.sub(r'!$', '！', text)
            text = re.sub(r'\?$', '？', text)
            text = re.sub(r',$', '，', text)
        text = text.strip()
        return text

    def _ensure_punctuation(self, translated, original):
        if not translated or not original:
            return translated
        if not re.search(r'[\u4e00-\u9fff]', translated):
            return translated
        last_char = translated[-1]
        if last_char in '。！？，、；：':
            return translated
        orig_stripped = original.rstrip()
        if not orig_stripped:
            return translated
        orig_last = orig_stripped[-1]
        punc_map = {
            '.': '。', '!': '！', '?': '？',
            ',': '，', ';': '；', ':': '：',
            '。': '。', '！': '！', '？': '？',
            '，': '，', '；': '；', '：': '：',
        }
        cn_punc = punc_map.get(orig_last)
        if cn_punc:
            translated += cn_punc
        else:
            translated += '。'
        return translated

    def translate_pipeline(self, text):
        if not text:
            return text
        if not self._ensure_model_loaded():
            print(f"[NLLB-200] 模型未就绪，无法翻译: {self._load_error}")
            return text

        text = self.clean_text(text)
        text = self.expand_contractions(text)
        text = self.fix_case(text)

        sentences = self.smart_split(text)
        if not sentences:
            return text

        results = []
        for sentence in sentences:
            translated = self.translate_sentence(sentence)
            translated = self.clean_translation(translated)
            translated = self._ensure_punctuation(translated, sentence)
            results.append(translated)

        if len(results) == 1:
            return results[0]
        final_parts = []
        for r in results:
            if final_parts and not final_parts[-1][-1:] in "。！？，、；：":
                final_parts[-1] += "。"
            final_parts.append(r)
        return "".join(final_parts)

    def translate_batch(self, texts):
        results = []
        for text in texts:
            results.append(self.translate_pipeline(text))
        return results

    def translate_zh_to_en(self, text):
        if not text:
            return text
        if not self._ensure_model_loaded():
            return text
        try:
            if len(text) > 200:
                parts = re.split(r'(?<=[。！？，；])', text)
                parts = [p.strip() for p in parts if p.strip()]
                if len(parts) > 1:
                    translated_parts = []
                    for part in parts:
                        if part:
                            translated_parts.append(self._zh_en_translate_single(part))
                    return " ".join(translated_parts)
            return self._zh_en_translate_single(text)
        except Exception as e:
            logger.error(f"zh→en翻译失败: {text}, 错误: {e}")
            return text

    def _zh_en_translate_single(self, text):
        if not text:
            return text
        try:
            self.tokenizer.src_lang = self.SRC_LANG["zh"]
            inputs = self.tokenizer(text, return_tensors="pt", padding=True, max_length=512, truncation=True)
            tgt_token_id = self.tokenizer.convert_tokens_to_ids(self.TGT_LANG["en"])
            translated = self.model.generate(
                **inputs,
                max_length=512,
                forced_bos_token_id=tgt_token_id,
            )
            result = self.tokenizer.decode(translated[0], skip_special_tokens=True)
            result = result.strip()
            result = re.sub(r'\s+', ' ', result)
            if result and not result[-1] in '.!?':
                for end in '.!?':
                    if text.endswith(end) or text.endswith({'.': '。', '!': '！', '?': '？'}.get(end, '')):
                        result += end
                        break
            return result
        except Exception as e:
            logger.error(f"zh→en单句翻译失败: {text}, 错误: {e}")
            return text

    def translate_zh_to_en_batch(self, texts):
        results = []
        for text in texts:
            results.append(self.translate_zh_to_en(text))
        return results


opus_translation_service = OPUSMTTranslationService()
