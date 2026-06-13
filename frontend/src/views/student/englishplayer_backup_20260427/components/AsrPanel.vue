<template>
  <div class="asr-panel" v-if="visible">
    <div class="asr-header">
      <h3>🎙️ 语音转字幕</h3>
      <button class="asr-close" @click="$emit('close')">&times;</button>
    </div>

    <div class="asr-body">
      <template v-if="status === 'idle'">
        <p class="asr-desc">使用{{ asrServiceName }}语音识别自动生成英文字幕</p>
        <div class="asr-estimate" v-if="estimatedDuration">
          ⏱️ 预计等待时间：<strong>{{ estimatedWait }}</strong>
        </div>
        <div class="asr-cache-hit" v-if="cacheHit">
          ✅ 发现已有字幕缓存！无需重新生成。
        </div>
        <button class="asr-btn asr-btn-primary" @click="handleGenerate">
          {{ cacheHit ? '使用缓存字幕' : '开始生成字幕' }}
        </button>
      </template>

      <template v-else-if="status === 'uploading'">
        <div class="asr-progress">
          <div class="spinner"></div>
          <p>正在上传视频... {{ uploadPercent }}%</p>
          <div class="progress-bar-mini">
            <div class="progress-fill-mini" :style="{ width: uploadPercent + '%' }"></div>
          </div>
        </div>
      </template>

      <template v-else-if="status === 'processing'">
        <div class="asr-progress">
          <div class="spinner"></div>
          <p>{{ processStep }}</p>
          <p class="asr-percent" v-if="processPercent > 0">{{ processPercent }}%</p>
        </div>
        <button class="asr-btn asr-btn-cancel" @click="$emit('cancelGenerate')">取消</button>
      </template>

      <template v-else-if="status === 'done'">
        <div class="asr-result">
          <p>✅ 字幕生成成功！共 {{ segmentCount }} 句</p>
        </div>
        <button class="asr-btn asr-btn-primary" @click="$emit('applySubtitle')">应用字幕</button>
      </template>

      <template v-else-if="status === 'error'">
        <div class="asr-result asr-error">
          <p>❌ {{ errorMessage }}</p>
        </div>
        <button class="asr-btn asr-btn-primary" @click="$emit('startGenerate')">重试</button>
      </template>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  visible: { type: Boolean, default: false },
  status: { type: String, default: 'idle' },
  cacheHit: { type: Boolean, default: false },
  uploadPercent: { type: Number, default: 0 },
  processStep: { type: String, default: '' },
  processPercent: { type: Number, default: 0 },
  segmentCount: { type: Number, default: 0 },
  errorMessage: { type: String, default: '' },
  estimatedDuration: { type: Number, default: 0 },
  asrSettings: { type: Object, default: () => ({ provider: 'tencent', apiKey: '' }) }
})

const emit = defineEmits(['close', 'startGenerate', 'cancelGenerate', 'applySubtitle'])

function handleGenerate() {
  emit('startGenerate')
}

const asrServiceName = computed(() => {
  const provider = props.asrSettings.provider
  switch (provider) {
    case 'tencent': return '腾讯云'
    case 'local_whisper': return '本地Whisper（离线）'
    case 'groq': return 'Groq'
    case 'openai': return 'OpenAI'
    case 'azure': return 'Azure'
    case 'google': return 'Google'
    default: return '语音识别'
  }
})

const estimatedWait = computed(() => {
  const dur = props.estimatedDuration
  if (!dur) return ''
  if (dur <= 300) return '约40秒'
  if (dur <= 1200) return `约${Math.ceil(dur / 300 * 2.5)}分钟`
  return `约${Math.ceil(dur / 3600 * 7)}分钟`
})
</script>

<style scoped>
.asr-panel {
  position: fixed; top: 50%; left: 50%; transform: translate(-50%, -50%);
  background: #1e293b; border: 1px solid #334155; border-radius: 16px;
  width: 90%; max-width: 420px; z-index: 200;
  box-shadow: 0 16px 48px rgba(0,0,0,0.5); animation: fadeIn 0.2s ease;
}
@keyframes fadeIn {
  from { opacity: 0; transform: translate(-50%, -50%) scale(0.95); }
  to { opacity: 1; transform: translate(-50%, -50%) scale(1); }
}
.asr-header {
  display: flex; align-items: center; justify-content: space-between;
  padding: 16px 20px; border-bottom: 1px solid #334155;
  background: linear-gradient(135deg, #8b5cf6, #6366f1); border-radius: 16px 16px 0 0;
}
.asr-header h3 { color: white; font-size: 18px; margin: 0; }
.asr-close { background: none; border: none; color: white; font-size: 24px; cursor: pointer; opacity: 0.7; padding: 0 4px; }
.asr-close:hover { opacity: 1; }
.asr-body { padding: 20px; }
.asr-desc { color: #94a3b8; margin-bottom: 16px; font-size: 14px; }
.asr-estimate { color: #f59e0b; font-size: 14px; margin-bottom: 12px; }
.asr-cache-hit {
  background: rgba(52,211,153,0.15); color: #34d399;
  padding: 10px; border-radius: 8px; margin-bottom: 12px; font-size: 14px;
}
.asr-btn {
  width: 100%; padding: 12px; border: none; border-radius: 8px;
  font-size: 16px; cursor: pointer; margin-top: 8px; transition: all 0.2s;
}
.asr-btn-primary {
  background: linear-gradient(135deg, #8b5cf6, #6366f1); color: white;
}
.asr-btn-primary:hover { box-shadow: 0 4px 16px rgba(139,92,246,0.4); }
.asr-btn-primary:disabled { opacity: 0.5; cursor: not-allowed; }
.asr-btn-cancel {
  background: #334155; color: #94a3b8; margin-top: 16px;
}
.asr-btn-cancel:hover { background: #475569; color: white; }
.asr-progress {
  display: flex; flex-direction: column; align-items: center; padding: 10px 0;
}
.spinner {
  width: 40px; height: 40px; border: 4px solid #334155;
  border-top-color: #8b5cf6; border-radius: 50%;
  animation: spin 1s linear infinite; margin-bottom: 12px;
}
@keyframes spin { to { transform: rotate(360deg); } }
.asr-progress p { color: #94a3b8; font-size: 14px; text-align: center; }
.asr-percent { font-size: 24px; font-weight: bold; color: #8b5cf6 !important; }
.progress-bar-mini {
  width: 100%; height: 6px; background: #334155; border-radius: 3px; margin-top: 8px; overflow: hidden;
}
.progress-fill-mini { height: 100%; background: linear-gradient(90deg, #8b5cf6, #6366f1); transition: width 0.3s; }
.asr-result {
  background: rgba(52,211,153,0.15); color: #34d399;
  padding: 16px; border-radius: 8px; text-align: center; font-size: 14px;
}
.asr-result.asr-error { background: rgba(239,68,68,0.15); color: #ef4444; }
</style>
