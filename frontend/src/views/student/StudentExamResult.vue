<template>
  <div class="result-page">
    <div v-if="loading" class="loading-state">
      <el-skeleton :rows="8" animated />
    </div>

    <template v-else-if="result">
      <!-- 顶部结果卡 -->
      <div class="result-hero" :class="result.passed ? 'passed' : 'failed'">
        <div class="hero-icon">{{ result.passed ? '✅' : '❌' }}</div>
        <div class="hero-title">{{ result.passed ? '恭喜通过！' : '未通过' }}</div>
        <div class="hero-score">
          <span class="score-num">{{ result.score }}</span>
          <span class="score-divider">/</span>
          <span class="score-total">{{ result.total_score }}</span>
          <span class="score-unit">分</span>
        </div>
        <div class="hero-info">
          <span>及格线：{{ result.pass_score }} 分</span>
          <span class="info-sep">|</span>
          <span>用时：{{ formatDuration(result.time_spent_seconds) }}</span>
          <span class="info-sep">|</span>
          <span>正确率：{{ calcAccuracy }}%</span>
        </div>
      </div>

      <!-- 统计条 -->
      <div class="stats-bar">
        <div class="stat-item correct">
          <span class="stat-num">{{ result.correct_count || 0 }}</span>
          <span class="stat-label">答对</span>
        </div>
        <div class="stat-item wrong">
          <span class="stat-num">{{ result.wrong_count || 0 }}</span>
          <span class="stat-label">答错</span>
        </div>
        <div class="stat-item skip">
          <span class="stat-num">{{ result.skip_count || 0 }}</span>
          <span class="stat-label">未答</span>
        </div>
      </div>

      <!-- 题目回顾 -->
      <div class="review-section">
        <h3 class="section-title">📋 题目回顾</h3>
        <div class="review-list">
          <div
            v-for="(item, idx) in (result.details || [])"
            :key="item.question_id || idx"
            class="review-item"
            :class="{ correct: item.is_correct, wrong: !item.is_correct && item.user_answer }"
          >
            <div class="review-header">
              <span class="review-index">第 {{ idx + 1 }} 题</span>
              <span class="review-status">
                <template v-if="item.is_correct">✅ 正确</template>
                <template v-else-if="item.user_answer">❌ 错误</template>
                <template v-else>⏭️ 未答</template>
              </span>
              <span class="review-score">{{ item.score || 0 }} 分</span>
            </div>
            <div class="review-question"><MarkdownKatex :content="item.question_text || ''" inline /></div>
            <div class="review-answers">
              <div class="answer-row">
                <span class="answer-label">我的答案：</span>
                <span class="answer-value" :class="{ 'text-success': item.is_correct, 'text-danger': !item.is_correct && item.user_answer }">
                  <MarkdownKatex :content="item.user_answer || '未作答'" inline />
                </span>
              </div>
              <div class="answer-row" v-if="!item.is_correct">
                <span class="answer-label">正确答案：</span>
                <span class="answer-value text-success"><MarkdownKatex :content="item.correct_answer || ''" inline /></span>
              </div>
            </div>

            <!-- 选项展示（如果有） -->
            <div class="review-options" v-if="item.options && item.options.length">
              <div
                v-for="(opt, oIdx) in item.options"
                :key="opt.id || oIdx"
                class="review-option"
                :class="{
                  'is-correct': opt.option_text === item.correct_answer || opt.text === item.correct_answer || opt.content === item.correct_answer || optionLabels[oIdx] === item.correct_answer,
                  'is-wrong': (opt.option_text === item.user_answer || opt.text === item.user_answer || opt.content === item.user_answer || optionLabels[oIdx] === item.user_answer) && !item.is_correct
                }"
              >
                <span class="opt-label">{{ optionLabels[oIdx] }}</span>
                <span class="opt-text"><MarkdownKatex :content="opt.option_text || opt.text || opt.content || ''" inline /></span>
                <span v-if="opt.option_text === item.correct_answer || opt.text === item.correct_answer || opt.content === item.correct_answer || optionLabels[oIdx] === item.correct_answer" class="opt-mark">✓ 正确答案</span>
                <span v-if="(opt.option_text === item.user_answer || opt.text === item.user_answer || opt.content === item.user_answer || optionLabels[oIdx] === item.user_answer) && !item.is_correct" class="opt-mark wrong-mark">✗ 你的选择</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 排行榜（可选） -->
      <div class="ranking-section" v-if="ranking.length">
        <h3 class="section-title">🏆 班级排行</h3>
        <el-table :data="ranking" stripe border size="small">
          <el-table-column label="排名" width="70" align="center">
            <template #default="{ row }">
              <span :class="{ 'top-1': row.rank === 1, 'top-2': row.rank === 2, 'top-3': row.rank === 3 }">
                {{ row.rank === 1 ? '🥇' : row.rank === 2 ? '🥈' : row.rank === 3 ? '🥉' : row.rank }}
              </span>
            </template>
          </el-table-column>
          <el-table-column prop="username" label="姓名" min-width="120" />
          <el-table-column prop="score" label="分数" width="80" align="center" />
          <el-table-column label="用时" width="100" align="center">
            <template #default="{ row }">
              {{ formatDuration(row.time_spent_seconds) }}
            </template>
          </el-table-column>
        </el-table>
      </div>

      <!-- 返回按钮 -->
      <div class="back-section">
        <el-button type="primary" size="large" @click="goBack">
          ← 返回作业列表
        </el-button>
        <el-button size="large" @click="retake" v-if="result.allow_resubmit">
          🔄 重新做
        </el-button>
      </div>
    </template>

    <template v-else>
      <el-empty description="暂无作业结果">
        <el-button type="primary" @click="goBack">返回作业列表</el-button>
      </el-empty>
    </template>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { getHomeworkResult, getHomeworkRanking } from '@/api'
