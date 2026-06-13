<template>
  <div class="waveform-container" ref="containerRef">
    <div class="wf-loading" v-if="loading">
      <span class="wf-spin"></span> 生成波形...
    </div>
    <canvas
      ref="canvasRef"
      @mousedown="onMouseDown"
      @mousemove="onMouseMove"
      @mouseup="onMouseUp"
      @mouseleave="onMouseLeave"
      @wheel.prevent="onWheel"
      @contextmenu.prevent="onRightClick"
      v-show="!loading"
    ></canvas>
    <div class="wf-time-axis" v-show="!loading">
      <span v-for="tick in timeTicks" :key="tick.time" class="wf-tick" :style="{ left: tick.pct + '%' }">{{ tick.label }}</span>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onUnmounted, nextTick } from 'vue'

const props = defineProps({
  videoSrc: { type: String, default: '' },
  duration: { type: Number, default: 0 },
  currentTime: { type: Number, default: 0 },
  segments: { type: Array, default: () => [] },
  syncOffset: { type: Number, default: 0 },
})

const emit = defineEmits(['seek', 'abSelect', 'abClear'])

const containerRef = ref(null)
const canvasRef = ref(null)
const loading = ref(false)
const peaks = ref([])
const abLoop = ref({ a: null, b: null })

let rafId = null
let canvasWidth = 800
let canvasHeight = 60
let isDragging = false
let dragStartX = 0
let dragStartPct = 0
let viewStart = 0   // 可见窗口起始时间（秒）
let viewScale = 1.0  // 缩放级别（秒/像素）
let resizeObserver = null

// === 音频提取 & 峰值计算 ===

async function extractPeaks(src) {
  if (!src) return
  loading.value = true
  peaks.value = []

  try {
    const response = await fetch(src)
    const arrayBuffer = await response.arrayBuffer()
    const audioCtx = new (window.AudioContext || window.webkitAudioContext)()
    const audioBuffer = await audioCtx.decodeAudioData(arrayBuffer)
    audioCtx.close()

    const channelData = audioBuffer.getChannelData(0)
    const totalSamples = channelData.length
    const targetWidth = 1600  // 目标峰值数组长度
    const samplesPerPixel = Math.max(1, Math.floor(totalSamples / targetWidth))
    const result = []

    for (let i = 0; i < targetWidth; i++) {
      const start = i * samplesPerPixel
      let max = 0
      for (let j = 0; j < samplesPerPixel; j++) {
        const idx = start + j
        if (idx < totalSamples) {
          const abs = Math.abs(channelData[idx])
          if (abs > max) max = abs
        }
      }
      result.push(max)
    }
    peaks.value = result
    viewStart = 0
    viewScale = props.duration / targetWidth
  } catch (e) {
    // 音频提取失败，静默降级
  } finally {
    loading.value = false
  }
}

watch(() => props.videoSrc, (src) => {
  if (src) { extractPeaks(src); abLoop.value = { a: null, b: null } }
}, { immediate: true })

// === Canvas 绘制 ===

