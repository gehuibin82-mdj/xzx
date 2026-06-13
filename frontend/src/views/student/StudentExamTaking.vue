<template>
  <div class="exam-taking">
    <!-- 重做提示 -->
    <div class="resubmit-hint" v-if="allowResubmit && !loading">
      <el-icon><InfoFilled /></el-icon>
      <span>你可以重新做这份作业</span>
    </div>

    <!-- 顶部固定栏 -->
    <div class="top-bar" :class="{ 'time-warning': remainingSeconds <= 60, 'time-danger': remainingSeconds <= 10 }">
      <div class="top-left">
        <h3 class="exam-title">{{ homeworkInfo.title || '加载中...' }}</h3>
        <span class="progress-text">{{ answeredCount }} / {{ questions.length }} 题</span>
      </div>
      <div class="top-right">
        <div class="timer" v-if="remainingSeconds > 0">
          <el-icon><Clock /></el-icon>
          <span class="timer-value">{{ formatTime(remainingSeconds) }}</span>
        </div>
        <div class="deadline-display" v-else-if="homeworkInfo.deadline">
          <el-icon><AlarmClock /></el-icon>
          <span>截止：{{ formatDeadline(homeworkInfo.deadline) }}</span>
        </div>
      </div>
    </div>

    <!-- 加载中 -->
    <div v-if="loading" class="loading-state">
      <el-skeleton :rows="8" animated />
    </div>

    <template v-else>
      <!-- 题目区域 -->
      <div class="question-area">
        <div class="question-card" v-if="currentQuestion">
          <div class="question-header">
            <span class="question-index">第 {{ currentIndex + 1 }} 题</span>
            <span class="question-score">{{ currentQuestion.score || questionScore }} 分</span>
          </div>
          <div class="question-text"><MarkdownKatex :content="currentQuestion.question_text || ''" inline /></div>

          <!-- 选项 -->
          <div class="options-list" v-if="currentQuestion.options && currentQuestion.options.length">
            <div
              v-for="(opt, idx) in currentQuestion.options"
              :key="opt.id || idx"
              class="option-item"
              :class="{ selected: isOptionSelected(opt) }"
              @click="selectOption(opt)"
            >
              <span class="option-label">{{ optionLabels[idx] }}</span>
              <span class="option-text"><MarkdownKatex :content="opt.option_text || opt.text || opt.content || ''" inline /></span>
            </div>
          </div>

          <!-- 填空题/计算题 -->
          <div v-else-if="currentQuestion.question_type === 'fill_blank' || currentQuestion.question_type === 'calculation'" class="fill-blank-area">
            <el-input
              v-model="answers[currentQuestion.id]"
              :placeholder="currentQuestion.question_type === 'calculation' ? '请输入计算结果' : '请输入你的答案'"
              @input="onAnswerInput(currentQuestion.id)"
            />
          </div>

          <!-- 判断题 -->
          <div v-else-if="currentQuestion.question_type === 'true_false'" class="tf-options">
            <div
              class="option-item"
              :class="{ selected: answers[currentQuestion.id] === true }"
              @click="answers[currentQuestion.id] = true; onAnswerInput(currentQuestion.id)"
            >
              <span class="option-label">T</span>
              <span class="option-text">正确</span>
            </div>
            <div
              class="option-item"
              :class="{ selected: answers[currentQuestion.id] === false }"
              @click="answers[currentQuestion.id] = false; onAnswerInput(currentQuestion.id)"
            >
              <span class="option-label">F</span>
              <span class="option-text">错误</span>
            </div>
          </div>
        </div>
      </div>

      <!-- 底部操作栏 -->
      <div class="bottom-bar">
        <div class="nav-btns">
          <el-button :disabled="currentIndex === 0" @click="goQuestion(currentIndex - 1)">
            上一题
          </el-button>
          <el-button v-if="currentIndex < questions.length - 1" type="primary" @click="goQuestion(currentIndex + 1)">
            下一题
          </el-button>
          <el-button v-else type="warning" @click="confirmSubmit">
            提交作业
          </el-button>
        </div>

        <!-- 题目导航 -->
        <div class="question-nav">
          <div
            v-for="(q, idx) in questions"
            :key="q.id"
            class="nav-dot"
            :class="{
              active: idx === currentIndex,
              answered: answers[q.id] !== undefined && answers[q.id] !== ''
            }"
            @click="goQuestion(idx)"
          >
            {{ idx + 1 }}
          </div>
        </div>

        <el-button type="danger" class="submit-btn" @click="confirmSubmit">
          🚀 提交作业
        </el-button>
      </div>
    </template>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Clock, InfoFilled, AlarmClock } from '@element-plus/icons-vue'
