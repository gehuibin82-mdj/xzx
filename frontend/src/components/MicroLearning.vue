<template>
  <!-- 弹窗遮罩 -->
  <Transition name="micro-fade">
    <div v-if="visible" class="micro-overlay" @click.self="handleClose">
      <div class="micro-panel">
        <!-- 顶部关闭按钮 -->
        <div class="panel-header">
          <div class="panel-title">
            <span class="bolt-icon">⚡</span>
            <span>快速学习</span>
          </div>
          <button class="close-btn" @click="handleClose">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
            </svg>
          </button>
        </div>

        <!-- 加载状态 -->
        <div v-if="loading" class="loading-state">
          <div class="spinner"></div>
          <p>正在准备学习内容...</p>
        </div>

        <template v-else>
          <!-- ====== Phase 1: 时长选择 ====== -->
          <div v-if="phase === 'select'" class="phase-content">
            <p class="phase-desc">没有大段整时间？试试快速模式！</p>
            <div class="time-cards">
              <div
                v-for="opt in timeOptions"
                :key="opt.min"
                class="time-card"
                @click="selectTime(opt)"
              >
                <div class="time-icon">{{ opt.icon }}</div>
                <div class="time-min">{{ opt.min }}分钟</div>
                <div class="time-detail">{{ opt.review }}复习+{{ opt.quiz }}题</div>
              </div>
            </div>
          </div>

          <!-- ====== Phase 2: 快速复习 ====== -->
          <div v-else-if="phase === 'review'" class="phase-content">
            <!-- 进度条 -->
            <div class="progress-wrap">
              <div class="progress-bar">
                <div class="progress-fill" :style="{ width: reviewProgress + '%' }"></div>
              </div>
              <span class="progress-text">复习 {{ reviewIndex + 1 }}/{{ reviewItems.length }}</span>
            </div>

            <div v-if="reviewItems.length > 0" class="review-phase">
              <div class="review-prompt">回忆一下这个知识点：</div>
              <div class="review-kp-card">
                <div class="kp-subject-tag" v-if="currentReview.subject_name">
                  {{ currentReview.subject_name }}
                </div>
                <div class="kp-title">{{ currentReview.knowledge_point_title || currentReview.title }}</div>
              </div>
              <div class="review-buttons">
                <button class="review-btn forgot-btn" @click="handleReview(false)">
                  <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <circle cx="12" cy="12" r="10"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/>
                  </svg>
                  <span>忘了</span>
                </button>
                <button class="review-btn remember-btn" @click="handleReview(true)">
                  <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/>
                  </svg>
                  <span>我记得</span>
                </button>
              </div>
            </div>
          </div>

          <!-- ====== Phase 3: 快速练习 ====== -->
          <div v-else-if="phase === 'quiz'" class="phase-content">
            <!-- 进度条 -->
            <div class="progress-wrap">
              <div class="progress-bar">
                <div class="progress-fill" :style="{ width: quizProgress + '%' }"></div>
              </div>
              <span class="progress-text">第 {{ quizIndex + 1 }}/{{ quizQuestions.length }} 题</span>
            </div>

            <div v-if="quizQuestions.length > 0" class="quiz-phase">
              <!-- 题目内容 -->
              <div class="quiz-question-card">
                <div class="quiz-type-tag">{{ getQuestionTypeLabel(currentQuestion.question_type) }}</div>
                <div class="quiz-content"><MarkdownKatex :content="currentQuestion.content || ''" /></div>
                <div v-if="currentQuestion.image_url" class="quiz-image">
                  <img :src="currentQuestion.image_url" alt="题目图片" />
                </div>
              </div>

              <!-- 选项（单选题） -->
              <div v-if="currentQuestion.question_type === 'single_choice'" class="quiz-options">
                <div
                  v-for="(option, idx) in currentQuestion.options"
                  :key="idx"
                  class="option-item"
                  :class="getOptionClass(idx, option)"
                  @click="handleOptionClick(idx, option)"
                >
                  <span class="option-letter">{{ optionLabels[idx] }}</span>
                  <span class="option-text"><MarkdownKatex :content="option.content || option.text || option || ''" inline /></span>
                </div>
              </div>

              <!-- 答题反馈 -->
              <Transition name="micro-fade">
                <div v-if="quizFeedback" class="quiz-feedback" :class="quizFeedback.correct ? 'correct' : 'wrong'">
                  <div class="feedback-icon">{{ quizFeedback.correct ? '✅' : '❌' }}</div>
                  <div class="feedback-text">
                    <div class="feedback-result">{{ quizFeedback.correct ? '回答正确！' : '回答错误' }}</div>
                    <div v-if="!quizFeedback.correct && currentQuestion.explanation" class="feedback-explain">
                      <strong>解析：</strong><MarkdownKatex :content="currentQuestion.explanation" inline />
                    </div>
                    <div v-if="!quizFeedback.correct" class="feedback-correct-answer">
                      正确答案：{{ getCorrectAnswerText() }}
                    </div>
                  </div>
                  <button
                    class="next-btn"
                    @click="nextQuestion"
                  >
                    {{ quizIndex < quizQuestions.length - 1 ? '下一题 →' : '查看结果' }}
                  </button>
                </div>
              </Transition>
            </div>
          </div>

          <!-- ====== Phase 4: 完成总结 ====== -->
          <div v-else-if="phase === 'summary'" class="phase-content">
            <div class="summary-card">
              <div class="summary-icon">🎉</div>
              <h2 class="summary-title">快速学习完成！</h2>
              <div class="summary-stats">
                <div class="summary-item">
                  <span class="summary-check">✅</span>
                  <span>复习了 {{ result.reviewsDone }} 个知识点</span>
                </div>
                <div class="summary-item">
                  <span class="summary-check">✅</span>
                  <span>完成了 {{ result.quizDone }} 道练习题</span>
                </div>
                <div v-if="result.quizDone > 0" class="summary-item">
                  <span class="summary-check">✅</span>
                  <span>正确率 {{ result.accuracy }}%</span>
                </div>
                <div class="summary-item">
                  <span class="summary-check">✅</span>
                  <span>已自动打卡 {{ result.checkedIn ? '🌟' : '' }}</span>
                </div>
              </div>
              <div class="summary-duration">
                用时约 {{ selectedTime }} 分钟
              </div>
              <button class="summary-close-btn" @click="handleComplete">
                返回学习中心
              </button>
            </div>
          </div>
        </template>
      </div>
    </div>
  </Transition>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { getReviewSchedulesToday as getTodayReviews, completeReviewSchedule as completeReview } from '@/api/index'
