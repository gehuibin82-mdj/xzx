<template>
  <div class="voice-input">
    <!-- 录音控制区 -->
    <div class="recorder-bar">
      <!-- 未录音 & 没有已存录音：显示开始录音 -->
      <el-button
        v-if="!isRecording && !audioUrl"
        type="primary"
        round
        :size="size"
        @click="startRecording"
      >
        <el-icon><Microphone /></el-icon>
        &nbsp;开始录音
      </el-button>

      <!-- 录音中：显示停止 + 动态波形 -->
      <div v-if="isRecording" class="recording-row">
        <span class="rec-dot"></span>
        <span class="rec-time">{{ formatTime(elapsed) }}</span>
        <el-button type="danger" round :size="size" @click="stopRecording">
          <el-icon><VideoPause /></el-icon>
          &nbsp;停止录音
        </el-button>
      </div>

      <!-- 有录音：播放 / 删除 -->
      <div v-if="!isRecording && audioUrl" class="playback-row">
        <audio ref="audioEl" :src="audioUrl" style="display:none" @ended="isPlaying = false" />
        <el-button
          :type="isPlaying ? 'warning' : 'success'"
          round
          :size="size"
          @click="togglePlay"
        >
          <el-icon>
            <component :is="isPlaying ? 'VideoPause' : 'VideoPlay'" />
          </el-icon>
          &nbsp;{{ isPlaying ? '暂停' : '播放录音' }}
        </el-button>
        <el-button type="danger" plain round :size="size" @click="deleteRecording">
          <el-icon><Delete /></el-icon>
          &nbsp;删除
        </el-button>
        <span class="audio-duration">{{ formatTime(audioDuration) }}</span>
      </div>
    </div>

    <!-- 文字识别结果区 -->
    <div v-if="showTranscript" class="transcript-area">
      <div class="transcript-header">
        <span class="transcript-label">
          <el-icon color="#409eff"><ChatLineRound /></el-icon>
          语音识别结果
          <el-tag v-if="isTranscribing" type="warning" size="small" style="margin-left:6px">识别中…</el-tag>
        </span>
        <el-button text size="small" @click="clearTranscript">清空</el-button>
      </div>
      <el-input
        v-model="transcript"
        type="textarea"
        :rows="rows"
        :placeholder="transcriptPlaceholder"
        resize="none"
        class="transcript-input"
        @input="onTranscriptInput"
      />
    </div>

    <!-- 不支持提示 -->
    <el-alert
      v-if="notSupported"
      title="浏览器不支持语音识别，请使用 Chrome 或 Edge"
      type="warning"
      show-icon
      :closable="false"
      style="margin-top:10px"
    />
  </div>
</template>

<script setup>
import { ref, watch, onUnmounted, computed } from 'vue'
import { ElMessage } from 'element-plus'
import {
  Microphone,
  VideoPause,
  VideoPlay,
  Delete,
  ChatLineRound
} from '@element-plus/icons-vue'

// ===================== Props =====================
const props = defineProps({
  /** 组件尺寸 */
  size: { type: String, default: 'default' },
  /** 是否显示文字识别区 */
  showTranscript: { type: Boolean, default: true },
  /** 识别语言 */
  lang: { type: String, default: 'zh-CN' },
  /** 文本框行数 */
  rows: { type: Number, default: 4 },
  /** 外部传入初始文字（用于继续编辑） */
  modelValue: { type: String, default: '' }
})

const emit = defineEmits(['update:modelValue', 'recorded', 'transcript-change'])

// ===================== 状态 =====================
const isRecording   = ref(false)
const isPlaying     = ref(false)
const isTranscribing = ref(false)
const notSupported  = ref(false)
const audioUrl      = ref('')        // Blob URL
const audioDuration = ref(0)
const elapsed       = ref(0)
const transcript    = ref(props.modelValue)
const audioEl       = ref(null)

let mediaRecorder = null
let audioChunks   = []
let recognition   = null
let timerInterval = null
let storedBlob    = null  // 保存 Blob 用于 IndexedDB

// 计时器
function startTimer() {
  elapsed.value = 0
  timerInterval = setInterval(() => { elapsed.value++ }, 1000)
}
function stopTimer() {
  clearInterval(timerInterval)
  timerInterval = null
}

function formatTime(sec) {
  const m = String(Math.floor(sec / 60)).padStart(2, '0')
  const s = String(sec % 60).padStart(2, '0')
  return `${m}:${s}`
}

