/**
 * 查词逻辑 — 调用后端 ECDICT 词库 + 生词本联动
 */
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import { queryWord, addToWordBook, checkInWordBook } from '@/api/index.js'

export function useWordLookup() {
  const wordPopupVisible = ref(false)
  const currentWord = ref('')
  const wordPhonetic = ref('')
  const wordMeaningEn = ref('')
  const wordMeaningCn = ref('')
  const wordContext = ref('')
  const wordAudio = ref(null)
  const wordLoading = ref(false)
  const wordNotFound = ref(false)
  const wordInBook = ref(false)
  const wordPos = ref('')
  const wordExchange = ref('')
  const wordFrq = ref(0)
  const wordSource = ref('')
  const wordDetail = ref('')
  const wordExample = ref('')
  const wordExamples = ref('')
  const wordCollins = ref(0)
  const wordOxford = ref(0)
  const wordTag = ref('')
  const wordGrammar = ref('')

  async function lookupWord(word, context = '') {
    const clean = word.replace(/[^a-zA-Z'-]/g, '').toLowerCase()
    if (!clean || clean.length <= 1) return

    currentWord.value = clean
    wordPhonetic.value = ''
    wordMeaningEn.value = ''
    wordMeaningCn.value = ''
    wordContext.value = context
    wordAudio.value = null
    wordInBook.value = false
    wordPos.value = ''
    wordExchange.value = ''
    wordFrq.value = 0
    wordSource.value = ''
    wordDetail.value = ''
    wordExample.value = ''
    wordExamples.value = ''
    wordCollins.value = 0
    wordOxford.value = 0
    wordTag.value = ''
    wordGrammar.value = ''
    wordLoading.value = true
    wordNotFound.value = false
    wordPopupVisible.value = true

    try {
      const res = await queryWord(clean)
      const data = res?.data || res
      if (data) {
        wordPhonetic.value = data.phonetic || ''
        wordMeaningEn.value = data.definition || ''
        wordMeaningCn.value = data.translation || ''
        wordAudio.value = data.audio || null
        wordPos.value = data.pos || ''
        wordExchange.value = data.exchange || ''
        wordFrq.value = data.frq || data.bnc || 0
        wordSource.value = data.source || ''
        wordDetail.value = data.detail || ''
        wordExample.value = data.example || ''
        wordExamples.value = data.examples || ''
        wordCollins.value = data.collins || 0
        wordOxford.value = data.oxford || 0
        wordTag.value = data.tag || ''
        wordGrammar.value = data.grammar || ''
      }
      if (!wordMeaningEn.value && !wordMeaningCn.value) {
        wordNotFound.value = true
      }
    } catch {
      wordNotFound.value = true
    } finally {
      wordLoading.value = false
    }

    try {
      const checkRes = await checkInWordBook(clean)
      wordInBook.value = checkRes?.in_word_book || checkRes?.data?.in_word_book || false
    } catch { /* 静默 */ }
  }

  async function handleAddToWordBook() {
    if (wordInBook.value) {
      ElMessage.warning('该单词已在生词本中')
      return
    }
    try {
      const result = await addToWordBook({
        word: currentWord.value,
        phonetic: wordPhonetic.value,
        translation: wordMeaningCn.value || wordMeaningEn.value,
        context: wordContext.value
      })
      console.log('[生词本] 添加结果:', result)
      if (result?.success) {
        wordInBook.value = true
        ElMessage.success('已加入生词本')
      } else {
        ElMessage.error(result?.message || '加入失败，请重试')
      }
    } catch (e) {
      console.error('[生词本] 添加失败:', e)
      if (e?.response?.status === 401) {
        ElMessage.error('请先登录后再添加生词本')
      } else if (e?.response?.status >= 500) {
        ElMessage.error('服务器错误，请稍后重试')
      } else {
        ElMessage.error('加入生词本失败: ' + (e?.message || '未知错误'))
      }
    }
  }

  function playWordAudio() {
    if (!currentWord.value) return
    const youdaoUrl = `https://dict.youdao.com/dictvoice?audio=${encodeURIComponent(currentWord.value)}&type=2`
    const audio = new Audio(youdaoUrl)
    audio.play().catch(() => {
      if (wordAudio.value && /^https?:\/\//.test(wordAudio.value)) {
        const fallback = new Audio(wordAudio.value)
        fallback.play().catch(() => {
          _speakBrowserTTS()
        })
      } else {
        _speakBrowserTTS()
      }
    })
  }

  function _speakBrowserTTS() {
    if (!currentWord.value || !('speechSynthesis' in window)) return
    speechSynthesis.cancel()
    const utt = new SpeechSynthesisUtterance(currentWord.value)
    utt.lang = 'en-US'
    utt.rate = 0.9
    speechSynthesis.speak(utt)
  }

  function closeWordPopup() {
    wordPopupVisible.value = false
  }

  const EXCHANGE_LABELS = {
    p: '过去式',
    d: '过去分词',
    i: '现在分词',
    '3': '第三人称',
    s: '复数',
    r: '比较级',
    t: '最高级',
    '0': '原形',
    '1': '词类',
    '2': '词类2'
  }

  function parseExchange(exchangeStr) {
    if (!exchangeStr) return []
    const parts = exchangeStr.split('/').map(s => s.trim()).filter(Boolean)
    const variants = []
    for (const p of parts) {
      const colonIdx = p.indexOf(':')
      if (colonIdx > 0) {
        const key = p.substring(0, colonIdx)
        const val = p.substring(colonIdx + 1)
        if (val && /^[a-z]+(-[a-z]+)*$/i.test(val)) {
          const label = EXCHANGE_LABELS[key] || key
          variants.push({ label, word: val.toLowerCase() })
        }
      } else if (/^[a-z]+(-[a-z]+)*$/i.test(p)) {
        variants.push({ label: '', word: p.toLowerCase() })
      }
    }
    return variants
  }

  return {
    wordPopupVisible, currentWord, wordPhonetic,
    wordMeaningEn, wordMeaningCn, wordContext,
    wordAudio, wordLoading, wordNotFound, wordInBook,
    wordPos, wordExchange, wordFrq, wordSource, wordDetail, wordExample, wordExamples,
    wordCollins, wordOxford, wordTag, wordGrammar,
    lookupWord, handleAddToWordBook, playWordAudio, closeWordPopup, parseExchange
  }
}