import { startQuiz, submitQuiz } from '@/api/index'
import MarkdownKatex from '@/components/MarkdownKatex.vue'

const props = defineProps({
  visible: Boolean
})

const emit = defineEmits(['close', 'complete'])

// ===== 状态 =====
const loading = ref(false)
const phase = ref('select') // select | review | quiz | summary
const selectedTime = ref(5)

// 复习相关
const reviewItems = ref([])
const reviewIndex = ref(0)

// 练习相关
const quizSessionId = ref(null)
const quizQuestions = ref([])
const quizIndex = ref(0)
const quizAnswers = ref([])
const quizFeedback = ref(null)
const quizCorrectCount = ref(0)

// 结果统计
const result = ref({
  reviewsDone: 0,
  reviewsRemembered: 0,
  quizDone: 0,
  correctCount: 0,
  accuracy: 0,
  checkedIn: false
})

// 选项标签
const optionLabels = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H']

// 时长配置
const timeOptions = [
  { min: 5, review: 2, quiz: 3, icon: '🐢' },
  { min: 10, review: 3, quiz: 7, icon: '🐇' },
  { min: 15, review: 5, quiz: 10, icon: '🚀' }
]

// ===== 计算属性 =====
const currentReview = computed(() => reviewItems.value[reviewIndex.value] || {})
const currentQuestion = computed(() => quizQuestions.value[quizIndex.value] || {})

