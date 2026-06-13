<template>
  <div class="page">
    <div class="page-header">
      <h2 class="page-title">知识点管理</h2>
      <div class="header-btns">
        <el-button @click="downloadTemplate">
          <el-icon><Download /></el-icon> 下载导入模板
        </el-button>
        <el-button @click="showImport = true">
          <el-icon><Upload /></el-icon> Excel 导入
        </el-button>
        <el-button @click="exportData" :disabled="!selectedSubjectId">
          <el-icon><DocumentCopy /></el-icon> 导出当前科目
        </el-button>
        <el-button type="primary" @click="openAdd" :disabled="!selectedSubjectId">
          <el-icon><Plus /></el-icon> 添加知识点
        </el-button>
      </div>
    </div>

    <el-row :gutter="16" style="flex:1; height:calc(100vh - 140px)">

      <!-- 左侧：阶段 + 科目树 -->
      <el-col :span="5">
        <el-card class="subject-tree" shadow="never">
          <div
            v-for="(stageInfo, stageKey) in stageTree"
            :key="stageKey"
            class="stage-block"
          >
            <!-- 阶段标题 -->
            <div class="stage-title" @click="stageInfo.open = !stageInfo.open">
              <el-icon style="font-size:12px; margin-right:4px">
                <component :is="stageInfo.open ? 'ArrowDown' : 'ArrowRight'" />
              </el-icon>
              <span>{{ stageInfo.label }}</span>
              <el-badge :value="stageInfo.subjects.length" type="info" class="stage-badge" />
            </div>

            <!-- 科目列表 -->
            <transition name="slide">
              <div v-show="stageInfo.open">
                <div
                  v-for="sub in stageInfo.subjects"
                  :key="sub.id"
                  class="subject-item"
                  :class="{ active: selectedSubjectId === sub.id }"
                  @click="selectSubject(sub, stageKey)"
                >
                  <span>{{ sub.name }}</span>
                  <el-badge
                    v-if="subjectCountMap[sub.id] !== undefined"
                    :value="subjectCountMap[sub.id]"
                    :max="9999"
                    :type="subjectCountMap[sub.id] > 0 ? 'success' : 'info'"
                    class="kp-count"
                  />
                </div>
              </div>
            </transition>
          </div>
        </el-card>
      </el-col>

      <!-- 右侧：知识点表格 -->
      <el-col :span="19">
        <div v-if="!selectedSubjectId" class="empty-tip">
          <el-empty description="← 请从左侧选择一个科目" />
        </div>

        <el-card v-else shadow="never" class="kp-card">
          <template #header>
            <div class="kp-card-header">
              <span>
                <el-tag type="primary" size="small" style="margin-right:6px">
                  {{ currentStageName }}
                </el-tag>
                <strong>{{ currentSubjectName }}</strong>
                <span style="color:#909399; font-size:13px; margin-left:8px">
                  共 {{ points.length }} 个知识点
                </span>
              </span>
              <div style="display:flex; gap:10px; align-items:center">
                <el-input
                  v-model="searchText"
                  placeholder="搜索知识点..."
                  clearable
                  style="width:180px"
                  :prefix-icon="Search"
                />
                <el-select v-model="filterGrade" placeholder="年级" clearable size="small" style="width:130px">
                  <el-option v-for="g in GRADE_OPTIONS" :key="g" :label="g" :value="g" />
                </el-select>
                <el-select v-model="filterSemester" placeholder="学期" clearable size="small" style="width:100px">
                  <el-option v-for="s in SEMESTER_OPTIONS" :key="s" :label="s" :value="s" />
                </el-select>
                <el-button size="small" @click="saveOrder" :disabled="!orderChanged" type="warning">
                  <el-icon><Rank /></el-icon> 保存排序
                </el-button>
                <el-popconfirm title="确定删除选中的记录吗？" @confirm="batchRemove">
                  <template #reference>
                    <el-button size="small" type="danger" :disabled="!selectedRows.length">
                      批量删除 ({{ selectedRows.length }})
                    </el-button>
                  </template>
                </el-popconfirm>
              </div>
            </div>
          </template>

          <el-table ref="tableRef" :data="paginatedPoints" stripe border max-height="580" 
            @selection-change="handleSelectionChange">
            <el-table-column type="selection" width="40" />
            <el-table-column label="排序" width="60" align="center">
              <template #default="{ row, $index }">
                <div class="drag-handle">
                  <el-icon class="drag-icon"><Rank /></el-icon>
                  <span class="order-num">{{ (currentPage - 1) * pageSize + $index + 1 }}</span>
                </div>
              </template>
            </el-table-column>
            <el-table-column type="index" label="#" width="50" />
            <el-table-column prop="title" label="知识点标题" width="180" show-overflow-tooltip />
            <el-table-column prop="content" label="内容" show-overflow-tooltip />
            <el-table-column prop="grade" label="年级" width="100" show-overflow-tooltip />
            <el-table-column prop="difficulty" label="难度" width="100">
              <template #default="{ row }">
                <el-rate v-model="row.difficulty" disabled :max="5" size="small" />
              </template>
            </el-table-column>
            <el-table-column prop="tags" label="标签" width="100" show-overflow-tooltip />
            <el-table-column label="附件" width="120">
              <template #default="{ row }">
                <div v-if="row.file_name" style="display:flex; align-items:center; gap:4px; flex-wrap:wrap">
                  <el-tag size="small" type="info">{{ row.file_type?.toUpperCase() }}</el-tag>
                  <el-button size="small" type="primary" link @click="previewFile(row)">
                    <el-icon><View /></el-icon>
                  </el-button>
                </div>
                <span v-else style="color:#c0c4cc">无</span>
              </template>
            </el-table-column>
            <el-table-column prop="created_at" label="创建时间" width="110">
              <template #default="{ row }">
                {{ formatDate(row.created_at) }}
              </template>
            </el-table-column>
            <el-table-column label="操作" width="130">
              <template #default="{ row }">
                <el-button size="small" @click="openEdit(row)">编辑</el-button>
                <el-popconfirm title="确定删除吗？" @confirm="remove(row.id)">
                  <template #reference>
                    <el-button size="small" type="danger">删除</el-button>
                  </template>
                </el-popconfirm>
              </template>
            </el-table-column>
          </el-table>
          
          <!-- 拖拽提示 -->
          <div class="drag-tip">
            <el-icon><InfoFilled /></el-icon>
            提示：点击并按住左侧排序图标可上下拖动调整顺序，调整后请点击"保存排序"按钮
          </div>

          <div class="pagination-wrap">
            <el-pagination
              v-model:current-page="currentPage"
              :page-size="pageSize"
              :total="filteredPoints.length"
              layout="total, sizes, prev, pager, next, jumper"
              :page-sizes="[10, 20, 50, 100]"
              background
              size="small"
              style="justify-content: flex-end"
            />
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 添加/编辑对话框 -->
    <el-dialog v-model="dialogVisible" :title="isEdit ? '编辑知识点' : '添加知识点'" :width="isMobile ? '96%' : '500px'" class="knowledge-dialog" :fullscreen="isMobile">
      <el-form :model="form" label-width="90px">
        <el-form-item label="所属科目">
          <span class="kp-name-text">{{ currentStageName }} — {{ currentSubjectName }}</span>
        </el-form-item>
        <el-form-item label="标题">
          <el-input v-model="form.title" placeholder="知识点标题..." />
        </el-form-item>
        <el-form-item label="内容描述">
          <el-input v-model="form.description" type="textarea" :rows="3" placeholder="资料详细描述（可选）" />
        </el-form-item>
        <el-form-item label="详细内容">
          <el-input v-model="form.content" type="textarea" :rows="5" placeholder="知识点详细内容..." />
        </el-form-item>
        <el-form-item label="年级学期">
          <div style="display:flex; gap:8px; width:100%">
            <el-select v-model="form.grade" placeholder="选择年级" clearable style="flex:1">
              <el-option v-for="g in GRADE_OPTIONS" :key="g" :label="g" :value="g" />
            </el-select>
            <el-select v-model="form.semester" placeholder="学期" clearable style="width:100px">
              <el-option v-for="s in SEMESTER_OPTIONS" :key="s" :label="s" :value="s" />
            </el-select>
          </div>
        </el-form-item>
        <el-form-item label="难度">
          <el-rate v-model="form.difficulty" :max="5" show-text :texts="['非常简单','简单','中等','较难','很难']" />
        </el-form-item>
        <el-form-item label="标签">
          <el-input v-model="form.tags" placeholder="多个标签用逗号分隔（可选）" />
        </el-form-item>
        <el-form-item label="附件文件">
          <div v-if="form.file_url" style="width:100%">
            <el-tag closable @close="removeFile" type="success" style="margin-bottom:8px">
              {{ form.file_name }} ({{ formatFileSize(form.file_size) }})
            </el-tag>
            <div style="color:#909399; font-size:12px">点击标签右侧 × 可移除文件，重新上传</div>
          </div>
          <el-upload
            v-else
            accept=".pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.jpg,.png,.gif,.txt,.mp4"
            :auto-upload="false"
            :on-change="handleFileUpload"
            :show-file-list="false"
            :disabled="uploadingFile"
          >
            <el-button size="small" type="primary" :loading="uploadingFile">
              {{ uploadingFile ? '上传中...' : '选择文件' }}
            </el-button>
            <template #tip>
              <div style="color:#909399; font-size:12px; margin-top:4px">
                支持 PDF、Word、Excel、PPT、图片等格式，最大50MB
              </div>
            </template>
          </el-upload>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="save" :loading="uploadingFile">保存</el-button>
      </template>
    </el-dialog>

    <!-- Excel 导入对话框 -->
    <el-dialog v-model="showImport" title="Excel 批量导入知识点" :width="isMobile ? '96%' : '600px'" :fullscreen="isMobile">
      <el-alert type="info" :closable="false" style="margin-bottom:16px">
        <template #title>
          <div>
            <strong>导入说明：</strong>请先点击「下载导入模板」获取 .xlsx 模板文件，按格式填写后上传。<br>
            Excel 列：<code>阶段</code>（小学/初中/高中）、<code>科目</code>、<code>标题</code>、<code>内容</code>、<code>难度</code>（1-5）、<code>标签</code>（可选）
          </div>
        </template>
      </el-alert>

      <el-upload
        ref="uploadRef"
        accept=".xlsx,.xls"
        :auto-upload="false"
        :on-change="onFileChange"
        :limit="1"
        :on-exceed="() => ElMessage.warning('每次只能上传一个文件')"
        drag
      >
        <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
        <div class="el-upload__text">
          将 Excel 文件拖到此处，或 <em>点击选择文件</em>
        </div>
        <template #tip>
          <div style="color:#909399; font-size:12px; margin-top:6px">支持 .xlsx / .xls 格式</div>
        </template>
      </el-upload>

      <!-- 预览解析结果 -->
      <div v-if="previewData.length > 0" style="margin-top:16px">
        <el-divider>预览（共 {{ previewData.length }} 条，最多显示10条）</el-divider>
        <el-table :data="previewData.slice(0,10)" border size="small" max-height="220">
          <el-table-column prop="stage" label="阶段" width="60" />
          <el-table-column prop="subject_name" label="科目" width="70" />
          <el-table-column prop="title" label="标题" width="120" show-overflow-tooltip />
          <el-table-column prop="content" label="内容" show-overflow-tooltip />
          <el-table-column prop="difficulty" label="难度" width="50" />
        </el-table>
      </div>

      <template #footer>
        <el-button @click="cancelImport">取消</el-button>
        <el-button
          type="primary"
          :disabled="previewData.length === 0"
          :loading="importing"
          @click="doImport"
        >
          确认导入 {{ previewData.length > 0 ? `(${previewData.length}条)` : '' }}
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, nextTick } from 'vue'
import Sortable from 'sortablejs'
import * as XLSX from 'xlsx'
import { Search, Rank, InfoFilled, View } from '@element-plus/icons-vue'
import {
  getSubjectsGrouped,
  getKnowledgePoints,
  createKnowledgePoint,
  updateKnowledgePoint,
  deleteKnowledgePoint,
  batchDeleteKnowledgePoints,
  importKnowledgePoints,
  exportKnowledgePoints,
  reorderKnowledgePoints,
  uploadKnowledgeFile
} from '@/api/index'
import { ElMessage } from 'element-plus'

