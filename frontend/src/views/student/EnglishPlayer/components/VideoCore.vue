<template>
  <div class="video-wrap" ref="wrapRef">
    <video
      ref="videoRef"
      playsinline
      @click="$emit('videoClick')"
      @timeupdate="onTimeUpdate"
      @play="onPlayEvent"
      @pause="onPauseEvent"
      @ended="onEndedEvent"
      @loadedmetadata="onLoadedMetadata"
      @error="onError"
      @ratechange="$emit('rateChange', videoRef?.playbackRate)"
    ></video>
  </div>
</template>

<script setup>
import { ref, onBeforeUnmount } from 'vue'

const emit = defineEmits(['timeUpdate', 'tick', 'playState', 'videoClick', 'loadedMetadata', 'error', 'rateChange'])

const videoRef = ref(null)
const wrapRef = ref(null)
let rafId = null

// rAF 高精度循环（~16ms），仅播放时运行
function startRafLoop() {
  if (rafId) return
  const tick = () => {
    if (videoRef.value) {
      emit('tick', { currentTime: videoRef.value.currentTime, duration: videoRef.value.duration })
    }
    rafId = requestAnimationFrame(tick)
  }
  rafId = requestAnimationFrame(tick)
}

function stopRafLoop() {
  if (rafId) {
    cancelAnimationFrame(rafId)
    rafId = null
  }
}

function onPlayEvent() {
  startRafLoop()
  emit('playState', true)
}

function onPauseEvent() {
  stopRafLoop()
  emit('playState', false)
}

function onEndedEvent() {
  stopRafLoop()
  emit('playState', false)
  emit('ended')
}

function onTimeUpdate() {
  if (!videoRef.value) return
  emit('timeUpdate', { currentTime: videoRef.value.currentTime, duration: videoRef.value.duration })
}

function onLoadedMetadata() {
  if (!videoRef.value) return
  emit('loadedMetadata', { duration: videoRef.value.duration, videoWidth: videoRef.value.videoWidth, videoHeight: videoRef.value.videoHeight })
}

function onError() { emit('error', videoRef.value?.error) }

function loadFile(file) { stopRafLoop(); if (!videoRef.value) return; videoRef.value.src = URL.createObjectURL(file); videoRef.value.load() }
function loadUrl(url) { stopRafLoop(); if (!videoRef.value) return; videoRef.value.src = url; videoRef.value.load() }
function play() { videoRef.value?.play() }
function pause() { stopRafLoop(); videoRef.value?.pause() }
function togglePlay() { videoRef.value?.paused ? play() : pause() }
function seek(time) { if (videoRef.value) videoRef.value.currentTime = time }
function setRate(rate) { if (videoRef.value) videoRef.value.playbackRate = rate }
function getDuration() { return videoRef.value?.duration || 0 }
function getCurrentTime() { return videoRef.value?.currentTime || 0 }
function isPaused() { return videoRef.value?.paused ?? true }

onBeforeUnmount(() => stopRafLoop())

defineExpose({ loadFile, loadUrl, play, pause, togglePlay, seek, setRate, getDuration, getCurrentTime, isPaused, videoRef })
</script>

<style scoped>
.video-wrap {
  position: relative; background: #000; flex: 1; display: flex;
  align-items: center; justify-content: center; min-height: 0; overflow: hidden;
}
.video-wrap video { width: 100%; height: 100%; object-fit: contain; }
</style>