const reviewProgress = computed(() => {
  if (reviewItems.value.length === 0) return 0
  return ((reviewIndex.value + 1) / reviewItems.value.length) * 100
})

const quizProgress = computed(() => {
  if (quizQuestions.value.length === 0) return 0
  return ((quizIndex.value + 1) / quizQuestions.value.length) * 100
})

// ===== 监听 visible 变化，重置状态 =====
watch(() => props.visible, (val) => {
  if (val) {
    resetState()
  }
})

function resetState() {
  phase.value = 'select'
  loading.value = false
  selectedTime.value = 5
  reviewItems.value = []
  reviewIndex.value = 0
  quizSessionId.value = null
  quizQuestions.value = []
  quizIndex.value = 0
  quizAnswers.value = []
  quizFeedback.value = null
  quizCorrectCount.value = 0
  result.value = { reviewsDone: 0, reviewsRemembered: 0, quizDone: 0, correctCount: 0, accuracy: 0, checkedIn: false }
}

// ===== Phase 1: 选择时长 =====
async function selectTime(opt) {
  selectedTime.value = opt.min
  loading.value = true

  try {
    // 1. 获取待复习知识点
    let reviews = []
    try {
      const reviewRes = await getTodayReviews()
      reviews = (reviewRes.reviews || reviewRes.data || reviewRes || []).slice(0, opt.review)
    } catch (e) {
      console.warn('获取复习列表失败，跳过复习阶段', e)
    }

    reviewItems.value = reviews
    result.value.reviewsDone = reviews.length

    // 2. 根据复习情况调整练习数量
    let quizCount = opt.quiz
    if (reviews.length < opt.review) {
      quizCount = Math.min(opt.quiz + (opt.review - reviews.length), 15)
    }

    // 3. 如果有复习，先进入复习阶段
    if (reviews.length > 0) {
      reviewIndex.value = 0
      phase.value = 'review'
    } else {
      // 没有复习，直接进入练习
      await startQuizPhase(quizCount)
    }
  } catch (e) {
    console.error('初始化失败', e)
    phase.value = 'select'
  } finally {
    loading.value = false
  }
}

// ===== Phase 2: 复习 =====
async function handleReview(remembered) {
  const item = reviewItems.value[reviewIndex.value]
  if (!item) return

  // 调用 API 记录复习结果（自动按遗忘曲线推进）
  try {
    await completeReview(item.id || item.schedule_id)
  } catch (e) {
    console.warn('记录复习结果失败', e)
  }

  if (remembered) {
    result.value.reviewsRemembered++
  }

  // 下一个复习
  if (reviewIndex.value < reviewItems.value.length - 1) {
    reviewIndex.value++
  } else {
    // 复习完成，进入练习阶段
    const opt = timeOptions.find(t => t.min === selectedTime.value)
    const quizCount = reviewItems.value.length < opt.review
      ? Math.min(opt.quiz + (opt.review - reviewItems.value.length), 15)
      : opt.quiz
    await startQuizPhase(quizCount)
  }
}

// ===== Phase 3: 练习 =====
async function startQuizPhase(count) {
  loading.value = true
  quizFeedback.value = null

  try {
    // 获取有题目的科目，选择第一个有题目的科目作为出题范围
    let subjectId = 6 // 默认语文
    try {
      const { getSubjects } = await import('@/api/index')
      const subjects = await getSubjects()
      if (subjects && subjects.length > 0) {
        subjectId = subjects[0].id
      }
    } catch (e) {
      console.warn('获取科目列表失败，使用默认科目', e)
    }
    const res = await startQuiz({ subject_id: subjectId, count, mode: 'weak' })
    const questions = res.questions || res.data?.questions || []

    if (questions.length === 0) {
      // 没有题目可做，直接进入总结
      await finishSession()
      return
    }

    quizSessionId.value = res.quiz_session_id || res.data?.quiz_session_id
    quizQuestions.value = questions.map((q, idx) => ({
      ...q,
      options: q.options || [],
      question_index: idx
    }))
    quizIndex.value = 0
    quizAnswers.value = []
    quizCorrectCount.value = 0
    phase.value = 'quiz'
  } catch (e) {
    console.warn('出题失败，跳过练习阶段', e)
    await finishSession()
  } finally {
    loading.value = false
  }
}