// ===================== 录音 =====================
async function startRecording() {
  try {
    // 先申请麦克风 stream，录音和识别共用同一个 stream
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
    audioChunks = []

    // MediaRecorder：负责保存音频文件
    const mimeType = MediaRecorder.isTypeSupported('audio/webm;codecs=opus')
      ? 'audio/webm;codecs=opus'
      : MediaRecorder.isTypeSupported('audio/webm')
        ? 'audio/webm'
        : ''
    mediaRecorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream)

    mediaRecorder.ondataavailable = e => {
      if (e.data.size > 0) audioChunks.push(e.data)
    }

    mediaRecorder.onstop = () => {
      const blob = new Blob(audioChunks, { type: mediaRecorder.mimeType || 'audio/webm' })
      storedBlob = blob
      if (audioUrl.value) URL.revokeObjectURL(audioUrl.value)
      audioUrl.value = URL.createObjectURL(blob)
      saveToIndexedDB(blob)

      const tmpAudio = new Audio(audioUrl.value)
      tmpAudio.addEventListener('loadedmetadata', () => {
        audioDuration.value = Math.round(tmpAudio.duration)
      })

      emit('recorded', { blob, url: audioUrl.value })
      stream.getTracks().forEach(t => t.stop())
    }

    mediaRecorder.start(200)
    isRecording.value = true
    startTimer()

    // SpeechRecognition：传入同一个 stream（通过 AudioContext 桥接）
    startSpeechRecognition(stream)
  } catch (err) {
    ElMessage.error('无法访问麦克风：' + (err.message || err))
    console.error('[VoiceInput] getUserMedia error:', err)
  }
}

function stopRecording() {
  if (mediaRecorder && mediaRecorder.state !== 'inactive') {
    mediaRecorder.stop()
  }
  isRecording.value = false
  stopTimer()
  stopSpeechRecognition()
}

function deleteRecording() {
  if (audioUrl.value) URL.revokeObjectURL(audioUrl.value)
  audioUrl.value = ''
  audioDuration.value = 0
  isPlaying.value = false
  storedBlob = null
  emit('recorded', null)
  ElMessage.info('录音已删除')
}

// ===================== 播放 =====================
function togglePlay() {
  if (!audioEl.value) return
  if (isPlaying.value) {
    audioEl.value.pause()
    isPlaying.value = false
  } else {
    audioEl.value.play()
    isPlaying.value = true
  }
}

// ===================== 语音识别 =====================
const transcriptPlaceholder = computed(() =>
  notSupported.value
    ? '当前浏览器不支持语音识别，请手动输入'
    : '录音时实时显示识别内容，也可手动编辑…'
)

let audioContext = null
let sourceNode   = null

function startSpeechRecognition(stream) {
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition
  if (!SpeechRecognition) {
    notSupported.value = true
    console.warn('[VoiceInput] SpeechRecognition API 不支持')
    return
  }

  // 用 AudioContext 把 MediaStream 输出到扬声器（让识别引擎能拿到音频）
  // 注意：仅 Chrome/Edge 支持，且需要 https 或 localhost
  try {
    audioContext = new AudioContext()
    sourceNode   = audioContext.createMediaStreamSource(stream)
    // 不连接到 destination，避免回音；识别引擎通过 webkitAudioContext 内部接管
  } catch (e) {
    console.warn('[VoiceInput] AudioContext 创建失败，继续尝试直接识别:', e)
  }

  recognition = new SpeechRecognition()
  recognition.lang            = props.lang
  recognition.continuous      = true
  recognition.interimResults  = true
  recognition.maxAlternatives = 1

  let finalText = transcript.value

  recognition.onstart = () => {
    isTranscribing.value = true
    console.log('[VoiceInput] 识别已启动，lang:', props.lang)
  }

  recognition.onend = () => {
    isTranscribing.value = false
    console.log('[VoiceInput] 识别结束，isRecording:', isRecording.value)
    if (isRecording.value && recognition) {
      // 自动重启，防止超时
      setTimeout(() => {
        try { recognition && recognition.start() } catch (e) {
          console.warn('[VoiceInput] 重启识别失败:', e)
        }
      }, 200)
    }
  }

  recognition.onerror = (e) => {
    console.error('[VoiceInput] 识别错误:', e.error, e.message)
    if (e.error === 'not-allowed') {
      ElMessage.error('麦克风权限被拒绝，无法识别语音')
      notSupported.value = true
    } else if (e.error === 'network') {
      ElMessage.warning('语音识别需要网络连接（Chrome 使用 Google 服务）')
    } else if (e.error === 'service-not-allowed') {
      ElMessage.warning('语音识别服务不可用，请检查网络或改用 Edge 浏览器')
    }
    // no-speech / audio-capture 不弹提示，静默处理
  }

  recognition.onresult = (event) => {
    console.log('[VoiceInput] 收到识别结果，results 数量:', event.results.length)
    let interim = ''
    for (let i = event.resultIndex; i < event.results.length; i++) {
      const res = event.results[i]
      if (res.isFinal) {
        finalText += res[0].transcript
        console.log('[VoiceInput] 最终结果:', res[0].transcript)
      } else {
        interim += res[0].transcript
        console.log('[VoiceInput] 临时结果:', res[0].transcript)
      }
    }
    transcript.value = finalText + interim
    emit('update:modelValue', transcript.value)
    emit('transcript-change', transcript.value)
  }

  try {
    recognition.start()
    console.log('[VoiceInput] recognition.start() 已调用')
  } catch (e) {
    console.error('[VoiceInput] recognition.start() 异常:', e)
  }
}

