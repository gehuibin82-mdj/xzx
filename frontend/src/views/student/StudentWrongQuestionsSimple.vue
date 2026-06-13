<template>
  <div class="wq-page">
    <!-- 复习模式提示条 -->
    <div v-if="reviewMode" class="review-mode-bar">
      <div class="review-mode-left">
        <span class="review-mode-icon">📚</span>
        <span class="review-mode-text">今日复习模式</span>
        <span class="review-mode-progress">
          （{{ completedReviewCount }}/{{ todayReviewItems.length }} 已完成）
        </span>
      </div>
      <div class="review-mode-right">
        <el-button size="small" @click="exitReviewMode" type="warning" plain>
          退出复习模式
        </el-button>
      </div>
    </div>

    <!-- 顶部统计概览 -->
    <div class="stats-bar">
      <div class="stat-item">
        <span class="stat-value">{{ questions.length }}</span>
        <span class="stat-label">全部错题</span>
      </div>
      <div class="stat-divider"></div>
      <div class="stat-item">
        <span class="stat-value stat-danger">{{ unmasteredCount }}</span>
        <span class="stat-label">未掌握</span>
      </div>
      <div class="stat-divider"></div>
      <div class="stat-item">
        <span class="stat-value stat-success">{{ masteredCount }}</span>
        <span class="stat-label">已掌握</span>
      </div>
      <div class="stat-divider"></div>
      <div class="stat-item">
        <span class="stat-value stat-warning">{{ redoCount }}</span>
        <span class="stat-label">已重做</span>
      </div>
    </div>

    <!-- 工具栏 -->
    <div class="toolbar">
      <div class="toolbar-left">
        <el-input
          v-model="searchKeyword"
          placeholder="搜索题目内容..."
          clearable
          class="search-input"
          prefix-icon="Search"
        />
        <el-select v-model="filterStage" placeholder="学段筛选" clearable class="filter-select" @change="filterStageChanged">
          <el-option
            v-for="stage in stages"
            :key="stage.id"
            :label="stage.name"
            :value="stage.id"
          />
        </el-select>
        <el-select v-model="filterSubject" placeholder="学科筛选" clearable class="filter-select">
          <el-option
            v-for="subject in filteredSubjects"
            :key="subject.id"
            :label="getStageName(subject.stage) + subject.name"
            :value="subject.id"
          />
        </el-select>
        <el-select v-model="sortBy" placeholder="排序" class="filter-select" style="width: 130px;">
          <el-option label="最新添加" value="created_desc" />
          <el-option label="最早添加" value="created_asc" />
        </el-select>
        <el-select v-model="filterStatus" placeholder="学情筛选" clearable class="filter-select">
          <el-option label="未掌握" value="unmastered" />
          <el-option label="已掌握" value="mastered" />
        </el-select>
      </div>
      <el-button type="primary" @click="openAddDialog" class="add-btn">
        <el-icon><Plus /></el-icon> 添加错题
      </el-button>
      <el-button type="success" @click="openImportDialog" class="import-btn">
        <el-icon><Upload /></el-icon> 批量导入
      </el-button>
    </div>

    <!-- 错题卡片列表 -->
    <div class="questions-list" v-loading="loading">
      <div v-if="filteredQuestions.length === 0" class="empty-state">
        <el-empty :description="searchKeyword || filterSubject || filterStatus ? '没有找到匹配的错题' : '暂无错题，点击上方按钮添加'" />
      </div>

      <div v-else class="question-cards">
        <div
          v-for="item in filteredQuestions"
          :key="item.id"
          class="question-card"
          :class="{
            'card-mastered': item.is_mastered,
            'card-highlight': highlightId === item.id,
            'card-review-completed': reviewMode && isReviewCompleted(item.id)
          }"
          :data-question-id="item.id"
          @click="openDetail(item)"
        >
          <!-- 卡片头部：科目 + 标签 + 操作 -->
          <div class="card-header">
            <div class="card-left">
              <span class="question-id-badge">ID: {{ item.id }}</span>
              <span class="subject-badge">{{ item.subject_name || '未分类' }}</span>
              <span v-if="hasAiAnalysis(item)" class="tag-badge" style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white;">🤖 AI评判</span>
              <span v-if="item.redo_count > 0" class="tag-badge tag-redone">已重做 {{ item.redo_count }}次</span>
              <template v-if="parseJson(item.exam_tags).length > 0">
                <span
                  v-for="tag in parseJson(item.exam_tags).slice(0, 3)"
                  :key="tag"
                  class="tag-badge tag-exam"
                >{{ tag }}</span>
              </template>
            </div>
            <div class="card-status">
              <!-- 复习模式下显示复习状态 -->
              <template v-if="reviewMode">
                <el-tag v-if="isReviewCompleted(item.id)" type="success" size="small" effect="dark">✓ 已复习</el-tag>
                <el-tag v-else type="warning" size="small" effect="dark">待复习</el-tag>
              </template>
              <template v-else>
                <el-tag v-if="item.is_mastered" type="success" size="small" effect="light">已掌握</el-tag>
                <el-tag v-else type="danger" size="small" effect="light">未掌握</el-tag>
              </template>
            </div>
          </div>

          <!-- 题目内容 -->
          <div class="card-body">
            <div v-if="getItemImages(item).length > 0" class="question-image-wrap">
              <el-image
                v-for="(imgUrl, imgIdx) in getItemImages(item).slice(0, 3)"
                :key="imgIdx"
                :src="imgSrc(imgUrl)"
                fit="cover"
                class="question-thumb"
                :preview-src-list="getItemImages(item).map(u => imgSrc(u))"
                :initial-index="imgIdx"
                preview-teleported
                @click.stop
              />
              <span v-if="getItemImages(item).length > 3" class="image-more">+{{ getItemImages(item).length - 3 }}</span>
            </div>
            <div class="question-text" v-if="item.question">
              <MarkdownKatex :content="truncatedQuestion(item.question)" :inline="true" />
            </div>
            <div v-else class="question-text">（图片题目）</div>

            <!-- 信息行 -->
            <div class="card-meta">
              <!-- 知识点 -->
              <div v-if="item.knowledge_point_title || (item.knowledge_point_titles && item.knowledge_point_titles.length > 0)" class="meta-item">
                <el-icon size="13"><Collection /></el-icon>
                <span>{{ getKpDisplay(item) }}</span>
              </div>
              <!-- 重做信息 -->
              <div v-if="item.redo_count > 0" class="meta-item">
                <el-icon size="13"><RefreshRight /></el-icon>
                <span>最近重做 {{ formatDate(item.redo_at) }}</span>
              </div>
              <!-- 创建时间 -->
              <div class="meta-item">
                <el-icon size="13"><Clock /></el-icon>
                <span>{{ formatDate(item.created_at) }}</span>
              </div>
            </div>
          </div>

          <!-- 卡片底部操作 -->
          <div class="card-footer">
            <el-button size="small" type="primary" text class="footer-btn" @click.stop="openDetail(item)">
              <el-icon><Reading /></el-icon> <span class="btn-text">费曼学习</span>
            </el-button>
            <el-button size="small" type="warning" text class="footer-btn" @click.stop="openEditDialog(item)">
              <el-icon><Edit /></el-icon> <span class="btn-text">编辑</span>
            </el-button>
            <el-button
              size="small"
              :type="item.is_mastered ? 'warning' : 'success'"
              text
              class="footer-btn"
              @click.stop="toggleMastered(item)"
            >
              <el-icon><CircleCheck /></el-icon> <span class="btn-text">{{ item.is_mastered ? '取消掌握' : '标记掌握' }}</span>
            </el-button>
            <el-button size="small" text class="footer-btn footer-btn-delete" @click.stop="confirmDelete(item)">
              <el-icon><Delete /></el-icon> <span class="btn-text">删除</span>
            </el-button>
          </div>
        </div>
      </div>
    </div>

    <!-- 错题详情弹窗（费曼学习法） -->
    <WrongQuestionDrawer
      v-model="drawerVisible"
      :item="currentItem"
      :aiResult="currentAiResult"
      :reviewMode="reviewMode"
      @submitRedo="handleSubmitRedo"
      @goToKnowledge="handleGoToKnowledge"
      @close="handleDrawerClose"
    />

    <!-- 添加/编辑错题弹窗 -->
    <FullAddWrongQuestionDialog
      v-model="dialogVisible"
      :item="editItem"
      @success="onAddSuccess"
    />

    <!-- 批量导入对话框 -->
    <el-dialog
      v-model="importDialogVisible"
      title="批量导入错题"
      width="600px"
      :close-on-click-modal="false"
      destroy-on-close
    >
      <div class="import-dialog-content">
        <!-- 模板说明 -->
        <el-alert type="info" :closable="false" style="margin-bottom: 16px">
          <template #title>
            <strong>导入说明</strong>
          </template>
          <div style="font-size: 13px; line-height: 1.8">
            <p>1. 下载模板文件，按模板格式填写错题</p>
            <p>2. Excel 需包含以下列：科目名称、知识点、题目内容、我的答案、正确答案、解析、难点标签、易错点标签、考点标签</p>
            <p>3. 科目名称必须与系统中已有的科目匹配</p>
            <p>4. 公式使用 LaTeX 格式，用 $ 包裹，如 $x^2+2x-3=0$</p>
          </div>
        </el-alert>

        <!-- 下载模板按钮 -->
        <el-button type="primary" plain @click="downloadTemplate" style="margin-bottom: 16px">
          <el-icon><Download /></el-icon> 下载模板文件
        </el-button>

        <!-- 上传区域 -->
        <el-upload
          ref="uploadRef"
          class="import-upload"
          drag
          :auto-upload="false"
          :limit="1"
          accept=".xlsx"
          :on-change="handleFileChange"
          :on-exceed="handleExceed"
        >
          <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
          <div class="el-upload__text">
            拖拽文件到此处，或 <em>点击选择文件</em>
          </div>
          <template #tip>
            <div class="el-upload__tip">
              只能上传 .xlsx 格式的 Excel 文件，单次最多导入 200 条
            </div>
          </template>
        </el-upload>

        <!-- 导入结果 -->
        <div v-if="importResult" class="import-result">
          <el-alert
            :type="importResult.failed > 0 ? 'warning' : 'success'"
            :closable="false"
          >
            <template #title>
              <strong>{{ importResult.message }}</strong>
            </template>
            <div v-if="importResult.errors && importResult.errors.length > 0" style="margin-top: 8px">
              <p style="font-size: 12px; color: #e6a23c">失败原因：</p>
              <ul style="font-size: 12px; color: #909399; padding-left: 16px; margin: 4px 0">
                <li v-for="(err, i) in importResult.errors" :key="i">{{ err }}</li>
              </ul>
            </div>
          </el-alert>
        </div>
      </div>

      <template #footer>
        <el-button @click="importDialogVisible = false">关闭</el-button>
        <el-button
          type="primary"
          :loading="importing"
          :disabled="!importFile"
          @click="doImport"
        >
          开始导入
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onUnmounted, nextTick } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useRouter, useRoute } from 'vue-router'
import {
  Plus, Delete, Edit, Reading, CircleCheck, Upload, Download, Collection, RefreshRight, Clock, UploadFilled
} from '@element-plus/icons-vue'
import WrongQuestionDrawer from '@/components/student/WrongQuestionDrawer.vue'
import FullAddWrongQuestionDialog from '@/components/student/FullAddWrongQuestionDialog.vue'
import MarkdownKatex from '@/components/MarkdownKatex.vue'
import * as XLSX from 'xlsx'
import {
  getWrongQuestions,
  createWrongQuestion,
  deleteWrongQuestion,
  redoCorrect,
  submitRedo,
  getSubjects,
  importWrongQuestionsExcel,
  getImportTemplateInfo,
  getWrongQuestionRedoHistory,
  getTodayReviews,
  completeReview
} from '@/api/index'