// ===== 阶段配置 =====
const STAGE_LABELS = { primary: '小学', middle: '初中', high: '高中' }
const STAGE_KEYS_CN = { '小学': 'primary', '初中': 'middle', '高中': 'high' }

// ===== 响应式数据 =====
const stageTree = ref({
  primary: { label: '小学', open: true,  subjects: [] },
  middle:  { label: '初中', open: false, subjects: [] },
  high:    { label: '高中', open: false, subjects: [] }
})

const selectedSubjectId  = ref(null)
const selectedStageKey   = ref('')
const currentSubjectName = ref('')
const points             = ref([])
const searchText         = ref('')
const dialogVisible      = ref(false)
const isEdit             = ref(false)
const showImport         = ref(false)
const importing          = ref(false)
const previewData        = ref([])
const subjectCountMap    = ref({})
const uploadRef          = ref(null)
const tableRef          = ref(null)
const form = ref({ 
  title: '', 
  content: '', 
  difficulty: 3, 
  tags: '',
  grade: '',
  semester: '',
  file_url: '',
  file_name: '',
  file_type: '',
  file_size: 0,
  description: ''
})
const originalOrder      = ref([])  // 保存原始顺序
const orderChanged       = ref(false)
const selectedRows       = ref([])
const currentPage         = ref(1)
const pageSize            = ref(20)
const filterGrade         = ref('')
const filterSemester      = ref('')
const uploadingFile       = ref(false)  // 文件上传状态
const GRADE_OPTIONS = [
  '一年级上册','一年级下册','二年级上册','二年级下册',
  '三年级上册','三年级下册','四年级上册','四年级下册',
  '五年级上册','五年级下册','六年级上册','六年级下册',
  '七年级上册','七年级下册','八年级上册','八年级下册',
  '九年级上册','九年级下册','小升初专项','中考专项',
]
const SEMESTER_OPTIONS = ['上学期','下学期']

