<template>
  <div class="homework-page">
    <div class="page-header">
      <h2 class="page-title">作业管理</h2>
      <p class="page-desc">创建和管理作业，查看学生完成情况</p>
      <el-button type="primary" @click="openCreateDialog">
        <el-icon><Plus /></el-icon> 创建作业
      </el-button>
    </div>

    <div v-if="loading" class="loading-state">
      <el-skeleton :rows="5" animated />
    </div>

    <template v-else>
      <!-- 作业列表 -->
      <el-table :data="homeworks" stripe border class="hw-table" v-if="homeworks.length">
        <el-table-column prop="title" label="作业名称" min-width="180" show-overflow-tooltip />
        <el-table-column label="科目" width="100" align="center">
          <template #default="{ row }">
            {{ getSubjectName(row.subject_id) }}
          </template>
        </el-table-column>
        <el-table-column prop="question_count" label="题数" width="70" align="center" />
        <el-table-column label="截止时间" width="160" align="center">
          <template #default="{ row }">
            <span v-if="row.deadline" :class="{ 'text-danger': isExpired(row.deadline) }">
              {{ formatDateTime(row.deadline) }}
            </span>
            <span v-else>-</span>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="90" align="center">
          <template #default="{ row }">
            <el-tag :type="row.is_published ? 'success' : 'info'" size="small">
              {{ row.is_published ? '已发布' : '草稿' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="完成情况" width="100" align="center">
          <template #default="{ row }">
            {{ row.submitted_count || 0 }} / {{ row.total_students || 0 }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="220" align="center" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" link size="small" @click="viewSubmissions(row)">查看</el-button>
            <el-button
              v-if="!row.is_published"
              type="success" link size="small"
              @click="publishHw(row.id)"
            >发布</el-button>
            <el-button
              v-else
              type="warning" link size="small"
              @click="unpublishHw(row.id)"
            >取消发布</el-button>
            <el-button type="danger" link size="small" @click="deleteHw(row.id)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>

      <el-empty v-else description="暂无作业，点击上方按钮创建" />

      <!-- 分页 -->
      <div class="pagination-wrap" v-if="total > pageSize">
        <el-pagination
          v-model:current-page="currentPage"
          :page-size="pageSize"
          :total="total"
          layout="prev, pager, next"
          @current-change="loadHomeworks"
        />
      </div>
    </template>

    <!-- 创建作业对话框 -->
    <el-dialog
      v-model="createDialogVisible"
      title="创建作业"
      width="600px"
      :close-on-click-modal="false"
      class="create-dialog"
    >
      <el-form :model="createForm" label-width="100px" :rules="formRules" ref="createFormRef">
        <el-form-item label="作业标题" prop="title">
          <el-input v-model="createForm.title" placeholder="输入作业标题" maxlength="100" show-word-limit />
        </el-form-item>
        <el-form-item label="作业描述" prop="description">
          <el-input v-model="createForm.description" type="textarea" :rows="3" placeholder="简要描述作业内容（可选）" />
        </el-form-item>
        <el-form-item label="选择科目" prop="subject_id">
          <el-select v-model="createForm.subject_id" placeholder="选择科目" style="width: 100%" @change="onSubjectChange">
            <el-option
              v-for="s in subjects"
              :key="s.id"
              :label="s.name"
              :value="s.id"
            />
          </el-select>
        </el-form-item>

        <!-- 选题模式 -->
        <el-form-item label="选题方式">
          <el-radio-group v-model="createForm.select_mode">
            <el-radio value="manual">手动选题</el-radio>
            <el-radio value="random">随机出题</el-radio>
          </el-radio-group>
        </el-form-item>

        <!-- 手动选题：从题库选 -->
        <el-form-item v-if="createForm.select_mode === 'manual'" label="选择题目">
          <div class="question-select-area">
            <div class="qs-filters">
              <el-select v-model="qsFilter.difficulty" placeholder="难度" clearable style="width: 120px">
                <el-option label="简单" value="1" />
                <el-option label="中等" value="2" />
                <el-option label="困难" value="3" />
              </el-select>
              <el-select v-model="qsFilter.type" placeholder="题型" clearable style="width: 130px">
                <el-option label="单选题" value="single_choice" />
                <el-option label="多选题" value="multi_choice" />
                <el-option label="判断题" value="true_false" />
                <el-option label="填空题" value="fill_blank" />
                <el-option label="计算题" value="calculation" />
              </el-select>
              <el-button size="small" @click="loadQuestions">搜索题目</el-button>
            </div>
            <div class="qs-selected-count">
              已选 {{ selectedQuestionIds.length }} 题
            </div>
            <div class="qs-list" v-if="availableQuestions.length">
              <div
                v-for="q in availableQuestions"
                :key="q.id"
                class="qs-item"
                :class="{ selected: selectedQuestionIds.includes(q.id) }"
                @click="toggleQuestion(q.id)"
              >
                <el-checkbox :model-value="selectedQuestionIds.includes(q.id)" @click.stop />
                <span class="qs-text"><MarkdownKatex :content="q.question_text" inline /></span>
                <el-tag size="small" type="info">{{ q.question_type }}</el-tag>
              </div>
            </div>
            <el-empty v-else-if="createForm.subject_id" description="暂无题目，请调整筛选条件" :image-size="60" />
            <el-empty v-else description="请先选择科目" :image-size="60" />
          </div>
        </el-form-item>

        <!-- 随机出题 -->
        <el-form-item v-if="createForm.select_mode === 'random'" label="出题数量" prop="random_count">
          <el-input-number v-model="createForm.random_count" :min="1" :max="50" />
        </el-form-item>
        <el-form-item v-if="createForm.select_mode === 'random'" label="难度筛选">
          <el-select v-model="createForm.random_difficulty" placeholder="不限" clearable style="width: 200px">
            <el-option label="简单" value="1" />
            <el-option label="中等" value="2" />
            <el-option label="困难" value="3" />
          </el-select>
        </el-form-item>

        <el-form-item label="截止时间">
          <el-date-picker
            v-model="createForm.deadline"
            type="datetime"
            placeholder="选择截止时间（可选）"
            style="width: 100%"
            value-format="YYYY-MM-DDTHH:mm:ss"
          />
        </el-form-item>
        <el-form-item label="允许重做">
          <el-switch v-model="createForm.allow_resubmit" />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="createDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="doCreateHomework" :loading="creating">创建</el-button>
      </template>
    </el-dialog>

    <!-- 学生完成情况对话框 -->
    <el-dialog
      v-model="submissionDialogVisible"
      :title="`${currentHomework?.title || ''} - 完成情况`"
      width="700px"
    >
      <el-table :data="submissions" stripe border size="small">
        <el-table-column prop="username" label="学生姓名" min-width="120" />
        <el-table-column prop="score" label="分数" width="80" align="center">
          <template #default="{ row }">
            <span :class="{ 'text-success': row.passed, 'text-danger': !row.passed }">
              {{ row.score !== null && row.score !== undefined ? row.score : '未提交' }}
            </span>
          </template>
        </el-table-column>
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
        <el-table-column label="完成时间" width="160" align="center">
          <template #default="{ row }">
            {{ formatDateTime(row.completed_at) }}
          </template>
        </el-table-column>
      </el-table>

      <template #footer>
        <el-button @click="submissionDialogVisible = false">关闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import MarkdownKatex from '@/components/MarkdownKatex.vue'
import {
  getHomeworks, createHomework, publishHomework, unpublishHomework,
  deleteHomework as deleteHomeworkApi, getHomeworkSubmissions,
  getSubjects, getQuestions
} from '@/api'

const loading = ref(false)
const creating = ref(false)
const homeworks = ref([])
const subjects = ref([])
const currentPage = ref(1)
const pageSize = ref(20)
const total = ref(0)

// 创建表单
const createDialogVisible = ref(false)
const createFormRef = ref(null)
const createForm = reactive({
  title: '',
  description: '',
  subject_id: null,
  select_mode: 'manual',
  question_ids: [],
  random_count: 10,
  random_difficulty: null,
  deadline: null,
  allow_resubmit: false
})

const formRules = {
  title: [{ required: true, message: '请输入作业标题', trigger: 'blur' }],
  subject_id: [{ required: true, message: '请选择科目', trigger: 'change' }]
}

// 题目选择
const availableQuestions = ref([])
const selectedQuestionIds = ref([])
const qsFilter = reactive({ difficulty: '', type: '' })

// 提交情况
const submissionDialogVisible = ref(false)
const submissions = ref([])
const currentHomework = ref(null)

function getSubjectName(subjectId) {
  const s = subjects.value.find(item => item.id === subjectId)
  return s ? s.name : '-'
}

function formatDateTime(dateStr) {
  if (!dateStr) return '-'
  const d = new Date(dateStr)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')} ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
}

function formatDuration(seconds) {
  if (!seconds) return '-'
  const m = Math.floor(seconds / 60)
  const s = seconds % 60
  return `${m}分${s}秒`
}

function isExpired(deadline) {
  if (!deadline) return false
  return new Date(deadline) < new Date()
}

function openCreateDialog() {
  createForm.title = ''
  createForm.description = ''
  createForm.subject_id = null
  createForm.select_mode = 'manual'
  createForm.question_ids = []
  createForm.random_count = 10
  createForm.random_difficulty = null
  createForm.deadline = null
  createForm.allow_resubmit = false
  selectedQuestionIds.value = []
  availableQuestions.value = []
  createDialogVisible.value = true
}

function onSubjectChange() {
  selectedQuestionIds.value = []
  availableQuestions.value = []
  if (createForm.select_mode === 'manual') {
    loadQuestions()
  }
}

async function loadQuestions() {
  if (!createForm.subject_id) return
  try {
    const params = { subject_id: createForm.subject_id, page_size: 50, is_active: true }
    if (qsFilter.difficulty) params.difficulty = qsFilter.difficulty
    if (qsFilter.type) params.question_type = qsFilter.type
    const res = await getQuestions(params)
    availableQuestions.value = Array.isArray(res) ? res : res.items || res.data || []
  } catch (e) {
    console.error('加载题目失败', e)
  }
}

function toggleQuestion(qId) {
  const idx = selectedQuestionIds.value.indexOf(qId)
  if (idx >= 0) {
    selectedQuestionIds.value.splice(idx, 1)
  } else {
    selectedQuestionIds.value.push(qId)
  }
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
    const res = await getHomeworks({ page: currentPage.value, page_size: pageSize.value })
    homeworks.value = Array.isArray(res) ? res : res.items || res.data || []
    total.value = res.total || homeworks.value.length
  } catch (e) {
    console.error('加载作业列表失败', e)
  } finally {
    loading.value = false
  }
}

async function doCreateHomework() {
  if (!createFormRef.value) return
  try {
    await createFormRef.value.validate()
  } catch {
    return
  }

  const data = {
    title: createForm.title,
    description: createForm.description,
    subject_id: createForm.subject_id,
    deadline: createForm.deadline,
    allow_resubmit: createForm.allow_resubmit
  }

  if (createForm.select_mode === 'manual') {
    if (!selectedQuestionIds.value.length) {
      ElMessage.warning('请至少选择一道题目')
      return
    }
    data.question_ids = selectedQuestionIds.value
  } else {
    data.random_count = createForm.random_count
    data.random_difficulty = createForm.random_difficulty
  }

  creating.value = true
  try {
    await createHomework(data)
    ElMessage.success('作业创建成功')
    createDialogVisible.value = false
    loadHomeworks()
  } catch (e) {
    console.error('创建作业失败', e)
  } finally {
    creating.value = false
  }
}

async function publishHw(id) {
  try {
    await publishHomework(id)
    ElMessage.success('已发布')
    loadHomeworks()
  } catch (e) {
    console.error('发布失败', e)
  }
}

async function unpublishHw(id) {
  try {
    await unpublishHomework(id)
    ElMessage.success('已取消发布')
    loadHomeworks()
  } catch (e) {
    console.error('取消发布失败', e)
  }
}

async function deleteHw(id) {
  try {
    await ElMessageBox.confirm('确定删除此作业？删除后不可恢复', '确认删除', {
      confirmButtonText: '确认删除',
      cancelButtonText: '取消',
      type: 'warning'
    })
    await deleteHomeworkApi(id)
    ElMessage.success('已删除')
    loadHomeworks()
  } catch (e) {
    // 用户取消或删除失败
  }
}

async function viewSubmissions(hw) {
  currentHomework.value = hw
  submissionDialogVisible.value = true
  try {
    const res = await getHomeworkSubmissions(hw.id)
    submissions.value = Array.isArray(res) ? res : res.data || res.items || []
  } catch (e) {
    console.error('加载完成情况失败', e)
    submissions.value = []
  }
}

onMounted(() => {
  loadSubjects()
  loadHomeworks()
})
</script>

<style scoped>
.homework-page {
  padding: 0 4px;
}
.page-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  margin-bottom: 20px;
}
.page-header .page-title {
  margin: 0;
}
.page-header .page-desc {
  margin: 4px 0 0;
}
.page-title {
  font-size: 22px;
  font-weight: 600;
}
.page-desc {
  color: var(--el-text-color-secondary);
  font-size: 14px;
}
.loading-state {
  padding: 20px 0;
}
.hw-table {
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

/* 题目选择区域 */
.question-select-area {
  border: 1px solid var(--el-border-color);
  border-radius: 8px;
  padding: 12px;
  max-height: 300px;
  overflow-y: auto;
}
.qs-filters {
  display: flex;
  gap: 8px;
  margin-bottom: 10px;
  flex-wrap: wrap;
}
.qs-selected-count {
  font-size: 13px;
  color: var(--el-color-primary);
  margin-bottom: 8px;
  font-weight: 500;
}
.qs-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.qs-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 10px;
  border-radius: 6px;
  cursor: pointer;
  transition: background 0.2s;
  border: 1px solid transparent;
}
.qs-item:hover {
  background: var(--el-fill-color-light);
}
.qs-item.selected {
  background: var(--el-color-primary-light-9);
  border-color: var(--el-color-primary-light-5);
}
.qs-text {
  flex: 1;
  font-size: 13px;
  line-height: 1.4;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* 移动端适配 */
@media (max-width: 767px) {
  .page-header {
    flex-direction: column;
  }
  .create-dialog :deep(.el-dialog) {
    width: 95% !important;
    margin: 10px auto !important;
  }
}
</style>
