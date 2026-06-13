<template>
  <el-dialog
    v-model="visible"
    width="900px"
    top="5vh"
    :close-on-click-modal="false"
    :destroy-on-close="true"
    class="today-review-dialog"
    append-to-body
  >
    <template #header>
      <div class="dialog-header">
        <div class="header-title">
          <span class="icon">📚</span>
          <span>{{ subjectName }} - 今日复习</span>
        </div>
        <div class="header-progress">
          <span class="progress-text">进度：{{ completedCount }} / {{ totalCount }}</span>
          <el-progress
            :percentage="progressPercentage"
            :stroke-width="8"
            :show-text="false"
            style="width: 120px"
          />
        </div>
      </div>
    </template>

    <div class="review-dialog-body">
      <!-- 复习完成状态 -->
      <div v-if="allCompleted" class="all-completed">
        <div class="completed-icon">🎉</div>
        <div class="completed-text">太棒了！今日复习已全部完成！</div>
        <div class="completed-subtext">继续保持，下次记得按时复习哦~</div>
      </div>

      <!-- 复习列表 -->
      <div v-else class="review-list">
        <div class="list-header">
          <span>待复习 ({{ uncompletedCount }}题)</span>
        </div>

        <div class="question-cards">
          <div
            v-for="(item, index) in reviewItems"
            :key="item.review_id"
            class="review-card"
            :class="{
              'card-completed': item.is_completed,
              'card-current': currentIndex === index
            }"
            @click="!item.is_completed && startReview(item, index)"
          >
            <div class="card-number">{{ index + 1 }}</div>
            <div class="card-content">
              <div class="card-title">{{ getQuestionText(item) }}</div>
              <div class="card-meta">
                <span v-if="item.is_completed" class="status-completed">✓ 已完成</span>
                <span v-else class="status-pending">待复习</span>
              </div>
            </div>
            <div class="card-action">
              <el-button
                v-if="!item.is_completed"
                type="primary"
                size="small"
                @click.stop="startReview(item, index)"
              >
                {{ currentIndex === index ? '继续' : '开始' }}
              </el-button>
              <el-tag v-else type="success" size="small">已完成</el-tag>
            </div>
          </div>
        </div>
      </div>

      <!-- 当前复习区域 -->
      <div v-if="currentItem && !allCompleted" class="current-review">
        <div class="current-header">
          <span class="current-label">正在复习</span>
          <span class="current-title">{{ getQuestionText(currentItem) }}</span>
        </div>
        <WrongQuestionDrawer
          v-model="drawerVisible"
          :item="currentQuestion"
          :aiResult="currentAiResult"
          @submitRedo="handleSubmitRedo"
          @goToKnowledge="handleGoToKnowledge"
        />
      </div>
    </div>

    <template #footer>
      <div class="dialog-footer">
        <el-button @click="handleClose">关闭</el-button>
        <el-button v-if="!allCompleted" type="primary" @click="startNextReview">
          {{ currentItem ? '继续复习' : '开始复习' }}
        </el-button>
      </div>
    </template>
  </el-dialog>
</template>

<script setup>
import { ref, computed, watch, nextTick } from 'vue'
import { ElMessage } from 'element-plus'
import { useRouter } from 'vue-router'
import WrongQuestionDrawer from './WrongQuestionDrawer.vue'
import { completeReview, submitRedo, getWrongQuestions } from '@/api/index'

const props = defineProps({
  modelValue: {
    type: Boolean,
    default: false
  },
  subjectId: {
    type: [Number, String],
    default: null
  },
  subjectName: {
    type: String,
    default: ''
  },
  reviewItems: {
    type: Array,
    default: () => []
  }
})

const emit = defineEmits(['update:modelValue', 'review-complete', 'refresh'])

const router = useRouter()

const visible = computed({
  get: () => props.modelValue,
  set: (val) => emit('update:modelValue', val)
})

const drawerVisible = ref(false)
const currentIndex = ref(-1)
const currentItem = ref(null)
const currentQuestion = ref(null)
const currentAiResult = ref(null)
const questionsMap = ref({})

const totalCount = computed(() => props.reviewItems.length)
const completedCount = computed(() => props.reviewItems.filter(i => i.is_completed).length)
const uncompletedCount = computed(() => props.reviewItems.filter(i => !i.is_completed).length)
const allCompleted = computed(() => completedCount.value === totalCount.value && totalCount.value > 0)
const progressPercentage = computed(() => {
  if (totalCount.value === 0) return 0
  return Math.round((completedCount.value / totalCount.value) * 100)
})

function getQuestionText(item) {
  if (!item) return ''
  const q = questionsMap.value[item.wrong_question_id]
  if (q) {
    const text = q.question || q.title || '图片题目'
    return text.length > 50 ? text.substring(0, 50) + '...' : text
  }
  return `错题 #${item.wrong_question_id}`
}

async function loadQuestionDetails() {
  try {
    const res = await getWrongQuestions({})
    const questions = Array.isArray(res.data) ? res.data : Array.isArray(res) ? res : []
    questions.forEach(q => {
      questionsMap.value[q.id] = q
    })
  } catch (e) {
    console.error('加载错题详情失败:', e)
  }
}

function startReview(item, index) {
  currentIndex.value = index
  currentItem.value = item
  currentQuestion.value = questionsMap.value[item.wrong_question_id] || {
    id: item.wrong_question_id,
    question: '',
    subject_name: props.subjectName
  }
  currentAiResult.value = null
  drawerVisible.value = true
}

