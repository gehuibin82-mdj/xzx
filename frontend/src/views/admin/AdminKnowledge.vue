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
                  style="width:200px"
                  :prefix-icon="Search"
                />
                <el-button size="small" @click="saveOrder" :disabled="!orderChanged" type="warning">
                  <el-icon><Rank /></el-icon> 保存排序
                </el-button>
              </div>
            </div>
          </template>

          <el-table ref="tableRef" :data="filteredPoints" stripe border max-height="580" 
            @selection-change="handleSelectionChange">
            <el-table-column type="selection" width="40" />
            <el-table-column label="排序" width="60" align="center">
              <template #default="{ row, $index }">
                <div class="drag-handle">
                  <el-icon class="drag-icon"><Rank /></el-icon>
                  <span class="order-num">{{ $index + 1 }}</span>
                </div>
              </template>
            </el-table-column>
            <el-table-column type="index" label="#" width="50" />
            <el-table-column prop="title" label="知识点标题" width="200" show-overflow-tooltip />
            <el-table-column prop="content" label="内容" show-overflow-tooltip />
            <el-table-column prop="difficulty" label="难度" width="120">
              <template #default="{ row }">
                <el-rate v-model="row.difficulty" disabled :max="5" size="small" />
              </template>
            </el-table-column>
            <el-table-column prop="tags" label="标签" width="120" show-overflow-tooltip />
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
        </el-card>
      </el-col>
    </el-row>

    <!-- 添加/编辑对话框 -->
    <el-dialog v-model="dialogVisible" :title="isEdit ? '编辑知识点' : '添加知识点'" width="580px">
      <el-form :model="form" label-width="80px">
        <el-form-item label="所属科目">
          <span class="kp-name-text">{{ currentStageName }} — {{ currentSubjectName }}</span>
        </el-form-item>
        <el-form-item label="标题">
          <el-input v-model="form.title" placeholder="知识点标题..." />
        </el-form-item>
        <el-form-item label="内容">
          <el-input v-model="form.content" type="textarea" :rows="7" placeholder="知识点详细内容..." />
        </el-form-item>
        <el-form-item label="难度">
          <el-rate v-model="form.difficulty" :max="5" show-text :texts="['非常简单','简单','中等','较难','很难']" />
        </el-form-item>
        <el-form-item label="标签">
          <el-input v-model="form.tags" placeholder="多个标签用逗号分隔（可选）" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="save">保存</el-button>
      </template>
    </el-dialog>

    <!-- Excel 导入对话框 -->
    <el-dialog v-model="showImport" title="Excel 批量导入知识点" width="600px">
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
import { ref, computed, onMounted, nextTick } from 'vue'
import * as XLSX from 'xlsx'
import { Search, Rank, InfoFilled } from '@element-plus/icons-vue'
import {
  getSubjectsGrouped,
  getKnowledgePoints,
  createKnowledgePoint,
  updateKnowledgePoint,
  deleteKnowledgePoint,
  importKnowledgePoints,
  exportKnowledgePoints,
  reorderKnowledgePoints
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
const form = ref({ title: '', content: '', difficulty: 3, tags: '' })
const originalOrder      = ref([])  // 保存原始顺序
const orderChanged       = ref(false)
const selectedRows       = ref([])

const currentStageName = computed(() => STAGE_LABELS[selectedStageKey.value] || '')

const filteredPoints = computed(() => {
  if (!searchText.value) return points.value
  const q = searchText.value.toLowerCase()
  return points.value.filter(p =>
    p.title.toLowerCase().includes(q) ||
    (p.content || '').toLowerCase().includes(q) ||
    (p.tags || '').toLowerCase().includes(q)
  )
})

// ===== 初始化 =====
onMounted(async () => {
  await loadSubjects()
  initDragDrop()
})

function initDragDrop() {
  nextTick(() => {
    const table = tableRef.value?.$el
    if (!table) return
    
    const tbody = table.querySelector('tbody')
    if (!tbody) return
    
    let draggedIndex = null
    
    // 处理拖拽开始
    tbody.addEventListener('mousedown', (e) => {
      const row = e.target.closest('tr')
      if (!row) return
      
      // 检查是否点击了排序图标
      const dragIcon = e.target.closest('.drag-handle')
      if (!dragIcon) return
      
      draggedIndex = Array.from(tbody.children).indexOf(row)
      row.style.opacity = '0.5'
      row.style.cursor = 'grabbing'
    })
    
    // 处理拖拽中
    tbody.addEventListener('mousemove', (e) => {
      if (draggedIndex === null) return
      
      const rows = Array.from(tbody.children)
      const currentRow = e.target.closest('tr')
      if (!currentRow || !rows.includes(currentRow)) return
      
      const targetIndex = rows.indexOf(currentRow)
      if (targetIndex === draggedIndex) return
      
      // 移动数据
      const movedItem = points.value.splice(draggedIndex, 1)[0]
      points.value.splice(targetIndex, 0, movedItem)
      draggedIndex = targetIndex
      
      // 更新序号显示
      updateOrderNumbers()
    })
    
    // 处理拖拽结束
    document.addEventListener('mouseup', (e) => {
      if (draggedIndex === null) return
      
      const rows = tbody.querySelectorAll('tr')
      rows.forEach(row => {
        row.style.opacity = '1'
        row.style.cursor = ''
      })
      
      draggedIndex = null
      orderChanged.value = true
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
  const allSubs = [
    ...stageTree.value.primary.subjects,
    ...stageTree.value.middle.subjects,
    ...stageTree.value.high.subjects
  ]
  for (const sub of allSubs) {
    try {
      const pts = await getKnowledgePoints(sub.id) || []
      subjectCountMap.value[sub.id] = pts.length
    } catch {}
  }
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
  nextTick(() => updateOrderNumbers())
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
  form.value = { title: '', content: '', difficulty: 3, tags: '' }
  isEdit.value = false
  dialogVisible.value = true
}

function openEdit(row) {
  form.value = { ...row }
  isEdit.value = true
  dialogVisible.value = true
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

// ===== 下载模板 =====
function downloadTemplate() {
  const wb = XLSX.utils.book_new()
  const readme = [
    ['【导入说明】'],
    ['请在"知识点数据"工作表中填写知识点，请勿修改表头行'],
    ['阶段：只能填写 小学 / 初中 / 高中'],
    ['科目：小学(语文/数学/英语/道德与法治/科学)'],
    ['      初中(语文/数学/英语/物理/化学/生物/历史/地理/道德与法治)'],
    ['      高中(语文/数学/英语/物理/化学/生物/历史/地理/政治)'],
    ['难度：填1-5的整数，1=非常简单，5=很难'],
    ['标签：可选，多个用英文逗号分隔，如：力学,基础'],
  ]
  const wsReadme = XLSX.utils.aoa_to_sheet(readme)
  wsReadme['!cols'] = [{ wch: 60 }]
  XLSX.utils.book_append_sheet(wb, wsReadme, '填写说明')

  const data = [
    ['阶段', '科目', '标题', '内容', '难度', '标签'],
    ['小学', '数学', '乘法口诀', '1×1=1，2×2=4，3×3=9...', 2, '乘法,基础'],
    ['初中', '物理', '牛顿第二定律', 'F=ma，合外力等于质量乘以加速度，方向与合外力方向相同。', 4, '力学'],
    ['高中', '化学', '元素周期律', '随原子序数递增，元素的物理和化学性质呈周期性变化。', 4, '元素,规律'],
  ]
  const wsData = XLSX.utils.aoa_to_sheet(data)
  wsData['!cols'] = [
    { wch: 8 }, { wch: 12 }, { wch: 20 }, { wch: 50 }, { wch: 8 }, { wch: 20 }
  ]
  XLSX.utils.book_append_sheet(wb, wsData, '知识点数据')

  XLSX.writeFile(wb, '知识点导入模板.xlsx')
  ElMessage.success('模板下载成功！')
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
        const stageKey = STAGE_KEYS_CN[stageCN]

        if (!stageKey || !subName || !title || !content) continue
        items.push({ stage: stageKey, subject_name: subName, title, content, difficulty: diff, tags })
      }

      if (items.length === 0) {
        ElMessage.warning('未读取到有效数据，请检查 Excel 格式')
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
</style>