// 定义 props
const props = defineProps({
  studentId: {
    type: Number,
    default: null
  }
})

const router = useRouter()
const route = useRoute()

// 高亮指定错题ID（从 URL query 参数获取）
const highlightId = computed(() => {
  const id = route.query.highlight
  return id ? parseInt(id) : null
})

// 监听高亮ID变化，滚动到对应错题
watch(highlightId, (newId) => {
  if (newId) {
    nextTick(() => {
      const el = document.querySelector(`[data-question-id="${newId}"]`)
      if (el) {
        el.scrollIntoView({ behavior: 'smooth', block: 'center' })
        // 添加高亮闪烁效果
        el.classList.add('highlight-flash')
        setTimeout(() => el.classList.remove('highlight-flash'), 2000)
      }
    })
  }
})



// 管理员代看模式：优先用 props（嵌入模式），其次用路由参数（跳转模式）
const adminModeStudentId = computed(() => {
  if (props.studentId) return props.studentId
  const sid = route.params.studentId
  return sid ? Number(sid) : null
})

// 页面标题（管理员模式显示学生信息）
const pageTitle = computed(() => {
  if (adminModeStudentId.value) {
    return '错题本（管理员代操作）'
  }
  return '错题本'
})

// ===== 数据状态 =====
const loading = ref(false)
const questions = ref([])
const subjects = ref([])

// ===== 复习模式状态 =====
const reviewMode = ref(false)
const todayReviewItems = ref([])
const activeReviewId = ref(null)

// 复习进度计算
const completedReviewCount = computed(() => {
  return todayReviewItems.value.filter(item => item.is_completed).length
})

// 退出复习模式
function exitReviewMode() {
  reviewMode.value = false
  todayReviewItems.value = []
  activeReviewId.value = null
  router.push({ path: '/student/wrong-questions' })
}

// 获取错题对应的复习项
function getReviewItem(wrongQuestionId) {
  return todayReviewItems.value.find(item => item.wrong_question_id === wrongQuestionId)
}

// 获取错题的复习状态
function isReviewCompleted(wrongQuestionId) {
  const item = getReviewItem(wrongQuestionId)
  return item ? item.is_completed : false
}

// ===== 筛选状态 =====
const searchKeyword = ref('')
const filterStage = ref('')  // 学段筛选
const filterSubject = ref('')
const filterStatus = ref('')  // 学情筛选（已掌握/未掌握）
const sortBy = ref('created_desc')  // 排序（最新添加/最早添加）

// ===== 统计 =====
const unmasteredCount = computed(() => questions.value.filter(q => !q.is_mastered).length)
const masteredCount = computed(() => questions.value.filter(q => q.is_mastered).length)
const redoCount = computed(() => questions.value.filter(q => q.redo_count > 0).length)

// ===== 学段列表 =====
const stages = computed(() => {
  const uniqueStages = new Set()
  subjects.value.forEach(subj => {
    if (subj.stage) {
      uniqueStages.add(subj.stage)
    }
  })
  return Array.from(uniqueStages).map(stage => ({
    id: getStageName(stage),
    name: getStageName(stage),
    originalId: stage
  }))
})

// 学段名称映射
const getStageName = (stage) => {
  const stageMap = {
    'primary': '小学',
    'junior': '初中',
    'senior': '高中',
    'high': '高中',
    'middle': '初中',
    '小学': '小学',
    '初中': '初中',
    '高中': '高中'
  }
  return stageMap[stage] || stage
}

