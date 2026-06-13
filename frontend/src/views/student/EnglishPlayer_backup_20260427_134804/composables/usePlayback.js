import { ref, computed } from 'vue'

function resetSentenceState() {
  window.__sentencePaused = false
  window.__pauseSegIdx = -1
  window.__userActionTime = Date.now()
}

function initSentenceState() {
  if (window.__sentencePaused === undefined) window.__sentencePaused = false
  if (window.__pauseSegIdx === undefined) window.__pauseSegIdx = -1
  if (window.__userActionTime === undefined) window.__userActionTime = 0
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
    if (segments.value.length > 0) {
      const idx = currentSegIndex.value
      const newIdx = findSegmentAt(t)

      if (sentenceMode.value && idx >= 0 && idx < segments.value.length) {
        const seg = segments.value[idx]
        const nextSeg = segments.value[idx + 1]
        const endsWithPunc = /[.!?]$/.test(seg.text.trim())
        const nextClose = nextSeg && (nextSeg.start - seg.end) < 1.0
        const shouldPause = endsWithPunc || !nextClose

        const pauseAt = nextSeg
          ? Math.min(seg.end + 0.5, nextSeg.start - 0.05)
          : seg.end + 0.5

        if (shouldPause && t >= pauseAt && !window.__sentencePaused) {
          if (window.__userActionTime && (Date.now() - window.__userActionTime < 1500)) {
          } else {
            window.__sentencePaused = true
            window.__pauseSegIdx = idx
            videoCoreRef.value?.pause()
          }
        }

        if (!window.__sentencePaused) {
          if (newIdx >= 0 && newIdx !== idx) {
            currentSegIndex.value = newIdx
          } else if (newIdx < 0 && t >= seg.start && t < seg.end + 1.0) {
            currentSegIndex.value = idx
          }
        }
      } else {
        if (newIdx >= 0) {
          currentSegIndex.value = newIdx
        }
      }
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
