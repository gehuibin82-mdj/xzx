<template>
  <transition name="slide-up">
    <div v-if="showPanel" class="practice-panel">
      <!-- Tab 切换 -->
      <div class="pp-tabs" v-if="canSwitchTab">
        <button class="pp-tab" :class="{ active: mode === 'repeat' }" @click="emit('update:mode', 'repeat')">🎤 跟读</button>
        <button class="pp-tab" :class="{ active: mode === 'dictation' }" @click="emit('update:mode', 'dictation')">✍️ 听写</button>
      </div>

      <!-- ===== 跟读模式 ===== -->
      <template v-if="mode === 'repeat'">
        <!-- 录音阶段 -->
        <template v-if="!repeatResult && !isEvaluating">
          <div class="pp-best" v-if="bestResult || history">
            <span class="pp-best-label">🏆 最佳</span>
            <span class="pp-best-score" :class="'score-' + bestScoreClass">{{ bestResult?.score || history?.bestScore || 0 }}分</span>
            <span class="pp-history-count" v-if="history?.attemptCount > 0">
              · {{ history.attemptCount }}次练习
            </span>
          </div>
          <div class="pp-actions">
            <button v-if="!isRecording" class="pp-btn pp-btn-record" @click="emit('start-recording')">🎤 开始录音</button>
            <button v-else class="pp-btn pp-btn-stop" @click="emit('stop-recording')">⏹ 停止录音 ({{ recordingDuration }}s)</button>
            <button class="pp-btn pp-btn-skip" @click="emit('skip')">⏭ 跳过</button>
          </div>
        </template>

        <!-- 评分中 -->
        <template v-if="isEvaluating">
          <div class="pp-loading">
            <div class="pp-spinner"></div>
            <span>AI 评分中...</span>
          </div>
        </template>

        <!-- 评分结果 -->
        <template v-if="repeatResult && !isEvaluating">
          <div class="pp-score-row">
            <div class="pp-score" :class="repeatScoreClass">{{ repeatResult.score }}<span class="pp-score-unit">分</span></div>
            <div class="pp-score-label">{{ repeatScoreLabel }}</div>
          </div>

          <div class="pp-compare">
            <div class="pp-compare-row" v-if="repeatResult.recognized">
              <span class="pp-compare-label you">你说</span>
              <span class="pp-compare-text">{{ repeatResult.recognized }}</span>
            </div>
          </div>

          <div class="pp-diff" v-if="repeatResult.diff?.length > 0">
            <div class="pp-diff-title">逐词对比</div>
            <div class="pp-diff-words">
              <template v-for="(d, i) in repeatResult.diff" :key="i">
                <span class="pp-word" :class="'pp-word-' + d.status" :title="d.tip || ''">{{ d.word }}</span>
                <span class="pp-word-space"> </span>
              </template>
            </div>
            <div class="pp-tips" v-if="wrongRepeatItems.length > 0">
              <div class="pp-tip" v-for="(w, i) in wrongRepeatItems" :key="i">
                <span class="pp-tip-word">⚠️ "{{ w.word }}"</span>
                <span class="pp-tip-said" v-if="w.said">→ 你读成了 "{{ w.said }}"</span>
                <span class="pp-tip-advice" v-if="w.tip">💡 {{ w.tip }}</span>
              </div>
            </div>
            <div class="pp-liaisons" v-if="repeatResult.liaisons?.length > 0">
              <div class="pp-liaison" v-for="(l, i) in repeatResult.liaisons" :key="i">
                <span class="pp-liaison-words">🔗 {{ l.words }}</span>
                <span class="pp-liaison-tip" v-if="l.tip">{{ l.tip }}</span>
              </div>
            </div>
          </div>

          <div class="pp-overall" v-if="repeatResult.overall_tip">📝 {{ repeatResult.overall_tip }}</div>
        </template>
      </template>

      <!-- ===== 听写模式 ===== -->
      <template v-if="mode === 'dictation'">
        <!-- 输入阶段 -->
        <template v-if="!dictSubmitted">
          <div class="pp-header">
            <span class="pp-icon">✍️</span>
            <span class="pp-title">听写练习</span>
          </div>
          <div class="pp-hint">听原句，写出英语和中文翻译</div>
          <div class="pp-field">
            <label class="pp-label">英语听写</label>
            <textarea ref="enInputRef" v-model="enInput" class="pp-textarea" placeholder="写出你听到的英语..." rows="2" @keydown.ctrl.enter="onDictSubmit"></textarea>
          </div>
          <div class="pp-field">
            <label class="pp-label">中文翻译</label>
            <textarea v-model="zhInput" class="pp-textarea" placeholder="写出中文翻译..." rows="2" @keydown.ctrl.enter="onDictSubmit"></textarea>
          </div>
          <div class="pp-actions">
            <button class="pp-btn pp-btn-replay" @click="emit('replay')">🔊 重听</button>
            <button class="pp-btn pp-btn-submit" :disabled="!enInput.trim()" @click="onDictSubmit">提交 (Ctrl+Enter)</button>
            <button class="pp-btn pp-btn-skip" @click="emit('skip')">⏭ 跳过</button>
          </div>
        </template>

        <!-- 结果阶段 -->
        <template v-else>
          <div class="pp-score-row">
            <div class="pp-score" :class="dictScoreClass">{{ dictAccuracy }}%</div>
            <div class="pp-score-label">准确率</div>
          </div>

          <div class="pp-compare">
            <div class="pp-compare-row">
              <span class="pp-compare-label">原句</span>
              <span class="pp-compare-text">{{ originalText }}</span>
            </div>
            <div class="pp-compare-row" v-if="zhOriginal">
              <span class="pp-compare-label zh">翻译</span>
              <span class="pp-compare-text">{{ zhOriginal }}</span>
            </div>
          </div>

          <div class="pp-diff" v-if="dictWordDiff.length > 0">
            <div class="pp-diff-title">逐词对比</div>
            <div class="pp-diff-words">
              <template v-for="(w, i) in dictWordDiff" :key="i">
                <span class="pp-word" :class="'pp-word-' + w.status">{{ w.word }}</span>
                <span class="pp-word-space"> </span>
              </template>
            </div>
          </div>

          <div class="pp-wrong-words" v-if="dictWrongWords.length > 0">
            <div class="pp-wrong-title">❌ 错误单词（已加入生词本）</div>
            <div class="pp-wrong-list">
              <span class="pp-wrong-tag" v-for="(w, i) in dictWrongWords" :key="i">{{ w }}</span>
            </div>
          </div>

          <div class="pp-actions">
            <button class="pp-btn pp-btn-retry" @click="onDictRetry">🔄 重新练习</button>
            <button class="pp-btn pp-btn-next" @click="emit('next')">⏭ 下一句</button>
          </div>
        </template>
      </template>
    </div>
  </transition>