function draw() {
  const canvas = canvasRef.value
  if (!canvas || peaks.value.length === 0) return
  const ctx = canvas.getContext('2d')
  const w = canvasWidth
  const h = canvasHeight
  const dpr = window.devicePixelRatio || 1

  canvas.width = w * dpr
  canvas.height = h * dpr
  canvas.style.width = w + 'px'
  canvas.style.height = h + 'px'
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0)

  // 背景
  ctx.fillStyle = '#161b22'
  ctx.fillRect(0, 0, w, h)

  const midY = h / 2
  const dur = props.duration
  if (dur <= 0) return

  const secPerPixel = viewScale
  const visibleStart = viewStart
  const visibleEnd = visibleStart + w * secPerPixel

  // 字幕 segment 覆盖层
  for (const seg of props.segments) {
    const segStart = seg.start + props.syncOffset / 1000
    const segEnd = seg.end + props.syncOffset / 1000
    if (segEnd < visibleStart || segStart > visibleEnd) continue
    const x1 = (segStart - visibleStart) / secPerPixel
    const x2 = (segEnd - visibleStart) / secPerPixel
    ctx.fillStyle = 'rgba(163,113,247,0.12)'
    ctx.fillRect(x1, 0, x2 - x1, h)
  }

  // AB 循环区间高亮
  if (abLoop.value.a !== null && abLoop.value.b !== null) {
    const a = abLoop.value.a - props.syncOffset / 1000
    const b = abLoop.value.b - props.syncOffset / 1000
    const ax = (a - visibleStart) / secPerPixel
    const bx = (b - visibleStart) / secPerPixel
    ctx.fillStyle = 'rgba(240,136,62,0.25)'
    ctx.fillRect(ax, 0, bx - ax, h)
    // A/B 标记线
    ctx.strokeStyle = '#f0883e'
    ctx.lineWidth = 1.5
    ctx.beginPath(); ctx.moveTo(ax, 0); ctx.lineTo(ax, h); ctx.stroke()
    ctx.beginPath(); ctx.moveTo(bx, 0); ctx.lineTo(bx, h); ctx.stroke()
    // 标签
    ctx.fillStyle = '#f0883e'
    ctx.font = '10px monospace'
    ctx.fillText('A', ax + 3, 12)
    ctx.fillText('B', bx + 3, 12)
  }

  // 波形峰值条
  const peakLen = peaks.value.length
  const totalPeakSpan = peakLen * (props.duration / peakLen)  // 每个峰值代表的秒数
  for (let px = 0; px < w; px++) {
    const timeAtPx = visibleStart + px * secPerPixel
    const peakIdx = Math.floor(timeAtPx / props.duration * peakLen)
    if (peakIdx < 0 || peakIdx >= peakLen) continue
    const peak = peaks.value[peakIdx]
    const barH = peak * midY * 0.9

    // 判断此像素是否在某个 segment 内
    let inSeg = false
    const adjustedTime = timeAtPx - props.syncOffset / 1000
    for (const seg of props.segments) {
      if (adjustedTime >= seg.start && adjustedTime < seg.end) {
        inSeg = true
        break
      }
    }
    ctx.fillStyle = inSeg ? 'rgba(126,231,135,0.55)' : 'rgba(139,148,158,0.3)'
    ctx.fillRect(px, midY - barH, 1.5, barH * 2)
  }

  // 当前播放位置指示线
  const cursorX = (props.currentTime - visibleStart) / secPerPixel
  if (cursorX >= 0 && cursorX <= w) {
    ctx.strokeStyle = '#f0883e'
    ctx.lineWidth = 2
    ctx.beginPath()
    ctx.moveTo(cursorX, 0)
    ctx.lineTo(cursorX, h)
    ctx.stroke()
    // 顶部三角形
    ctx.fillStyle = '#f0883e'
    ctx.beginPath()
    ctx.moveTo(cursorX, 0)
    ctx.lineTo(cursorX - 5, -6)
    ctx.lineTo(cursorX + 5, -6)
    ctx.closePath()
    ctx.fill()
  }

  // 顶部分隔线
  ctx.strokeStyle = '#30363d'
  ctx.lineWidth = 1
  ctx.beginPath()
  ctx.moveTo(0, 0)
  ctx.lineTo(w, 0)
  ctx.stroke()
}

function startDrawLoop() {
  stopDrawLoop()
  function loop() {
    draw()
    rafId = requestAnimationFrame(loop)
  }
  rafId = requestAnimationFrame(loop)
}

function stopDrawLoop() {
  if (rafId) { cancelAnimationFrame(rafId); rafId = null }
}

// === 时间轴刻度 ===

const timeTicks = computed(() => {
  if (props.duration <= 0 || peaks.value.length === 0) return []
  const w = canvasWidth
  const visibleEnd = viewStart + w * viewScale
  const visibleDuration = visibleEnd - viewStart
  let tickInterval
  if (visibleDuration <= 30) tickInterval = 5
  else if (visibleDuration <= 120) tickInterval = 15
  else if (visibleDuration <= 600) tickInterval = 60
  else tickInterval = 300

  const ticks = []
  const firstTick = Math.ceil(viewStart / tickInterval) * tickInterval
  for (let t = firstTick; t <= visibleEnd; t += tickInterval) {
    const pct = ((t - viewStart) / visibleDuration) * 100
    if (pct < 0 || pct > 100) continue
    const m = Math.floor(t / 60)
    const s = Math.floor(t % 60)
    ticks.push({ time: t, pct, label: `${m}:${String(s).padStart(2, '0')}` })
  }
  return ticks
})

