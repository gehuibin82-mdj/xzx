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

  /** 检测文本是否包含中文字符 */
  function hasChinese(text) {
    return /[一-鿿㐀-䶿]/.test(text)
  }

  /**
   * 解析中英双语 SRT：按时间轴配对，分离英文 segments 和中文 subtitles。
   * 返回 { enSegments, zhSubtitles } 或 null（非双语文件）。
   * toleranceMs: 同一时间轴的误差容忍（毫秒）
   */
  function parseBilingualSRT(text, toleranceMs = 200) {
    const allSegs = parseSubtitle(text)
    if (allSegs.length < 2) return null

    const hasEnSeg = allSegs.some(s => !hasChinese(s.text))
    const hasZhSeg = allSegs.some(s => hasChinese(s.text))
    if (!hasEnSeg || !hasZhSeg) return null

    const tolerance = toleranceMs / 1000
    // 按 start 时间分组
    const groups = []
    for (const seg of allSegs) {
      let found = false
      for (const group of groups) {
        if (Math.abs(group[0].start - seg.start) <= tolerance) {
          group.push(seg)
          found = true
          break
        }
      }
      if (!found) groups.push([seg])
    }

    // 检查是否为配对模式：大部分组应有恰好 2 条（一中一英）
    const pairedGroups = groups.filter(g => g.length === 2)
    const totalRate = pairedGroups.reduce((sum, g) => sum + g.length, 0) / allSegs.length
    if (pairedGroups.length < groups.length * 0.6 || totalRate < 0.5) {
      // 不是明确的双语字幕，返回 null 让调用方退回原逻辑
      return null
    }

    // 分离：每组取中文和非中文各一条
    const enSeqs = []
    const zhSeqs = []
    for (const group of groups) {
      let enSeg = null
      let zhSeg = null
      for (const seg of group) {
        if (hasChinese(seg.text)) {
          zhSeg = zhSeg || seg
        } else {
          enSeg = enSeg || seg
        }
      }
      // 时间取组内平均值
      const avgStart = group.reduce((s, g) => s + g.start, 0) / group.length
      const avgEnd = group.reduce((s, g) => s + g.end, 0) / group.length
      enSeqs.push({ text: enSeg ? enSeg.text : '', start: avgStart, end: avgEnd })
      zhSeqs.push({ text: zhSeg ? zhSeg.text : '', start: avgStart, end: avgEnd })
    }
    return { enSegments: enSeqs, zhSubtitles: zhSeqs }
  }

  /** 从文件加载字幕 */
  async function loadSubtitleFile(file) {
    const text = await file.text()
    segments.value = parseSubtitle(text)
    return segments.value.length
  }

  /** 从 JSON（ASR缓存）加载字幕，同步提取 chinese_text 到 chineseSubtitles */
  function loadSubtitleJson(jsonData, chineseSubtitles = null) {
    let segs = null
    if (jsonData && jsonData.segments) {
      segs = jsonData.segments
    } else if (Array.isArray(jsonData)) {
      segs = jsonData
    }
    if (!segs) return 0
    segments.value = segs
    // 从 segment.chinese_text 提取到 chineseSubtitles 数组（前端显示中文用）
    if (chineseSubtitles) {
      chineseSubtitles.value = segs.map(s => ({
        text: s.chinese_text || '',
        start: s.start || 0,
        end: s.end || 0
      }))
    }
    return segs.length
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
    // 在重叠区域（后端允许段尾有0.05s重叠），选 start 离 time 最近的段
    let bestIdx = -1
    let bestDist = Infinity
    for (let i = 0; i < segments.value.length; i++) {
      const seg = segments.value[i]
      if (time >= seg.start && time < seg.end) {
        const dist = Math.abs(time - seg.start)
        if (dist < bestDist) { bestDist = dist; bestIdx = i }
      }
    }
    if (bestIdx >= 0) return bestIdx

    // 在间隙中或已越过全部：返回最后一个 end <= time 的 segment
    for (let i = segments.value.length - 1; i >= 0; i--) {
      if (segments.value[i].end <= time) return i
    }
    // time 在所有 segment 之前，返回第一个
    return segments.value.length > 0 ? 0 : -1
  }

  function clear() {
    segments.value = []
  }

  return {
    segments,
    parseSubtitle,
    parseBilingualSRT,
    hasChinese,
    loadSubtitleFile,
    loadSubtitleJson,
    generateSRT,
    formatSRTTime,
    findSegmentAt,
    clear
  }
}
