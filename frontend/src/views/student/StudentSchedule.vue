<template>
  <div class="schedule-page">
    <!-- 页头 -->
    <div class="page-header">
      <div class="header-left">
        <el-icon size="24" color="#1a6b3a"><Calendar /></el-icon>
        <h2>我的课程表</h2>
      </div>
      <el-button type="primary" @click="openAddDialog" :icon="Plus">
        添加课程
      </el-button>
    </div>

    <!-- 周视图课程表 -->
    <div class="schedule-grid-wrap">
      <div class="schedule-grid">
        <!-- 表头：周一到周日 -->
        <div class="grid-header time-col"></div>
        <div
          v-for="day in weekDays"
          :key="day.value"
          class="grid-header day-col"
          :class="{ today: day.value === todayIndex }"
        >
          <span class="day-name">{{ day.label }}</span>
          <span class="day-date" v-if="day.value === todayIndex">今天</span>
        </div>

        <!-- 时间行 -->
        <template v-for="slot in timeSlots" :key="slot.time">
          <div class="time-cell">{{ slot.time }}</div>
          <div
            v-for="day in weekDays"
            :key="day.value"
            class="day-cell"
            :class="{ today: day.value === todayIndex }"
          >
            <!-- 该时间段的课程 -->
            <div
              v-for="item in getCellItems(day.value, slot.time)"
              :key="item.id"
              class="course-block"
              :class="item.type"
              :style="{ backgroundColor: item.color + '22', borderColor: item.color }"
              @click="openEditDialog(item)"
            >
              <span class="course-name">{{ item.subject_name }}</span>
              <span class="course-time">{{ item.start_time }}–{{ item.end_time }}</span>
            </div>
          </div>
        </template>
      </div>
    </div>

    <!-- 今日课程卡片 -->
    <div class="today-section" v-if="todayCourses.length > 0">
      <h3>📅 今日课程（{{ todayCourses.length }} 节）</h3>
      <div class="today-cards">
        <div
          v-for="item in todayCourses"
          :key="item.id"
          class="today-card"
          :style="{ borderLeftColor: item.color }"
        >
          <div class="card-subject">{{ item.subject_name }}</div>
          <div class="card-time">🕐 {{ item.start_time }} – {{ item.end_time }}</div>
          <div class="card-actions">
            <el-button size="small" text @click="openEditDialog(item)">编辑</el-button>
            <el-button size="small" text type="danger" @click="deleteItem(item.id)">删除</el-button>
          </div>
        </div>
      </div>
    </div>

    <!-- 添加/编辑对话框 -->
    <el-dialog
      v-model="dialogVisible"
      :title="editingItem ? '编辑课程' : '添加课程'"
      width="420px"
      :close-on-click-modal="false"
    >
      <el-form :model="form" label-width="80px" :rules="rules" ref="formRef">
        <el-form-item label="科目名称" prop="subject_name">
          <el-input v-model="form.subject_name" placeholder="如：数学、英语…" />
        </el-form-item>
        <el-form-item label="星期" prop="day_of_week">
          <el-select v-model="form.day_of_week" style="width:100%">
            <el-option v-for="d in weekDays" :key="d.value" :label="d.label" :value="d.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="开始时间" prop="start_time">
          <el-time-select
            v-model="form.start_time"
            start="07:00"
            step="00:10"
            end="22:00"
            placeholder="选择开始时间"
            style="width:100%"
          />
        </el-form-item>
        <el-form-item label="结束时间" prop="end_time">
          <el-time-select
            v-model="form.end_time"
            :start="form.start_time || '07:00'"
            step="00:10"
            end="22:00"
            placeholder="选择结束时间"
            style="width:100%"
          />
        </el-form-item>
        <el-form-item label="颜色标记">
          <div class="color-picker">
            <div
              v-for="c in colorOptions"
              :key="c"
              class="color-dot"
              :style="{ backgroundColor: c }"
              :class="{ active: form.color === c }"
              @click="form.color = c"
            ></div>
          </div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitForm" :loading="submitting">
          {{ editingItem ? '保存修改' : '添加' }}
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Calendar, Plus } from '@element-plus/icons-vue'
import {
  getSchedules, createSchedule, updateSchedule, deleteSchedule
} from '@/api/index'

// ===== 常量 =====
const weekDays = [
  { label: '周一', value: 0 },
  { label: '周二', value: 1 },
  { label: '周三', value: 2 },
  { label: '周四', value: 3 },
  { label: '周五', value: 4 },
  { label: '周六', value: 5 },
  { label: '周日', value: 6 },
]

const timeSlots = [
  { time: '07:00' }, { time: '08:00' }, { time: '09:00' }, { time: '10:00' },
  { time: '11:00' }, { time: '12:00' }, { time: '13:00' }, { time: '14:00' },
  { time: '15:00' }, { time: '16:00' }, { time: '17:00' }, { time: '18:00' },
  { time: '19:00' }, { time: '20:00' }, { time: '21:00' }
]

const colorOptions = [
  '#1a6b3a', '#4A90D9', '#F5A623', '#D0021B', '#7B68EE',
  '#50C878', '#FF6B6B', '#4ECDC4', '#45B7D1', '#96CEB4'
]

// ===== 状态 =====
const schedules = ref([])
const dialogVisible = ref(false)
const editingItem = ref(null)
const submitting = ref(false)
const formRef = ref(null)

const form = ref({
  subject_name: '',
  day_of_week: 0,
  start_time: '08:00',
  end_time: '09:00',
  color: '#1a6b3a'
})

const rules = {
  subject_name: [{ required: true, message: '请输入科目名称', trigger: 'blur' }],
  day_of_week: [{ required: true, message: '请选择星期', trigger: 'change' }],
  start_time: [{ required: true, message: '请选择开始时间', trigger: 'change' }],
  end_time: [{ required: true, message: '请选择结束时间', trigger: 'change' }],
}

