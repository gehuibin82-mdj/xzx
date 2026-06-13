import { ref } from 'vue'

function resetSentenceState() {
  window.__sentencePaused = false
  window.__pauseSegIdx = -1
}

function initSentenceState() {
  if (window.__sentencePaused === undefined) window.__sentencePaused = false
  if (window.__pauseSegIdx === undefined) window.__pauseSegIdx = -1
}

export function usePlayback({ segments, videoCoreRef, findSegmentAt }) {
  initSentenceState()

  const currentSegIndex = ref(-1)
  const sentenceMode = ref(true)
  const isPlaying = ref(false)
  const playbackSpeed = ref(1.0)
  const currentTime = ref(0)
  const duration = ref(0)

  function onTimeUpdate({ currentTime: t, duration: d }) {
    currentTime.value = t
    duration.value = d
    if (segments.value.length === 0) return

    const idx = currentSegIndex.value
    if (idx < 0 || idx >= segments.value.length) {
      const newIdx = findSegmentAt(t)
      if (newIdx >= 0) currentSegIndex.value = newIdx
      return
    }

    if (sentenceMode.value) {
      const seg = segments.value[idx]
      if (t >= seg.end && !window.__sentencePaused) {
        window.__sentencePaused = true
        window.__pauseSegIdx = idx
        videoCoreRef.value?.pause()
      }
    } else {
      const newIdx = findSegmentAt(t)
      if (newIdx >= 0) currentSegIndex.value = newIdx
    }
  }

  function onPlayClick() {
    if (isPlaying.value) {
      videoCoreRef.value?.pause()
      return
    }
    if (sentenceMode.value && window.__sentencePaused && segments.value.length > 0) {
      const pausedIdx = window.__pauseSegIdx >= 0 ? window.__pauseSegIdx : currentSegIndex.value
      const nextIdx = pausedIdx + 1
      if (nextIdx < segments.value.length) {
        currentSegIndex.value = nextIdx
        resetSentenceState()
        videoCoreRef.value?.seek(segments.value[nextIdx].start)
        videoCoreRef.value?.play()
      } else {
        resetSentenceState()
        videoCoreRef.value?.play()
      }
    } else {
      resetSentenceState()
      videoCoreRef.value?.play()
    }
  }

  function prevSegment() {
    resetSentenceState()
    if (segments.value.length === 0) return
    if (currentSegIndex.value > 0) {
      currentSegIndex.value--
      videoCoreRef.value?.seek(segments.value[currentSegIndex.value].start)
    }
  }

  function nextSegment() {
    resetSentenceState()
    if (segments.value.length === 0) return
    if (currentSegIndex.value < segments.value.length - 1) {
      currentSegIndex.value++
      videoCoreRef.value?.seek(segments.value[currentSegIndex.value].start)
      videoCoreRef.value?.play()
    }
  }

  function repeatSegment() {
    resetSentenceState()
    if (segments.value.length === 0) return
    const idx = currentSegIndex.value >= 0 ? currentSegIndex.value : 0
    currentSegIndex.value = idx
    videoCoreRef.value?.seek(segments.value[idx].start)
    videoCoreRef.value?.play()
  }

  function seekToSegment(idx) {
    if (idx < 0 || idx >= segments.value.length) return
    resetSentenceState()
    currentSegIndex.value = idx
    videoCoreRef.value?.seek(segments.value[idx].start)
  }

  function toggleSentenceMode() {
    sentenceMode.value = !sentenceMode.value
    resetSentenceState()
  }

  function onPlay() { isPlaying.value = true }
  function onPause() { isPlaying.value = false }
  function onEnded() { isPlaying.value = false; resetSentenceState() }

  function resetPlayback() {
    isPlaying.value = false; currentTime.value = 0; duration.value = 0; currentSegIndex.value = -1
    sentenceMode.value = true
    resetSentenceState()
  }

  return {
    currentSegIndex, sentenceMode, isPlaying, playbackSpeed, currentTime, duration,
    onTimeUpdate, onPlayClick, prevSegment, nextSegment, repeatSegment,
    seekToSegment, toggleSentenceMode, onPlay, onPause, onEnded, resetPlayback,
    resetSentenceState
  }
}
