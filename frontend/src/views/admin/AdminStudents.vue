<template>
  <div class="page">
    <div class="page-header">
      <h2 class="page-title">👤 学生管理</h2>
      <el-button type="primary" @click="openAdd" :disabled="activeStudents.length >= 10">
        <el-icon><Plus /></el-icon> 添加学生 ({{ activeStudents.length }}/10)
      </el-button>
    </div>

    <el-table :data="allUsers" stripe border>
      <el-table-column type="index" label="#" width="50" />
      <el-table-column prop="username" label="用户名" />
      <el-table-column prop="real_name" label="真实姓名" />
      <el-table-column prop="email" label="邮箱" />
      <el-table-column label="状态">
        <template #default="{ row }">
          <el-tag v-if="row.status === 'pending'" type="warning">待激活</el-tag>
          <el-tag v-else-if="row.status === 'active'" type="success">已激活</el-tag>
          <el-tag v-else-if="row.status === 'disabled'" type="danger">已禁用</el-tag>
          <el-tag v-else :type="row.is_active ? 'success' : 'danger'">{{ row.is_active ? '正常' : '已停用' }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" :width="isMobile ? 200 : 480">
        <template #default="{ row }">
          <el-button size="small" type="primary" @click="viewDetail(row)">详情</el-button>
          
          <el-button size="small" type="success" @click="viewRedoHistory(row)">学习历史</el-button>

          <el-button size="small" type="info" @click="openImportForStudent(row)">导入错题</el-button>

          <el-button size="small" type="warning" @click="viewWrongQuestions(row)">错题</el-button>
          <el-button size="small" type="info" @click="openResetPassword(row)">密码</el-button>
          <el-button v-if="row.status === 'pending'" size="small" type="success" @click="handleActivate(row)">激活</el-button>
          <el-popconfirm
            v-if="row.status === 'active'"
            title="确定禁用该学生账号吗？禁用后学生将无法登录。"
            @confirm="handleDisable(row)"
          >
            <template #reference>
              <el-button size="small" type="danger">禁用</el-button>
            </template>
          </el-popconfirm>
          <el-button v-if="row.status === 'disabled'" size="small" type="success" @click="handleActivate(row)">重新激活</el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- 添加学生对话框 -->
    <el-dialog v-model="dialogVisible" title="添加学生账号" width="420px" :fullscreen="isMobile">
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

    <!-- ===== 学生详情抽屉 ===== -->
    <el-drawer
      v-model="detailVisible"
      :title="`${detailData.username || ''} — 学习详情`"
      :size="isMobile ? '100%' : '60%'"
    >
      <div v-if="detailLoading" style="text-align:center;padding:60px;">
        <el-icon class="is-loading" size="32" color="var(--text-hint)"><Loading /></el-icon>
        <p style="color: var(--text-hint); margin-top: 8px;">加载中...</p>
      </div>
      <template v-else>
        <!-- 用户基本信息卡片 -->
        <div class="detail-user-card">
          <el-avatar :size="56" style="background: #1a6b3c; font-size: 24px;">
            {{ detailData.username?.[0]?.toUpperCase() }}
          </el-avatar>
          <div class="detail-user-info">
            <h3>{{ detailData.real_name || detailData.username }}</h3>
            <p class="detail-sub">@{{ detailData.username }} · 注册于 {{ detailData.created_at }}</p>
          </div>
        </div>

        <!-- 6个统计指标 -->
        <div class="detail-stats">
          <div class="detail-stat-item">
            <div class="detail-stat-value">{{ detailData.total_study_hours || 0 }}</div>
            <div class="detail-stat-label">学习时长(h)</div>
          </div>
          <div class="detail-stat-item">
            <div class="detail-stat-value">{{ detailData.total_questions || 0 }}</div>
            <div class="detail-stat-label">答题数</div>
          </div>
          <div class="detail-stat-item">
            <div class="detail-stat-value">{{ detailData.quiz_accuracy || 0 }}%</div>
            <div class="detail-stat-label">正确率</div>
          </div>
          <div class="detail-stat-item">
            <div class="detail-stat-value">{{ detailData.mastered_kps || 0 }}</div>
            <div class="detail-stat-label">已掌握</div>
          </div>
          <div class="detail-stat-item">
            <div class="detail-stat-value">{{ detailData.wrong_remaining || 0 }}</div>
            <div class="detail-stat-label">待复习错题</div>
          </div>
          <div class="detail-stat-item">
            <div class="detail-stat-value">{{ detailData.streak_days || 0 }}</div>
            <div class="detail-stat-label">连续打卡</div>
          </div>
        </div>

        <!-- 近7天学习趋势 -->
        <div class="detail-chart-card">
          <h4 class="detail-section-title">📈 近7天学习趋势（分钟）</h4>
          <EChart :option="detailTrendOption" height="220px" />
        </div>

        <!-- 两列图表 -->
        <div class="detail-charts-row">
          <div class="detail-chart-card">
            <h4 class="detail-section-title">📝 错题科目分布</h4>
            <EChart :option="wrongSubjectOption" height="240px" />
          </div>
          <div class="detail-chart-card">
            <h4 class="detail-section-title">🎯 知识点掌握分布</h4>
            <EChart :option="kpMasteryOption" height="240px" />
          </div>
        </div>
      </template>
    </el-drawer>

    <!-- 重置密码对话框 -->
    <el-dialog v-model="resetPwDialogVisible" title="重置学生密码" width="400px" :fullscreen="isMobile">
      <el-form :model="resetPwForm" label-width="80px">
        <el-form-item label="用户名">
          <el-input :model-value="resetPwTarget" disabled />
        </el-form-item>
        <el-form-item label="新密码">
          <el-input v-model="resetPwForm.new_password" type="password" show-password placeholder="请输入新密码（至少6位）" />
        </el-form-item>
        <el-form-item label="确认密码">
          <el-input v-model="resetPwForm.confirm_password" type="password" show-password placeholder="再次输入新密码" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="resetPwDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="resetPassword" :loading="resetPwLoading">确认重置</el-button>
      </template>
    </el-dialog>



    <!-- 学生费曼学习历史对话框 -->
    <el-dialog 
      v-model="redoHistoryVisible" 
      :title="`${currentStudentName} 的费曼学习历史`" 
      :width="isMobile ? '98%' : '900px'" 
      top="3vh"
      destroy-on-close
    >
      <div v-if="loadingRedoHistory" style="text-align:center;padding:40px">
        <el-icon class="is-loading" size="32"><Loading /></el-icon>
        <p style="margin-top:12px;color:var(--text-hint)">加载中...</p>
      </div>
      <div v-else-if="redoHistoryList.length === 0" style="text-align:center;padding:40px;color:var(--text-hint)">
        该学生还没有费曼学习记录
      </div>
      <div v-else class="redo-history-list">
        <div class="history-stats">
          <span>共 {{ redoHistoryTotal }} 次学习记录</span>
          <span> | </span>
          <span>正确：{{ redoHistoryList.filter(r => r.is_correct).length }} 次</span>
          <span> | </span>
          <span>错误：{{ redoHistoryList.filter(r => !r.is_correct).length }} 次</span>
        </div>
        <el-collapse accordion>
          <el-collapse-item v-for="record in redoHistoryList" :key="record.id" :name="record.id">
            <template #title>
              <div class="history-title">
                <el-tag :type="record.is_correct ? 'success' : 'danger'" size="small">
                  {{ record.is_correct ? '正确' : '错误' }}
                </el-tag>
                <span class="history-time">{{ record.created_at }}</span>
                <el-tag v-if="record.wrong_question?.subject_name" size="small" type="info">
                  {{ record.wrong_question.subject_name }}
                </el-tag>
                <span class="history-question-preview"><MarkdownKatex :content="truncatedText(record.wrong_question?.question || '（无题目）', 100)" inline /></span>
              </div>
            </template>
            <div class="history-body">
              <!-- 关联的错题信息 -->
              <div v-if="record.wrong_question" class="history-section">
                <strong>原题信息：</strong>
                <div class="wrong-question-info">
                  <p v-if="record.wrong_question.question">
                    <span class="label">题目：</span>
                    <MarkdownKatex :content="record.wrong_question.question" inline />
                  </p>
                  <p v-if="record.wrong_question.correct_answer">
                    <span class="label correct">正确答案：</span>
                    <MarkdownKatex :content="record.wrong_question.correct_answer" inline />
                  </p>
                </div>
              </div>
              
              <!-- 学生讲解 -->
              <div v-if="record.explanation" class="history-section">
                <strong>学生讲解（费曼输出）：</strong>
                <div class="explanation-text"><MarkdownKatex :content="record.explanation" inline /></div>
                <el-tag v-if="record.explanation_quality" size="small" type="warning" style="margin-top: 4px">
                  讲解质量：{{ record.explanation_quality }}
                </el-tag>
                <div v-if="record.explanation_feedback" class="ai-feedback">
                  <span class="label">AI反馈：</span><MarkdownKatex :content="record.explanation_feedback" inline />
                </div>
              </div>
              
              <!-- 重做答案 -->
              <div class="history-section">
                <strong>重做答案：</strong>
                <div :class="['redo-answer', record.is_correct ? 'correct' : 'wrong']">
                  <MarkdownKatex :content="record.redo_answer" inline />
                </div>
                <el-image 
                  v-if="record.redo_answer_image_url" 
                  :src="imgSrc(record.redo_answer_image_url)" 
                  fit="contain"
                  style="max-height: 200px; margin-top: 8px;"
                />
              </div>
              
              <!-- AI 分析 -->
              <div v-if="record.ai_analysis" class="history-section">
                <strong>AI 分析：</strong>
                <div class="ai-analysis"><MarkdownKatex :content="record.ai_analysis" inline /></div>
              </div>
              
              <!-- 薄弱点 -->
              <div v-if="record.weakness_found && record.weakness_found.length > 0" class="history-section">
                <strong>发现的薄弱点：</strong>
                <div class="weakness-list">
                  <el-tag v-for="(w, i) in record.weakness_found" :key="i" size="small" type="warning" style="margin: 2px">
                    {{ w }}
                  </el-tag>
                </div>
              </div>
              
              <!-- AI 建议 -->
              <div v-if="record.guidance" class="history-section">
                <strong>AI 学习建议：</strong>
                <div class="guidance-text">{{ record.guidance }}</div>
              </div>
              
              <!-- 鼓励语 -->
              <div v-if="record.encouragement" class="history-section encouragement">
                <strong>鼓励：</strong>
                <span>{{ record.encouragement }}</span>
              </div>
              
              <!-- 学习时长 -->
              <div class="history-meta">
                <span>学习时长：{{ formatDuration(record.study_duration_seconds) }}</span>
              </div>
            </div>
          </el-collapse-item>
        </el-collapse>
        
        <!-- 分页 -->
        <div v-if="redoHistoryTotal > redoHistoryLimit" class="pagination-wrap">
          <el-pagination
            v-model:current-page="redoHistoryPage"
            :page-size="redoHistoryLimit"
            :total="redoHistoryTotal"
            layout="prev, pager, next"
            @current-change="loadRedoHistory"
          />
        </div>
      </div>
      <template #footer>
        <el-button @click="redoHistoryVisible = false">关闭</el-button>
      </template>
    </el-dialog>

    <!-- 管理员批量导入错题对话框 -->
    <el-dialog
      v-model="importDialogVisible"
      :title="`批量导入错题 - ${importTargetName}`"
      :width="isMobile ? '95%' : '600px'"
      :close-on-click-modal="false"
      :fullscreen="isMobile"
      destroy-on-close
    >
      <div class="import-dialog-content">
        <el-alert type="info" :closable="false" style="margin-bottom: 16px">
          <template #title>
            <strong>导入说明</strong>
          </template>
          <div style="font-size: 13px; line-height: 1.8">
            <p>1. 下载模板文件，按模板格式填写错题</p>
            <p>2. Excel 需包含以下列：科目名称、知识点、题目内容、我的答案、正确答案、解析</p>
            <p>3. 科目名称必须与系统中已有的科目匹配</p>
          </div>
        </el-alert>

        <el-button type="primary" plain @click="downloadTemplate" style="margin-bottom: 16px">
          <el-icon><Download /></el-icon> 下载模板文件
        </el-button>

        <el-upload
          ref="uploadRef"
          class="import-upload"
          drag
          :auto-upload="false"
          :limit="1"
          accept=".xlsx"
          :on-change="handleFileChange"
        >
          <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
          <div class="el-upload__text">拖拽文件到此处，或 <em>点击选择</em></div>
          <template #tip>
            <div class="el-upload__tip">只能上传 .xlsx 格式，单次最多 200 条</div>
          </template>
        </el-upload>

        <div v-if="importResult" class="import-result">
          <el-alert :type="importResult.failed > 0 ? 'warning' : 'success'" :closable="false">
            <template #title><strong>{{ importResult.message }}</strong></template>
            <div v-if="importResult.errors?.length > 0" style="margin-top: 8px">
              <ul style="font-size: 12px; color: #909399; padding-left: 16px; margin: 4px 0">
                <li v-for="(err, i) in importResult.errors" :key="i">{{ err }}</li>
              </ul>
            </div>
          </el-alert>
        </div>
      </div>

      <template #footer>
        <el-button @click="importDialogVisible = false">关闭</el-button>
        <el-button type="primary" :loading="importing" :disabled="!importFile" @click="doImportForStudent">
          开始导入
        </el-button>
      </template>
    </el-dialog>

    <!-- 管理员为学生添加错题（嵌入学生端界面） -->
    <el-drawer
      v-model="wrongQuestionDrawerVisible"
      :title="`添加错题 - ${wrongQuestionTargetName}`"
      :size="isMobile ? '100%' : '85%'"
      direction="rtl"
      destroy-on-close
    >
      <StudentWrongQuestionsSimple
        v-if="wrongQuestionDrawerVisible"
        :student-id="wrongQuestionTargetId"
      />
    </el-drawer>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { getUsers, createUser, deleteUser, enableUser, activateUser, disableUser, getStudyStats, getStudentWrongQuestions, getAdminStudentDetail, adminResetPassword, getStudentRedoHistory, importWrongQuestionsExcelAdmin } from '@/api/index'
import { ElMessage } from 'element-plus'
import { Plus, EditPen, Loading, Upload, Download, UploadFilled } from '@element-plus/icons-vue'
import * as XLSX from 'xlsx'
import EChart from '@/components/EChart.vue'
import MarkdownKatex from '@/components/MarkdownKatex.vue'
import StudentWrongQuestionsSimple from '@/views/student/StudentWrongQuestionsSimple.vue'
import { createLineChartOption, createPieChartOption } from '@/utils/chart-options'

const BASE_URL = import.meta.env.VITE_API_BASE_URL || ''
const router = useRouter()

// 响应式
const isMobile = ref(window.innerWidth < 768)
const allUsers = ref([])

function checkMobile() {
  isMobile.value = window.innerWidth < 768
}

onMounted(async () => {
  window.addEventListener('resize', checkMobile)
  allUsers.value = await getUsers() || []
})

onUnmounted(() => {
  window.removeEventListener('resize', checkMobile)
})
const activeStudents = computed(() => allUsers.value.filter(u => u.is_active))
const dialogVisible = ref(false)
const form = ref({ username: '', real_name: '', password: '', role: 'student' })
const currentStudentName = ref('')

// 费曼学习历史相关
const redoHistoryVisible = ref(false)
const loadingRedoHistory = ref(false)
const redoHistoryList = ref([])
const redoHistoryTotal = ref(0)
const redoHistoryPage = ref(1)
const redoHistoryLimit = 20
const currentStudentId = ref(null)

// 批量导入相关
const importDialogVisible = ref(false)
const importFile = ref(null)
const importing = ref(false)
const importResult = ref(null)
const importTargetId = ref(null)
const importTargetName = ref('')
const uploadRef = ref(null)

// 错题抽屉相关
const wrongQuestionDrawerVisible = ref(false)
const wrongQuestionTargetId = ref(null)
const wrongQuestionTargetName = ref('')

// 重置密码
const resetPwDialogVisible = ref(false)
const resetPwLoading = ref(false)
const resetPwTarget = ref('')
const resetPwTargetId = ref(null)
const resetPwForm = ref({ new_password: '', confirm_password: '' })

function openResetPassword(row) {
  resetPwTarget.value = row.username
  resetPwTargetId.value = row.id
  resetPwForm.value = { new_password: '', confirm_password: '' }
  resetPwDialogVisible.value = true
}

async function resetPassword() {
  if (!resetPwForm.value.new_password) {
    return ElMessage.warning('请输入新密码')
  }
  if (resetPwForm.value.new_password.length < 6) {
    return ElMessage.warning('密码长度不能少于6位')
  }
  if (resetPwForm.value.new_password !== resetPwForm.value.confirm_password) {
    return ElMessage.warning('两次输入的密码不一致')
  }
  resetPwLoading.value = true
  try {
    await adminResetPassword(resetPwTargetId.value, resetPwForm.value.new_password)
    ElMessage.success(`${resetPwTarget.value} 的密码已重置`)
    resetPwDialogVisible.value = false
  } catch (e) {
    ElMessage.error('重置密码失败')
  } finally {
    resetPwLoading.value = false
  }
}

// 学生详情
const detailVisible = ref(false)
const detailLoading = ref(false)
const detailData = ref({})

// Mock 详情数据
const mockDetail = {
  user_id: 1, username: '张三', created_at: '2026-03-01 10:00:00',
  total_study_hours: 45.2, total_questions: 320, quiz_accuracy: 78.5,
  mastered_kps: 30, learning_kps: 15, wrong_remaining: 12,
  streak_days: 5, checkin_total: 20,
  recent_7days_study_minutes: [60, 0, 30, 45, 90, 120, 0],
  top_wrong_subjects: [
    { subject_name: '初中物理', wrong_count: 8 },
    { subject_name: '初中数学', wrong_count: 5 },
    { subject_name: '初中英语', wrong_count: 3 }
  ],
  kp_mastery_distribution: { mastered: 30, learning: 15, not_started: 200 }
}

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

async function handleActivate(row) {
  try {
    await activateUser(row.id)
    ElMessage.success(`用户 ${row.username} 已激活`)
    allUsers.value = await getUsers() || []
  } catch (err) {
    const detail = err?.response?.data?.detail || '激活失败'
    ElMessage.error(detail)
  }
}

async function handleDisable(row) {
  try {
    await disableUser(row.id)
    ElMessage.success(`用户 ${row.username} 已禁用`)
    allUsers.value = await getUsers() || []
  } catch (err) {
    const detail = err?.response?.data?.detail || '禁用失败'
    ElMessage.error(detail)
  }
}

// ===== 学生详情 =====
async function viewDetail(student) {
  detailVisible.value = true
  detailLoading.value = true
  detailData.value = { username: student.username }
  try {
    const res = await getAdminStudentDetail(student.id)
    detailData.value = res || mockDetail
  } catch {
    detailData.value = { ...mockDetail, username: student.username, user_id: student.id }
  } finally {
    detailLoading.value = false
  }
}

// 近7天学习趋势图
const detailTrendOption = computed(() => {
  const days = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']
  const data = detailData.value.recent_7days_study_minutes || []
  return createLineChartOption(
    null,
    days,
    [{ name: '学习时长', data }]
  )
})

// 错题科目分布饼图
const wrongSubjectOption = computed(() => {
  const items = detailData.value.top_wrong_subjects || []
  if (items.length === 0) {
    return createPieChartOption('错题科目', [{ name: '无', value: 1 }])
  }
  return createPieChartOption(
    '错题科目',
    items.map(s => ({ name: s.subject_name, value: s.wrong_count }))
  )
})

// 知识点掌握分布饼图
const kpMasteryOption = computed(() => {
  const dist = detailData.value.kp_mastery_distribution || {}
  return createPieChartOption(
    '掌握分布',
    [
      { name: '已掌握', value: dist.mastered || 0 },
      { name: '学习中', value: dist.learning || 0 },
      { name: '未开始', value: dist.not_started || 0 }
    ]
  )
})


function viewWrongQuestions(student) {
  wrongQuestionTargetId.value = student.id
  wrongQuestionTargetName.value = student.real_name || student.username
  wrongQuestionDrawerVisible.value = true
}

// ===== 费曼学习历史 =====
async function viewRedoHistory(student) {
  currentStudentName.value = student.real_name || student.username
  currentStudentId.value = student.id
  redoHistoryVisible.value = true
  redoHistoryPage.value = 1
  await loadRedoHistory()
}

async function loadRedoHistory(page = 1) {
  if (!currentStudentId.value) return
  loadingRedoHistory.value = true
  redoHistoryList.value = []
  try {
    const offset = (page - 1) * redoHistoryLimit
    const res = await getStudentRedoHistory(currentStudentId.value, { limit: redoHistoryLimit, offset })
    redoHistoryList.value = res.history || []
    redoHistoryTotal.value = res.total || 0
  } catch (e) {
    ElMessage.error('获取学习历史失败')
  } finally {
    loadingRedoHistory.value = false
  }
}

function formatDuration(seconds) {
  if (!seconds) return '未记录'
  if (seconds < 60) return `${seconds}秒`
  const mins = Math.floor(seconds / 60)
  const secs = seconds % 60
  return secs > 0 ? `${mins}分${secs}秒` : `${mins}分钟`
}

// ===== 批量导入错题 =====
function openImportForStudent(student) {
  importTargetId.value = student.id
  importTargetName.value = student.real_name || student.username
  importDialogVisible.value = true
  importFile.value = null
  importResult.value = null
}

function handleFileChange(uploadFile) {
  importFile.value = uploadFile.raw
}

function downloadTemplate() {
  const templateData = [
    ['科目名称', '知识点', '题目内容', '我的答案', '正确答案', '解析', '难点标签', '易错点标签', '考点标签'],
    ['初中数学', '一元二次方程', '已知 $x^2+3x-4=0$，求x的值', '$x=1$', '$x_1=1, x_2=-4$', '因式分解得 $(x+4)(x-1)=0$', '因式分解;方程求解', '漏解;符号错误', '填空题;易错题'],
    ['初中物理', '速度计算', '一辆汽车以20m/s的速度行驶了500m，求时间', '20s', '25s', '$t=s/v=500/20=25s$', '单位换算', '计算错误', '计算题']
  ]
  const ws = XLSX.utils.aoa_to_sheet(templateData)
  const wb = XLSX.utils.book_new()
  XLSX.utils.book_append_sheet(wb, ws, '错题导入模板')
  ws['!cols'] = [{ wch: 12 }, { wch: 15 }, { wch: 40 }, { wch: 15 }, { wch: 15 }, { wch: 30 }, { wch: 15 }, { wch: 15 }, { wch: 15 }]
  XLSX.writeFile(wb, '错题导入模板.xlsx')
}

async function doImportForStudent() {
  if (!importFile.value || !importTargetId.value) {
    ElMessage.warning('请先选择要导入的文件')
    return
  }
  importing.value = true
  importResult.value = null
  try {
    const res = await importWrongQuestionsExcelAdmin(importTargetId.value, importFile.value)
    importResult.value = res
    if (res.imported > 0) {
      ElMessage.success(`成功导入 ${res.imported} 条错题`)
    }
    if (res.failed > 0) {
      ElMessage.warning(`${res.failed} 条导入失败`)
    }
  } catch (error) {
    ElMessage.error(error.response?.data?.detail || '导入失败')
    importResult.value = { message: '导入失败', imported: 0, failed: 1, errors: [error.response?.data?.detail || '网络错误'] }
  } finally {
    importing.value = false
  }
}

function imgSrc(url) {
  if (!url) return ''
  if (url.startsWith('http')) return url
  if (url.startsWith('/uploads')) return url  // nginx 直接服务
  return BASE_URL + url
}

function formatTime(isoString) {
  if (!isoString) return ''
  const d = new Date(isoString)
  return d.toLocaleString('zh-CN')
}

// 截断文本用于标题预览
function truncatedText(text, maxLen = 100) {
  if (!text) return '（图片题目）'
  return text.length > maxLen ? text.slice(0, maxLen) + '...' : text
}
</script>

<style scoped>
.page { padding: 24px; }
.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
.page-title { font-size: 22px; color: var(--text-primary); }

/* ===== 学生详情抽屉 ===== */
.detail-user-card {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 20px;
  background: var(--bg-page);
  border-radius: 12px;
  margin-bottom: 20px;
}
.detail-user-info h3 { margin: 0; font-size: 18px; color: var(--text-primary); }
.detail-sub { font-size: 13px; color: var(--text-hint); margin: 4px 0 0; }

.detail-stats {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
  margin-bottom: 20px;
}
.detail-stat-item {
  background: var(--bg-page);
  border-radius: 10px;
  padding: 14px;
  text-align: center;
}
.detail-stat-value { font-size: 22px; font-weight: 700; color: var(--text-primary); line-height: 1; }
.detail-stat-label { font-size: 12px; color: var(--text-secondary); margin-top: 6px; }

.detail-chart-card {
  background: var(--bg-page);
  border-radius: 10px;
  padding: 16px;
  margin-bottom: 16px;
}
.detail-section-title { font-size: 14px; color: var(--text-primary); margin: 0 0 12px; }
.detail-charts-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}