// 根据学段过滤科目
const filteredSubjects = computed(() => {
  if (!filterStage.value) {
    return subjects.value
  }
  return subjects.value.filter(subj => getStageName(subj.stage) === filterStage.value)
})

// ===== 过滤后的错题列表 =====
const filteredQuestions = computed(() => {
  let result = [...questions.value]
  
  // 0. 复习模式：只显示今日待复习的错题
  if (reviewMode.value && todayReviewItems.value.length > 0) {
    const wqIds = new Set(todayReviewItems.value.map(item => item.wrong_question_id))
    result = result.filter(q => wqIds.has(q.id))
    
    // 按今日复习的顺序排序
    const wqOrder = {}
    todayReviewItems.value.forEach((item, idx) => {
      wqOrder[item.wrong_question_id] = idx
    })
    result.sort((a, b) => (wqOrder[a.id] || 999) - (wqOrder[b.id] || 999))
    
    return result
  }
  
  // 1. 学段筛选
  if (filterStage.value) {
    result = result.filter(q => {
      // 找到对应的科目，获取学段信息
      const subject = subjects.value.find(s => String(s.id) === String(q.subject_id))
      if (!subject) return false
      return getStageName(subject.stage) === filterStage.value
    })
  }

  // 2. 学科筛选
  if (filterSubject.value) {
    result = result.filter(q => {
      if (q.subject_id === undefined || q.subject_id === null) return false
      return String(q.subject_id) === String(filterSubject.value)
    })
  }

  // 3. 学情筛选（已掌握/未掌握）
  if (filterStatus.value === 'mastered') {
    result = result.filter(q => {
      return q.is_mastered === true || 
             q.is_mastered === 'true' || 
             q.is_mastered === 1 || 
             q.is_mastered === '1'
    })
  } else if (filterStatus.value === 'unmastered') {
    result = result.filter(q => {
      const isMastered = q.is_mastered === true || 
                        q.is_mastered === 'true' || 
                        q.is_mastered === 1 || 
                        q.is_mastered === '1'
      return !isMastered
    })
  }

  // 4. 关键词搜索
  if (searchKeyword.value.trim()) {
    const kw = searchKeyword.value.toLowerCase()
    result = result.filter(q =>
      (q.question && q.question.toLowerCase().includes(kw)) ||
      (q.correct_answer && q.correct_answer.toLowerCase().includes(kw)) ||
      (q.my_answer && q.my_answer.toLowerCase().includes(kw)) ||
      (q.analysis && q.analysis.toLowerCase().includes(kw)) ||
      (q.mistake_analysis && q.mistake_analysis.toLowerCase().includes(kw)) ||
      (q.subject_name && q.subject_name.toLowerCase().includes(kw)) ||
      (q.knowledge_point_title && q.knowledge_point_title.toLowerCase().includes(kw))
    )
  }

  // 5. 排序（最新添加/最早添加）
  if (sortBy.value === 'created_desc') {
    result.sort((a, b) => new Date(b.created_at) - new Date(a.created_at))
  } else if (sortBy.value === 'created_asc') {
    result.sort((a, b) => new Date(a.created_at) - new Date(b.created_at))
  }

  return result
})

// ===== 详情弹窗 =====
const drawerVisible = ref(false)
const currentItem = ref(null)
const currentAiResult = ref(null)

// ===== 添加/编辑错题弹窗 =====
const dialogVisible = ref(false)
const editItem = ref(null)

async function onAddSuccess() {
  await loadQuestions()
}

function openAddDialog() {
  editItem.value = null
  dialogVisible.value = true
}

function openEditDialog(item) {
  editItem.value = item
  dialogVisible.value = true
}

// ===== 批量导入状态 =====
const importDialogVisible = ref(false)
const importFile = ref(null)
const importing = ref(false)
const importResult = ref(null)
const uploadRef = ref(null)



// ===== 工具方法 =====
function parseJson(str) {
  if (!str) return []
  if (Array.isArray(str)) return str
  if (typeof str === 'string' && str.startsWith('[')) {
    try { return JSON.parse(str) } catch { return [] }
  }
  return []
}

function imgSrc(url) {
  if (!url) return ''
  if (typeof url !== 'string') return ''
  if (url.startsWith('http')) return url
  if (url.startsWith('/uploads')) return url  // nginx 直接服务
  return `/api${url}`
}

function formatDate(dateStr) {
  if (!dateStr) return ''
  const d = new Date(dateStr)
  return d.toLocaleDateString('zh-CN', { month: '2-digit', day: '2-digit' })
}

// ===== 批量导入功能 =====
function openImportDialog() {
  importDialogVisible.value = true
  importFile.value = null
  importResult.value = null
}

// 学段变更时清空学科筛选
function filterStageChanged() {
  filterSubject.value = ''
}

function handleFileChange(uploadFile) {
  importFile.value = uploadFile.raw
}

function handleExceed() {
  ElMessage.warning('只能上传一个文件')
}

async function downloadTemplate() {
  // 创建模板数据
  const templateData = [
    ['科目名称', '知识点', '题目内容', '我的答案', '正确答案', '解析', '难点标签', '易错点标签', '考点标签'],
    ['初中数学', '一元二次方程', '已知 $x^2+3x-4=0$，求x的值', '$x=1$', '$x_1=1, x_2=-4$', '因式分解得 $(x+4)(x-1)=0$', '因式分解;方程求解', '漏解;符号错误', '填空题;易错题'],
    ['初中物理', '速度计算', '一辆汽车以20m/s的速度行驶了500m，求时间', '20s', '25s', '$t=s/v=500/20=25s$', '单位换算', '计算错误', '计算题'],
    ['初中数学', '勾股定理', '在Rt△ABC中，∠C=90°，AC=3，BC=4，求AB', '6', '5', '由勾股定理 $AB=\\sqrt{3^2+4^2}=5$', '勾股定理应用', '开方错误', '选择题']
  ]

  // 使用 SheetJS 的方式（简单实现）
  const ws_data = templateData
  const ws = XLSX.utils.aoa_to_sheet(ws_data)
  const wb = XLSX.utils.book_new()
  XLSX.utils.book_append_sheet(wb, ws, '错题导入模板')

  // 设置列宽
  ws['!cols'] = [
    { wch: 12 }, { wch: 15 }, { wch: 40 }, { wch: 15 }, { wch: 15 },
    { wch: 30 }, { wch: 15 }, { wch: 15 }, { wch: 15 }
  ]

  // 下载文件
  XLSX.writeFile(wb, '错题导入模板.xlsx')
}

async function doImport() {
  if (!importFile.value) {
    ElMessage.warning('请先选择要导入的文件')
    return
  }

  importing.value = true
  importResult.value = null

  try {
    const res = await importWrongQuestionsExcel(importFile.value)
    importResult.value = res

    if (res.imported > 0) {
      ElMessage.success(`成功导入 ${res.imported} 条错题`)
      // 刷新列表
      await loadQuestions()
    }

    if (res.failed > 0) {
      ElMessage.warning(`${res.failed} 条导入失败，请查看详情`)
    }
  } catch (error) {
    console.error('导入失败:', error)
    ElMessage.error(error.response?.data?.detail || '导入失败，请检查文件格式')
    importResult.value = {
      message: '导入失败',
      imported: 0,
      failed: 1,
      errors: [error.response?.data?.detail || '文件格式错误或网络问题']
    }
  } finally {
    importing.value = false
  }
}