import MarkdownKatex from '@/components/MarkdownKatex.vue'

const route = useRoute()
const router = useRouter()
const homeworkId = parseInt(route.params.homeworkId || route.params.examId)

const loading = ref(true)
const result = ref(null)
const ranking = ref([])

const optionLabels = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H']

const calcAccuracy = computed(() => {
  if (!result.value) return 0
  const total = result.value.correct_count + result.value.wrong_count + result.value.skip_count
  if (!total) return 0
  return Math.round(result.value.correct_count / total * 100)
})

function formatDuration(seconds) {
  if (!seconds) return '-'
  const m = Math.floor(seconds / 60)
  const s = seconds % 60
  return `${m}分${s}秒`
}

function goBack() {
  router.push('/student/homeworks')
}

function retake() {
  router.push(`/student/homework-taking/${homeworkId}`)
}

async function loadResult() {
  loading.value = true
  try {
    const res = await getHomeworkResult(homeworkId)
    result.value = res.data || res
  } catch (e) {
    console.error('加载作业结果失败', e)
    ElMessage.error('加载作业结果失败')
  } finally {
    loading.value = false
  }
}

async function loadRanking() {
  try {
    const res = await getHomeworkRanking(homeworkId)
    ranking.value = Array.isArray(res) ? res : res.data || res.items || []
  } catch (e) {
    console.warn('加载排行榜失败', e)
  }
}

onMounted(() => {
  loadResult()
  loadRanking()
})
</script>

<style scoped>
.result-page {
  max-width: 860px;
  margin: 0 auto;
  padding: 0 4px;
}
.loading-state {
  padding: 40px 0;
}

