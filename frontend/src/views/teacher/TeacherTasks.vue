<template>
  <div class="teacher-tasks">
    <!-- 加载态 -->
    <div v-if="loading" class="loading-state">
      <el-skeleton :rows="6" animated />
    </div>

    <template v-else>
      <!-- 顶部 -->
      <div class="page-header">
        <div>
          <h2 class="page-title">📝 学习任务</h2>
          <p class="date-text">为学生布置和管理学习任务</p>
        </div>
        <el-button type="primary" @click="showCreateDialog = true">
          ➕ 创建任务
        </el-button>
      </div>

      <!-- 任务列表 -->
      <el-card shadow="hover">
        <el-table :data="taskList" style="width: 100%;" empty-text="暂无学习任务">
          <el-table-column prop="title" label="任务标题" min-width="160" />
          <el-table-column prop="class_name" label="班级" width="140">
            <template #default="{ row }">
              {{ row.class_name || '未知班级' }}
            </template>
          </el-table-column>
          <el-table-column prop="deadline" label="截止时间" width="160">
            <template #default="{ row }">
              {{ formatDate(row.deadline) }}
            </template>
          </el-table-column>
          <el-table-column label="完成进度" width="200">
            <template #default="{ row }">
              <div class="progress-row">
                <el-progress
                  :percentage="calcProgress(row)"
                  :stroke-width="10"
                  :color="calcProgress(row) >= 80 ? '#67c23a' : calcProgress(row) >= 50 ? '#e6a23c' : '#f56c6c'"
                />
                <span class="progress-text">{{ row.completed_count || 0 }}/{{ row.total_count || 0 }}</span>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="180" fixed="right">
            <template #default="{ row }">
              <el-button size="small" text type="primary" @click="showProgress(row)">查看进度</el-button>
              <el-button size="small" text type="danger" @click="handleDeleteTask(row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-card>

      <!-- 创建任务弹窗 -->
      <el-dialog
        v-model="showCreateDialog"
        title="创建学习任务"
        width="560px"
        destroy-on-close
      >
        <el-form :model="taskForm" :rules="taskRules" ref="taskFormRef" label-width="100px">
          <el-form-item label="选择班级" prop="class_id">
            <el-select v-model="taskForm.class_id" placeholder="选择班级" style="width: 100%;">
              <el-option
                v-for="cls in classOptions"
                :key="cls.id"
                :label="cls.name"
                :value="cls.id"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="任务标题" prop="title">
            <el-input v-model="taskForm.title" placeholder="例如：完成数学第三章练习" />
          </el-form-item>
          <el-form-item label="任务描述">
            <el-input v-model="taskForm.description" type="textarea" :rows="3" placeholder="任务详细描述（可选）" />
          </el-form-item>
          <el-form-item label="截止时间" prop="deadline">
            <el-date-picker
              v-model="taskForm.deadline"
              type="datetime"
              placeholder="选择截止时间"
              style="width: 100%;"
            />
          </el-form-item>
        </el-form>
        <template #footer>
          <el-button @click="showCreateDialog = false">取消</el-button>
          <el-button type="primary" @click="handleCreateTask" :loading="creating">发布任务</el-button>
        </template>
      </el-dialog>

      <!-- 查看进度弹窗 -->
      <el-dialog
        v-model="showProgressDialog"
        title="任务完成进度"
        width="600px"
        destroy-on-close
      >
        <div v-if="progressLoading" style="padding: 20px;">
          <el-skeleton :rows="4" animated />
        </div>
        <el-table v-else :data="progressData" style="width: 100%;" border empty-text="暂无进度数据">
          <el-table-column prop="username" label="学生姓名" />
          <el-table-column prop="status" label="状态" width="100">
            <template #default="{ row }">
              <el-tag :type="row.status === 'completed' ? 'success' : row.status === 'in_progress' ? 'warning' : 'info'" size="small">
                {{ row.status === 'completed' ? '已完成' : row.status === 'in_progress' ? '进行中' : '未开始' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="completed_at" label="完成时间" width="160">
            <template #default="{ row }">
              {{ row.completed_at ? formatDate(row.completed_at) : '-' }}
            </template>
          </el-table-column>
        </el-table>
      </el-dialog>
    </template>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  getTeacherTasks, createTask, deleteTask, getTaskProgress,
  getTeacherClasses
} from '@/api'

const taskFormRef = ref(null)
const showCreateDialog = ref(false)
const showProgressDialog = ref(false)
const progressData = ref([])
const progressLoading = ref(false)
const loading = ref(false)
const creating = ref(false)
const classOptions = ref([])

const taskForm = ref({
  class_id: null,
  title: '',
  description: '',
  deadline: null
})

const taskRules = {
  class_id: [{ required: true, message: '请选择班级', trigger: 'change' }],
  title: [{ required: true, message: '请输入任务标题', trigger: 'blur' }],
  deadline: [{ required: true, message: '请选择截止时间', trigger: 'change' }]
}

const taskList = ref([])

function formatDate(dateStr) {
  if (!dateStr) return '-'
  try { return new Date(dateStr).toLocaleString() } catch { return dateStr }
}

function calcProgress(row) {
  const total = row.total_count || 0
  if (total === 0) return 0
  return Math.round((row.completed_count || 0) / total * 100)
}

async function loadClasses() {
  try {
    const res = await getTeacherClasses()
    classOptions.value = Array.isArray(res) ? res : res?.classes || []
  } catch {
    classOptions.value = []
  }
}

async function loadTasks() {
  loading.value = true
  try {
    const res = await getTeacherTasks()
    taskList.value = Array.isArray(res) ? res : res?.tasks || []
  } catch (err) {
    console.error('加载任务失败:', err)
    ElMessage.error('加载任务列表失败')
  } finally {
    loading.value = false
  }
}

async function showProgress(row) {
  progressData.value = []
  progressLoading.value = true
  showProgressDialog.value = true
  try {
    const res = await getTaskProgress(row.id)
    progressData.value = Array.isArray(res) ? res : res?.progress || []
  } catch (err) {
    console.error('加载进度失败:', err)
    ElMessage.error('加载进度数据失败')
  } finally {
    progressLoading.value = false
  }
}

async function handleDeleteTask(row) {
  try {
    await ElMessageBox.confirm(
      `确定要删除任务「${row.title}」吗？`,
      '确认删除',
      { confirmButtonText: '确认删除', cancelButtonText: '取消', type: 'warning' }
    )
    await deleteTask(row.id)
    const idx = taskList.value.findIndex(t => t.id === row.id)
    if (idx !== -1) taskList.value.splice(idx, 1)
    ElMessage.success('任务已删除')
  } catch (err) {
    if (err !== 'cancel' && err?.toString?.() !== 'cancel') {
      console.error('删除失败:', err)
    }
  }
}

async function handleCreateTask() {
  if (!taskFormRef.value) return
  try {
    await taskFormRef.value.validate()
    creating.value = true
    await createTask({
      class_id: taskForm.value.class_id,
      title: taskForm.value.title,
      description: taskForm.value.description,
      deadline: taskForm.value.deadline ? new Date(taskForm.value.deadline).toISOString() : null
    })
    showCreateDialog.value = false
    taskForm.value = { class_id: null, title: '', description: '', deadline: null }
    ElMessage.success('任务创建成功')
    await loadTasks()
  } catch (err) {
    console.error('创建任务失败:', err)
    if (err !== false) {
      ElMessage.error('创建任务失败，请稍后重试')
    }
  } finally {
    creating.value = false
  }
}

onMounted(() => {
  loadClasses()
  loadTasks()
})
</script>

<style scoped>
.teacher-tasks {
  padding: 4px;
}

.loading-state {
  padding: 40px 0;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: 20px;
  flex-wrap: wrap;
  gap: 12px;
}

.page-title {
  margin: 0 0 4px;
  font-size: 22px;
  color: var(--text-primary);
}

.date-text {
  margin: 0;
  font-size: 13px;
  color: var(--text-secondary);
}

.progress-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.progress-row .el-progress {
  flex: 1;
}

.progress-text {
  font-size: 12px;
  color: var(--text-secondary);
  white-space: nowrap;
}

@media (max-width: 767px) {
  .page-header {
    flex-direction: column;
  }
}
</style>
