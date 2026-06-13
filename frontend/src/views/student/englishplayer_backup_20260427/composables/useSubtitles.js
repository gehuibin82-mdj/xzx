/**
 * 字幕加载、解析、SRT 处理
 */
import { ref } from 'vue'

export function useSubtitles() {
  const segments = ref([])

  function parseSubtitle(text) {
    const segs = []
    const blocks = text.replace(/\r\n/g, '\n').split(/\n\n+/)

    for (const block of blocks) {
      const lines = block.trim().split('\n')
      let timeLineIndex = 0
      for (let i = 0; i < lines.length; i++) {
        if (lines[i].includes('-->')) { timeLineIndex = i; break }
      }

      const timeLine = lines[timeLineIndex]
      if (!timeLine || !timeLine.includes('-->')) continue

      const times = timeLine.split('-->').map(t => t.trim())
      const start = parseTime(times[0])
      const end = parseTime(times[1])
      const textLines = lines.slice(timeLineIndex + 1)
      const txt = textLines.join(' ').replace(/<[^>]+>/g, '').trim()

      if (txt) segs.push({ start, end, text: txt })
    }
    return segs
  }

  function parseTime(timeStr) {
    const match = timeStr.match(/(\d+):(\d{2}):(\d{2})[,.](\d{3})/)
    if (match) {
      return parseInt(match[1]) * 3600 + parseInt(match[2]) * 60 + parseInt(match[3]) + parseInt(match[4]) / 1000
    }
    const match2 = timeStr.match(/(\d+):(\d{2})[,.](\d{3})/)
    if (match2) {
      return parseInt(match2[1]) * 60 + parseInt(match2[2]) + parseInt(match2[3]) / 1000
    }
    return 0
  }

  /** 从文件加载字幕 */
  async function loadSubtitleFile(file) {
    const text = await file.text()
    segments.value = parseSubtitle(text)
    return segments.value.length
  }

  /** 从 JSON（ASR缓存）加载字幕 */
  function loadSubtitleJson(jsonData, chineseSubtitles = null) {
    if (jsonData && jsonData.segments) {
      segments.value = jsonData.segments
      return segments.value.length
    }
    if (Array.isArray(jsonData)) {
      segments.value = jsonData
      return segments.value.length
    }
    return 0
  }

  /** 生成 SRT 格式文本 */
  function generateSRT(segs) {
    const data = segs || segments.value
    return data.map((seg, i) => {
      const start = formatSRTTime(seg.start)
      const end = formatSRTTime(seg.end)
      return `${i + 1}\n${start} --> ${end}\n${seg.text}\n`
    }).join('\n')
  }

  function formatSRTTime(s) {
    const h = Math.floor(s / 3600)
    const m = Math.floor((s % 3600) / 60)
    const sec = Math.floor(s % 60)
    const ms = Math.floor((s % 1) * 1000)
    return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:${String(sec).padStart(2, '0')},${String(ms).padStart(3, '0')}`
  }

  function findSegmentAt(time) {
    for (let i = 0; i < segments.value.length; i++) {
      const seg = segments.value[i]
      if (time >= seg.start && time < seg.end) {
        return i
      }
    }
    return -1
  }

  function clear() {
    segments.value = []
  }

  return {
    segments,
    parseSubtitle,
    loadSubtitleFile,
    loadSubtitleJson,
    generateSRT,
    formatSRTTime,
    findSegmentAt,
    clear
  }
}
