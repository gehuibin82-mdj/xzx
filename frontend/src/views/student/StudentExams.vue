<template>
  <div class="exam-page">
    <div class="page-header">
      <h2 class="page-title">📝 我的作业</h2>
      <p class="page-desc">完成作业，巩固所学知识</p>
    </div>

    <div v-if="loading" class="loading-state">
      <el-skeleton :rows="5" animated />
    </div>

    <template v-else>
      <!-- 作业卡片列表 -->
      <div v-if="homeworks.length" class="exam-cards">
        <el-card
          v-for="hw in homeworks"
          :key="hw.id"
          class="exam-card"
          shadow="hover"
        >
          <div class="card-body">
            <div class="card-info">
              <h3 class="card-title">{{ hw.title }}</h3>
              <p class="card-desc" v-if="hw.description">{{ hw.description }}</p>
              <div class="card-meta">
                <span class="meta-item">
                  <el-icon><Collection /></el-icon> {{ getSubjectName(hw.subject_id) }}
                </span>
                <span class="meta-item">
                  <el-icon><Document /></el-icon> {{ hw.question_count || 0 }}题
                </span>
                <span class="meta-item deadline-item" :class="{ 'deadline-expired': isExpired(hw.deadline), 'deadline-soon': isSoon(hw.deadline) }" v-if="hw.deadline">
                  <el-icon><AlarmClock /></el-icon> 截止：{{ formatDate(hw.deadline) }}
                </span>
                <span class="meta-item" v-if="hw.allow_resubmit">
                  <el-icon><RefreshRight /></el-icon> 可重做
                </span>
              </div>
            </div>

            <div class="card-actions">
              <!-- 已完成 -->
              <template v-if="hw.my_best_score !== null && hw.my_best_score !== undefined">
                <div class="score-display" :class="{ passed: hw.my_best_score >= (hw.pass_score || 60) }">
                  <span class="score-value">{{ hw.my_best_score }}</span>
                  <span class="score-label">最高分</span>
                  <el-tag :type="hw.my_best_score >= (hw.pass_score || 60) ? 'success' : 'danger'" size="small">
                    {{ hw.my_best_score >= (hw.pass_score || 60) ? '已通过' : '未通过' }}
                  </el-tag>
                </div>
                <div class="action-btns">
                  <el-button v-if="hw.allow_resubmit" type="primary" @click="startHomework(hw.id)">重新做</el-button>
                  <el-button @click="viewResult(hw.id)">查看结果</el-button>
                </div>
              </template>
              <!-- 已过期未完成 -->
              <template v-else-if="isExpired(hw.deadline)">
                <el-tag type="danger" size="large">已截止</el-tag>
              </template>
              <!-- 未完成 -->
              <template v-else>
                <el-button type="primary" size="large" @click="startHomework(hw.id)">
                  <el-icon><EditPen /></el-icon> 开始做作业
                </el-button>
              </template>
            </div>
          </div>
        </el-card>
      </div>

      <el-empty v-else description="暂无作业" />

      <!-- 我的作业记录 -->
      <div class="records-section" v-if="records.length">
        <h3 class="section-title">📊 我的作业记录</h3>
        <el-table :data="records" stripe border class="records-table">
          <el-table-column prop="homework_title" label="作业名称" min-width="160" show-overflow-tooltip />
          <el-table-column prop="score" label="分数" width="80" align="center">
            <template #default="{ row }">
              <span :class="{ 'text-success': row.passed, 'text-danger': !row.passed }">{{ row.score }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="total_score" label="满分" width="80" align="center" />
          <el-table-column label="正确率" width="90" align="center">
            <template #default="{ row }">
              {{ row.correct_count && row.total_count ? Math.round(row.correct_count / row.total_count * 100) + '%' : '-' }}
            </template>
          </el-table-column>
          <el-table-column label="用时" width="100" align="center">
            <template #default="{ row }">
              {{ formatDuration(row.time_spent_seconds) }}
            </template>
          </el-table-column>
          <el-table-column label="状态" width="80" align="center">
            <template #default="{ row }">
              <el-tag :type="row.passed ? 'success' : 'danger'" size="small">
                {{ row.passed ? '通过' : '未通过' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="完成时间" width="160" align="center">
            <template #default="{ row }">
              {{ formatDate(row.completed_at) }}
            </template>
          </el-table-column>
          <el-table-column label="操作" width="90" align="center">
            <template #default="{ row }">
              <el-button type="primary" link size="small" @click="viewResult(row.homework_id)">详情</el-button>
            </template>
          </el-table-column>
        </el-table>

        <div class="pagination-wrap" v-if="recordTotal > recordPageSize">
          <el-pagination
            v-model:current-page="recordPage"
            :page-size="recordPageSize"
            :total="recordTotal"
            layout="prev, pager, next"
            @current-change="loadRecords"
          />
        </div>
      </div>
    </template>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Collection, Document, AlarmClock, RefreshRight, EditPen } from '@element-plus/icons-vue'
import { getHomeworks, startHomework as startHomeworkApi, getMyHomeworkRecords, getSubjects } from '@/api'

const router = useRouter()
const loading = ref(false)
const homeworks = ref([])
const subjects = ref([])
const records = ref([])
const recordPage = ref(1)
const recordPageSize = ref(10)
const recordTotal = ref(0)

function getSubjectName(subjectId) {
  const s = subjects.value.find(item => item.id === subjectId)
  return s ? s.name : '未知'
}

function formatDate(dateStr) {
  if (!dateStr) return '-'
  const d = new Date(dateStr)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')} ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
}

function isExpired(deadline) {
  if (!deadline) return false
  return new Date(deadline) < new Date()
}

function isSoon(deadline) {
  if (!deadline) return false
  const diff = new Date(deadline) - new Date()
  return diff > 0 && diff < 24 * 60 * 60 * 1000 // 24小时内
}

function formatDuration(seconds) {
  if (!seconds) return '-'
  const m = Math.floor(seconds / 60)
  const s = seconds % 60
  return `${m}分${s}秒`
}

async function loadSubjects() {
  try {
    const res = await getSubjects()
    subjects.value = Array.isArray(res) ? res : res.data || res.items || []
  } catch (e) { console.error(e) }
}

async function loadHomeworks() {
  loading.value = true
  try {
    const res = await getHomeworks({ page: 1, page_size: 50 })
    homeworks.value = Array.isArray(res) ? res : res.items || res.data || []
  } catch (e) {
    console.error('加载作业列表失败', e)
  } finally {
    loading.value = false
  }
}

async function loadRecords() {
  try {
    const res = await getMyHomeworkRecords({ page: recordPage.value, page_size: recordPageSize.value })
    records.value = Array.isArray(res) ? res : res.items || res.data || []
    recordTotal.value = res.total || records.value.length
  } catch (e) {
    console.error('加载作业记录失败', e)
  }
}

async function startHomework(homeworkId) {
  try {
    const res = await startHomeworkApi(homeworkId)
    router.push(`/student/homework-taking/${homeworkId}`)
  } catch (e) {
    console.error('开始做作业失败', e)
  }
}

function viewResult(homeworkId) {
  router.push(`/student/homework-result/${homeworkId}`)
}

onMounted(() => {
  loadSubjects()
  loadHomeworks()
  loadRecords()
})
</script>

<style scoped>
.exam-page {
  padding: 0 4px;
}
.page-header {
  margin-bottom: 20px;
}
.page-title {
  font-size: 22px;
  font-weight: 600;
  margin: 0 0 4px 0;
}
.page-desc {
  color: var(--el-text-color-secondary);
  font-size: 14px;
  margin: 0;
}
.loading-state {
  padding: 20px 0;
}
.exam-cards {
  display: flex;
  flex-direction: column;
  gap: 14px;
  margin-bottom: 28px;
}
.exam-card :deep(.el-card__body) {
  padding: 18px 20px;
}
.card-body {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 20px;
}
.card-title {
  font-size: 17px;
  font-weight: 600;
  margin: 0 0 6px 0;
  color: var(--el-text-color-primary);
}
.card-desc {
  font-size: 13px;
  color: var(--el-text-color-secondary);
  margin: 0 0 10px 0;
  line-height: 1.5;
}
.card-meta {
  display: flex;
  gap: 16px;
  flex-wrap: wrap;
}
.meta-item {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 13px;
  color: var(--el-text-color-regular);
}
.deadline-expired {
  color: var(--el-color-danger) !important;
  font-weight: 600;
}
.deadline-soon {
  color: var(--el-color-warning) !important;
  font-weight: 500;
}
.card-actions {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 10px;
  flex-shrink: 0;
}
.score-display {
  text-align: center;
  padding: 6px 12px;
  border-radius: 8px;
  background: #fef0f0;
}
.score-display.passed {
  background: #f0f9eb;
}
.score-value {
  display: block;
  font-size: 28px;
  font-weight: 700;
  color: var(--el-color-danger);
}
.score-display.passed .score-value {
  color: var(--el-color-success);
}
.score-label {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}
.action-btns {
  display: flex;
  gap: 8px;
}
.records-section {
  margin-top: 8px;
}
.section-title {
  font-size: 17px;
  font-weight: 600;
  margin: 0 0 12px 0;
}
.records-table {
  width: 100%;
}
.pagination-wrap {
  display: flex;
  justify-content: center;
  margin-top: 14px;
}
.text-success {
  color: var(--el-color-success);
  font-weight: 600;
}
.text-danger {
  color: var(--el-color-danger);
  font-weight: 600;
}
</style>