function getKpDisplay(item) {
  if (item.knowledge_point_titles && item.knowledge_point_titles.length > 0) {
    return item.knowledge_point_titles.map(kp => kp.title).join('、')
  }
  return item.knowledge_point_title || ''
}

function getItemImages(item) {
  if (!item.image_url) return []
  return item.image_url.split(',').map(u => u.trim()).filter(u => u)
}

function truncatedQuestion(text) {
  if (!text) return ''
  
  // 检查是否是JSON格式的字符串
  try {
    if (text.trim().startsWith('{') && text.trim().endsWith('}')) {
      const parsed = JSON.parse(text)
      if (parsed.question_text) {
        text = parsed.question_text
      }
    }
  } catch (e) {
    // 不是有效的JSON，保持原样
  }
  
  if (text.length <= 300) return text
  
  let result = ''
  let i = 0
  const MAX_LENGTH = 280
  
  while (i < text.length && result.length < MAX_LENGTH) {
    // 检测 $$...$$ 块公式
    if (text.slice(i, i + 2) === '$$') {
      const end = text.indexOf('$$', i + 2)
      if (end !== -1 && end - i < 100) {  // 增加公式长度限制
        // 如果公式会超过最大长度，提前结束
        if (result.length + (end - i + 2) > MAX_LENGTH) {
          break
        }
        result += text.slice(i, end + 2)
        i = end + 2
        continue
      }
    }
    // 检测 $...$ 行内公式
    if (text[i] === '$') {
      const end = text.indexOf('$', i + 1)
      if (end !== -1 && end - i < 50) {  // 增加公式长度限制
        // 如果公式会超过最大长度，提前结束
        if (result.length + (end - i + 1) > MAX_LENGTH) {
          break
        }
        result += text.slice(i, end + 1)
        i = end + 1
        continue
      }
    }
    result += text[i]
    i++
  }
  
  // 确保不留下未闭合的$
  const dollarCount = (result.match(/\$/g) || []).length
  if (dollarCount % 2 !== 0) {
    // 删除最后一个未闭合的$及其后面的内容
    const lastDollarIndex = result.lastIndexOf('$')
    if (lastDollarIndex !== -1) {
      result = result.substring(0, lastDollarIndex)
      // 如果删除后以空格或标点结尾，清理一下
      result = result.replace(/[\s,，。\.]+$/, '')
    }
  }
  
  // 确保不留下未闭合的$$
  const doubleDollarCount = (result.match(/\$\$/g) || []).length
  if (doubleDollarCount % 2 !== 0) {
    // 删除最后一个未闭合的$$及其后面的内容
    const lastDoubleDollarIndex = result.lastIndexOf('$$')
    if (lastDoubleDollarIndex !== -1) {
      result = result.substring(0, lastDoubleDollarIndex)
      // 如果删除后以空格或标点结尾，清理一下
      result = result.replace(/[\s,，。\.]+$/, '')
    }
  }
  
  if (i < text.length) result += '...'
  return result
}

// ===== 数据加载 =====
async function loadQuestions() {
  loading.value = true
  try {
    const params = { sort: sortBy.value }
    // 管理员模式：传入 student_id 参数
    if (adminModeStudentId.value) {
      params.student_id = adminModeStudentId.value
    }
    console.log('=== 开始加载错题列表 ===')
    console.log('加载参数:', params)
    const res = await getWrongQuestions(params)
    console.log('返回结果:', res)
    
    // 确保questions.value是数组
    questions.value = Array.isArray(res.data) ? res.data : Array.isArray(res) ? res : []
    console.log('错题列表长度:', questions.value.length)
    console.log('所有错题数据:', questions.value.map(q => ({ id: q.id, subject_id: q.subject_id, subject_name: q.subject_name, is_mastered: q.is_mastered })))
    
    // 检查错题数据结构
    if (questions.value.length > 0) {
      console.log('第一个错题的完整结构:', questions.value[0])
      console.log('所有字段列表:', Object.keys(questions.value[0]))
      
      // 检查是否有AI评判相关字段
      const aiFields = ['ai_analysis', 'redo_ai_analysis', 'mistake_analysis', 'ai_judgment', 'judgment']
      console.log('AI相关字段检查:')
      aiFields.forEach(field => {
        const hasField = questions.value.some(q => q[field] !== undefined && q[field] !== null && q[field] !== '')
        console.log(`  ${field}: ${hasField ? '有数据' : '无数据'}`)
        if (hasField) {
          const sample = questions.value.find(q => q[field])
          console.log(`    示例:`, sample[field])
        }
      })
    } else {
      console.log('警告：错题列表为空')
    }
  } catch (error) {
    console.error('加载错题失败:', error)
    ElMessage.error('加载失败')
    questions.value = [] // 确保是数组
  } finally {
    loading.value = false
  }
}

async function loadSubjects() {
  try {
    const res = await getSubjects()
    // 确保subjects.value是数组
    subjects.value = Array.isArray(res.data) ? res.data : Array.isArray(res) ? res : []
    console.log('科目列表:', subjects.value)
    console.log('科目数量:', subjects.value.length)
    
    // 检查科目数据结构
    if (subjects.value.length > 0) {
      console.log('第一个科目的详细结构:', {
        id: subjects.value[0].id,
        name: subjects.value[0].name,
        stage: subjects.value[0].stage
      })
    }
  } catch (error) {
    console.error('加载科目失败:', error)
    subjects.value = [] // 确保是数组
  }
}

async function loadTodayReviews() {
  try {
    const res = await getTodayReviews()
    // 后端返回格式: { code: 200, data: { subjects: [...], total, completed, ... } }
    // 需要从 subjects 中扁平化提取 items
    const data = res.data || res
    const subjects = data.subjects || data || []
    const items = []
    if (Array.isArray(subjects)) {
      subjects.forEach(subj => {
        if (subj.items && Array.isArray(subj.items)) {
          items.push(...subj.items)
        }
      })
    }
    todayReviewItems.value = items
    console.log('今日复习列表:', todayReviewItems.value.length, '题')
    
    // 如果有今日复习数据，自动定位到第一个未完成的
    if (todayReviewItems.value.length > 0) {
      nextTick(() => {
        const firstUncompleted = todayReviewItems.value.find(item => !item.is_completed)
        if (firstUncompleted) {
          const el = document.querySelector(`[data-question-id="${firstUncompleted.wrong_question_id}"]`)
          if (el) {
            el.scrollIntoView({ behavior: 'smooth', block: 'center' })
            el.classList.add('card-highlight')
            setTimeout(() => el.classList.remove('card-highlight'), 3000)
          }
        }
      })
    }
  } catch (error) {
    console.error('加载今日复习列表失败:', error)
    todayReviewItems.value = []
  }
}

async function onSortChange() {
  await loadQuestions()
}