// 响应式检测
const isMobile = ref(window.innerWidth < 768)
function checkMobile() { isMobile.value = window.innerWidth < 768 }

const currentStageName = computed(() => STAGE_LABELS[selectedStageKey.value] || '')

const filteredPoints = computed(() => {
  let list = points.value
  if (searchText.value) {
    const q = searchText.value.toLowerCase()
    list = list.filter(p =>
      p.title.toLowerCase().includes(q) ||
      (p.content || '').toLowerCase().includes(q) ||
      (p.tags || '').toLowerCase().includes(q)
    )
  }
  if (filterGrade.value) {
    list = list.filter(p => p.grade === filterGrade.value)
  }
  if (filterSemester.value) {
    list = list.filter(p => p.semester === filterSemester.value)
  }
  return list
})

const paginatedPoints = computed(() => {
  const start = (currentPage.value - 1) * pageSize.value
  return filteredPoints.value.slice(start, start + pageSize.value)
})

// ===== 初始化 =====
onMounted(async () => {
  window.addEventListener('resize', checkMobile)
  await loadSubjects()
  initDragDrop()
})

onUnmounted(() => {
  window.removeEventListener('resize', checkMobile)
})

let sortableInstance = null

function initDragDrop() {
  nextTick(() => {
    const table = tableRef.value?.$el
    if (!table) return

    const tbody = table.querySelector('.el-table__body-wrapper tbody')
    if (!tbody) return

    // 销毁旧实例（切换科目时需要重建）
    if (sortableInstance) {
      sortableInstance.destroy()
      sortableInstance = null
    }

    sortableInstance = Sortable.create(tbody, {
      animation: 150,
      handle: '.drag-handle',
      ghostClass: 'sortable-ghost',
      dragClass: 'sortable-drag',
      onEnd(evt) {
        const { oldIndex, newIndex } = evt
        if (oldIndex === newIndex) return

        // 同步更新 points 数组
        const movedItem = points.value.splice(oldIndex, 1)[0]
        points.value.splice(newIndex, 0, movedItem)

        orderChanged.value = true
        updateOrderNumbers()
      }
    })
  })
}

