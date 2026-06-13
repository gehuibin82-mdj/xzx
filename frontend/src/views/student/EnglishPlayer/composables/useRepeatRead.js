import { ref, onUnmounted } from 'vue'
import { ElMessage } from 'element-plus'
import api from '@/api/index'

export function useRepeatRead() {
  const isRecording = ref(false)
  const isEvaluating = ref(false)
  const repeatResult = ref(null)
  const bestResult = ref(null)
  const recordingDuration = ref(0)
  const showPanel = ref(false)

  let mediaRecorder = null
  let audioChunks = []
  let durationTimer = null
  let audioContext = null
  let analyser = null
  let silenceTimer = null
  let stream = null
  let autoStopFn = null
  let stopResolve = null
  let currentMime = ''
  let useFallback = false
  let fallbackProcessor = null
  let fallbackChunks = []
  let recordedBlob = null

  function getSupportedMime() {
    if (typeof MediaRecorder === 'undefined') return ''
    const types = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4', 'audio/ogg;codecs=opus']
    for (const t of types) {
      if (MediaRecorder.isTypeSupported(t)) return t
    }
    return ''
  }

  function getExtForMime(mime) {
    if (mime.includes('mp4')) return 'mp4'
    if (mime.includes('ogg')) return 'ogg'
    return 'webm'
  }

  function encodeWAV(chunks, sampleRate) {
    const samples = chunks.reduce((arr, c) => { for (let i = 0; i < c.length; i++) arr.push(c[i]); return arr }, [])
    const len = samples.length
    const buf = new ArrayBuffer(44 + len * 2)
    const v = new DataView(buf)
    const ws = (o, s) => { for (let i = 0; i < s.length; i++) v.setUint8(o + i, s.charCodeAt(i)) }
    ws(0, 'RIFF'); v.setUint32(4, 36 + len * 2, true); ws(8, 'WAVE')
    ws(12, 'fmt '); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true)
    v.setUint32(24, sampleRate, true); v.setUint32(28, sampleRate * 2, true)
    v.setUint16(32, 2, true); v.setUint16(34, 16, true)
    ws(36, 'data'); v.setUint32(40, len * 2, true)
    let off = 44
    for (let i = 0; i < len; i++) {
      const s = Math.max(-1, Math.min(1, samples[i]))
      v.setInt16(off, s < 0 ? s * 0x8000 : s * 0x7FFF, true)
      off += 2
    }
    return new Blob([buf], { type: 'audio/wav' })
  }

  async function startRecording() {
    // 先彻底清理上一次录音的残留资源
    await cleanupRecording()

    audioChunks = []
    fallbackChunks = []
    recordedBlob = null
    recordingDuration.value = 0
    useFallback = false

    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      if (location.protocol !== 'https:' && location.hostname !== 'localhost' && location.hostname !== '127.0.0.1') {
        ElMessage.error('录音需要HTTPS访问，请使用 https:// 访问本站')
      } else {
        ElMessage.error('浏览器不支持录音，请使用Chrome/Safari')
      }
      return
    }

    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true })
    } catch (e) {
      if (e.name === 'NotAllowedError' || e.name === 'PermissionDeniedError') {
        ElMessage.error('麦克风权限被拒绝，请在浏览器设置中允许本站访问麦克风')
      } else if (e.name === 'NotFoundError') {
        ElMessage.error('未检测到麦克风设备')
      } else if (e.name === 'NotReadableError') {
        ElMessage.error('麦克风被其他应用占用，请关闭后重试')
      } else {
        ElMessage.error('无法访问麦克风：' + (e.message || '请检查权限设置'))
      }
      return
    }

    currentMime = getSupportedMime()
    if (currentMime) {
      try {
        mediaRecorder = new MediaRecorder(stream, { mimeType: currentMime })
        mediaRecorder.ondataavailable = (e) => {
          if (e.data.size > 0) audioChunks.push(e.data)
        }
        mediaRecorder.onstop = () => {
          stopDurationTimer()
          stopSilenceDetection()
          if (stream) stream.getTracks().forEach(t => t.stop())
          stream = null
          if (stopResolve) { stopResolve(); stopResolve = null }
        }
        mediaRecorder.start(500)
        isRecording.value = true
        startDurationTimer()
        startSilenceDetection(stream)
        return
      } catch (e) {
        // fall through to fallback
      }
    }

    useFallback = true
    try {
      audioContext = new (window.AudioContext || window.webkitAudioContext)()
    } catch (e) {
      ElMessage.error('浏览器不支持录音功能')
      if (stream) { stream.getTracks().forEach(t => t.stop()); stream = null }
      return
    }

    const source = audioContext.createMediaStreamSource(stream)

    fallbackProcessor = audioContext.createScriptProcessor(4096, 1, 1)
    fallbackProcessor.onaudioprocess = (e) => {
      if (isRecording.value) {
        fallbackChunks.push(new Float32Array(e.inputBuffer.getChannelData(0)))
      }
    }
    source.connect(fallbackProcessor)
    fallbackProcessor.connect(audioContext.destination)

    analyser = audioContext.createAnalyser()
    analyser.fftSize = 2048
    source.connect(analyser)
    startSilenceCheck()

    isRecording.value = true
    startDurationTimer()
  }

  function stopRecording() {
    if (useFallback) {
      isRecording.value = false
      stopDurationTimer()
      stopSilenceCheck()

      if (fallbackProcessor) {
        fallbackProcessor.disconnect()
        fallbackProcessor = null
      }

      if (fallbackChunks.length > 0 && audioContext) {
        recordedBlob = encodeWAV(fallbackChunks, audioContext.sampleRate)
      }

      if (audioContext) { audioContext.close().catch(() => {}); audioContext = null }
      analyser = null
      if (stream) { stream.getTracks().forEach(t => t.stop()); stream = null }

      if (stopResolve) { stopResolve(); stopResolve = null }
      return Promise.resolve()
    }

    if (mediaRecorder && mediaRecorder.state !== 'inactive') {
      const p = new Promise(r => { stopResolve = r })
      mediaRecorder.stop()
      isRecording.value = false
      return p
    }
    isRecording.value = false
    return Promise.resolve()
  }

  function startDurationTimer() {
    stopDurationTimer()
    durationTimer = setInterval(() => {
      recordingDuration.value += 1
    }, 1000)
  }

  function stopDurationTimer() {
    if (durationTimer) { clearInterval(durationTimer); durationTimer = null }
  }

  function startSilenceCheck() {
    const dataArray = new Uint8Array(analyser.frequencyBinCount)
    let silentStart = null
    const check = () => {
      if (!isRecording.value) return
      analyser.getByteFrequencyData(dataArray)
      const avg = dataArray.reduce((a, b) => a + b, 0) / dataArray.length
      if (avg < 8) {
        if (!silentStart) silentStart = Date.now()
        else if (Date.now() - silentStart > 2000) {
          stopRecording().then(() => { if (autoStopFn) autoStopFn() })
          return
        }
      } else {
        silentStart = null
      }
      silenceTimer = requestAnimationFrame(check)
    }
    check()
  }

  function startSilenceDetection(audioStream) {
    try {
      audioContext = new AudioContext()
      analyser = audioContext.createAnalyser()
      analyser.fftSize = 2048
      const source = audioContext.createMediaStreamSource(audioStream)
      source.connect(analyser)
      startSilenceCheck()
    } catch (e) {
      // silence detection is optional
    }
  }

  function stopSilenceCheck() {
    if (silenceTimer) { cancelAnimationFrame(silenceTimer); silenceTimer = null }
  }

  function stopSilenceDetection() {
    stopSilenceCheck()
    if (audioContext) { audioContext.close().catch(() => {}); audioContext = null }
    analyser = null
  }

  // 跟读历史记录：{ text -> { bestScore, attemptCount } }
  const repeatHistory = ref({})

  function loadRepeatHistory() {
    try {
      const data = localStorage.getItem('ep_repeat_history')
      if (data) repeatHistory.value = JSON.parse(data)
    } catch {}
  }

  function saveRepeatHistory() {
    try {
      localStorage.setItem('ep_repeat_history', JSON.stringify(repeatHistory.value))
    } catch {}
  }

  async function submitRepeatRead(originalText) {
    let blob, filename

    if (useFallback && recordedBlob) {
      blob = recordedBlob
      filename = 'recording.wav'
    } else if (audioChunks.length > 0) {
      const ext = getExtForMime(currentMime)
      blob = new Blob(audioChunks, { type: currentMime || 'audio/webm' })
      filename = `recording.${ext}`
    } else {
      ElMessage.warning('没有录音数据')
      return
    }

    const formData = new FormData()
    formData.append('audio', blob, filename)
    formData.append('original_text', originalText)

    isEvaluating.value = true
    try {
      const res = await api.post('/english/repeat-eval', formData, {
        timeout: 120000
      })
      repeatResult.value = res
      if (!bestResult.value || res.score > bestResult.value.score) {
        bestResult.value = res
      }
      // 记录历史最佳分数
      const textKey = originalText.substring(0, 50)
      const prev = repeatHistory.value[textKey]
      const newBest = prev ? Math.max(prev.bestScore, res.score || 0) : (res.score || 0)
      repeatHistory.value[textKey] = {
        bestScore: newBest,
        attemptCount: (prev?.attemptCount || 0) + 1,
        lastAttempt: Date.now()
      }
      saveRepeatHistory()
    } catch (e) {
      if (e.code === 'ECONNABORTED' || e.message?.includes('timeout')) {
        ElMessage.error('评分超时，请重试')
      } else if (!e.response) {
        ElMessage.error('网络连接失败，请检查后端服务是否运行')
      } else {
        ElMessage.error('评分失败: ' + (e.response?.data?.detail || e.message || '未知错误'))
      }
      repeatResult.value = null
    } finally {
      isEvaluating.value = false
    }
  }

  function getRepeatHistory(originalText) {
    const textKey = (originalText || '').substring(0, 50)
    return repeatHistory.value[textKey] || null
  }

  function resetRepeatHistory() {
    repeatHistory.value = {}
    try { localStorage.removeItem('ep_repeat_history') } catch {}
  }

  async function cleanupRecording() {
    stopDurationTimer()
    stopSilenceCheck()
    if (mediaRecorder && mediaRecorder.state !== 'inactive') {
      try { mediaRecorder.stop() } catch {}
    }
    mediaRecorder = null
    if (fallbackProcessor) {
      try { fallbackProcessor.disconnect() } catch {}
      fallbackProcessor = null
    }
    if (audioContext) {
      try { await audioContext.close() } catch {}
      audioContext = null
    }
    analyser = null
    if (stream) {
      stream.getTracks().forEach(t => { try { t.stop() } catch {} })
      stream = null
    }
    stopResolve = null
  }

  function resetRepeatRead() {
    repeatResult.value = null
    isRecording.value = false
    isEvaluating.value = false
    recordingDuration.value = 0
    audioChunks = []
    fallbackChunks = []
    recordedBlob = null
    useFallback = false
    cleanupRecording()
  }

  function clearBestResult() {
    bestResult.value = null
  }

  function hidePanel() {
    resetRepeatRead()
    showPanel.value = false
  }

  loadRepeatHistory()

  onUnmounted(() => {
    resetRepeatRead()
  })

  return {
    isRecording,
    isEvaluating,
    repeatResult,
    bestResult,
    recordingDuration,
    showPanel,
    repeatHistory,
    startRecording,
    stopRecording,
    submitRepeatRead,
    resetRepeatRead,
    clearBestResult,
    hidePanel,
    getRepeatHistory,
    resetRepeatHistory,
    onAutoStop: (fn) => { autoStopFn = fn }
  }
}