// ===== 详情弹窗 =====
async function openDetail(item) {
  currentItem.value = item
  
  console.log('🚀 打开错题详情，ID:', item.id)
  console.log('📋 错题完整数据:', item)
  console.log('📋 redo_ai_analysis:', item.redo_ai_analysis)
  
  // 尝试从多个可能的字段中获取 AI 评判结果
  let aiResult = null
  
  // 1. 优先从 redo_ai_analysis 字段获取（数据库中这个字段已经有完整数据）
  if (item.redo_ai_analysis) {
    console.log('✅ 找到 redo_ai_analysis')
    try {
      aiResult = typeof item.redo_ai_analysis === 'string'
        ? JSON.parse(item.redo_ai_analysis)
        : item.redo_ai_analysis
      console.log('✅ 成功解析 redo_ai_analysis:', aiResult)
    } catch (e) {
      console.error('❌ 解析 redo_ai_analysis 失败:', e)
    }
  }
  
  // 2. 如果没有从 redo_ai_analysis 获取到，再尝试调用 API 获取重做历史
  if (!aiResult) {
    try {
      console.log('📡 尝试获取重做历史')
      const historyRes = await getWrongQuestionRedoHistory(item.id, { limit: 1 })
      console.log('📡 获取到的重做历史:', historyRes)
      
      if (historyRes && historyRes.history && historyRes.history.length > 0) {
        const latestHistory = historyRes.history[historyRes.history.length - 1]
        console.log('📡 最新重做历史:', latestHistory)
        
        aiResult = {
          is_correct: latestHistory.is_correct,
          analysis: latestHistory.ai_analysis,
          weakness_found: latestHistory.weakness_found || [],
          guidance: latestHistory.guidance,
          encouragement: latestHistory.encouragement,
          explanation_quality: latestHistory.explanation_quality,
          explanation_feedback: latestHistory.explanation_feedback
        }
        console.log('✅ 从重做历史构建的AI结果:', aiResult)
      }
    } catch (error) {
      console.error('❌ 获取重做历史失败:', error)
    }
  }
  
  // 3. 如果还没有，尝试从其他字段获取
  if (!aiResult) {
    // 尝试 analysis
    if (item.analysis) {
      console.log('📡 使用 analysis')
      aiResult = { analysis: item.analysis }
    }
    // 尝试 mistake_analysis
    else if (item.mistake_analysis) {
      console.log('📡 使用 mistake_analysis')
      aiResult = {
        is_correct: false,
        analysis: item.mistake_analysis,
        weakness_found: [],
        guidance: '',
        encouragement: ''
      }
    }
  }
  
  currentAiResult.value = aiResult
  console.log('最终 AI 结果:', currentAiResult.value)
  
  drawerVisible.value = true
}

async function handleSubmitRedo(payload) {
  // 处理申辩更新事件（AI修正了评判结论）
  if (payload.type === 'appeal-updated') {
    if (payload.judgment) {
      currentAiResult.value = { ...currentAiResult.value, ...payload.judgment }
      ElMessage.success('AI已根据你的申辩更新了评判结果！')
    }
    return
  }

  let redoSuccess = false
  let apiAiResult = null
  try {
    const res = await submitRedo(payload.wrong_question_id, {
      redo_answer: payload.redo_answer,
      redo_answer_image_url: payload.redo_answer_image_url || '',
      explanation: payload.redo_explanation
    })
    if (res?.ai_analysis) {
      currentAiResult.value = res.ai_analysis
      apiAiResult = res.ai_analysis
    }
    redoSuccess = true
    await loadQuestions()
    const updated = questions.value.find(q => q.id === payload.wrong_question_id)
    if (updated && currentItem.value?.id === payload.wrong_question_id) {
      Object.assign(currentItem.value, updated)
      if (!apiAiResult && currentItem.value.redo_ai_analysis) {
        try {
          currentAiResult.value = typeof currentItem.value.redo_ai_analysis === 'string'
            ? JSON.parse(currentItem.value.redo_ai_analysis)
            : currentItem.value.redo_ai_analysis
        } catch {
          // 解析失败时不覆盖已有的AI结果
        }
      }
    }
  } catch (error) {
    console.error('提交重做失败:', error)
    const errMsg = error.code === 'ECONNABORTED' ? 'AI评判超时，请稍后再试'
      : error.code === 'ERR_NETWORK' ? '网络连接失败，请检查后端服务是否运行'
      : (error.response?.data?.detail || error.message || '未知错误')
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

  if (reviewMode.value) {
    try {
      const quality = currentAiResult.value?.is_correct ? 3 : 1
      await completeReview(payload.wrong_question_id, quality)
      await loadTodayReviews()
      const nextUncompleted = todayReviewItems.value.find(item => !item.is_completed)
      if (nextUncompleted) {
        pendingReviewNextId = nextUncompleted.wrong_question_id
      }
      ElMessage.success('复习完成，请查看AI评判结果后关闭')
      return
    } catch (e) {
      console.error('标记复习完成失败:', e)
      if (e.response?.status !== 404) {
        ElMessage.warning('标记复习完成失败: ' + (e.response?.data?.detail || e.message))
      }
    }
  }

  if (redoSuccess) {
    ElMessage.success('提交成功')
  }
}

function handleGoToKnowledge(kpId) {
  router.push({ path: '/student/knowledge', query: { kp: kpId } })
}

let pendingReviewNextId = null

function handleDrawerClose() {
  if (reviewMode.value && pendingReviewNextId) {
    const nextId = pendingReviewNextId
    pendingReviewNextId = null
    nextTick(() => {
      const el = document.querySelector(`[data-question-id="${nextId}"]`)
      if (el) {
        el.scrollIntoView({ behavior: 'smooth', block: 'center' })
        el.classList.add('card-highlight')
        setTimeout(() => el.classList.remove('card-highlight'), 2000)
      }
    })
  }
}

// 检查是否有AI评判
function hasAiAnalysis(item) {
  return !!(item.latest_history_ai_analysis ||
           item.redo_ai_analysis || 
           item.ai_analysis || 
           item.ai_judgment || 
           item.judgment || 
           item.mistake_analysis)
}

// 调试：打印所有错题的AI信息
function debugAllQuestions() {
  console.log('========== 所有错题AI信息调试 ==========')
  console.log('总错题数:', questions.value.length)
  
  const aiFields = ['redo_ai_analysis', 'ai_analysis', 'ai_judgment', 'judgment', 'mistake_analysis']
  
  questions.value.forEach((item, index) => {
    console.log(`\n--- 错题 ${index + 1} (ID: ${item.id}) ---`)
    console.log('所有字段:', Object.keys(item))
    
    aiFields.forEach(field => {
      const value = item[field]
      if (value !== undefined && value !== null && value !== '') {
        console.log(`  ✅ ${field}:`, value)
      } else {
        console.log(`  ❌ ${field}: 无数据`)
      }
    })
  })
  console.log('\n========== 调试结束 ==========')
}

// 测试重做历史API
async function testRedoHistoryAPI() {
  console.log('========== 测试重做历史API ==========')
  try {
    console.log('调用API: getWrongQuestionRedoHistory(1)')
    const historyRes = await getWrongQuestionRedoHistory(1)
    console.log('API返回结果:', historyRes)
    console.log('API返回结果类型:', typeof historyRes)
    console.log('history字段:', historyRes.history)
    console.log('history字段类型:', typeof historyRes.history)
    console.log('history字段长度:', historyRes.history?.length)
    
    if (historyRes.history && historyRes.history.length > 0) {
      console.log('第一条记录:', historyRes.history[0])
      console.log('最后一条记录:', historyRes.history[historyRes.history.length - 1])
    }
  } catch (error) {
    console.error('API调用失败:', error)
  }
  console.log('========== 测试结束 ==========')
}

// 批量排查指定错题的历史AI评判
async function debugAllQuestionsWithHistory() {
  const targetIds = [37, 35, 34, 33, 32, 30, 29, 25, 16, 15, 14, 13, 5, 1]
  console.log('========== 批量排查指定错题 ==========')
  console.log('目标错题ID:', targetIds)
  
  for (const questionId of targetIds) {
    console.log(`\n===== 排查错题ID ${questionId} =====`)
    
    // 1. 查找错题数据
    const question = questions.value.find(q => q.id === questionId)
    if (!question) {
      console.log(`❌ 错题ID ${questionId} 在列表中不存在`)
      continue
    }
    console.log('✅ 找到错题数据:', question)
    console.log('  redo_count:', question.redo_count)
    console.log('  has_history_ai_analysis:', question.has_history_ai_analysis)
    console.log('  latest_history_ai_analysis:', question.latest_history_ai_analysis)
    console.log('  redo_ai_analysis:', question.redo_ai_analysis)
    
    // 2. 尝试调用API获取重做历史
    try {
      console.log('  📡 调用API获取重做历史...')
      const historyRes = await getWrongQuestionRedoHistory(questionId)
      console.log('  API返回结果:', historyRes)
      
      if (historyRes && historyRes.history && historyRes.history.length > 0) {
        console.log(`  ✅ 找到 ${historyRes.history.length} 条历史记录`)
        const latestHistory = historyRes.history[historyRes.history.length - 1]
        console.log('  最新历史记录:', latestHistory)
        console.log('  ai_analysis:', latestHistory.ai_analysis)
        console.log('  is_correct:', latestHistory.is_correct)
      } else {
        console.log('  ❌ 没有找到历史记录')
      }
    } catch (error) {
      console.error('  ❌ API调用失败:', error)
    }
  }
  console.log('\n========== 批量排查结束 ==========')
}

// ===== 切换掌握/未掌握 =====
async function toggleMastered(item) {
  const oldState = item.is_mastered
  const newState = !oldState
  try {
    await redoCorrect(item.id)
    // 更新传入的 item 对象
    item.is_mastered = newState
    // 同时更新 questions 数组中的原始对象（确保统计正确）
    const originalItem = questions.value.find(q => q.id === item.id)
    if (originalItem) {
      originalItem.is_mastered = newState
    }
    ElMessage.success(newState ? '已标记为掌握' : '已标记为未掌握，下次再确认')
  } catch (error) {
    ElMessage.error('操作失败')
  }
}

// ===== 删除 =====
async function confirmDelete(item) {
  try {
    await ElMessageBox.confirm(
      `确定删除这道错题吗？"${item.question?.substring(0, 30)}${item.question?.length > 30 ? '...' : ''}"`,
      '确认删除',
      { confirmButtonText: '删除', cancelButtonText: '取消', type: 'warning' }
    )
    await deleteWrongQuestion(item.id)
    ElMessage.success('已删除')
    await loadQuestions()
  } catch (e) {
    if (e !== 'cancel') {
      ElMessage.error('删除失败')
    }
  }
}

// 排序监听
watch(sortBy, () => { loadQuestions() })

// ===== 复习导航处理 =====
function handleReviewNavigation() {
  const reviewParam = route.query.review
  const subjectParam = route.query.subject

  if (reviewParam === 'today') {
    reviewMode.value = true
    filterSubject.value = subjectParam ? parseInt(subjectParam) : ''
    loadTodayReviews()
  } else {
    reviewMode.value = false
    if (subjectParam) {
      filterSubject.value = parseInt(subjectParam)
    }
  }
}

// 监听路由变化（处理直接在已加载页面时跳转过来的情况）
watch(() => route.query, (newQuery) => {
  if (newQuery.review === 'today') {
    reviewMode.value = true
    if (newQuery.subject) {
      filterSubject.value = parseInt(newQuery.subject)
    }
    loadTodayReviews()
  } else {
    reviewMode.value = false
  }
}, { immediate: false })

// ===== 初始化 =====
onMounted(() => {
  loadSubjects()
  loadQuestions()
  // 处理复习导航
  handleReviewNavigation()
})
</script>

<style scoped>
.wq-page {
  padding: 32px;
  max-width: 1200px;
  margin: 0 auto;
}

/* ===== 复习模式提示条 ===== */
.review-mode-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 24px;
  background: linear-gradient(135deg, #fff3e0, #ffe0b2);
  border-radius: 12px;
  margin-bottom: 24px;
  border: 2px solid #ff9800;
  animation: fadeInUp 0.5s ease-out;
}

.review-mode-left {
  display: flex;
  align-items: center;
  gap: 12px;
}

.review-mode-icon {
  font-size: 24px;
}

.review-mode-text {
  font-size: 18px;
  font-weight: 600;
  color: #e65100;
}

.review-mode-progress {
  font-size: 14px;
  color: #f57c00;
}

/* ===== 统计栏 ===== */
.stats-bar {
  display: flex;
  align-items: center;
  gap: 20px;
  padding: 24px 32px;
  background: linear-gradient(135deg, #f0f9eb 0%, #e3f2fd 100%);
  border-radius: 16px;
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.08);
  margin-bottom: 32px;
  animation: fadeInUp 0.8s ease-out;
  flex-wrap: nowrap;
  overflow-x: auto;
  padding-bottom: 12px;
}

.stats-bar::-webkit-scrollbar {
  height: 4px;
}

.stats-bar::-webkit-scrollbar-track {
  background: rgba(255, 255, 255, 0.5);
  border-radius: 2px;
}

.stats-bar::-webkit-scrollbar-thumb {
  background: rgba(0, 0, 0, 0.1);
  border-radius: 2px;
}

.stats-bar::-webkit-scrollbar-thumb:hover {
  background: rgba(0, 0, 0, 0.2);
}

.stat-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 20px;
  background: rgba(255, 255, 255, 0.8);
  border-radius: 12px;
  backdrop-filter: blur(10px);
  border: 1px solid rgba(255, 255, 255, 0.5);
  flex: 1;
  min-width: 100px;
  transition: all 0.3s ease;
}

