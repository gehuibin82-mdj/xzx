<template>
  <div class="page">
    <div class="page-header">
      <h2 class="page-title">学生管理</h2>
      <el-button type="primary" @click="openAdd" :disabled="activeStudents.length >= 10">
        <el-icon><Plus /></el-icon> 添加学生 ({{ activeStudents.length }}/10)
      </el-button>
    </div>

    <el-table :data="students" stripe border>
      <el-table-column type="index" label="#" width="50" />
      <el-table-column prop="username" label="用户名" />
      <el-table-column prop="real_name" label="真实姓名" />
      <el-table-column label="状态">
        <template #default="{ row }">
          <el-tag :type="row.is_active ? 'success' : 'danger'">{{ row.is_active ? '正常' : '已停用' }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="280">
        <template #default="{ row }">
          <el-button size="small" @click="viewReport(row)">查看报告</el-button>
          <el-button size="small" type="warning" @click="viewWrongQuestions(row)">查看错题</el-button>
          <el-popconfirm
            :title="row.is_active ? '确定停用该学生账号吗？停用后学生将无法登录，历史数据保留。' : '确定重新启用该学生账号吗？'"
            @confirm="toggleActive(row)"
          >
            <template #reference>
              <el-button size="small" :type="row.is_active ? 'danger' : 'success'">
                {{ row.is_active ? '停用' : '启用' }}
              </el-button>
            </template>
          </el-popconfirm>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="dialogVisible" title="添加学生账号" width="420px">
      <el-form :model="form" label-width="80px">
        <el-form-item label="用户名">
          <el-input v-model="form.username" placeholder="登录用的用户名" />
        </el-form-item>
        <el-form-item label="姓名">
          <el-input v-model="form.real_name" placeholder="学生真实姓名（可选）" />
        </el-form-item>
        <el-form-item label="密码">
          <el-input v-model="form.password" type="password" show-password placeholder="初始密码" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="save">创建账号</el-button>
      </template>
    </el-dialog>

    <!-- 学习报告对话框 -->
    <el-dialog v-model="reportDialogVisible" :title="`${currentStudentName} 的学习报告`" width="600px">
      <div class="report-content">
        <el-row :gutter="16">
          <el-col :span="12">
            <el-card class="report-card">
              <div class="report-icon" style="background: #e8f5e9;">
                <el-icon size="24" color="#67c23a"><Collection /></el-icon>
              </div>
              <div class="report-info">
                <div class="report-value">{{ currentStudentReport.total_knowledge || 0 }}</div>
                <div class="report-label">已学知识点</div>
              </div>
            </el-card>
          </el-col>
          <el-col :span="12">
            <el-card class="report-card">
              <div class="report-icon" style="background: #e3f2fd;">
                <el-icon size="24" color="#409eff"><EditPen /></el-icon>
              </div>
              <div class="report-info">
                <div class="report-value">{{ currentStudentReport.total_feynman || 0 }}</div>
                <div class="report-label">费曼笔记</div>
              </div>
            </el-card>
          </el-col>
          <el-col :span="12" style="margin-top: 16px;">
            <el-card class="report-card">
              <div class="report-icon" style="background: #fff8e1;">
                <el-icon size="24" color="#e6a23c"><AlarmClock /></el-icon>
              </div>
              <div class="report-info">
                <div class="report-value">{{ currentStudentReport.total_reviews || 0 }}</div>
                <div class="report-label">累计复习</div>
              </div>
            </el-card>
          </el-col>
          <el-col :span="12" style="margin-top: 16px;">
            <el-card class="report-card">
              <div class="report-icon" style="background: #ffeef0;">
                <el-icon size="24" color="#f56c6c"><WarnTriangleFilled /></el-icon>
              </div>
              <div class="report-info">
                <div class="report-value">{{ currentStudentReport.total_wrong || 0 }}</div>
                <div class="report-label">错题数量</div>
              </div>
            </el-card>
          </el-col>
        </el-row>
      </div>
      <template #footer>
        <el-button @click="reportDialogVisible = false">关闭</el-button>
      </template>
    </el-dialog>

    <!-- 学生错题列表对话框 -->
    <el-dialog v-model="wrongQuestionsDialogVisible" :title="`${currentStudentName} 的错题本`" width="750px" destroy-on-close>
      <div v-if="loadingWrongQuestions" style="text-align:center;padding:40px">
        <el-icon class="is-loading" size="32"><Loading /></el-icon>
        <p style="margin-top:12px;color:#909399">加载中...</p>
      </div>
      <div v-else-if="studentWrongQuestions.length === 0" style="text-align:center;padding:40px;color:#909399">
        该学生还没有错题记录
      </div>
      <div v-else class="wrong-questions-list">
        <div class="wq-stats">
          <span>共 {{ studentWrongQuestions.length }} 道错题</span>
          <span> | </span>
          <span>未掌握：{{ studentWrongQuestions.filter(q => !q.is_mastered).length }} 道</span>
          <span> | </span>
          <span>已掌握：{{ studentWrongQuestions.filter(q => q.is_mastered).length }} 道</span>
        </div>
        <el-collapse>
          <el-collapse-item v-for="item in studentWrongQuestions" :key="item.id" :name="item.id">
            <template #title>
              <div class="wq-title">
                <el-tag :type="item.is_mastered ? 'success' : 'danger'" size="small">
                  {{ item.is_mastered ? '已掌握' : '未掌握' }}
                </el-tag>
                <el-tag v-if="item.subject_name" size="small" type="info">{{ item.subject_name }}</el-tag>
                <span class="wq-title-text">{{ item.question || '（图片题目）' }}</span>
              </div>
            </template>
            <div class="wq-body">
              <div v-if="item.subject_name || item.knowledge_point_title" class="wq-section">
                <strong>所属分类：</strong>
                <el-tag v-if="item.subject_name" size="small" type="info">{{ item.subject_name }}</el-tag>
                <span v-if="item.knowledge_point_title"> / {{ item.knowledge_point_title }}</span>
              </div>
              <div v-if="item.image_url" class="wq-section">
                <strong>题目图片：</strong>
                <div class="img-preview-wrap">
                  <el-image :src="imgSrc(item.image_url)" fit="contain" style="max-height:200px" />
                </div>
              </div>
              <div v-if="item.question" class="wq-section">
                <strong>题目：</strong>
                <p>{{ item.question }}</p>
              </div>
              <div v-if="item.my_answer" class="wq-section">
                <strong>学生答案：</strong>
                <p class="wrong-answer">{{ item.my_answer }}</p>
              </div>
              <div v-if="item.correct_answer" class="wq-section">
                <strong>正确答案：</strong>
                <p class="correct-answer">{{ item.correct_answer }}</p>
              </div>
              <div v-if="item.analysis" class="wq-section">
                <strong>解析：</strong>
                <p>{{ item.analysis }}</p>
              </div>
              <div class="wq-time">
                添加时间：{{ formatTime(item.created_at) }}
              </div>
            </div>
          </el-collapse-item>
        </el-collapse>
      </div>
      <template #footer>
        <el-button @click="wrongQuestionsDialogVisible = false">关闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { getUsers, createUser, deleteUser, enableUser, getStudyStats, getStudentWrongQuestions } from '@/api/index'
import { ElMessage } from 'element-plus'
import { Plus, Collection, EditPen, AlarmClock, WarnTriangleFilled, Loading } from '@element-plus/icons-vue'

const BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8002'

const allUsers = ref([])
const students = computed(() => allUsers.value.filter(u => u.role === 'student'))
const activeStudents = computed(() => students.value.filter(u => u.is_active))
const dialogVisible = ref(false)
const form = ref({ username: '', real_name: '', password: '', role: 'student' })
const reportDialogVisible = ref(false)
const currentStudentReport = ref({})
const currentStudentName = ref('')

// 错题相关
const wrongQuestionsDialogVisible = ref(false)
const studentWrongQuestions = ref([])
const loadingWrongQuestions = ref(false)

onMounted(async () => {
  allUsers.value = await getUsers() || []
})

function openAdd() {
  form.value = { username: '', real_name: '', password: '', role: 'student' }
  dialogVisible.value = true
}

async function save() {
  if (!form.value.username || !form.value.password) return ElMessage.warning('用户名和密码不能为空')
  await createUser(form.value)
  ElMessage.success('学生账号创建成功！')
  dialogVisible.value = false
  allUsers.value = await getUsers() || []
}

async function toggleActive(row) {
  if (row.is_active) {
    await deleteUser(row.id)
    ElMessage.success('账号已停用，历史数据已保留')
  } else {
    await enableUser(row.id)
    ElMessage.success('账号已重新启用')
  }
  allUsers.value = await getUsers() || []
}

async function viewReport(student) {
  currentStudentName.value = student.real_name || student.username
  try {
    currentStudentReport.value = await getStudyStats(student.id) || {}
    reportDialogVisible.value = true
  } catch (e) {
    ElMessage.error('获取学习报告失败')
  }
}

async function viewWrongQuestions(student) {
  currentStudentName.value = student.real_name || student.username
  wrongQuestionsDialogVisible.value = true
  loadingWrongQuestions.value = true
  studentWrongQuestions.value = []
  try {
    studentWrongQuestions.value = await getStudentWrongQuestions(student.id) || []
  } catch (e) {
    ElMessage.error('获取错题列表失败')
  } finally {
    loadingWrongQuestions.value = false
  }
}

function imgSrc(url) {
  if (!url) return ''
  if (url.startsWith('http')) return url
  return BASE_URL + url
}

function formatTime(isoString) {
  if (!isoString) return ''
  const d = new Date(isoString)
  return d.toLocaleString('zh-CN')
}
</script>

<style scoped>
.page { padding: 24px; }
.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
.page-title { font-size: 22px; color: #1a3a5c; }

/* 学习报告样式 */
.report-content { padding: 4px; }
.report-card :deep(.el-card__body) {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 20px;
}
.report-icon {
  width: 48px;
  height: 48px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.report-value {
  font-size: 28px;
  font-weight: bold;
  color: #303133;
  line-height: 1;
}
.report-label {
  font-size: 13px;
  color: #909399;
  margin-top: 4px;
}

/* 错题列表样式 */
.wrong-questions-list { }
.wq-stats {
  margin-bottom: 16px;
  padding: 10px 16px;
  background: #f5f7fa;
  border-radius: 8px;
  font-size: 13px;
  color: #606266;
}
.wq-title {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: 1;
  min-width: 0;
}
.wq-title-text {
  flex: 1;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
  font-size: 14px;
}
.wq-body { padding: 8px 16px 4px; }
.wq-section { margin-bottom: 12px; }
.wq-section p { margin-top: 4px; color: #606266; line-height: 1.6; white-space: pre-wrap; }
.wrong-answer { color: #f56c6c !important; }
.correct-answer { color: #67c23a !important; }
.wq-time {
  margin-top: 12px;
  padding-top: 10px;
  border-top: 1px solid #f0f0f0;
  font-size: 12px;
  color: #909399;
}
.img-preview-wrap {
  margin-top: 8px;
  max-width: 400px;
  border-radius: 8px;
  overflow: hidden;
  border: 1px solid #e4e7ed;
}
</style>