function updateOrderNumbers() {
  nextTick(() => {
    const table = tableRef.value?.$el
    if (!table) return
    const orderNums = table.querySelectorAll('.order-num')
    orderNums.forEach((el, i) => {
      el.textContent = i + 1
    })
  })
}

function handleSelectionChange(selection) {
  selectedRows.value = selection
}

// ===== 加载数据 =====
async function loadSubjects() {
  const grouped = await getSubjectsGrouped() || {}
  for (const key of ['primary', 'middle', 'high']) {
    stageTree.value[key].subjects = grouped[key] || []
  }
  loadSubjectCounts()
}

async function loadSubjectCounts() {
  try {
    const countMap = await getKpCountBySubject() || {}
    subjectCountMap.value = countMap
  } catch {}
}

// ===== 选择科目 =====
async function selectSubject(sub, stageKey) {
  if (orderChanged.value) {
    await saveOrder()
  }
  selectedSubjectId.value = sub.id
  selectedStageKey.value = stageKey
  currentSubjectName.value = sub.name
  await loadKP()
}

async function loadKP() {
  if (!selectedSubjectId.value) return
  points.value = await getKnowledgePoints(selectedSubjectId.value) || []
  subjectCountMap.value[selectedSubjectId.value] = points.value.length
  originalOrder.value = points.value.map(p => p.id)
  orderChanged.value = false
  nextTick(() => {
    updateOrderNumbers()
    initDragDrop()
  })
}