.stat-item:hover {
  transform: translateY(-4px);
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.12);
  background: rgba(255, 255, 255, 0.95);
}

.stat-value {
  font-size: 32px;
  font-weight: 700;
  background: linear-gradient(135deg, #67c23a, #409eff);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
  transition: all 0.3s ease;
}

.stat-item:hover .stat-value {
  transform: scale(1.1);
}

.stat-danger {
  background: linear-gradient(135deg, #f56c6c, #f093fb);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
}

.stat-success {
  background: linear-gradient(135deg, #67c23a, #85ce61);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
}

.stat-warning {
  background: linear-gradient(135deg, #e6a23c, #f39c12);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
}

.stat-label {
  font-size: 14px;
  color: #606266;
  font-weight: 500;
  transition: color 0.3s ease;
}

.stat-item:hover .stat-label {
  color: #303133;
}

.stat-divider {
  width: 1px;
  height: 60px;
  background: rgba(255, 255, 255, 0.5);
}

/* ===== 工具栏 ===== */
.toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 32px;
  gap: 16px;
  flex-wrap: nowrap;
  animation: fadeInUp 0.8s ease-out 0.2s both;
  overflow-x: auto;
  padding-bottom: 8px;
}

.toolbar::-webkit-scrollbar {
  height: 4px;
}

.toolbar::-webkit-scrollbar-track {
  background: #f1f1f1;
  border-radius: 2px;
}

.toolbar::-webkit-scrollbar-thumb {
  background: #c1c1c1;
  border-radius: 2px;
}

.toolbar::-webkit-scrollbar-thumb:hover {
  background: #a8a8a8;
}

.toolbar-left {
  display: flex;
  gap: 12px;
  align-items: center;
  flex: 1;
  min-width: 0;
}

.search-input {
  width: 240px !important;
  border-radius: 12px;
  border: 2px solid #e4e7ed;
  transition: all 0.3s ease;
  flex-shrink: 1;
  min-width: 180px;
}

.search-input:hover {
  border-color: #67c23a;
  box-shadow: 0 0 0 3px rgba(103, 194, 58, 0.1);
}

.search-input :deep(.el-input__wrapper) {
  border-radius: 12px;
}

.filter-select {
  width: 120px !important;
  border-radius: 12px;
  border: 2px solid #e4e7ed;
  transition: all 0.3s ease;
  flex-shrink: 0;
}

/* 响应式设计 */
@media (max-width: 1024px) {
  .search-input {
    width: 200px !important;
  }
  .filter-select {
    width: 110px !important;
  }
}

@media (max-width: 768px) {
  .toolbar {
    gap: 12px;
  }
  .search-input {
    width: 180px !important;
  }
  .filter-select {
    width: 100px !important;
  }
  .add-btn,
  .import-btn {
    padding: 8px 12px;
    font-size: 12px;
  }
}

@media (max-width: 480px) {
  .toolbar {
    gap: 8px;
  }
  .search-input {
    width: 150px !important;
    min-width: 120px;
  }
  .filter-select {
    width: 90px !important;
  }
  .add-btn,
  .import-btn {
    padding: 6px 10px;
    font-size: 11px;
  }
  .toolbar-left {
    gap: 8px;
  }
}

.filter-select:hover {
  border-color: #67c23a;
  box-shadow: 0 0 0 3px rgba(103, 194, 58, 0.1);
}

.filter-select :deep(.el-select__wrapper) {
  border-radius: 12px;
}

.add-btn,
.import-btn {
  flex-shrink: 0;
  border-radius: 8px;
  transition: all 0.3s ease;
  position: relative;
  overflow: hidden;
}

.add-btn {
  background: linear-gradient(135deg, #67c23a, #85ce61);
  border-color: #67c23a;
}

.add-btn:hover {
  background: linear-gradient(135deg, #85ce61, #67c23a);
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(103, 194, 58, 0.4);
}

.import-btn {
  background: linear-gradient(135deg, #409eff, #667eea);
  border-color: #409eff;
  margin-left: 12px;
}

.import-btn:hover {
  background: linear-gradient(135deg, #667eea, #409eff);
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(64, 158, 255, 0.4);
}

.add-btn::before,
.import-btn::before {
  content: '';
  position: absolute;
  top: 0;
  left: -100%;
  width: 100%;
  height: 100%;
  background: linear-gradient(90deg, transparent, rgba(255, 255, 255, 0.2), transparent);
  transition: left 0.6s ease;
}

.add-btn:hover::before,
.import-btn:hover::before {
  left: 100%;
}

/* ===== 错题卡片 ===== */
.questions-list {
  min-height: 400px;
}

.empty-state {
  padding: 80px 0;
  text-align: center;
  animation: fadeInUp 0.8s ease-out;
}

.question-cards {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(360px, 1fr));
  gap: 24px;
}

.question-card {
  background: #fff;
  border-radius: 16px;
  padding: 20px;
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.08);
  cursor: pointer;
  transition: all 0.3s ease;
  border: 1px solid #e4e7ed;
  position: relative;
  overflow: hidden;
  animation: fadeInUp 0.6s ease-out;
}

.question-card::before {
  content: '';
  position: absolute;
  left: 0;
  top: 0;
  bottom: 0;
  width: 4px;
  background: linear-gradient(135deg, #67c23a, #409eff);
  transform: scaleY(0);
  transition: transform 0.3s ease;
}

.question-card:hover {
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.12);
  transform: translateY(-6px);
  border-color: #67c23a;
}

.question-card:hover::before {
  transform: scaleY(1);
}

.question-card.card-mastered {
  opacity: 0.8;
  border-color: var(--el-color-success-light-5);
}

.question-card.card-mastered:hover {
  opacity: 1;
}

/* 复习已完成卡片样式 */
.question-card.card-review-completed {
  opacity: 0.75;
  border-color: var(--el-color-success-light-5);
  background: linear-gradient(135deg, #f0f9eb, #e8f5e9);
}

.question-card.card-review-completed:hover {
  opacity: 0.9;
}

/* 高亮错题样式 */
.question-card.card-highlight {
  border-color: var(--el-color-primary) !important;
  box-shadow: 0 0 0 3px rgba(64, 158, 255, 0.3);
  animation: highlight-flash 2s ease-in-out;
}

@keyframes highlight-flash {
  0%, 100% { box-shadow: 0 0 0 0 rgba(64, 158, 255, 0); }
  50% { box-shadow: 0 0 0 15px rgba(64, 158, 255, 0.3); }
}

html.dark .question-card.highlight-flash {
  animation: highlight-flash-dark 2s ease-in-out;
}

@keyframes highlight-flash-dark {
  0%, 100% { box-shadow: 0 0 0 0 rgba(64, 158, 255, 0); }
  50% { box-shadow: 0 0 0 15px rgba(64, 158, 255, 0.3); }
}

/* 卡片头部 */
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: 16px;
  flex-wrap: wrap;
  gap: 12px;
}

.card-left {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  align-items: center;
}

.subject-badge {
  display: inline-block;
  padding: 6px 16px;
  border-radius: 16px;
  font-size: 13px;
  font-weight: 600;
  background: linear-gradient(135deg, #ecf5ff, #d6ecff);
  color: var(--el-color-primary);
  transition: all 0.3s ease;
}

.subject-badge:hover {
  background: linear-gradient(135deg, #409eff, #667eea);
  color: white;
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(64, 158, 255, 0.3);
}

.question-id-badge {
  display: inline-block;
  padding: 4px 12px;
  border-radius: 8px;
  font-size: 12px;
  font-weight: 600;
  background: linear-gradient(135deg, #f0f9eb, #e6f7e6);
  color: var(--el-color-success);
  font-family: monospace;
  transition: all 0.3s ease;
}

.question-id-badge:hover {
  background: linear-gradient(135deg, #67c23a, #85ce61);
  color: white;
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(103, 194, 58, 0.3);
}

.tag-badge {
  display: inline-block;
  padding: 4px 12px;
  border-radius: 12px;
  font-size: 12px;
  font-weight: 500;
  transition: all 0.3s ease;
}

.tag-redone {
  background: linear-gradient(135deg, #fdf6ec, #f9e8c9);
  color: var(--el-color-success);
}

.tag-redone:hover {
  background: linear-gradient(135deg, #67c23a, #85ce61);
  color: white;
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(103, 194, 58, 0.3);
}

.tag-exam {
  background: linear-gradient(135deg, #f5f0ff, #e6e0ff);
  color: var(--el-color-info);
}

.tag-exam:hover {
  background: linear-gradient(135deg, #909399, #606266);
  color: white;
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(144, 147, 153, 0.3);
}

/* 卡片内容 */
.card-body {
  margin-bottom: 16px;
}

.question-image-wrap {
  display: flex;
  gap: 12px;
  margin-bottom: 16px;
  flex-wrap: wrap;
}

.question-thumb {
  width: 100px;
  height: 100px;
  border-radius: 12px;
  cursor: pointer;
  object-fit: cover;
  border: 2px solid #e4e7ed;
  transition: all 0.3s ease;
}

.question-thumb:hover {
  transform: scale(1.05);
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.15);
  border-color: #67c23a;
}

.image-more {
  width: 100px;
  height: 100px;
  border-radius: 12px;
  background: linear-gradient(135deg, #f5f7fa, #e4e7ed);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 16px;
  color: #909399;
  font-weight: 600;
  transition: all 0.3s ease;
  border: 2px dashed #dcdfe6;
}

.image-more:hover {
  background: linear-gradient(135deg, #e3f2fd, #ecf5ff);
  color: #409eff;
  border-color: #409eff;
  transform: translateY(-2px);
}

.question-text {
  font-size: 15px;
  line-height: 1.6;
  color: #303133;
  margin-bottom: 12px;
  display: -webkit-box;
  -webkit-line-clamp: 4;
  -webkit-box-orient: vertical;
  overflow: hidden;
  transition: all 0.3s ease;
}

.question-card:hover .question-text {
  color: #2d5a27;
}

.question-text :deep(.markdown-content) {
  display: block;
  font-size: 14px;
  line-height: 1.6;
}

.question-text :deep(.katex) {
  font-size: 0.95em;
}

.question-text :deep(.katex-display) {
  margin: 0.3em 0;
}

.card-meta {
  display: flex;
  gap: 16px;
  flex-wrap: wrap;
  font-size: 13px;
  color: #909399;
  transition: all 0.3s ease;
}

.question-card:hover .card-meta {
  color: #606266;
}

.meta-item {
  display: flex;
  align-items: center;
  gap: 6px;
  transition: all 0.3s ease;
}

.meta-item:hover {
  color: #409eff;
  transform: translateX(4px);
}

/* 卡片底部 */
.card-footer {
  display: flex;
  gap: 8px;
  padding-top: 12px;
  border-top: 1px solid #f0f0f0;
  flex-wrap: nowrap;
  justify-content: space-between;
}

.card-footer .footer-btn {
  flex: 1;
  min-width: 0;
  padding: 6px 8px;
  transition: all 0.2s ease;
  border-radius: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
}

.card-footer .footer-btn .btn-text {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.card-footer .footer-btn-delete {
  color: var(--el-color-danger);
}

.card-footer .footer-btn-delete:hover {
  background: rgba(245, 108, 108, 0.1);
}

.card-footer .footer-btn:hover {
  transform: translateY(-1px);
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
}

/* ===== 表单样式 ===== */
.wq-form .form-row {
  display: flex;
  gap: 16px;
  margin-bottom: 20px;
  flex-wrap: wrap;
}

.wq-form .form-row .el-form-item {
  flex: 1;
  min-width: 220px;
}

.form-divider {
  font-size: 14px;
  font-weight: 600;
  color: #606266;
  padding: 12px 0 8px;
  margin-top: 12px;
  border-bottom: 1px solid #f0f0f0;
  position: relative;
}

.form-divider::after {
  content: '';
  position: absolute;
  left: 0;
  bottom: -1px;
  width: 60px;
  height: 3px;
  background: linear-gradient(135deg, #67c23a, #409eff);
  border-radius: 3px;
}

.tag-input-wrap {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
}

.tag-input-item {
  margin: 0;
  transition: all 0.3s ease;
}

.tag-input-item:hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
}

.json-list-input {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.json-list-item {
  display: flex;
  gap: 12px;
  align-items: center;
}

.json-list-item .el-input {
  flex: 1;
  border-radius: 8px;
}

.json-list-item .el-button {
  border-radius: 8px;
  transition: all 0.3s ease;
}

.json-list-item .el-button:hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(245, 108, 108, 0.4);
}

/* ===== 图片上传区域 ===== */
.image-upload-area {
  width: 100%;
}

.image-preview-list {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 12px;
}

.image-preview-item {
  position: relative;
  width: 100px;
  height: 100px;
  border-radius: 12px;
  overflow: hidden;
  border: 2px solid #e4e7ed;
  transition: all 0.3s ease;
}

.image-preview-item:hover {
  border-color: #67c23a;
  transform: scale(1.05);
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.15);
}

.preview-thumb {
  width: 100%;
  height: 100%;
}

.preview-remove {
  position: absolute;
  top: 8px;
  right: 8px;
  width: 24px;
  height: 24px;
  border-radius: 50%;
  background: linear-gradient(135deg, #f56c6c, #f093fb);
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  color: #fff;
  font-size: 14px;
  box-shadow: 0 2px 8px rgba(245, 108, 108, 0.4);
  transition: all 0.3s ease;
  opacity: 0;
}

.image-preview-item:hover .preview-remove {
  opacity: 1;
  transform: scale(1.1);
}

.preview-loading {
  position: absolute;
  inset: 0;
  background: rgba(255, 255, 255, 0.9);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 20px;
  color: var(--el-color-primary);
  border-radius: 12px;
}

.image-upload-actions {
  display: flex;
  gap: 12px;
  align-items: center;
  margin-bottom: 12px;
  flex-wrap: wrap;
}

.paste-hint {
  margin-top: 8px;
  font-size: 12px;
  color: var(--el-color-primary);
  background: linear-gradient(135deg, #ecf5ff, #d6ecff);
  padding: 6px 12px;
  border-radius: 8px;
  display: inline-block;
  font-weight: 500;
  transition: all 0.3s ease;
}

.paste-hint:hover {
  background: linear-gradient(135deg, #409eff, #667eea);
  color: white;
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(64, 158, 255, 0.3);
}

.image-hint {
  margin-top: 8px;
  font-size: 12px;
  color: #909399;
}

/* ===== AI 识别进度 ===== */
.ai-recognize-bar {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 16px 20px;
  background: linear-gradient(135deg, #f0f9eb, #e6f7e6);
  border-radius: 12px;
  color: var(--el-color-success);
  font-size: 14px;
  margin: -20px -20px 20px -20px;
  animation: recognizePulse 1.5s ease-in-out infinite;
  box-shadow: 0 2px 8px rgba(103, 194, 58, 0.2);
  font-weight: 500;
}

@keyframes recognizePulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.7; }
}

/* ===== 响应式 ===== */
@media (max-width: 768px) {
  .wq-page { padding: 24px 16px; }

  .stats-bar {
    gap: 16px;
    padding: 20px 24px;
  }

  .stat-value { font-size: 28px; }

  .toolbar {
    align-items: center;
  }

  .toolbar-left {
    align-items: center;
  }

  .wq-form .form-row {
    flex-direction: column;
    gap: 16px;
  }

  .question-cards {
    grid-template-columns: 1fr;
    gap: 16px;
  }

  .question-card {
    padding: 16px;
  }

  .question-thumb,
  .image-more {
    width: 80px;
    height: 80px;
  }

  .card-footer {
    gap: 4px;
  }

  .card-footer .footer-btn {
    padding: 4px 6px;
    font-size: 12px;
  }

  .card-footer .footer-btn .btn-text {
    display: none;
  }

  .card-footer .footer-btn .el-icon {
    margin: 0;
  }
}

/* ===== 批量导入样式 ===== */
.import-upload {
  width: 100%;
  margin: 20px 0;
  border-radius: 12px;
  border: 2px dashed #dcdfe6;
  transition: all 0.3s ease;
}

.import-upload:hover {
  border-color: #67c23a;
  background: rgba(103, 194, 58, 0.05);
}

.import-upload :deep(.el-upload-dragger) {
  width: 100%;
  height: 160px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  border-radius: 12px;
}

.import-result {
  margin-top: 20px;
}

.import-result ul {
  max-height: 120px;
  overflow-y: auto;
}

/* ===== 动画关键帧 ===== */
@keyframes fadeInUp {
  from {
    opacity: 0;
    transform: translateY(30px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

/* ===== 响应式设计 - 统计栏 ===== */
@media (max-width: 768px) {
  .stats-bar {
    gap: 16px;
    padding: 20px 24px;
  }
  .stat-item {
    padding: 16px;
    min-width: 80px;
  }
  .stat-value {
    font-size: 28px;
  }
  .stat-label {
    font-size: 13px;
  }
  .stat-divider {
    height: 50px;
  }
}

@media (max-width: 480px) {
  .stats-bar {
    gap: 12px;
    padding: 16px 20px;
  }
  .stat-item {
    padding: 12px;
    min-width: 70px;
  }
  .stat-value {
    font-size: 24px;
  }
  .stat-label {
    font-size: 12px;
  }
  .stat-divider {
    height: 40px;
  }
}
</style>