// 选项点击
function handleOptionClick(idx, option) {
  if (quizFeedback.value) return // 已答题，不可再点

  const q = currentQuestion.value
  const optionObj = typeof option === 'object' ? option : { content: option, text: option }
  const isCorrect = optionObj.is_correct === true || optionObj.is_correct === 1

  // 记录答案
  quizAnswers.value.push({
    question_id: q.id,
    user_answer: optionLabels[idx],
    time_spent_seconds: 0
  })

  if (isCorrect) {
    quizCorrectCount.value++
  }

  quizFeedback.value = { correct: isCorrect }
}

// 获取选项样式
function getOptionClass(idx, option) {
  const classes = []
  if (quizFeedback.value) {
    const optionObj = typeof option === 'object' ? option : { is_correct: false }
    if (optionObj.is_correct === true || optionObj.is_correct === 1) {
      classes.push('is-correct')
    }
    // 判断是否为用户选择的选项
    const selectedAnswer = quizAnswers.value[quizAnswers.value.length - 1]?.user_answer
    if (optionLabels[idx] === selectedAnswer && !(optionObj.is_correct === true || optionObj.is_correct === 1)) {
      classes.push('is-wrong')
    }
  }
  return classes
}

// 获取正确答案文本
function getCorrectAnswerText() {
  const q = currentQuestion.value
  if (!q || !q.options) return ''
  const correct = q.options.find(o => o.is_correct === true || o.is_correct === 1)
  if (!correct) return ''
  const idx = q.options.indexOf(correct)
  return `${optionLabels[idx]}. ${correct.content || correct.text || ''}`
}

// 下一题
async function nextQuestion() {
  quizFeedback.value = null

  if (quizIndex.value < quizQuestions.value.length - 1) {
    quizIndex.value++
  } else {
    // 所有题目答完，提交
    await submitQuizAnswers()
  }
}

// 提交答案
async function submitQuizAnswers() {
  loading.value = true
  try {
    if (quizSessionId.value && quizAnswers.value.length > 0) {
      await submitQuiz({
        quiz_session_id: quizSessionId.value,
        answers: quizAnswers.value
      })
    }
    result.value.quizDone = quizQuestions.value.length
    result.value.correctCount = quizCorrectCount.value
    result.value.accuracy = quizQuestions.value.length > 0
      ? Math.round((quizCorrectCount.value / quizQuestions.value.length) * 1000) / 10
      : 0
  } catch (e) {
    console.warn('提交答案失败', e)
    // 仍然用本地统计
    result.value.quizDone = quizQuestions.value.length
    result.value.correctCount = quizCorrectCount.value
    result.value.accuracy = quizQuestions.value.length > 0
      ? Math.round((quizCorrectCount.value / quizQuestions.value.length) * 1000) / 10
      : 0
  } finally {
    loading.value = false
    await finishSession()
  }
}

// ===== Phase 4: 完成总结 =====
async function finishSession() {
  phase.value = 'summary'
}

// ===== 题型标签 =====
function getQuestionTypeLabel(type) {
  const labels = {
    single_choice: '单选题',
    multiple_choice: '多选题',
    true_false: '判断题',
    fill_blank: '填空题',
    short_answer: '简答题'
  }
  return labels[type] || '练习题'
}

// ===== 关闭 =====
function handleClose() {
  if (phase.value === 'summary' || phase.value === 'select') {
    emit('close')
  }
  // 学习中不允许直接关闭，防止误操作丢失进度
}