function stopSpeechRecognition() {
  if (recognition) {
    recognition.onend = null
    try { recognition.stop() } catch (e) {}
    recognition = null
  }
  if (sourceNode) { try { sourceNode.disconnect() } catch (e) {} sourceNode = null }
  if (audioContext) { try { audioContext.close() } catch (e) {} audioContext = null }
  isTranscribing.value = false
}

function clearTranscript() {
  transcript.value = ''
  emit('update:modelValue', '')
  emit('transcript-change', '')
}

function onTranscriptInput(val) {
  emit('update:modelValue', val)
  emit('transcript-change', val)
}

// ===================== IndexedDB 存储 =====================
const DB_NAME    = 'xiaozixi_audio'
const STORE_NAME = 'recordings'
const DB_VERSION = 1

function openDB() {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB_NAME, DB_VERSION)
    req.onupgradeneeded = e => {
      e.target.result.createObjectStore(STORE_NAME, { keyPath: 'id', autoIncrement: true })
    }
    req.onsuccess = e => resolve(e.target.result)
    req.onerror   = e => reject(e.target.error)
  })
}

async function saveToIndexedDB(blob) {
  try {
    const db = await openDB()
    const tx = db.transaction(STORE_NAME, 'readwrite')
    tx.objectStore(STORE_NAME).add({
      blob,
      createdAt: new Date().toISOString()
    })
  } catch (e) {
    console.warn('IndexedDB 存储失败:', e)
  }
}

// ===================== 生命周期 =====================
watch(() => props.modelValue, val => {
  if (val !== transcript.value) transcript.value = val
})

onUnmounted(() => {
  stopRecording()
  if (audioUrl.value) URL.revokeObjectURL(audioUrl.value)
})

// 暴露给父组件的方法和状态
defineExpose({
  transcript,
  audioUrl,
  storedBlob,
  isRecording,
  stopRecording,
  clearTranscript
})
</script>

<style scoped>
.voice-input {
  width: 100%;
}

/* 录音控制栏 */
.recorder-bar {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

/* 录音中状态 */
.recording-row {
  display: flex;
  align-items: center;
  gap: 10px;
}

.rec-dot {
  display: inline-block;
  width: 10px;
  height: 10px;
  background: #f56c6c;
  border-radius: 50%;
  animation: blink 1s infinite;
}

@keyframes blink {
  0%, 100% { opacity: 1; }
  50%       { opacity: 0.2; }
}

.rec-time {
  font-size: 15px;
  font-weight: bold;
  color: #f56c6c;
  font-variant-numeric: tabular-nums;
  min-width: 42px;
}

/* 播放区 */
.playback-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.audio-duration {
  font-size: 13px;
  color: #909399;
}

/* 识别结果区 */
.transcript-area {
  margin-top: 14px;
  border: 1px solid #e4e7ed;
  border-radius: 10px;
  overflow: hidden;
}

.transcript-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 12px;
  background: #f5f7fa;
  border-bottom: 1px solid #e4e7ed;
}

.transcript-label {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 13px;
  color: #606266;
}

.transcript-input :deep(.el-textarea__inner) {
  border: none;
  border-radius: 0;
  font-size: 14px;
  line-height: 1.8;
  padding: 12px;
}
</style>