/* 结果英雄区 */
.result-hero {
  text-align: center;
  padding: 36px 20px;
  border-radius: 14px;
  margin-bottom: 20px;
}
.result-hero.passed {
  background: linear-gradient(135deg, #e8f5e9 0%, #c8e6c9 100%);
  border: 2px solid #66bb6a;
}
.result-hero.failed {
  background: linear-gradient(135deg, #ffebee 0%, #ffcdd2 100%);
  border: 2px solid #ef5350;
}
.hero-icon {
  font-size: 56px;
  margin-bottom: 10px;
}
.hero-title {
  font-size: 22px;
  font-weight: 700;
  margin-bottom: 16px;
  color: var(--el-text-color-primary);
}
.hero-score {
  margin-bottom: 14px;
}
.score-num {
  font-size: 52px;
  font-weight: 800;
}
.passed .score-num { color: #2e7d32; }
.failed .score-num { color: #c62828; }
.score-divider {
  font-size: 28px;
  color: var(--el-text-color-secondary);
  margin: 0 4px;
}
.score-total {
  font-size: 24px;
  font-weight: 600;
  color: var(--el-text-color-secondary);
}
.score-unit {
  font-size: 16px;
  color: var(--el-text-color-secondary);
}
.hero-info {
  font-size: 14px;
  color: var(--el-text-color-secondary);
}
.info-sep {
  margin: 0 8px;
  opacity: 0.4;
}

/* 统计条 */
.stats-bar {
  display: flex;
  justify-content: center;
  gap: 30px;
  margin-bottom: 24px;
}
.stat-item {
  text-align: center;
}
.stat-num {
  display: block;
  font-size: 28px;
  font-weight: 700;
}
.stat-label {
  font-size: 13px;
  color: var(--el-text-color-secondary);
}
.stat-item.correct .stat-num { color: #2e7d32; }
.stat-item.wrong .stat-num { color: #c62828; }
.stat-item.skip .stat-num { color: #f57c00; }

/* 题目回顾 */
.review-section {
  margin-bottom: 24px;
}
.section-title {
  font-size: 17px;
  font-weight: 600;
  margin: 0 0 14px 0;
}
.review-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.review-item {
  background: var(--el-bg-color);
  border-radius: 10px;
  padding: 18px;
  border-left: 4px solid var(--el-border-color);
}
.review-item.correct {
  border-left-color: #66bb6a;
}
.review-item.wrong {
  border-left-color: #ef5350;
}
.review-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}
.review-index {
  font-size: 13px;
  color: var(--el-color-primary);
  font-weight: 600;
}
.review-status {
  font-size: 13px;
}
.review-score {
  font-size: 13px;
  color: var(--el-text-color-secondary);
}
.review-question {
  font-size: 15px;
  line-height: 1.6;
  margin-bottom: 10px;
  color: var(--el-text-color-primary);
}
.review-answers {
  margin-bottom: 8px;
}
.answer-row {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  margin-bottom: 3px;
}
.answer-label {
  color: var(--el-text-color-secondary);
  flex-shrink: 0;
}
.answer-value {
  font-weight: 500;
}
.review-options {
  margin-top: 8px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.review-option {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 5px 10px;
  border-radius: 4px;
  font-size: 13px;
}
.review-option.is-correct {
  background: #e8f5e9;
}
.review-option.is-wrong {
  background: #ffebee;
}
.opt-label {
  font-weight: 600;
  color: var(--el-text-color-secondary);
  min-width: 20px;
}
.opt-text {
  flex: 1;
}
.opt-mark {
  font-size: 12px;
  color: #2e7d32;
}
.opt-mark.wrong-mark {
  color: #c62828;
}

/* 排行榜 */
.ranking-section {
  margin-bottom: 24px;
}
.top-1, .top-2, .top-3 {
  font-size: 16px;
}

/* 返回按钮 */
.back-section {
  display: flex;
  gap: 12px;
  justify-content: center;
  padding: 20px 0 40px;
}
.text-success {
  color: #2e7d32;
  font-weight: 600;
}
.text-danger {
  color: #c62828;
  font-weight: 600;
}
</style>