function handleComplete() {
  emit('complete')
  emit('close')
}
</script>

<style scoped>
/* ===== 遮罩层 ===== */
.micro-overlay {
  position: fixed;
  inset: 0;
  z-index: 2000;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(0, 0, 0, 0.45);
  padding: 16px;
}

/* ===== 面板 ===== */
.micro-panel {
  background: var(--bg-card);
  border-radius: 16px;
  width: 100%;
  max-width: 520px;
  max-height: 90vh;
  overflow-y: auto;
  box-shadow: 0 8px 40px rgba(0, 0, 0, 0.2);
  animation: panelSlideUp 0.3s ease-out;
}

@keyframes panelSlideUp {
  from { transform: translateY(30px); opacity: 0; }
  to { transform: translateY(0); opacity: 1; }
}

/* ===== 面板顶部 ===== */
.panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px 20px;
  border-bottom: 1px solid var(--border-color);
}

.panel-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 18px;
  font-weight: 700;
  color: var(--text-primary);
}

.bolt-icon {
  font-size: 22px;
}

.close-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  border: none;
  border-radius: 8px;
  background: transparent;
  color: var(--text-hint);
  cursor: pointer;
  transition: all 0.2s;
}

.close-btn:hover {
  background: var(--option-hover, #f0f0f0);
  color: var(--text-primary);
}

/* ===== 内容区 ===== */
.phase-content {
  padding: 24px 20px 28px;
}

/* ===== 加载状态 ===== */
.loading-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 60px 20px;
  color: var(--text-secondary);
  gap: 16px;
}

.spinner {
  width: 36px;
  height: 36px;
  border: 3px solid var(--border-color);
  border-top-color: var(--el-color-primary, #409eff);
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

/* ===== Phase 1: 时长选择 ===== */
.phase-desc {
  text-align: center;
  color: var(--text-secondary);
  margin: 0 0 24px;
  font-size: 14px;
}

.time-cards {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
}

.time-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 20px 8px;
  border-radius: 12px;
  border: 2px solid var(--border-color);
  background: var(--bg-card);
  cursor: pointer;
  transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1);
  user-select: none;
}