import { getHomeworkDetail, startHomework as startHomeworkApi, submitHomework } from '@/api'
import MarkdownKatex from '@/components/MarkdownKatex.vue'

const route = useRoute()
const router = useRouter()
const homeworkId = parseInt(route.params.homeworkId || route.params.examId)

const loading = ref(true)
const homeworkInfo = ref({})
const questions = ref([])
const currentIndex = ref(0)
const answers = reactive({})
const questionScore = ref(5)
const remainingSeconds = ref(0)
const allowResubmit = ref(false)

let timer = null

const optionLabels = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H']

const currentQuestion = computed(() => questions.value[currentIndex.value] || null)

const answeredCount = computed(() => {
  return questions.value.filter(q => answers[q.id] !== undefined && answers[q.id] !== '').length
})

function formatTime(seconds) {
  const m = Math.floor(Math.max(0, seconds) / 60).toString().padStart(2, '0')
  const s = (Math.max(0, seconds) % 60).toString().padStart(2, '0')
  return `${m}:${s}`
}

function formatDeadline(dateStr) {
  if (!dateStr) return ''
  const d = new Date(dateStr)
  return `${d.getMonth() + 1}/${d.getDate()} ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
}

function isOptionSelected(opt) {
  const ans = answers[currentQuestion.value?.id]
  if (ans === undefined || ans === null || ans === '') return false
  const idx = currentQuestion.value.options?.indexOf(opt)
  return idx !== undefined && idx >= 0 && ans === optionLabels[idx]
}

function selectOption(opt) {
  if (!currentQuestion.value) return
  const qId = currentQuestion.value.id
  const idx = currentQuestion.value.options?.indexOf(opt)
  answers[qId] = optionLabels[idx] !== undefined ? optionLabels[idx] : opt.id
}

function onAnswerInput(qId) {
  // 触发响应式更新
}

function goQuestion(idx) {
  if (idx >= 0 && idx < questions.length) {
    currentIndex.value = idx
  }
}

function startTimer(durationMinutes) {
  remainingSeconds.value = durationMinutes * 60
  timer = setInterval(() => {
    remainingSeconds.value--
    if (remainingSeconds.value <= 0) {
      clearInterval(timer)
      timer = null
      ElMessage.warning('时间到，自动提交！')
      autoSubmit()
    }
  }, 1000)
}

async function confirmSubmit() {
  const unanswered = questions.value.filter(q => answers[q.id] === undefined || answers[q.id] === '').length
  let msg = '确认提交作业？'
  if (unanswered > 0) {
    msg = `还有 ${unanswered} 题未作答，确认提交？`
  }

  try {
    await ElMessageBox.confirm(msg, '提交确认', {
      confirmButtonText: '确认提交',
      cancelButtonText: '继续答题',
      type: 'warning'
    })
    doSubmit()
  } catch {
    // 用户取消
  }
}

async function autoSubmit() {
  await doSubmit()
}

async function doSubmit() {
  if (timer) {
    clearInterval(timer)
    timer = null
  }

  const answerList = questions.value.map(q => ({
    question_id: q.id,
    user_answer: answers[q.id] !== undefined ? String(answers[q.id]) : ''
  }))

  try {
    await submitHomework(homeworkId, { answers: answerList })
    ElMessage.success('作业已提交！')
    router.push(`/student/homework-result/${homeworkId}`)
  } catch (e) {
    console.error('提交作业失败', e)
    ElMessage.error('提交失败，请重试')
  }
}

async function loadHomework() {
  loading.value = true
  try {
    const detail = await getHomeworkDetail(homeworkId)
    homeworkInfo.value = detail.data || detail
    questionScore.value = homeworkInfo.value.question_score || 5
    allowResubmit.value = homeworkInfo.value.allow_resubmit || false

    const res = await startHomeworkApi(homeworkId)
    const data = res.data || res
    questions.value = data.questions || data.items || (Array.isArray(data) ? data : [])

    // 如果有时长限制就启动计时器，否则显示截止时间
    if (homeworkInfo.value.duration_minutes) {
      startTimer(homeworkInfo.value.duration_minutes)
    }
  } catch (e) {
    console.error('加载作业失败', e)
    ElMessage.error('加载作业失败，请刷新重试')
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  await loadHomework()
})

onUnmounted(() => {
  if (timer) {
    clearInterval(timer)
    timer = null
  }
})
</script>

<style scoped>
.exam-taking {
  display: flex;
  flex-direction: column;
  min-height: 100%;
  position: relative;
}

/* 重做提示 */
.resubmit-hint {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 20px;
  background: var(--el-color-primary-light-9);
  color: var(--el-color-primary);
  font-size: 14px;
  border-bottom: 1px solid var(--el-color-primary-light-7);
}

/* 顶部栏 */
.top-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 20px;
  background: var(--el-bg-color);
  border-bottom: 2px solid var(--el-color-primary);
  position: sticky;
  top: 0;
  z-index: 10;
  transition: background-color 0.3s;
}
.top-bar.time-warning {
  background: #fdf6ec;
  border-bottom-color: var(--el-color-warning);
}
.top-bar.time-danger {
  background: #fef0f0;
  border-bottom-color: var(--el-color-danger);
  animation: pulse 1s infinite;
}
@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.85; }
}
.top-left {
  display: flex;
  align-items: center;
  gap: 16px;
}
.exam-title {
  font-size: 17px;
  font-weight: 600;
  margin: 0;
}
.progress-text {
  font-size: 14px;
  color: var(--el-text-color-secondary);
}
.timer {
  display: flex;
  align-items: center;
  gap: 6px;
}
.timer-value {
  font-size: 26px;
  font-weight: 700;
  font-family: 'Courier New', Courier, monospace;
  color: var(--el-color-primary);
}
.time-warning .timer-value {
  color: var(--el-color-warning);
}
.time-danger .timer-value {
  color: var(--el-color-danger);
}
.deadline-display {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  color: var(--el-text-color-secondary);
}

/* 加载态 */
.loading-state {
  padding: 40px 20px;
}

/* 题目区域 */
.question-area {
  flex: 1;
  padding: 20px;
  max-width: 800px;
  margin: 0 auto;
  width: 100%;
}
.question-card {
  background: var(--el-bg-color);
  border-radius: 10px;
  padding: 24px;
  box-shadow: 0 1px 4px rgba(0,0,0,0.06);
}
.question-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 14px;
}
.question-index {
  font-size: 13px;
  color: var(--el-color-primary);
  font-weight: 600;
  background: var(--el-color-primary-light-9);
  padding: 2px 10px;
  border-radius: 4px;
}
.question-score {
  font-size: 13px;
  color: var(--el-text-color-secondary);
}
.question-text {
  font-size: 16px;
  line-height: 1.7;
  color: var(--el-text-color-primary);
  margin-bottom: 20px;
}

/* 选项 */
.options-list, .tf-options {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.option-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 16px;
  border: 2px solid var(--el-border-color);
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.2s;
}
.option-item:hover {
  border-color: var(--el-color-primary-light-5);
  background: var(--el-color-primary-light-9);
}
.option-item.selected {
  border-color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
}
.option-label {
  width: 30px;
  height: 30px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  background: var(--el-fill-color-light);
  font-weight: 700;
  font-size: 14px;
  color: var(--el-text-color-secondary);
  flex-shrink: 0;
}
.option-item.selected .option-label {
  background: var(--el-color-primary);
  color: #fff;
}
.option-text {
  font-size: 15px;
  color: var(--el-text-color-regular);
  line-height: 1.5;
}

/* 填空 */
.fill-blank-area {
  margin-top: 10px;
}

/* 底部栏 */
.bottom-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 20px;
  background: var(--el-bg-color);
  border-top: 1px solid var(--el-border-color-lighter);
  position: sticky;
  bottom: 0;
  z-index: 10;
  gap: 12px;
  flex-wrap: wrap;
}
.nav-btns {
  display: flex;
  gap: 8px;
  flex-shrink: 0;
}

/* 题目导航 */
.question-nav {
  display: flex;
  gap: 5px;
  flex-wrap: wrap;
  justify-content: center;
  flex: 1;
}
.nav-dot {
  width: 32px;
  height: 32px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  border: 2px solid var(--el-border-color);
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s;
  color: var(--el-text-color-regular);
}
.nav-dot:hover {
  border-color: var(--el-color-primary-light-5);
}
.nav-dot.answered {
  background: var(--el-color-primary-light-9);
  border-color: var(--el-color-primary-light-5);
  color: var(--el-color-primary);
}
.nav-dot.active {
  background: var(--el-color-primary);
  border-color: var(--el-color-primary);
  color: #fff;
}

.submit-btn {
  flex-shrink: 0;
}
</style>