// ===== 保存排序 =====
async function saveOrder() {
  const items = points.value.map((p, index) => ({
    id: p.id,
    sort_order: index + 1
  }))
  
  try {
    await reorderKnowledgePoints(items)
    originalOrder.value = items.map(i => i.id)
    orderChanged.value = false
    ElMessage.success('排序已保存')
  } catch (e) {
    console.error('保存排序失败', e)
    ElMessage.error('保存排序失败')
  }
}

// ===== 添加 / 编辑 =====
function openAdd() {
  form.value = { 
    title: '', 
    content: '', 
    difficulty: 3, 
    tags: '',
    grade: '',
    semester: '',
    file_url: '',
    file_name: '',
    file_type: '',
    file_size: 0,
    description: ''
  }
  isEdit.value = false
  dialogVisible.value = true
}

function openEdit(row) {
  form.value = { ...row }
  isEdit.value = true
  dialogVisible.value = true
}

async function handleFileUpload(uploadFile) {
  if (!uploadFile) return
  
  uploadingFile.value = true
  try {
    const res = await uploadKnowledgeFile(uploadFile.raw || uploadFile)
    form.value.file_url = res.file_url
    form.value.file_name = res.file_name
    form.value.file_type = res.file_type
    form.value.file_size = res.file_size
    
    ElMessage.success('文件上传成功！')
  } catch (e) {
    console.error('文件上传失败:', e)
    ElMessage.error('文件上传失败：' + (e?.response?.data?.detail || e.message))
  } finally {
    uploadingFile.value = false
  }
}

function removeFile() {
  form.value.file_url = ''
  form.value.file_name = ''
  form.value.file_type = ''
  form.value.file_size = 0
}

function formatFileSize(bytes) {
  if (!bytes) return '0 B'
  const k = 1024
  const sizes = ['B', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i]
}

