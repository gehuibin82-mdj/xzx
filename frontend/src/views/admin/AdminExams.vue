<template>
  <div class="page">
    <div class="page-header">
      <h2 class="page-title">📋 考试管理</h2>
      <div class="header-actions">
        <el-button type="primary" @click="openCreateDialog">
          <el-icon><Plus /></el-icon> 创建考试
        </el-button>
      </div>
    </div>

    <!-- 筛选栏 -->
    <div class="filter-bar">
      <el-select v-model="filter.subjectId" placeholder="全部科目" clearable style="width:140px" @change="loadExams">
        <el-option v-for="s in subjects" :key="s.id" :label="getSubjectLabel(s)" :value="s.id" />
      </el-select>
      <el-select v-model="filter.status" placeholder="全部状态" clearable style="width:120px" @change="loadExams">
        <el-option label="草稿" value="draft" />
        <el-option label="已发布" value="published" />
      </el-select>
    </div>

    <!-- 考试列表 -->
    <el-table :data="exams" stripe border v-loading="loading" class="exam-table">
      <el-table-column prop="id" label="ID" width="60" />
      <el-table-column prop="title" label="考试标题" min-width="180" show-overflow-tooltip />
      <el-table-column label="科目" width="100">
        <template #default="{ row }">
          {{ getSubjectName(row.subject_id) }}
        </template>
      </el-table-column>
      <el-table-column prop="duration_minutes" label="时长(分钟)" width="100" align="center" />
      <el-table-column label="题目数" width="80" align="center">
        <template #default="{ row }">
          {{ row.question_count || 0 }}
        </template>
      </el-table-column>
      <el-table-column prop="pass_score" label="及格分" width="80" align="center" />
      <el-table-column label="状态" width="90" align="center">
        <template #default="{ row }">
          <el-tag :type="row.status === 'published' ? 'success' : 'info'" size="small">
            {{ row.status === 'published' ? '已发布' : '草稿' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="创建时间" width="170" align="center">
        <template #default="{ row }">
          {{ formatDate(row.created_at) }}
        </template>
      </el-table-column>
      <el-table-column label="操作" width="200" align="center" fixed="right">
        <template #default="{ row }">
          <el-button type="primary" link size="small" @click="openEditDialog(row)">编辑</el-button>
          <el-button
            v-if="row.status === 'draft'"
            type="success"
            link
            size="small"
            @click="handlePublish(row)"
          >发布</el-button>
          <el-button
            v-else
            type="warning"
            link
            size="small"
            @click="handlePublish(row)"
          >取消发布</el-button>
          <el-button type="danger" link size="small" @click="handleDelete(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- 分页 -->
    <div class="pagination-wrap" v-if="total > pageSize">
      <el-pagination
        v-model:current-page="currentPage"
        :page-size="pageSize"
        :total="total"
        layout="prev, pager, next"
        @current-change="loadExams"
      />
    </div>

    <!-- 创建/编辑对话框 -->
    <el-dialog
      v-model="dialogVisible"
      :title="isEditing ? '编辑考试' : '创建考试'"
      :width="isMobile ? '98%' : '720px'"
      :fullscreen="isMobile"
      :close-on-click-modal="false"
      destroy-on-close
    >
      <el-form :model="form" :rules="formRules" ref="formRef" label-width="100px">
        <el-form-item label="考试标题" prop="title">
          <el-input v-model="form.title" placeholder="请输入考试标题" maxlength="100" show-word-limit />
        </el-form-item>
        <el-form-item label="考试描述">
          <el-input v-model="form.description" type="textarea" :rows="3" placeholder="考试描述（选填）" />
        </el-form-item>
        <el-form-item label="选择科目" prop="subject_id">
          <el-select v-model="form.subject_id" placeholder="请选择科目" style="width:100%" @change="onSubjectChange">
            <el-option v-for="s in subjects" :key="s.id" :label="getSubjectLabel(s)" :value="s.id" />
          </el-select>
        </el-form-item>
        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="考试时长" prop="duration_minutes">
              <el-input-number v-model="form.duration_minutes" :min="1" :max="180" :step="5" style="width:100%" />
              <div class="form-tip">分钟</div>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="及格分数" prop="pass_score">
              <el-input-number v-model="form.pass_score" :min="0" :max="100" :step="10" style="width:100%" />
            </el-form-item>
          </el-col>
        </el-row>

        <!-- 选择题目 -->
        <el-form-item label="选择题目">
          <div class="question-picker">
            <div class="picker-toolbar">
              <el-select v-model="pickerFilter.difficulty" placeholder="难度" clearable size="small" style="width:100px">
                <el-option v-for="n in 5" :key="n" :label="`${n}星`" :value="n" />
              </el-select>
              <el-button size="small" @click="loadAvailableQuestions">筛选</el-button>
              <el-button size="small" type="primary" link @click="toggleSelectAll">
                {{ isAllSelected ? '取消全选' : '全选当前' }}
              </el-button>
              <span class="selected-count">已选 {{ form.question_ids.length }} 题</span>
            </div>
            <div class="picker-list">
              <el-checkbox-group v-model="form.question_ids" v-if="availableQuestions.length">
                <div v-for="q in availableQuestions" :key="q.id" class="picker-item">
                  <el-checkbox :label="q.id" :value="q.id">
                    <span class="picker-q-text">{{ truncate(q.question_text, 50) }}</span>
                    <el-tag size="small" type="info" style="margin-left:6px">{{ q.difficulty }}星</el-tag>
                  </el-checkbox>
                </div>
              </el-checkbox-group>
              <el-empty v-else description="请先选择科目" :image-size="60" />
            </div>
          </div>
        </el-form-item>

        <el-form-item label="题目分值" prop="question_score">
          <el-input-number v-model="form.question_score" :min="1" :max="50" style="width:200px" />
          <div class="form-tip">统一分值，总分 = 题数 × 分值</div>
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="handleSubmit">
          {{ isEditing ? '保存修改' : '创建考试' }}
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, computed, onUnmounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import {
  getHomeworks, createHomework, updateHomework, deleteHomework, publishHomework,
  getSubjects, getQuestions
} from '@/api'

const loading = ref(false)
const submitting = ref(false)
const exams = ref([])
const subjects = ref([])

// 响应式检测
const isMobile = ref(window.innerWidth < 768)
function checkMobile() { isMobile.value = window.innerWidth < 768 }
onMounted(() => {
  window.addEventListener('resize', checkMobile)
})
onUnmounted(() => {
  window.removeEventListener('resize', checkMobile)
})

const stageLabels = { primary: '小学', middle: '初中', high: '高中' }
const getSubjectLabel = (subject) => {
  const prefix = stageLabels[subject.stage] || ''
  return prefix ? `${prefix}${subject.name}` : subject.name
}

const currentPage = ref(1)
const pageSize = ref(20)
const total = ref(0)

const filter = reactive({ subjectId: null, status: null })

// 对话框
const dialogVisible = ref(false)
const isEditing = ref(false)
const editingId = ref(null)
const formRef = ref(null)
const availableQuestions = ref([])
const pickerFilter = reactive({ difficulty: null })

const defaultForm = () => ({
  title: '',
  description: '',
  subject_id: null,
  duration_minutes: 30,
  pass_score: 60,
  question_ids: [],
  question_score: 5
})

const form = reactive(defaultForm())

const formRules = {
  title: [{ required: true, message: '请输入考试标题', trigger: 'blur' }],
  subject_id: [{ required: true, message: '请选择科目', trigger: 'change' }],
  duration_minutes: [{ required: true, message: '请设置时长', trigger: 'blur' }],
  pass_score: [{ required: true, message: '请设置及格分', trigger: 'blur' }]
}

// 全选判断
const isAllSelected = computed(() => {
  if (!availableQuestions.value.length) return false
  return availableQuestions.value.every(q => form.question_ids.includes(q.id))
})

function truncate(text, len) {
  if (!text) return ''
  return text.length > len ? text.slice(0, len) + '...' : text
}

function formatDate(dateStr) {
  if (!dateStr) return '-'
  const d = new Date(dateStr)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')} ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
}

function getSubjectName(subjectId) {
  const s = subjects.value.find(item => item.id === subjectId)
  return s ? s.name : '-'
}

async function loadSubjects() {
  try {
    const res = await getSubjects()
    subjects.value = Array.isArray(res) ? res : res.data || res.items || []
  } catch (e) {
    console.error('加载科目失败', e)
  }
}

async function loadExams() {
  loading.value = true
  try {
    const params = { page: currentPage.value, page_size: pageSize.value }
    if (filter.subjectId) params.subject_id = filter.subjectId
    const res = await getHomeworks(params)
    exams.value = Array.isArray(res) ? res : res.items || res.data || []
    total.value = res.total || exams.value.length
  } catch (e) {
    console.error('加载考试列表失败', e)
  } finally {
    loading.value = false
  }
}

function openCreateDialog() {
  isEditing.value = false
  editingId.value = null
  Object.assign(form, defaultForm())
  availableQuestions.value = []
  dialogVisible.value = true
}

function openEditDialog(row) {
  isEditing.value = true
  editingId.value = row.id
  Object.assign(form, {
    title: row.title,
    description: row.description || '',
    subject_id: row.subject_id,
    duration_minutes: row.duration_minutes,
    pass_score: row.pass_score,
    question_ids: row.question_ids || [],
    question_score: row.question_score || 5
  })
  dialogVisible.value = true
  // 加载题目
  if (row.subject_id) {
    loadAvailableQuestions()
  }
}

async function onSubjectChange() {
  form.question_ids = []
  pickerFilter.difficulty = null
  if (form.subject_id) {
    await loadAvailableQuestions()
  } else {
    availableQuestions.value = []
  }
}

async function loadAvailableQuestions() {
  if (!form.subject_id) {
    availableQuestions.value = []
    return
  }
  try {
    const params = { subject_id: form.subject_id, page_size: 100, is_active: true }
    if (pickerFilter.difficulty) params.difficulty = pickerFilter.difficulty
    const res = await getQuestions(params)
    availableQuestions.value = Array.isArray(res) ? res : res.items || res.data || []
  } catch (e) {
    console.error('加载题目失败', e)
    availableQuestions.value = []
  }
}

function toggleSelectAll() {
  const ids = availableQuestions.value.map(q => q.id)
  if (isAllSelected.value) {
    // 取消选择当前页的题目
    form.question_ids = form.question_ids.filter(id => !ids.includes(id))
  } else {
    // 合并，去重
    form.question_ids = [...new Set([...form.question_ids, ...ids])]
  }
}

async function handleSubmit() {
  try {
    await formRef.value.validate()
  } catch { return }

  submitting.value = true
  try {
    const payload = { ...form }
    if (isEditing.value) {
      await updateHomework(editingId.value, payload)
      ElMessage.success('作业已更新')
    } else {
      await createHomework(payload)
      ElMessage.success('作业已创建')
    }
    dialogVisible.value = false
    loadExams()
  } catch (e) {
    console.error('保存考试失败', e)
  } finally {
    submitting.value = false
  }
}

async function handlePublish(row) {
  const action = row.status === 'published' ? '取消发布' : '发布'
  try {
    await ElMessageBox.confirm(`确认${action}考试「${row.title}」？`, '提示', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
    await publishHomework(row.id)
    ElMessage.success(`已${action}`)
    loadExams()
  } catch (e) {
    if (e !== 'cancel') console.error(e)
  }
}

async function handleDelete(row) {
  try {
    await ElMessageBox.confirm(`确认删除考试「${row.title}」？此操作不可恢复！`, '警告', {
      confirmButtonText: '删除',
      cancelButtonText: '取消',
      type: 'error'
    })
    await deleteHomework(row.id)
    ElMessage.success('作业已删除')
    loadExams()
  } catch (e) {
    if (e !== 'cancel') console.error(e)
  }
}

onMounted(() => {
  loadSubjects()
  loadExams()
})
</script>

<style scoped>
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}
.page-title {
  font-size: 20px;
  font-weight: 600;
  margin: 0;
}
.filter-bar {
  display: flex;
  gap: 10px;
  margin-bottom: 16px;
  flex-wrap: wrap;
  align-items: center;
}
.exam-table {
  width: 100%;
}
.pagination-wrap {
  display: flex;
  justify-content: center;
  margin-top: 16px;
}
.question-picker {
  width: 100%;
  border: 1px solid var(--el-border-color);
  border-radius: 6px;
  padding: 10px;
}
.picker-toolbar {
  display: flex;
  gap: 8px;
  align-items: center;
  margin-bottom: 10px;
  flex-wrap: wrap;
}
.selected-count {
  margin-left: auto;
  font-size: 13px;
  color: var(--el-color-primary);
  font-weight: 500;
}
.picker-list {
  max-height: 240px;
  overflow-y: auto;
}
.picker-item {
  padding: 4px 0;
}
.picker-item .el-checkbox {
  width: 100%;
}
.picker-q-text {
  font-size: 13px;
  color: var(--el-text-color-regular);
}
.form-tip {
  font-size: 12px;
  color: var(--el-text-color-placeholder);
  margin-top: 2px;
}

/* ===== 移动端响应式适配 ===== */
@media (max-width: 768px) {
  .page { padding: 12px !important; }
  .filter-bar { flex-direction: column; align-items: stretch; }
  .filter-bar .el-select, .filter-bar .el-input { width: 100% !important; }
  .filter-bar > * { margin-bottom: 6px !important; }
  .page-header { flex-direction: column; gap: 10px; align-items: flex-start; }
  .header-actions { width: 100%; display: flex; gap: 8px; }
  .header-actions .el-button { flex: 1; }
  .exam-table { font-size: 13px; }
  .exam-table :deep(th), .exam-table :deep(td) { padding-left: 4px !important; padding-right: 4px !important; }
  .question-picker { max-height: 200px; }
  /* 对话框内两列改为一列 */
  .el-col[span="12"] { width: 100% !important; max-width: 100% !important; }
}
@media (max-width: 480px) {
  .picker-toolbar { flex-direction: column; align-items: stretch; gap: 6px; }
  .selected-count { margin-left: 0 !important; text-align: center; }
}
</style>