// === 交互事件 ===

function clientXToTime(clientX) {
  const canvas = canvasRef.value
  if (!canvas) return 0
  const rect = canvas.getBoundingClientRect()
  const x = clientX - rect.left
  const pct = Math.max(0, Math.min(1, x / canvasWidth))
  return viewStart + pct * canvasWidth * viewScale
}

function onMouseDown(e) {
  isDragging = true
  dragStartX = e.clientX
  dragStartPct = e.clientX
}

function onMouseMove(e) {
  if (!isDragging) return
  const dx = Math.abs(e.clientX - dragStartX)
  if (dx < 3) return  // 防抖，避免误触发拖拽

  const time1 = clientXToTime(dragStartPct)
  const time2 = clientXToTime(e.clientX)
  const a = Math.min(time1, time2)
  const b = Math.max(time1, time2)
  if (b - a > 0.1) {
    abLoop.value = { a, b }
    emit('abSelect', { a, b })
  }
}

function onMouseUp(e) {
  if (!isDragging) return
  isDragging = false
  const dx = Math.abs(e.clientX - dragStartX)
  if (dx < 3) {
    // 点击 → seek
    const time = clientXToTime(e.clientX)
    emit('seek', time)
  }
}

function onMouseLeave() {
  if (isDragging) {
    isDragging = false
  }
}

function onRightClick() {
  abLoop.value = { a: null, b: null }
  emit('abClear')
}

function onWheel(e) {
  const delta = e.deltaY > 0 ? 1.3 : 0.7
  const canvas = canvasRef.value
  if (!canvas) return
  const rect = canvas.getBoundingClientRect()
  const mousePct = (e.clientX - rect.left) / canvasWidth
  const mouseTime = viewStart + mousePct * canvasWidth * viewScale

  viewScale = Math.max(props.duration / peaks.value.length, Math.min(props.duration, viewScale * delta))
  viewStart = Math.max(0, mouseTime - mousePct * canvasWidth * viewScale)
  // 确保不超出右边界
  const visibleEnd = viewStart + canvasWidth * viewScale
  if (visibleEnd > props.duration) {
    viewStart = Math.max(0, props.duration - canvasWidth * viewScale)
  }
}

// === 监听尺寸变化 ===

function updateSize() {
  if (containerRef.value) {
    canvasWidth = containerRef.value.clientWidth
    canvasHeight = 60
  }
}

onMounted(() => {
  nextTick(() => {
    updateSize()
    startDrawLoop()
    resizeObserver = new ResizeObserver(() => {
      updateSize()
    })
    if (containerRef.value) {
      resizeObserver.observe(containerRef.value)
    }
  })
})

onUnmounted(() => {
  stopDrawLoop()
  if (resizeObserver) { resizeObserver.disconnect(); resizeObserver = null }
})

// 暴露供外部调用的 AB 循环数据
defineExpose({ abLoop })
</script>

<style scoped>
.waveform-container {
  position: relative;
  width: 100%;
  min-height: 60px;
  background: #0d1117;
  border-radius: 4px;
  overflow: hidden;
}

.wf-loading {
  display: flex; align-items: center; justify-content: center; gap: 8px;
  height: 60px; color: #8b949e; font-size: 12px;
}

.wf-spin {
  width: 12px; height: 12px;
  border: 2px solid #30363d; border-top-color: #a371f7; border-radius: 50%;
  animation: wf-spin 0.8s linear infinite;
}

@keyframes wf-spin { to { transform: rotate(360deg); } }

.waveform-container canvas {
  display: block;
  cursor: crosshair;
}

.wf-time-axis {
  position: relative;
  height: 18px;
  background: #0d1117;
  border-top: 1px solid #30363d;
}

.wf-tick {
  position: absolute;
  top: 0;
  transform: translateX(-50%);
  font-size: 10px;
  font-family: monospace;
  color: #484f58;
  white-space: nowrap;
}
</style>