</template>

<script setup>
import { ref, computed, nextTick, watch } from 'vue'
import { addToWordBook } from '@/api/index'

const props = defineProps({
  showPanel: Boolean,
  mode: { type: String, default: 'repeat' },
  originalText: String,
  zhOriginal: String,
  isRecording: Boolean,
  isEvaluating: Boolean,
  repeatResult: Object,
  bestResult: Object,
  recordingDuration: Number,
  history: Object
})

const emit = defineEmits(['update:mode', 'start-recording', 'stop-recording', 'skip', 'retry', 'next', 'replay'])

const canSwitchTab = computed(() => {
  if (props.mode === 'repeat') return !props.repeatResult && !props.isEvaluating
  return !dictSubmitted.value
})

// ===== 跟读 =====
const bestScoreClass = computed(() => {
  const s = props.bestResult?.score || 0
  if (s >= 90) return 'excellent'
  if (s >= 70) return 'good'
  if (s >= 50) return 'fair'
  return 'poor'
})

const repeatScoreClass = computed(() => {
  const s = props.repeatResult?.score || 0
  if (s >= 90) return 'score-excellent'
  if (s >= 70) return 'score-good'
  if (s >= 50) return 'score-fair'
  return 'score-poor'
})

const repeatScoreLabel = computed(() => {
  const s = props.repeatResult?.score || 0
  if (s >= 90) return '优秀'
  if (s >= 70) return '良好'
  if (s >= 50) return '继续加油'
  return '需要练习'
})