// ===== 计算属性 =====
// 今天是周几（0=周一）
const todayIndex = computed(() => {
  const d = new Date().getDay()
  return d === 0 ? 6 : d - 1
})

const todayCourses = computed(() =>
  schedules.value
    .filter(s => s.day_of_week === todayIndex.value)
    .sort((a, b) => a.start_time.localeCompare(b.start_time))
)

// ===== 方法 =====
async function fetchSchedules() {
  try {
    const res = await getSchedules()
    schedules.value = res || []
  } catch {
    schedules.value = []
  }
}

function getCellItems(dayOfWeek, timeStr) {
  return schedules.value.filter(s => {
    if (s.day_of_week !== dayOfWeek) return false
    return s.start_time <= timeStr && s.end_time > timeStr
  })
}

function openAddDialog() {
  editingItem.value = null
  form.value = {
    subject_name: '',
    day_of_week: todayIndex.value,
    start_time: '08:00',
    end_time: '09:00',
    color: '#1a6b3a'
  }
  dialogVisible.value = true
}

function openEditDialog(item) {
  editingItem.value = item
  form.value = { ...item }
  dialogVisible.value = true
}

async function submitForm() {
  if (!formRef.value) return
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    submitting.value = true
    try {
      if (editingItem.value) {
        await updateSchedule(editingItem.value.id, form.value)
        ElMessage.success('课程已更新')
      } else {
        await createSchedule(form.value)
        ElMessage.success('课程已添加')
      }
      dialogVisible.value = false
      fetchSchedules()
    } catch (e) {
      // 错误已由 api 拦截器处理
    } finally {
      submitting.value = false
    }
  })
}

async function deleteItem(id) {
  await ElMessageBox.confirm('确定要删除这节课吗？', '提示', {
    confirmButtonText: '删除',
    cancelButtonText: '取消',
    type: 'warning'
  })
  await deleteSchedule(id)
  ElMessage.success('已删除')
  fetchSchedules()
}

onMounted(fetchSchedules)
</script>

<style scoped>
.schedule-page {
  padding: 24px;
  min-height: 100vh;
}

.page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 24px;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 10px;
}

.header-left h2 {
  font-size: 22px;
  font-weight: 700;
  color: #1a6b3a;
  margin: 0;
}

/* 课程表格 */
.schedule-grid-wrap {
  background: var(--bg-card);
  border-radius: 12px;
  box-shadow: 0 2px 8px rgba(0,0,0,0.08);
  overflow-x: auto;
  margin-bottom: 24px;
}

.schedule-grid {
  display: grid;
  grid-template-columns: 60px repeat(7, 1fr);
  min-width: 700px;
}

.grid-header {
  padding: 12px 8px;
  text-align: center;
  background: var(--bg-page);
  border-bottom: 2px solid #e8ecf0;
  font-weight: 600;
  font-size: 13px;
  color: var(--text-secondary);
}

.grid-header.today {
  background: var(--tag-selected-bg);
  color: #1a6b3a;
}

.day-col {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
}

.day-date {
  font-size: 10px;
  background: #1a6b3a;
  color: white;
  padding: 1px 6px;
  border-radius: 8px;
}

.time-col {
  border-right: 1px solid #e8ecf0;
}

.time-cell {
  padding: 8px 4px;
  font-size: 11px;
  color: var(--text-hint);
  text-align: center;
  border-right: 1px solid #e8ecf0;
  border-bottom: 1px solid #f0f2f5;
}

.day-cell {
  min-height: 48px;
  border-bottom: 1px solid #f0f2f5;
  border-right: 1px solid #f0f2f5;
  padding: 2px;
  position: relative;
}

.day-cell.today {
  background: #f8fff9;
}

.course-block {
  margin: 2px;
  padding: 4px 6px;
  border-radius: 6px;
  border-left: 3px solid;
  cursor: pointer;
  transition: opacity 0.2s;
}

.course-block:hover {
  opacity: 0.8;
}

.course-name {
  display: block;
  font-size: 12px;
  font-weight: 600;
  color: var(--text-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.course-time {
  display: block;
  font-size: 10px;
  color: #888;
}

/* 今日课程 */
.today-section {
  background: var(--bg-card);
  border-radius: 12px;
  padding: 20px 24px;
  box-shadow: 0 2px 8px rgba(0,0,0,0.08);
}

.today-section h3 {
  font-size: 16px;
  color: var(--text-primary);
  margin: 0 0 16px;
}

.today-cards {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}

.today-card {
  background: #f9fafb;
  border-radius: 10px;
  border-left: 4px solid #1a6b3a;
  padding: 12px 16px;
  min-width: 180px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.card-subject {
  font-size: 15px;
  font-weight: 700;
  color: #222;
}

.card-time {
  font-size: 13px;
  color: var(--text-secondary);
}

.card-actions {
  margin-top: 6px;
  display: flex;
  gap: 4px;
}

/* 颜色选择器 */
.color-picker {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.color-dot {
  width: 24px;
  height: 24px;
  border-radius: 50%;
  cursor: pointer;
  border: 2px solid transparent;
  transition: transform 0.15s, border-color 0.15s;
}

.color-dot:hover {
  transform: scale(1.2);
}

.color-dot.active {
  border-color: var(--text-primary);
  transform: scale(1.15);
}

/* 响应式 */
@media (max-width: 767px) {
  .schedule-container {
    padding: 12px;
  }
  .week-grid {
    gap: 4px;
  }
  .week-cell {
    padding: 8px;
    font-size: 12px;
  }
}
</style>