.time-card:hover {
  transform: translateY(-4px) scale(1.02);
  border-color: var(--el-color-primary, #409eff);
  box-shadow: 0 6px 20px rgba(64, 158, 255, 0.15);
}

.time-card:active {
  transform: translateY(-1px) scale(0.98);
}

.time-icon {
  font-size: 32px;
  margin-bottom: 8px;
}

.time-min {
  font-size: 18px;
  font-weight: 700;
  color: var(--text-primary);
  margin-bottom: 4px;
}

.time-detail {
  font-size: 12px;
  color: var(--text-hint);
}

/* ===== 进度条 ===== */
.progress-wrap {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 24px;
}

.progress-bar {
  flex: 1;
  height: 8px;
  border-radius: 4px;
  background: var(--progress-bg, #e0e0e0);
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  border-radius: 4px;
  background: linear-gradient(90deg, #43a047, #66bb6a, #81c784);
  transition: width 0.4s cubic-bezier(0.4, 0, 0.2, 1);
}

.progress-text {
  font-size: 13px;
  color: var(--text-hint);
  white-space: nowrap;
  min-width: 70px;
  text-align: right;
}

/* ===== Phase 2: 复习 ===== */
.review-phase {
  display: flex;
  flex-direction: column;
  align-items: center;
}

.review-prompt {
  font-size: 14px;
  color: var(--text-secondary);
  margin-bottom: 16px;
}

.review-kp-card {
  width: 100%;
  padding: 28px 24px;
  border-radius: 12px;
  background: var(--bg-page);
  border: 1px solid var(--border-color);
  text-align: center;
  margin-bottom: 28px;
  min-height: 100px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
}

.kp-subject-tag {
  display: inline-block;
  padding: 2px 10px;
  border-radius: 10px;
  background: var(--tag-selected-bg, #e8f5e9);
  color: var(--el-color-primary, #409eff);
  font-size: 12px;
  margin-bottom: 12px;
}

.kp-title {
  font-size: 18px;
  font-weight: 600;
  color: var(--text-primary);
  line-height: 1.5;
}

.review-buttons {
  display: flex;
  gap: 16px;
  width: 100%;
}

.review-btn {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 16px;
  border: 2px solid transparent;
  border-radius: 12px;
  font-size: 16px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s;
}

.remember-btn {
  background: #e8f5e9;
  color: #2e7d32;
  border-color: #43a047;
}

.remember-btn:hover {
  background: #c8e6c9;
  transform: translateY(-1px);
}

.remember-btn:active {
  transform: translateY(0);
}

.forgot-btn {
  background: #fff3e0;
  color: #e65100;
  border-color: #ff9800;
}

.forgot-btn:hover {
  background: #ffe0b2;
  transform: translateY(-1px);
}

.forgot-btn:active {
  transform: translateY(0);
}

/* ===== Phase 3: 练习 ===== */
.quiz-phase {
  display: flex;
  flex-direction: column;
}

.quiz-question-card {
  padding: 20px;
  border-radius: 12px;
  background: var(--bg-page);
  border: 1px solid var(--border-color);
  margin-bottom: 16px;
}

.quiz-type-tag {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 6px;
  background: var(--el-color-primary-light-9, #ecf5ff);
  color: var(--el-color-primary, #409eff);
  font-size: 12px;
  margin-bottom: 12px;
}

.quiz-content {
  font-size: 16px;
  color: var(--text-primary);
  line-height: 1.6;
}

.quiz-image {
  margin-top: 12px;
  border-radius: 8px;
  overflow: hidden;
}

.quiz-image img {
  max-width: 100%;
  max-height: 200px;
  object-fit: contain;
}

/* 选项 */
.quiz-options {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.option-item {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 14px 16px;
  border-radius: 10px;
  border: 2px solid var(--border-color);
  background: var(--bg-card);
  cursor: pointer;
  transition: all 0.2s;
}

.option-item:not(.is-correct):not(.is-wrong):hover {
  border-color: var(--el-color-primary, #409eff);
  background: var(--option-hover, #f0f7f0);
}

.option-letter {
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: var(--progress-bg, #e0e0e0);
  color: var(--text-secondary);
  font-size: 14px;
  font-weight: 600;
}

.option-text {
  flex: 1;
  font-size: 15px;
  color: var(--text-primary);
  line-height: 1.5;
  padding-top: 2px;
}

/* 答题后选项状态 */
.option-item.is-correct {
  border-color: #43a047;
  background: #e8f5e9;
}

.option-item.is-correct .option-letter {
  background: #43a047;
  color: white;
}

.option-item.is-wrong {
  border-color: #e53935;
  background: #ffebee;
}

.option-item.is-wrong .option-letter {
  background: #e53935;
  color: white;
}

/* 答题反馈 */
.quiz-feedback {
  margin-top: 16px;
  padding: 16px;
  border-radius: 12px;
  animation: feedbackSlide 0.3s ease-out;
}

.quiz-feedback.correct {
  background: #e8f5e9;
  border: 1px solid #a5d6a7;
}

.quiz-feedback.wrong {
  background: #ffebee;
  border: 1px solid #ef9a9a;
}

@keyframes feedbackSlide {
  from { transform: translateY(8px); opacity: 0; }
  to { transform: translateY(0); opacity: 1; }
}

.feedback-icon {
  font-size: 28px;
  margin-bottom: 8px;
}

.feedback-text {
  font-size: 14px;
  color: var(--text-primary);
}

.feedback-result {
  font-weight: 600;
  font-size: 16px;
  margin-bottom: 6px;
}

.feedback-explain {
  margin-top: 8px;
  line-height: 1.5;
  color: var(--text-secondary);
}

.feedback-correct-answer {
  margin-top: 6px;
  font-size: 13px;
  color: #2e7d32;
  font-weight: 500;
}

.next-btn {
  display: block;
  width: 100%;
  margin-top: 16px;
  padding: 12px;
  border: none;
  border-radius: 8px;
  background: var(--el-color-primary, #409eff);
  color: white;
  font-size: 15px;
  font-weight: 600;
  cursor: pointer;
  transition: opacity 0.2s;
}

.next-btn:hover {
  opacity: 0.9;
}

/* ===== Phase 4: 总结 ===== */
.summary-card {
  text-align: center;
  padding: 12px 0;
}

.summary-icon {
  font-size: 52px;
  margin-bottom: 12px;
  animation: summaryBounce 0.5s ease-out;
}

@keyframes summaryBounce {
  0% { transform: scale(0.3); opacity: 0; }
  50% { transform: scale(1.15); }
  100% { transform: scale(1); opacity: 1; }
}

.summary-title {
  font-size: 22px;
  font-weight: 700;
  color: var(--text-primary);
  margin: 0 0 24px;
}

.summary-stats {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-bottom: 20px;
}

.summary-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px 16px;
  border-radius: 10px;
  background: var(--bg-page);
  border: 1px solid var(--border-color);
  font-size: 15px;
  color: var(--text-primary);
}

.summary-check {
  font-size: 18px;
}

.summary-duration {
  font-size: 13px;
  color: var(--text-hint);
  margin-bottom: 24px;
}

.summary-close-btn {
  display: block;
  width: 100%;
  max-width: 240px;
  margin: 0 auto;
  padding: 14px 24px;
  border: none;
  border-radius: 10px;
  background: linear-gradient(135deg, #43a047, #66bb6a);
  color: white;
  font-size: 16px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s;
  box-shadow: 0 4px 12px rgba(67, 160, 71, 0.3);
}

.summary-close-btn:hover {
  transform: translateY(-2px);
  box-shadow: 0 6px 16px rgba(67, 160, 71, 0.4);
}

/* ===== 过渡动画 ===== */
.micro-fade-enter-active,
.micro-fade-leave-active {
  transition: opacity 0.25s ease;
}

.micro-fade-enter-active .micro-panel {
  animation: panelSlideUp 0.3s ease-out;
}

.micro-fade-leave-active {
  transition: opacity 0.2s ease;
}

.micro-fade-enter-from,
.micro-fade-leave-to {
  opacity: 0;
}

/* ===== 响应式 ===== */
@media (max-width: 480px) {
  .micro-overlay {
    padding: 0;
    align-items: flex-end;
  }

  .micro-panel {
    border-radius: 16px 16px 0 0;
    max-height: 95vh;
  }

  .time-cards {
    gap: 8px;
  }

  .time-card {
    padding: 14px 4px;
  }

  .time-icon {
    font-size: 26px;
  }

  .time-min {
    font-size: 15px;
  }

  .review-buttons {
    gap: 10px;
  }

  .review-btn {
    padding: 14px 8px;
    font-size: 15px;
  }

  .option-item {
    padding: 12px;
  }
}

/* ===== 暗色模式微调 ===== */
html.dark .remember-btn {
  background: rgba(67, 160, 71, 0.15);
  border-color: #43a047;
  color: #66bb6a;
}

html.dark .forgot-btn {
  background: rgba(255, 152, 0, 0.15);
  border-color: #ff9800;
  color: #ffb74d;
}

html.dark .quiz-feedback.correct {
  background: rgba(67, 160, 71, 0.12);
  border-color: rgba(67, 160, 71, 0.4);
}

html.dark .quiz-feedback.wrong {
  background: rgba(229, 57, 53, 0.12);
  border-color: rgba(229, 57, 53, 0.4);
}

html.dark .summary-close-btn {
  background: linear-gradient(135deg, #2e7d32, #43a047);
}
</style>