/* 错题列表样式 */
.wrong-questions-list {
  max-height: 60vh;
  overflow-y: auto;
  padding-right: 8px;
}
.wq-stats {
  margin-bottom: 16px; padding: 10px 16px;
  background: var(--bg-page); border-radius: 8px;
  font-size: 13px; color: var(--text-secondary);
}
.wq-title { display: flex; align-items: center; gap: 8px; flex: 1; min-width: 0; }
.wq-title-text { flex: 1; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; font-size: 14px; }
.wq-body { padding: 8px 16px 4px; }
.wq-section { margin-bottom: 12px; word-wrap: break-word; overflow-wrap: break-word; }
.wq-section p { margin-top: 4px; color: var(--text-secondary); line-height: 1.6; white-space: pre-wrap; }
.question-text { margin-top: 4px; color: var(--text-primary); line-height: 1.6; }
.wrong-answer { margin-top: 4px; color: #f56c6c !important; line-height: 1.6; }
.correct-answer { margin-top: 4px; color: #67c23a !important; line-height: 1.6; }
.analysis-text { margin-top: 4px; color: var(--text-secondary); line-height: 1.6; }
.wq-time {
  margin-top: 12px; padding-top: 10px; border-top: 1px solid var(--border-color);
  font-size: 12px; color: var(--text-hint);
}
.img-preview-wrap {
  margin-top: 8px; max-width: 100%; border-radius: 8px;
  overflow: hidden; border: 1px solid var(--border-color);
}

/* KaTeX 公式样式 */
:deep(.katex) {
  font-size: 1.1em !important;
}
:deep(.katex-display) {
  margin: 0.5em 0 !important;
  overflow-x: auto;
}

/* Markdown 内容样式 */
:deep(.markdown-content) {
  line-height: 1.6;
  word-wrap: break-word;
  overflow-wrap: break-word;
}
:deep(.markdown-content p) {
  margin: 0;
}

/* 响应式 */
@media (max-width: 768px) {
  .detail-stats { grid-template-columns: repeat(2, 1fr); }
  .detail-charts-row { grid-template-columns: 1fr; }
}

/* ===== 费曼学习历史样式 ===== */
.redo-history-list {
  max-height: 70vh;
  overflow-y: auto;
  padding-right: 8px;
}
.history-stats {
  margin-bottom: 16px;
  padding: 10px 16px;
  background: var(--bg-page);
  border-radius: 8px;
  font-size: 13px;
  color: var(--text-secondary);
}
.history-title {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: 1;
  min-width: 0;
}
.history-time {
  font-size: 12px;
  color: var(--text-hint);
  white-space: nowrap;
}
.history-question-preview {
  flex: 1;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
  font-size: 13px;
  color: var(--text-secondary);
}
.history-body {
  padding: 12px 16px;
}
.history-section {
  margin-bottom: 14px;
}
.history-section strong {
  display: block;
  margin-bottom: 6px;
  color: var(--text-primary);
  font-size: 13px;
}
.wrong-question-info {
  background: var(--bg-page);
  padding: 12px;
  border-radius: 8px;
}
.wrong-question-info .label {
  color: var(--text-secondary);
  font-size: 12px;
}
.wrong-question-info .label.correct {
  color: #67c23a;
}
.explanation-text {
  background: #f0f9eb;
  padding: 12px;
  border-radius: 8px;
  color: var(--text-primary);
  line-height: 1.6;
  white-space: pre-wrap;
}
.ai-feedback {
  margin-top: 8px;
  font-size: 13px;
  color: var(--text-secondary);
}
.redo-answer {
  padding: 12px;
  border-radius: 8px;
  line-height: 1.6;
}
.redo-answer.correct {
  background: #f0f9eb;
  color: #67c23a;
}
.redo-answer.wrong {
  background: #fef0f0;
  color: #f56c6c;
}
.ai-analysis {
  background: var(--bg-page);
  padding: 12px;
  border-radius: 8px;
  color: var(--text-primary);
  line-height: 1.6;
}
.weakness-list {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}
.guidance-text {
  background: #fdf6ec;
  padding: 12px;
  border-radius: 8px;
  color: #e6a23c;
  line-height: 1.6;
}
.history-section.encouragement {
  background: #ecf5ff;
  padding: 12px;
  border-radius: 8px;
}
.history-section.encouragement strong {
  margin-bottom: 4px;
}
.history-section.encouragement span {
  color: #409eff;
}
.history-meta {
  margin-top: 12px;
  padding-top: 10px;
  border-top: 1px solid var(--border-color);
  font-size: 12px;
  color: var(--text-hint);
}
.pagination-wrap {
  margin-top: 16px;
  display: flex;
  justify-content: center;
}

/* ===== 批量导入样式 ===== */
.import-dialog-content {
  padding: 0 8px;
}
.import-upload {
  width: 100%;
}
.import-upload :deep(.el-upload-dragger) {
  width: 100%;
  height: 140px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
}
.import-result {
  margin-top: 16px;
}
.import-result ul {
  max-height: 120px;
  overflow-y: auto;
}

/* ===== 移动端响应式适配 ===== */
@media (max-width: 768px) {
  .page { padding: 12px !important; }
  .page-header { flex-direction: column; gap: 10px; align-items: flex-start; }
  .el-table { font-size: 13px; }
  .el-table :deep(th), .el-table :deep(td) { padding-left: 6px !important; padding-right: 6px !important; }
  /* 操作按钮换行显示 */
  .el-table .cell { white-space: normal !important; word-break: break-all; }
}
@media (max-width: 480px) {
  .detail-drawer :deep(.el-drawer__body) { padding: 12px; }
  .history-item { flex-direction: column; align-items: flex-start; gap: 6px; }
  .import-dialog-content { padding: 0; }
}
</style>