function formatDate(dateStr) {
  if (!dateStr) return ''
  const date = new Date(dateStr)
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

function previewFile(row) {
  if (!row.file_url) {
    ElMessage.warning('该资料没有附件文件')
    return
  }
  
  // 在新窗口中打开文件（如果是图片直接预览，其他格式下载）
  const imageTypes = ['jpg', 'png', 'gif', 'jpeg']
  if (imageTypes.includes(row.file_type?.toLowerCase())) {
    window.open(row.file_url, '_blank')
  } else {
    // 对于非图片文件，创建一个隐藏的下载链接
    const link = document.createElement('a')
    link.href = row.file_url
    link.download = row.file_name || 'download'
    link.target = '_blank'
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    ElMessage.success(`正在下载: ${row.file_name}`)
  }
}

async function save() {
  if (!form.value.title || !form.value.content) return ElMessage.warning('标题和内容不能为空')
  if (isEdit.value) {
    await updateKnowledgePoint(form.value.id, { ...form.value, subject_id: selectedSubjectId.value })
    ElMessage.success('更新成功！')
  } else {
    await createKnowledgePoint({ ...form.value, subject_id: selectedSubjectId.value })
    ElMessage.success('添加成功！')
  }
  dialogVisible.value = false
  await loadKP()
}

async function remove(id) {
  await deleteKnowledgePoint(id)
  ElMessage.success('已删除')
  await loadKP()
}

async function batchRemove() {
  if (!selectedRows.value.length) return ElMessage.warning('请先选择要删除的记录')
  const ids = selectedRows.value.map(r => r.id)
  try {
    const res = await batchDeleteKnowledgePoints(ids)
    ElMessage.success(res?.message || `成功删除 ${ids.length} 条记录`)
    selectedRows.value = []
    await loadKP()
  } catch (e) {
    ElMessage.error('批量删除失败')
  }
}

// ===== 下载模板 =====
function downloadTemplate() {
  const wb = XLSX.utils.book_new()

  // 知识点数据工作表（空白，只有表头）
  const headerRow = ['阶段', '科目', '标题', '内容', '难度', '标签']
  const wsData = XLSX.utils.aoa_to_sheet([headerRow])
  wsData['!cols'] = [
    { wch: 10 },  // 阶段
    { wch: 14 },  // 科目
    { wch: 25 },  // 标题
    { wch: 60 },  // 内容
    { wch: 8 },   // 难度
    { wch: 20 }   // 标签
  ]
  XLSX.utils.book_append_sheet(wb, wsData, '知识点数据')

  // 填写说明工作表
  const readmeData = [
    ['知识点导入模板 - 填写说明'],
    [''],
    ['填写规则：'],
    ['阶段 — 只能填：小学 / 初中 / 高中（必须完全一致）'],
    ['科目 — 小学：语文、数学、英语、道德与法治、科学'],
    ['         初中：语文、数学、英语、物理、化学、生物、历史、地理、道德与法治'],
    ['         高中：语文、数学、英语、物理、化学、生物、历史、地理、政治'],
    ['标题 — 知识点名称，如：牛顿第二定律'],
    ['内容 — 知识点详细内容'],
    ['难度 — 1到5 整数（1最简单  5最难）'],
    ['标签 — 可选，多个用英文逗号分隔，如：力学,基础'],
    [''],
    ['注意事项：'],
    ['1. 表头行（第1行）不要修改或删除'],
    ['2. 阶段名必须完全匹配，不能写"初中生"等'],
    ['3. 难度只能是 1 2 3 4 5 数字'],
    ['4. 标签列可以留空'],
    [''],
    ['导入流程：'],
    ['1. 下载此模板'],
    ['2. 在"知识点数据"表中从第2行开始填写'],
    ['3. 保存为 .xlsx 格式'],
    ['4. 回到管理后台点"Excel导入"上传'],
  ]
  const wsReadme = XLSX.utils.aoa_to_sheet(readmeData)
  wsReadme['!cols'] = [{ wch: 65 }]
  XLSX.utils.book_append_sheet(wb, wsReadme, '填写说明')

  XLSX.writeFile(wb, '知识点导入模板.xlsx')
  ElMessage.success('模板已下载，请在"知识点数据"表中填写内容')
}

// ===== 读取 Excel 文件 =====
function onFileChange(file) {
  const reader = new FileReader()
  reader.onload = (e) => {
    try {
      const wb = XLSX.read(e.target.result, { type: 'array' })
      const sheetName = wb.SheetNames.includes('知识点数据')
        ? '知识点数据'
        : wb.SheetNames[0]
      const ws = wb.Sheets[sheetName]
      const rows = XLSX.utils.sheet_to_json(ws, { defval: '' })

      const items = []
      for (const row of rows) {
        const stageCN  = (row['阶段'] || '').toString().trim()
        const subName  = (row['科目'] || '').toString().trim()
        const title    = (row['标题'] || '').toString().trim()
        const content  = (row['内容'] || '').toString().trim()
        const diff     = parseInt(row['难度']) || 3
        const tags     = (row['标签'] || '').toString().trim()

        if (!stageCN || !subName || !title || !content) continue

        const stageKey = STAGE_KEYS_CN[stageCN]
        if (!stageKey) continue

        items.push({ stage: stageKey, subject_name: subName, title, content, difficulty: diff, tags })
      }

      if (items.length === 0) {
        ElMessage.warning('未读取到有效数据，请检查 Excel 格式是否正确')
      } else {
        previewData.value = items
        ElMessage.success(`已解析 ${items.length} 条数据，请确认后导入`)
      }
    } catch (err) {
      ElMessage.error('文件解析失败，请检查格式：' + err.message)
    }
  }
  reader.readAsArrayBuffer(file.raw)
}

// ===== 确认导入 =====
async function doImport() {
  if (previewData.value.length === 0) return
  importing.value = true
  try {
    const res = await importKnowledgePoints(previewData.value)
    const imported = res?.imported || 0
    const errors   = res?.errors || []
    if (errors.length > 0) {
      ElMessage.warning(`导入完成：成功 ${imported} 条，失败 ${errors.length} 条\n${errors.join('\n')}`)
    } else {
      ElMessage.success(`成功导入 ${imported} 个知识点！`)
    }
    cancelImport()
    await loadSubjects()
    if (selectedSubjectId.value) await loadKP()
  } finally {
    importing.value = false
  }
}

function cancelImport() {
  showImport.value = false
  previewData.value = []
  uploadRef.value?.clearFiles()
}

// ===== 导出当前科目 =====
async function exportData() {
  if (!selectedSubjectId.value) return
  const data = await exportKnowledgePoints(selectedSubjectId.value) || []
  if (data.length === 0) return ElMessage.warning('当前科目没有知识点')

  const rows = [['阶段', '科目', '标题', '内容', '难度', '标签']]
  for (const item of data) {
    rows.push([item.stage, item.subject, item.title, item.content, item.difficulty, item.tags])
  }
  const wb = XLSX.utils.book_new()
  const ws = XLSX.utils.aoa_to_sheet(rows)
  ws['!cols'] = [{ wch: 8 }, { wch: 12 }, { wch: 20 }, { wch: 50 }, { wch: 8 }, { wch: 20 }]
  XLSX.utils.book_append_sheet(wb, ws, '知识点数据')
  XLSX.writeFile(wb, `${currentStageName.value}_${currentSubjectName.value}_知识点.xlsx`)
  ElMessage.success('导出成功！')
}
</script>

<style scoped>
.page { padding: 24px; display: flex; flex-direction: column; height: 100%; }
.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
.page-title { font-size: 22px; color: #1a3a5c; margin: 0; }
.header-btns { display: flex; gap: 8px; flex-wrap: wrap; }

/* 左侧科目树 */
.subject-tree { height: 100%; overflow-y: auto; }
.subject-tree :deep(.el-card__body) { padding: 12px; }

.stage-block { margin-bottom: 8px; }

.stage-title {
  display: flex;
  align-items: center;
  padding: 8px 10px;
  background: #f0f4ff;
  border-radius: 6px;
  font-weight: bold;
  font-size: 13px;
  color: #1a3a5c;
  cursor: pointer;
  user-select: none;
}
.stage-title:hover { background: #e0e9ff; }
.stage-badge { margin-left: auto; }

.subject-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 7px 10px 7px 24px;
  font-size: 13px;
  color: #606266;
  cursor: pointer;
  border-radius: 6px;
  margin-top: 2px;
  transition: all 0.2s;
}
.subject-item:hover { background: #f5f7ff; color: #409eff; }
.subject-item.active { background: #ecf5ff; color: #409eff; font-weight: bold; }
.kp-count { margin-left: 4px; }

/* 右侧知识点 */
.kp-card { height: 100%; }
.kp-card-header { display: flex; justify-content: space-between; align-items: center; }

.empty-tip {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 400px;
}

/* 拖拽样式 */
.drag-handle {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  cursor: grab;
  padding: 4px;
  border-radius: 4px;
  transition: background 0.2s;
}
.drag-handle:hover {
  background: #f0f0f0;
}
.drag-icon {
  color: #909399;
  font-size: 14px;
}
.order-num {
  font-size: 12px;
  color: #409eff;
  font-weight: bold;
  min-width: 16px;
}

.drag-tip {
  margin-top: 12px;
  padding: 8px 12px;
  background: #f0f9ff;
  border-radius: 4px;
  font-size: 12px;
  color: #606266;
  display: flex;
  align-items: center;
  gap: 6px;
}
.drag-tip .el-icon {
  color: #409eff;
}

/* 对话框 */
.kp-name-text { font-size: 14px; font-weight: bold; color: #409eff; }

/* 折叠动画 */
.slide-enter-active, .slide-leave-active { transition: max-height 0.25s ease, opacity 0.2s; overflow: hidden; }
.slide-enter-from, .slide-leave-to { max-height: 0; opacity: 0; }
.slide-enter-to, .slide-leave-from { max-height: 500px; opacity: 1; }

/* ===== 移动端响应式适配 ===== */
@media (max-width: 768px) {
  .page { padding: 12px !important; flex-direction: column; }
  .page-header { flex-direction: column; gap: 8px; align-items: flex-start; }
  .header-btns { width: 100%; display: flex; gap: 8px; }
  .header-btns .el-button { flex: 1; font-size: 13px; }
  /* 左右布局改为上下堆叠 */
  .el-col[span="5"] { width: 100% !important; max-width: 100% !important; margin-bottom: 12px; }
  .el-col[span="19"] { width: 100% !important; max-width: 100% !important; }
  .kp-card { min-height: auto; }
  .subject-tree { max-height: 250px; }
  .kp-table :deep(th), .kp-table :deep(td) { padding-left: 4px !important; padding-right: 4px !important; }
}
@media (max-width: 480px) {
  .toolbar { flex-wrap: wrap; gap: 4px !important; }
  .search-box { width: 100% !important; }
}
</style>

<!-- SortableJS 样式需要全局作用域，因为 el-table 的 tbody 在 el-table 组件内部渲染 -->
<style>
.sortable-ghost {
  opacity: 0.4;
  background: #f0f0f0 !important;
}
.sortable-drag {
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
}
.sortable-ghost td {
  border-bottom: 2px dashed #409eff !important;
}

/* 知识点对话框 - 窄宽样式 */
.knowledge-dialog .el-dialog {
  max-height: 500px;
  width: 360px !important;
}
.knowledge-dialog .el-dialog__body {
  max-height: 350px;
  overflow-y: auto;
  padding: 16px 20px;
}
.knowledge-dialog .el-form {
  width: 100%;
}
.knowledge-dialog .el-form-item__content {
  max-width: 100%;
  overflow: hidden;
}
.knowledge-dialog .el-input,
.knowledge-dialog .el-textarea {
  width: 100%;
}
.kp-name-text {
  display: inline-block;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* tooltip宽度跟随表格列宽 */
.el-table .cell .el-tooltip__popper {
  max-width: none !important;
}
</style>