const wrongRepeatItems = computed(() => {
  if (!props.repeatResult?.diff) return []
  return props.repeatResult.diff.filter(d => d.status === 'wrong' || d.status === 'missing')
})

// ===== 听写 =====
const enInput = ref('')
const zhInput = ref('')
const dictSubmitted = ref(false)
const enInputRef = ref(null)

watch(() => props.showPanel, (v) => {
  if (v && props.mode === 'dictation') {
    enInput.value = ''
    zhInput.value = ''
    dictSubmitted.value = false
    nextTick(() => enInputRef.value?.focus())
  }
})

watch(() => props.mode, (m) => {
  if (m === 'dictation' && props.showPanel) {
    enInput.value = ''
    zhInput.value = ''
    dictSubmitted.value = false
    nextTick(() => enInputRef.value?.focus())
  }
})

function normalizeWord(w) {
  return w.toLowerCase().replace(/[^a-z'-]/g, '')
}

const dictWordDiff = computed(() => {
  if (!dictSubmitted.value) return []
  const origWords = props.originalText.split(/\s+/).filter(Boolean)
  const userWords = enInput.value.split(/\s+/).filter(Boolean)
  const userSet = new Set(userWords.map(normalizeWord))
  return origWords.map(w => ({
    word: w,
    status: userSet.has(normalizeWord(w)) ? 'correct' : 'wrong'
  }))
})

const dictWrongWords = computed(() => dictWordDiff.value.filter(w => w.status === 'wrong').map(w => w.word))

const dictAccuracy = computed(() => {
  if (dictWordDiff.value.length === 0) return 0
  const correct = dictWordDiff.value.filter(w => w.status === 'correct').length
  return Math.round(correct / dictWordDiff.value.length * 100)
})

const dictScoreClass = computed(() => {
  const a = dictAccuracy.value
  if (a >= 90) return 'score-excellent'
  if (a >= 70) return 'score-good'
  if (a >= 50) return 'score-fair'
  return 'score-poor'
})

async function onDictSubmit() {
  if (!enInput.value.trim()) return
  dictSubmitted.value = true
  for (const w of dictWrongWords.value) {
    try { await addToWordBook({ word: w, context: props.originalText }) } catch {}
  }
}

function onDictRetry() {
  enInput.value = ''
  zhInput.value = ''
  dictSubmitted.value = false
  nextTick(() => enInputRef.value?.focus())
}
</script>

<style scoped>
.practice-panel {
  background: rgba(22,27,34,0.95);
  border-top: 1px solid rgba(163,113,247,0.2);
  padding: 12px 20px;
  max-height: 350px;
  overflow-y: auto;
}

.pp-best {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 12px;
  background: rgba(33,38,45,0.8);
  border-radius: 8px;
  margin-bottom: 8px;
  border-left: 3px solid #f0883e;
}
.pp-best-label { font-size: 12px; font-weight: 600; color: #f0883e; }
.pp-best-score { font-size: 18px; font-weight: 700; }
.pp-best-score.score-excellent { color: #7ee787; }
.pp-best-score.score-good { color: #58a6ff; }
.pp-best-score.score-fair { color: #f0883e; }
.pp-best-score.score-poor { color: #f56c6c; }
.pp-history-count { font-size: 11px; color: #484f58; margin-left: 2px; }

.pp-tabs {
  display: flex;
  gap: 2px;
  margin-bottom: 10px;
  background: rgba(33,38,45,0.8);
  border-radius: 8px;
  padding: 2px;
}
.pp-tab {
  flex: 1;
  padding: 5px 14px;
  border: none;
  background: transparent;
  border-radius: 6px;
  cursor: pointer;
  font-size: 12px;
  color: #8b949e;
  transition: all 0.2s;
  text-align: center;
}
.pp-tab.active {
  background: linear-gradient(135deg, #a371f7, #8957e5);
  color: #fff;
  box-shadow: 0 2px 8px rgba(163,113,247,0.3);
}
.pp-tab:hover:not(.active) {
  color: #e6edf3;
  background: rgba(163,113,247,0.1);
}

.pp-header {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 8px;
}
.pp-icon { font-size: 16px; }
.pp-title { font-weight: 600; font-size: 13px; color: #e6edf3; }
.pp-original {
  font-size: 14px;
  color: #e6edf3;
  line-height: 1.6;
  padding: 8px 12px;
  background: rgba(33,38,45,0.8);
  border-radius: 8px;
  margin-bottom: 10px;
  border-left: 3px solid #a371f7;
}
.pp-hint {
  font-size: 12px;
  color: #8b949e;
  margin-bottom: 10px;
}
.pp-actions {
  display: flex;
  gap: 6px;
  margin-top: 8px;
}
.pp-btn {
  padding: 5px 14px;
  border-radius: 6px;
  border: 1px solid transparent;
  cursor: pointer;
  font-size: 12px;
  font-weight: 500;
  transition: all 0.2s;
}
.pp-btn:disabled { opacity: 0.4; cursor: not-allowed; }
.pp-btn-record { background: linear-gradient(135deg, #a371f7, #8957e5); color: #fff; border-color: transparent; }
.pp-btn-record:hover { box-shadow: 0 2px 10px rgba(163,113,247,0.4); }
.pp-btn-stop { background: linear-gradient(135deg, #f56c6c, #e6474b); color: #fff; animation: pulse 1.5s infinite; }
@keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.7; } }
.pp-btn-skip { background: rgba(33,38,45,0.8); color: #8b949e; border-color: #30363d; }
.pp-btn-skip:hover { border-color: #484f58; color: #e6edf3; }
.pp-btn-retry { background: rgba(240,136,62,0.15); color: #f0883e; border-color: rgba(240,136,62,0.3); }
.pp-btn-retry:hover { background: rgba(240,136,62,0.25); }
.pp-btn-next { background: rgba(126,231,135,0.15); color: #7ee787; border-color: rgba(126,231,135,0.3); }
.pp-btn-next:hover { background: rgba(126,231,135,0.25); }
.pp-btn-replay { background: rgba(88,166,255,0.15); color: #58a6ff; border-color: rgba(88,166,255,0.3); }
.pp-btn-replay:hover { background: rgba(88,166,255,0.25); }
.pp-btn-submit { background: rgba(126,231,135,0.15); color: #7ee787; border-color: rgba(126,231,135,0.3); }
.pp-btn-submit:hover { background: rgba(126,231,135,0.25); }

.pp-loading {
  display: flex;
  align-items: center;
  gap: 10px;
  justify-content: center;
  padding: 20px;
  color: #a371f7;
  font-size: 13px;
}
.pp-spinner {
  width: 18px;
  height: 18px;
  border: 2px solid rgba(163,113,247,0.2);
  border-top-color: #a371f7;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}
@keyframes spin { to { transform: rotate(360deg); } }

.pp-score-row {
  display: flex;
  align-items: baseline;
  gap: 8px;
  margin-bottom: 10px;
}
.pp-score { font-size: 32px; font-weight: 700; }
.pp-score-unit { font-size: 13px; font-weight: 400; }
.pp-score-label { font-size: 13px; color: #8b949e; }
.score-excellent { color: #7ee787; }
.score-good { color: #58a6ff; }
.score-fair { color: #f0883e; }
.score-poor { color: #f56c6c; }

.pp-compare {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin-bottom: 10px;
}
.pp-compare-row {
  display: flex;
  gap: 8px;
  font-size: 13px;
}
.pp-compare-label {
  flex-shrink: 0;
  padding: 1px 6px;
  border-radius: 4px;
  font-size: 11px;
  background: rgba(163,113,247,0.15);
  color: #a371f7;
}
.pp-compare-label.you { background: rgba(240,136,62,0.15); color: #f0883e; }
.pp-compare-label.zh { background: rgba(126,231,135,0.15); color: #7ee787; }
.pp-compare-text { color: #8b949e; line-height: 1.5; }

.pp-diff { margin-bottom: 10px; }
.pp-diff-title { font-size: 12px; color: #484f58; margin-bottom: 6px; }
.pp-diff-words { display: flex; flex-wrap: wrap; gap: 2px; }
.pp-word { padding: 2px 4px; border-radius: 3px; font-size: 14px; }
.pp-word-correct { color: #7ee787; }
.pp-word-wrong { color: #f56c6c; background: rgba(245,108,108,0.1); text-decoration: underline wavy #f56c6c; }
.pp-word-missing { color: #f0883e; background: rgba(240,136,62,0.1); text-decoration: line-through; }
.pp-word-extra { color: #8b949e; background: rgba(139,148,158,0.1); }

.pp-tips { margin-top: 8px; display: flex; flex-direction: column; gap: 4px; }
.pp-tip { font-size: 12px; color: #8b949e; padding: 4px 8px; background: rgba(33,38,45,0.8); border-radius: 6px; border-left: 2px solid #f0883e; }
.pp-tip-word { font-weight: 600; color: #f56c6c; }
.pp-tip-said { color: #f0883e; margin-left: 4px; }
.pp-tip-advice { color: #7ee787; margin-left: 4px; }

.pp-liaisons { margin-top: 8px; display: flex; flex-direction: column; gap: 4px; }
.pp-liaison { font-size: 12px; color: #8b949e; padding: 4px 8px; background: rgba(33,38,45,0.8); border-radius: 6px; border-left: 2px solid #58a6ff; }
.pp-liaison-words { font-weight: 600; color: #58a6ff; }
.pp-liaison-tip { color: #7ee787; margin-left: 6px; }

.pp-overall { font-size: 13px; color: #8b949e; padding: 8px 10px; background: rgba(33,38,45,0.8); border-radius: 6px; margin-bottom: 8px; }

.pp-field { margin-bottom: 8px; }
.pp-label { display: block; font-size: 12px; font-weight: 600; color: #8b949e; margin-bottom: 4px; }
.pp-textarea {
  width: 100%;
  padding: 8px 10px;
  border: 1px solid #30363d;
  border-radius: 8px;
  font-size: 14px;
  line-height: 1.5;
  resize: none;
  outline: none;
  background: rgba(13,17,23,0.8);
  color: #e6edf3;
  box-sizing: border-box;
  transition: border-color 0.2s;
}
.pp-textarea:focus { border-color: #a371f7; }
.pp-textarea::placeholder { color: #484f58; }

.pp-wrong-words { margin-bottom: 10px; }
.pp-wrong-title { font-size: 12px; color: #f56c6c; margin-bottom: 6px; }
.pp-wrong-list { display: flex; flex-wrap: wrap; gap: 4px; }
.pp-wrong-tag { padding: 2px 8px; border-radius: 4px; font-size: 12px; background: rgba(245,108,108,0.1); color: #f56c6c; border: 1px solid rgba(245,108,108,0.3); }

.slide-up-enter-active { transition: all 0.3s ease; }
.slide-up-leave-active { transition: all 0.2s ease; }
.slide-up-enter-from { transform: translateY(10px); opacity: 0; }
.slide-up-leave-to { transform: translateY(-5px); opacity: 0; }
</style>
