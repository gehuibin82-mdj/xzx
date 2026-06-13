import { ref } from 'vue'

/**
 * 播放控制 + 逐句模式
 *
 * 设计理念（对标 Language Reactor）：
 * 1. 不做主动 seek + setTimeout 跳句，让视频自然连续播放
 * 2. 逐句暂停通过 rAF 检测当前句结束边界触发，无竞态
 * 3. 相邻短间隙（< threshold）的字幕段合并为一句，防止切碎句子
 * 4. 通过 pausedSentenceIdx 确保暂停恢复后只检查新句子的结束，避免立即二次暂停
 */
export function usePlayback({ segments, videoCoreRef, findSegmentAt }) {
  const currentSegIndex = ref(-1)
  const sentenceMode = ref(true)
  const isPlaying = ref(false)
  const playbackSpeed = ref(1.0)
  const currentTime = ref(0)
  const duration = ref(0)
  const sentencePaused = ref(false)
  const syncOffset = ref(0) // 毫秒

  // 上次自动暂停的句子索引，用于恢复后跳过已完成的句子
  let pausedSentenceIdx = -1

  // ===== 字幕合并 =====

  /** 将相邻、短间隙、非完整句的字幕段合并为"句子" */
  function buildSentenceGroups(rawSegments, gapThreshold = 0) {
    if (!rawSegments || rawSegments.length === 0) return []
    const groups = []
    let cur = { ...rawSegments[0], _origCount: 1 }
    groups.push(cur)
    for (let i = 1; i < rawSegments.length; i++) {
      const seg = rawSegments[i]
      const gap = seg.start - cur.end
      const prevText = rawSegments[i - 1]?.text?.trim() || ''
      const endsWithPunct = /[.!?]$/.test(prevText)
      if (gap < gapThreshold && !endsWithPunct) {
        // 合并：上一段不以句末标点结尾，且间隙 < 阈值
        cur.end = seg.end
        cur.text = (cur.text + ' ' + seg.text).trim()
        cur._origCount++
      } else {
        cur = { ...seg, _origCount: 1 }
        groups.push(cur)
      }
    }
    // 为每个合并组附上原始段索引范围
    let origIdx = 0
    for (const g of groups) {
      g._startIdx = origIdx
      origIdx += g._origCount
      g._endIdx = origIdx - 1
    }
    return groups
  }

  // 内部缓存的合并后句子组
  let _sentenceGroups = []
  let _lastSegmentsLen = 0

  function _getSentenceGroups() {
    if (segments.value.length !== _lastSegmentsLen) {
      _sentenceGroups = buildSentenceGroups(segments.value)
      _lastSegmentsLen = segments.value.length
    }
    return _sentenceGroups
  }

  /** 根据合并后的句子组，找当前显示句子索引 */
  function _findSentenceGroupIdx(srtTime) {
    const groups = _getSentenceGroups()
    if (groups.length === 0) return -1
    for (let i = 0; i < groups.length; i++) {
      if (srtTime >= groups[i].start && srtTime < groups[i].end) {
        return i
      }
    }
    // 在间隙中或已越过全部
    for (let i = groups.length - 1; i >= 0; i--) {
      if (groups[i].end <= srtTime) return i
    }
    return 0
  }

  // ===== 时间转换 =====

  function _srtTime(videoTime) {
    return videoTime - syncOffset.value / 1000
  }

  // ===== rAF tick：字幕显示 + 逐句暂停检测 =====

  /** 当前句子组索引（合并后的"句子"） */
  const currentSentenceIdx = ref(-1)

  function onTick({ currentTime: t, duration: d }) {
    currentTime.value = t
    duration.value = d
    if (segments.value.length === 0) return

    const srtT = _srtTime(t)
    const displayIdx = findSegmentAt(srtT)          // 原始 SRT 段索引（用于字幕显示）
    const sentIdx = _findSentenceGroupIdx(srtT)     // 合并后句子组索引

    // 更新显示索引（原始段级别）
    if (displayIdx >= 0 && displayIdx !== currentSegIndex.value) {
      currentSegIndex.value = displayIdx
    }
    // 更新句子组索引
    if (sentIdx >= 0 && sentIdx !== currentSentenceIdx.value) {
      currentSentenceIdx.value = sentIdx
    }

    if (!sentenceMode.value) return

    // 逐句暂停检测：仅在进入新句子（sentIdx > lastPaused）后才检查其结束边界
    if (!sentencePaused.value && sentIdx >= 0 && sentIdx > pausedSentenceIdx) {
      const groups = _getSentenceGroups()
      if (sentIdx < groups.length) {
        const currentGroup = groups[sentIdx]
        if (srtT >= currentGroup.end) {
          sentencePaused.value = true
          pausedSentenceIdx = sentIdx
          // 字幕显示保持当前句，不跳到下一句
          if (currentGroup._startIdx >= 0) {
            currentSegIndex.value = currentGroup._startIdx
          }
          videoCoreRef.value?.pause()
        }
      }
    }
  }

  function onTimeUpdate({ currentTime: t, duration: d }) {
    currentTime.value = t
    duration.value = d
  }

  // ===== 播放控制 =====

  function onPlayClick() {
    if (isPlaying.value) {
      videoCoreRef.value?.pause()
      return
    }

    // 逐句暂停后恢复：pausedSentenceIdx 保持，播放进入下一句后才开始检查
    if (sentenceMode.value && sentencePaused.value) {
      sentencePaused.value = false
      videoCoreRef.value?.play()
      return
    }

    // 普通播放（首次播放或手动暂停后恢复）
    sentencePaused.value = false
    videoCoreRef.value?.play()
  }

  // ===== 导航 =====

  function _resetPauseTracking() {
    sentencePaused.value = false
    pausedSentenceIdx = -1
  }

  function prevSentence() {
    _resetPauseTracking()
    if (segments.value.length === 0) return

    const srtT = _srtTime(videoCoreRef.value?.getCurrentTime() || currentTime.value)
    let sentIdx = _findSentenceGroupIdx(srtT)
    if (sentIdx < 0) sentIdx = 0
    const prevSentIdx = Math.max(0, sentIdx - 1)
    const group = _getSentenceGroups()[prevSentIdx]
    if (group) {
      const seekTime = Math.max(0, group.start + syncOffset.value / 1000)
      currentSegIndex.value = group._startIdx
      videoCoreRef.value?.seek(seekTime)
    }
  }

  function nextSentence() {
    _resetPauseTracking()
    if (segments.value.length === 0) return

    const srtT = _srtTime(videoCoreRef.value?.getCurrentTime() || currentTime.value)
    let sentIdx = _findSentenceGroupIdx(srtT)
    if (sentIdx < 0) sentIdx = 0
    const groups = _getSentenceGroups()
    const nextSentIdx = Math.min(groups.length - 1, sentIdx + 1)
    const group = groups[nextSentIdx]
    if (group) {
      const seekTime = Math.max(0, group.start + syncOffset.value / 1000)
      currentSegIndex.value = group._startIdx
      videoCoreRef.value?.seek(seekTime)
    }
  }

  function repeatSegment() {
    _resetPauseTracking()
    if (segments.value.length === 0) return

    const srtT = _srtTime(videoCoreRef.value?.getCurrentTime() || currentTime.value)
    let sentIdx = _findSentenceGroupIdx(srtT)
    if (sentIdx < 0) sentIdx = 0
    const group = _getSentenceGroups()[sentIdx]
    if (group) {
      const seekTime = Math.max(0, group.start + syncOffset.value / 1000)
      currentSegIndex.value = group._startIdx
      videoCoreRef.value?.seek(seekTime)
      videoCoreRef.value?.play()
    }
  }

  function jumpToSegment(idx) {
    _resetPauseTracking()
    if (idx < 0 || idx >= segments.value.length) return
    currentSegIndex.value = idx
    const seekTime = segments.value[idx].start + syncOffset.value / 1000
    videoCoreRef.value?.seek(Math.max(0, seekTime))
  }

  function playSegment(idx) {
    _resetPauseTracking()
    if (idx < 0 || idx >= segments.value.length) return
    currentSegIndex.value = idx
    const seekTime = segments.value[idx].start + syncOffset.value / 1000
    videoCoreRef.value?.seek(Math.max(0, seekTime))
    videoCoreRef.value?.play()
  }

  function seekToSegment(idx) {
    _resetPauseTracking()
    if (idx < 0 || idx >= segments.value.length) return
    currentSegIndex.value = idx
    const seekTime = segments.value[idx].start + syncOffset.value / 1000
    videoCoreRef.value?.seek(Math.max(0, seekTime))
  }

  // ===== 状态回调 =====

  function onPlay() { isPlaying.value = true }
  function onPause() { isPlaying.value = false }

  function onEnded() {
    isPlaying.value = false
    sentencePaused.value = false
    pausedSentenceIdx = -1
  }

  function handleRateChange(rate) {
    playbackSpeed.value = rate
  }

  function handleSyncOffsetChange(newOffset) {
    syncOffset.value = newOffset
  }

  function resetPlayback() {
    isPlaying.value = false
    currentTime.value = 0
    duration.value = 0
    currentSegIndex.value = -1
    sentencePaused.value = false
    pausedSentenceIdx = -1
  }

  function resetSentenceState() {
    sentencePaused.value = false
    pausedSentenceIdx = -1
  }

  return {
    currentSegIndex, currentSentenceIdx, sentenceMode, isPlaying, playbackSpeed, currentTime, duration,
    sentencePaused, syncOffset,
    onTick, onTimeUpdate, onPlayClick, prevSentence, nextSentence, repeatSegment,
    playSegment, jumpToSegment, seekToSegment,
    onPlay, onPause, onEnded, handleRateChange, handleSyncOffsetChange,
    resetPlayback, resetSentenceState
  }
}