function startNextReview() {
  const uncompleted = props.reviewItems.filter(i => !i.is_completed)
  if (uncompleted.length === 0) {
    ElMessage.success('今日复习已全部完成！')
    return
  }

  if (currentItem.value) {
    const currentUncompletedIndex = uncompleted.findIndex(i => i.review_id === currentItem.value.review_id)
    if (currentUncompletedIndex >= 0 && currentUncompletedIndex < uncompleted.length - 1) {
      startReview(uncompleted[currentUncompletedIndex + 1], props.reviewItems.indexOf(uncompleted[currentUncompletedIndex + 1]))
    } else {
      startReview(uncompleted[0], props.reviewItems.indexOf(uncompleted[0]))
    }
  } else {
    startReview(uncompleted[0], props.reviewItems.indexOf(uncompleted[0]))
  }
}

async function handleSubmitRedo(payload) {
  if (payload.type === 'appeal-updated') {
    if (payload.judgment) {
      currentAiResult.value = { ...currentAiResult.value, ...payload.judgment }
      ElMessage.success('AI已根据你的申辩更新了评判结果！')
    }
    return
  }

  let redoSuccess = false
  try {
    const res = await submitRedo(payload.wrong_question_id, {
      redo_answer: payload.redo_answer,
      redo_answer_image_url: payload.redo_answer_image_url || '',
      explanation: payload.redo_explanation
    })

    if (res?.ai_analysis) {
      currentAiResult.value = res.ai_analysis
    }
    redoSuccess = true
  } catch (error) {
    console.error('提交重做失败:', error)
    const errMsg = error.code === 'ECONNABORTED' ? 'AI评判超时'
      : (error.response?.data?.detail || error.message || '未知错误')
    // 即使 redo-submit 失败，仍然标记复习完成
    currentAiResult.value = {
      success: false,
      is_correct: false,
      analysis: 'AI 评判暂时不可用，请稍后再试。',
      weakness_found: [],
      guidance: '建议复习相关知识点。',
      encouragement: '每次练习都是进步！'
    }
    ElMessage.error('AI评判失败: ' + errMsg)
  }

  // 无论 redo 是否成功，都标记复习完成
  if (currentItem.value) {
    try {
      const quality = currentAiResult.value?.is_correct ? 3 : 1
      await completeReview(payload.wrong_question_id, quality)
      emit('refresh')
    } catch (e) {
      console.error('标记复习完成失败:', e)
      if (e.response?.status !== 404) {
        ElMessage.warning('标记复习完成失败')
      }
    }
  }

  drawerVisible.value = false

  const uncompleted = props.reviewItems.filter(i => !i.is_completed && i.review_id !== currentItem.value?.review_id)
  if (uncompleted.length > 0) {
    ElMessage.success('复习完成！准备下一题...')
    setTimeout(() => {
      startNextReview()
    }, 500)
  } else {
    ElMessage.success('太棒了！今日复习已全部完成！')
    emit('review-complete')
  }
}

function handleGoToKnowledge(kpId) {
  router.push({ path: '/student/knowledge', query: { kp: kpId } })
}

function handleClose() {
  drawerVisible.value = false
  visible.value = false
}

watch(visible, (val) => {
  if (val) {
    currentIndex.value = -1
    currentItem.value = null
    currentQuestion.value = null
    currentAiResult.value = null
    loadQuestionDetails()
  }
})
</script>

<style scoped>
.dialog-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 0;
}

.header-title {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 18px;
  font-weight: 600;
}

.header-title .icon {
  font-size: 24px;
}

.header-progress {
  display: flex;
  align-items: center;
  gap: 12px;
}

.progress-text {
  font-size: 14px;
  color: #606266;
}

.review-dialog-body {
  min-height: 400px;
}

.all-completed {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 60px 20px;
  text-align: center;
}

.completed-icon {
  font-size: 64px;
  margin-bottom: 20px;
}

.completed-text {
  font-size: 24px;
  font-weight: 600;
  color: #67c23a;
  margin-bottom: 8px;
}

.completed-subtext {
  font-size: 14px;
  color: #909399;
}

.list-header {
  font-size: 14px;
  color: #606266;
  margin-bottom: 16px;
  padding-left: 4px;
}

.question-cards {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.review-card {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 16px;
  background: #fff;
  border: 2px solid #e4e7ed;
  border-radius: 12px;
  cursor: pointer;
  transition: all 0.3s ease;
}

.review-card:hover:not(.card-completed) {
  border-color: #409eff;
  box-shadow: 0 4px 12px rgba(64, 158, 255, 0.2);
  transform: translateY(-2px);
}

.review-card.card-completed {
  background: #f0f9eb;
  border-color: #67c23a;
  cursor: default;
}

.review-card.card-current {
  border-color: #409eff;
  background: #ecf5ff;
  box-shadow: 0 4px 16px rgba(64, 158, 255, 0.3);
}

.card-number {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  background: linear-gradient(135deg, #409eff, #667eea);
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 600;
  font-size: 14px;
  flex-shrink: 0;
}

.card-completed .card-number {
  background: linear-gradient(135deg, #67c23a, #85ce61);
}

.card-content {
  flex: 1;
  min-width: 0;
}

.card-title {
  font-size: 14px;
  color: #303133;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  margin-bottom: 4px;
}

.card-meta {
  font-size: 12px;
}

.status-completed {
  color: #67c23a;
}

.status-pending {
  color: #e6a23c;
}

.card-action {
  flex-shrink: 0;
}

.current-review {
  margin-top: 24px;
  padding: 20px;
  background: #f5f7fa;
  border-radius: 12px;
  border: 2px dashed #dcdfe6;
}

.current-header {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
}

.current-label {
  background: linear-gradient(135deg, #409eff, #667eea);
  color: #fff;
  padding: 4px 12px;
  border-radius: 4px;
  font-size: 12px;
  font-weight: 500;
}

.current-title {
  font-size: 14px;
  color: #303133;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.dialog-footer {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
}
</style>
