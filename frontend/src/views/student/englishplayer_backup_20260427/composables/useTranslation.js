import { ref } from 'vue'
import { ElMessage } from 'element-plus'

export function useTranslation({ segments, videoFile, setupStatus }) {
  const chineseSubtitles = ref([])
  const isTranslating = ref(false)
  const translationProgress = ref(0)

  async function translateSubtitles(force = false) {
    if (segments.value.length === 0) { ElMessage.warning('请先加载英文字幕'); return }
    const hasValid = chineseSubtitles.value.length > 0 && chineseSubtitles.value.some(s => s.text && !s.text.includes('[翻译失败]'))
    if (!force && hasValid) { ElMessage.info('中文字幕已存在'); return }
    const videoHash = videoFile.value ? videoFile.value.name + '_' + videoFile.value.size : 'default'
    const cached = localStorage.getItem('chineseSubtitles_' + videoHash)
    if (!force && cached) {
      try {
        const d = JSON.parse(cached)
        if (d.length > 0 && d.some(s => s.text && !s.text.includes('[翻译失败]'))) { chineseSubtitles.value = d; setupStatus.value = 'Translation loaded from cache.'; return }
      } catch {}
    }
    if (force) { chineseSubtitles.value = []; if (videoFile.value) localStorage.removeItem('chineseSubtitles_' + videoFile.value.name + '_' + videoFile.value.size) }
    isTranslating.value = true
    translationProgress.value = 0
    try {
      const texts = segments.value.map(s => s.text)
      const isChinese = (t) => /[\u4e00-\u9fff]/.test(t)
      const enIndices = []; const enTexts = []
      texts.forEach((t, i) => {
        if (isChinese(t)) { } else { enIndices.push(i); enTexts.push(t) }
      })
      const translatedMap = {}
      const batchSize = 10
      if (enTexts.length > 0) {
        const totalBatches = Math.ceil(enTexts.length / batchSize)
        for (let i = 0; i < totalBatches; i++) {
          const progress = Math.round((i / totalBatches) * 100)
          translationProgress.value = progress
          setupStatus.value = `Translating... ${progress}%`
          const batch = enTexts.slice(i * batchSize, (i + 1) * batchSize)
          const batchIndices = enIndices.slice(i * batchSize, (i + 1) * batchSize)
          try {
            const token = localStorage.getItem('token'); const headers = { 'Content-Type': 'application/json' }
            if (token) headers['Authorization'] = `Bearer ${token}`
            const res = await fetch('/api/ai/translate', { method: 'POST', headers, body: JSON.stringify({ texts: batch }) })
            if (res.ok) { const r = await res.json(); if (r.success && r.translations?.length > 0) batchIndices.forEach((idx, j) => { translatedMap[idx] = r.translations[j] || batch[j] }); else batchIndices.forEach((idx, j) => { translatedMap[idx] = batch[j] }) }
            else batchIndices.forEach((idx, j) => { translatedMap[idx] = batch[j] })
          } catch { batchIndices.forEach((idx, j) => { translatedMap[idx] = batch[j] }) }
        }
      }
      const all = texts.map((t, i) => isChinese(t) ? t : (translatedMap[i] || t))
      chineseSubtitles.value = all.map((text, i) => ({ text, start: segments.value[i]?.start || 0, end: segments.value[i]?.end || 0 }))
      if (videoFile.value) localStorage.setItem('chineseSubtitles_' + videoFile.value.name + '_' + videoFile.value.size, JSON.stringify(chineseSubtitles.value))
      const ok = all.filter(t => !t.includes('[翻译失败]')).length
      setupStatus.value = `Translation complete. ${ok}/${texts.length} sentences translated.`
      ElMessage.success(`翻译完成！${ok}/${texts.length} 条`)
    } catch (err) { ElMessage.error('翻译失败：' + (err.message || '未知错误')); setupStatus.value = 'Translation failed.' }
    finally { isTranslating.value = false; translationProgress.value = 100 }
  }

  function clearTranslation() {
    chineseSubtitles.value = []
    if (videoFile.value) localStorage.removeItem('chineseSubtitles_' + videoFile.value.name + '_' + videoFile.value.size)
  }

  return { chineseSubtitles, isTranslating, translationProgress, translateSubtitles, clearTranslation }
}
