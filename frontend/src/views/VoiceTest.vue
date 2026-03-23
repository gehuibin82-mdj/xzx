<template>
  <div class="test-page">
    <h2>🎤 语音组件测试台</h2>
    <p class="tip">本页为开发调试用，路径：<code>/voice-test</code></p>

    <!-- 环境自检 -->
    <el-card class="test-card" style="margin-bottom:16px">
      <template #header><span>环境检测</span></template>
      <div class="check-list">
        <div class="check-item">
          <el-tag :type="env.isSecure ? 'success' : 'danger'" size="small">
            {{ env.isSecure ? '✅' : '❌' }}
          </el-tag>
          <span>安全上下文（HTTPS / localhost）：<b>{{ env.origin }}</b></span>
        </div>
        <div class="check-item">
          <el-tag :type="env.hasSpeech ? 'success' : 'danger'" size="small">
            {{ env.hasSpeech ? '✅' : '❌' }}
          </el-tag>
          <span>SpeechRecognition API：{{ env.hasSpeech ? '支持' : '不支持（请用 Chrome / Edge）' }}</span>
        </div>
        <div class="check-item">
          <el-tag :type="env.hasMedia ? 'success' : 'danger'" size="small">
            {{ env.hasMedia ? '✅' : '❌' }}
          </el-tag>
          <span>getUserMedia：{{ env.hasMedia ? '支持' : '不支持' }}</span>
        </div>
        <div v-if="!env.isSecure" style="margin-top:8px">
          <el-alert
            title="当前不在安全上下文！麦克风权限和语音识别需要 HTTPS 或 localhost，请确认访问的是 http://localhost:5173"
            type="error" show-icon :closable="false"
          />
        </div>
        <div v-if="!env.hasSpeech" style="margin-top:8px">
          <el-alert
            title="浏览器不支持 SpeechRecognition。请用 Chrome 或 Edge，且需要能访问 Google 服务（识别走 Google API）。"
            type="warning" show-icon :closable="false"
          />
        </div>
      </div>
    </el-card>

    <el-card class="test-card">
      <template #header>
        <span>基础录音 + 实时识别</span>
      </template>
      <VoiceInput
        v-model="text1"
        :show-transcript="true"
        :rows="5"
        @recorded="onRecorded"
        @transcript-change="onTranscriptChange"
      />
      <div v-if="lastRecorded" class="result-row">
        <el-tag type="success">✅ 录音已保存到 IndexedDB</el-tag>
      </div>
    </el-card>

    <el-card class="test-card">
      <template #header>
        <span>仅录音（无识别区）</span>
      </template>
      <VoiceInput :show-transcript="false" size="small" />
    </el-card>

    <el-card class="test-card">
      <template #header>
        <span>当前识别文字内容</span>
      </template>
      <pre class="preview-text">{{ text1 || '（暂无内容，先录音）' }}</pre>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import VoiceInput from '@/components/VoiceInput.vue'

const text1        = ref('')
const lastRecorded = ref(null)

const env = reactive({
  isSecure: false,
  hasSpeech: false,
  hasMedia: false,
  origin: ''
})

onMounted(() => {
  env.isSecure  = location.protocol === 'https:' || location.hostname === 'localhost' || location.hostname === '127.0.0.1'
  env.hasSpeech = !!(window.SpeechRecognition || window.webkitSpeechRecognition)
  env.hasMedia  = !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia)
  env.origin    = location.origin
})

function onRecorded(data) {
  lastRecorded.value = data
  if (data) {
    console.log('录音 Blob 大小:', data.blob.size, 'bytes')
  }
}

function onTranscriptChange(val) {
  console.log('识别文字更新:', val)
}
</script>

<style scoped>
.test-page {
  max-width: 720px;
  margin: 40px auto;
  padding: 0 20px;
}

h2 {
  font-size: 22px;
  margin-bottom: 6px;
}

.tip {
  color: #909399;
  font-size: 13px;
  margin-bottom: 24px;
}

.tip code {
  background: #f0f2f5;
  padding: 2px 6px;
  border-radius: 4px;
}

.test-card {
  margin-bottom: 20px;
}

.check-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.check-item {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 14px;
}

.result-row {
  margin-top: 14px;
}

.preview-text {
  background: #f8fafc;
  border-radius: 8px;
  padding: 14px;
  font-size: 14px;
  line-height: 1.8;
  white-space: pre-wrap;
  word-break: break-all;
  color: #303133;
  min-height: 60px;
}
</style>
