import { ref } from 'vue'
import { ElMessage } from 'element-plus'

export function useTranslation({ segments, videoFile, setupStatus }) {
  const chineseSubtitles = ref([])
  const isTranslating = ref(false)
  const translationProgress = ref(0)

  // 批量翻译（NLLB-200 本地模型）
  async function translateBatch(batch) {
    const token = localStorage.getItem('token')
    const headers = { 'Content-Type': 'application/json' }
    if (token) headers['Authorization'] = `Bearer ${token}`
    const res = await fetch('/api/ai/translate', {
      method: 'POST',
      headers,
      body: JSON.stringify({ texts: batch })
    })
    if (res.ok) {
      const r = await res.json()
      if (r.success && r.translations?.length > 0) {
        return r.translations
      }
    }
    return null
  }

  const LS_PREFIX_CHINESE = 'ep_zh_'

  async function translateSubtitles(force = false) {
    if (segments.value.length === 0) { ElMessage.warning('请先加载英文字幕'); return }
    const hasValid = chineseSubtitles.value.length > 0
      && chineseSubtitles.value.some(s => s.text && s.text !== '[翻译失败]')
    if (!force && hasValid) { ElMessage.info('中文字幕已存在'); return }

    const videoKey = videoFile.value
      ? videoFile.value.name + '_' + videoFile.value.size + '_' + (videoFile.value.lastModified || 0)
      : 'default'
    const cacheKey = LS_PREFIX_CHINESE + videoKey
    const cached = localStorage.getItem(cacheKey)
    if (!force && cached) {
      try {
        const d = JSON.parse(cached)
        if (d.length > 0 && d.some(s => s.text && !s.text.includes('[翻译失败]'))) {
          chineseSubtitles.value = d
          setupStatus.value = '已从缓存恢复翻译。'
          return
        }
      } catch { /* ignore corrupt cache */ }
    }
    if (force) {
      chineseSubtitles.value = []
      if (videoFile.value) localStorage.removeItem(cacheKey)
    }

    isTranslating.value = true
    translationProgress.value = 0

    try {
      const texts = segments.value.map(s => s.text)
      const isChinese = (t) => /[一-鿿]/.test(t)
      const enIndices = []
      const enTexts = []
      texts.forEach((t, i) => {
        if (!isChinese(t)) { enIndices.push(i); enTexts.push(t) }
      })
      const translatedMap = {}

      if (enTexts.length > 0) {
        const BATCH_SIZE = 8
        const CONCURRENCY = 3
        const batches = []
        for (let i = 0; i < enTexts.length; i += BATCH_SIZE) {
          batches.push({
            texts: enTexts.slice(i, i + BATCH_SIZE),
            indices: enIndices.slice(i, i + BATCH_SIZE)
          })
        }

        const runBatch = async ({ texts, indices }) => {
          const results = await translateBatch(texts)
          indices.forEach((idx, j) => {
            translatedMap[idx] = results?.[j] || texts[j] || '[翻译失败]'
          })
        }

        for (let i = 0; i < batches.length; i += CONCURRENCY) {
          const chunk = batches.slice(i, i + CONCURRENCY)
          const progress = Math.round((i / batches.length) * 100)
          translationProgress.value = progress
          setupStatus.value = `NLLB-200 翻译中... ${progress}%`
          await Promise.all(chunk.map(runBatch))
        }
      }

      const all = texts.map((t, i) => isChinese(t) ? t : (translatedMap[i] || t))
      chineseSubtitles.value = all.map((text, i) => ({
        text,
        start: segments.value[i]?.start || 0,
        end: segments.value[i]?.end || 0
      }))

      if (videoFile.value) {
        const vk = videoFile.value.name + '_' + videoFile.value.size + '_' + (videoFile.value.lastModified || 0)
        localStorage.setItem(LS_PREFIX_CHINESE + vk, JSON.stringify(chineseSubtitles.value))
        cleanupOldCache()
      }

      const ok = all.filter(t => t !== '[翻译失败]').length
      const failedCount = texts.length - ok
      setupStatus.value = `NLLB-200 翻译完成. ${ok}/${texts.length} 条`
      if (failedCount > 0) {
        ElMessage.warning(`翻译完成！${ok}/${texts.length} 条，${failedCount} 条失败`)
      } else {
        ElMessage.success(`翻译完成！${ok}/${texts.length} 条`)
      }
    } catch (err) {
      ElMessage.error('翻译失败：' + (err.message || '未知错误'))
      setupStatus.value = 'Translation failed.'
    } finally {
      isTranslating.value = false
      translationProgress.value = 100
    }
  }

  function clearTranslation() {
    chineseSubtitles.value = []
    if (videoFile.value) {
      const vk = videoFile.value.name + '_' + videoFile.value.size + '_' + (videoFile.value.lastModified || 0)
      localStorage.removeItem(LS_PREFIX_CHINESE + vk)
    }
  }

  function cleanupOldCache() {
    try {
      const keys = Object.keys(localStorage).filter(k => k.startsWith(LS_PREFIX_CHINESE))
      if (keys.length > 20) {
        keys.sort()
        const toRemove = keys.slice(0, keys.length - 20)
        toRemove.forEach(k => localStorage.removeItem(k))
      }
    } catch { /* ignore */ }
  }

  return {
    chineseSubtitles, isTranslating, translationProgress,
    translateSubtitles, clearTranslation, cleanupOldCache
  }
}
