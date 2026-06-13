<template>
  <div class="page">
    <div class="page-header">
      <h2 class="page-title">学习中心管理</h2>
      <el-button type="primary" @click="openAdd">
        <el-icon><Plus /></el-icon> 添加学习资料
      </el-button>
    </div>

    <el-card shadow="never" class="main-card">
      <div class="toolbar">
        <div class="toolbar-left">
          <el-input
            v-model="searchText"
            placeholder="搜索标题、描述、标签..."
            clearable
            style="width:240px"
            :prefix-icon="Search"
            @clear="loadData"
            @keyup.enter="loadData"
          />
          <el-select v-model="filterGrade" placeholder="年级" clearable style="width:140px" @change="loadData">
            <el-option v-for="g in GRADE_OPTIONS" :key="g" :label="g" :value="g" />
          </el-select>
          <el-select v-model="filterSemester" placeholder="学期" clearable style="width:100px" @change="loadData">
            <el-option v-for="s in SEMESTER_OPTIONS" :key="s" :label="s" :value="s" />
          </el-select>
          <el-select v-model="filterSubjectId" placeholder="科目" clearable style="width:120px" @change="loadData">
            <el-option v-for="s in allSubjects" :key="s.id" :label="s.name" :value="s.id" />
          </el-select>
          <el-button @click="doSearch">搜索</el-button>
          <el-button @click="resetFilters">重置</el-button>
        </div>
        <div class="toolbar-right">
          <el-popconfirm title="确定删除选中的记录吗？" @confirm="batchRemove">
            <template #reference>
              <el-button type="danger" :disabled="!selectedRows.length">
                批量删除 ({{ selectedRows.length }})
              </el-button>
            </template>
          </el-popconfirm>
        </div>
      </div>

      <el-table
        ref="tableRef"
        :data="dataList"
        stripe
        border
        @selection-change="handleSelectionChange"
        v-loading="loading"
      >
        <el-table-column type="selection" width="40" />
        <el-table-column type="index" label="#" width="50" />
        <el-table-column prop="title" label="资料标题" min-width="160" show-overflow-tooltip />
        <el-table-column prop="description" label="描述" min-width="180" show-overflow-tooltip />
        <el-table-column prop="grade" label="年级" width="110" show-overflow-tooltip />
        <el-table-column prop="tags" label="分类标签" width="120" show-overflow-tooltip />
        <el-table-column label="附件" width="150">
          <template #default="{ row }">
            <div v-if="row.file_name" class="file-cell">
              <el-tag size="small" type="info">{{ row.file_type?.toUpperCase() }}</el-tag>
              <span class="file-name-text">{{ row.file_name }}</span>
              <el-button size="small" type="primary" link @click="previewFile(row)">预览</el-button>
            </div>
            <span v-else style="color:#c0c4cc">无</span>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="上传时间" width="110">
          <template #default="{ row }">
            {{ formatDate(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="140" fixed="right">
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

      <div class="pagination-wrap">
        <el-pagination
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :total="total"
          layout="total, sizes, prev, pager, next, jumper"
          :page-sizes="[10, 20, 50, 100]"
          background
          @current-change="loadData"
          @size-change="loadData"
        />
      </div>
    </el-card>

    <el-dialog
      v-model="dialogVisible"
      :title="isEdit ? '编辑学习资料' : '添加学习资料'"
      width="520px"
      :close-on-click-modal="false"
    >
      <el-form :model="form" label-width="80px">
        <el-form-item label="资料标题" required>
          <el-input v-model="form.title" placeholder="请输入资料标题" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="form.description" type="textarea" :rows="3" placeholder="资料描述（可选）" />
        </el-form-item>
        <el-form-item label="分类标签">
          <el-input v-model="form.tags" placeholder="多个标签用逗号分隔，如：数学,三年级,练习册" />
        </el-form-item>
        <el-form-item label="年级学期">
          <div style="display:flex;gap:8px;width:100%">
            <el-select v-model="form.grade" placeholder="年级" clearable style="flex:1">
              <el-option v-for="g in GRADE_OPTIONS" :key="g" :label="g" :value="g" />
            </el-select>
            <el-select v-model="form.semester" placeholder="学期" clearable style="width:100px">
              <el-option v-for="s in SEMESTER_OPTIONS" :key="s" :label="s" :value="s" />
            </el-select>
          </div>
        </el-form-item>
        <el-form-item label="所属科目">
          <el-select v-model="form.subject_id" placeholder="选择科目" style="width:100%">
            <el-option v-for="s in allSubjects" :key="s.id" :label="s.name" :value="s.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="附件文件">
          <div v-if="form.file_url" class="uploaded-file">
            <el-tag closable @close="removeFile" type="success">
              {{ form.file_name }} ({{ formatFileSize(form.file_size) }})
            </el-tag>
          </div>
          <el-upload
            v-else
            :accept="'.pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.jpg,.png,.gif,.txt,.mp4'"
            :auto-upload="false"
            :on-change="handleFileSelect"
            :show-file-list="false"
            :disabled="uploading"
          >
            <el-button size="small" :loading="uploading">
              {{ uploading ? '上传中...' : '选择文件' }}
            </el-button>
            <template #tip>
              <div style="color:#909399;font-size:12px;margin-top:4px">支持 PDF、Word、Excel、PPT、图片等，最大50MB</div>
            </template>
          </el-upload>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="save" :loading="saving">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { Search, Plus } from '@element-plus/icons-vue'
import {
  getLearningMaterials,
  createLearningMaterial,
  updateLearningMaterial,
  deleteLearningMaterial,
  batchDeleteLearningMaterials,
  uploadLearningMaterialFile,
  getSubjectsGrouped
} from '@/api/index'
import { ElMessage } from 'element-plus'

const GRADE_OPTIONS = [
  '一年级上册','一年级下册','二年级上册','二年级下册',
  '三年级上册','三年级下册','四年级上册','四年级下册',
  '五年级上册','五年级下册','六年级上册','六年级下册',
  '七年级上册','七年级下册','八年级上册','八年级下册',
  '九年级上册','九年级下册','小升初专项','中考专项',
]
const SEMESTER_OPTIONS = ['上学期','下学期']

const loading = ref(false)
const saving = ref(false)
const uploading = ref(false)
const dataList = ref([])
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(20)
const searchText = ref('')
const filterGrade = ref('')
const filterSemester = ref('')
const filterSubjectId = ref(null)
const selectedRows = ref([])
const dialogVisible = ref(false)
const isEdit = ref(false)
const editId = ref(null)
const allSubjects = ref([])

const form = ref({
  title: '',
  description: '',
  tags: '',
  grade: '',
  semester: '',
  subject_id: null,
  file_url: '',
  file_name: '',
  file_type: '',
  file_size: 0
})

function resetForm() {
  form.value = {
    title: '',
    description: '',
    tags: '',
    grade: '',
    semester: '',
    subject_id: null,
    file_url: '',
    file_name: '',
    file_type: '',
    file_size: 0
  }
  uploading.value = false
}

async function loadSubjects() {
  const grouped = await getSubjectsGrouped() || {}
  const list = []
  const idSet = new Set()
  for (const key of ['primary', 'middle', 'high']) {
    for (const s of (grouped[key] || [])) {
      if (!idSet.has(s.id)) {
        idSet.add(s.id)
        list.push(s)
      }
    }
  }
  allSubjects.value = list
}

async function loadData() {
  loading.value = true
  try {
    const params = {
      page: currentPage.value,
      page_size: pageSize.value
    }
    if (searchText.value) params.search = searchText.value
    if (filterGrade.value) params.grade = filterGrade.value
    if (filterSemester.value) params.semester = filterSemester.value
    if (filterSubjectId.value) params.subject_id = filterSubjectId.value

    const res = await getLearningMaterials(params)
    dataList.value = res.items || []
    total.value = res.total || 0
  } catch (e) {
    ElMessage.error('加载数据失败')
  } finally {
    loading.value = false
  }
}

function doSearch() {
  currentPage.value = 1
  loadData()
}

function resetFilters() {
  searchText.value = ''
  filterGrade.value = ''
  filterSemester.value = ''
  filterSubjectId.value = null
  currentPage.value = 1
  loadData()
}

function handleSelectionChange(selection) {
  selectedRows.value = selection
}

function openAdd() {
  isEdit.value = false
  editId.value = null
  resetForm()
  dialogVisible.value = true
}

function openEdit(row) {
  isEdit.value = true
  editId.value = row.id
  form.value = {
    title: row.title || '',
    description: row.description || '',
    tags: row.tags || '',
    grade: row.grade || '',
    semester: row.semester || '',
    subject_id: row.subject_id || null,
    file_url: row.file_url || '',
    file_name: row.file_name || '',
    file_type: row.file_type || '',
    file_size: row.file_size || 0
  }
  dialogVisible.value = true
}

async function handleFileSelect(uploadFile) {
  if (!uploadFile || !uploadFile.raw) return
  uploading.value = true
  try {
    const res = await uploadLearningMaterialFile(uploadFile.raw)
    form.value.file_url = res.file_url
    form.value.file_name = res.file_name
    form.value.file_type = res.file_type
    form.value.file_size = res.file_size
    ElMessage.success('文件上传成功')
  } catch (e) {
    ElMessage.error('文件上传失败: ' + (e?.response?.data?.detail || e.message))
  } finally {
    uploading.value = false
  }
}

function removeFile() {
  form.value.file_url = ''
  form.value.file_name = ''
  form.value.file_type = ''
  form.value.file_size = 0
}

async function save() {
  if (!form.value.title) return ElMessage.warning('请输入资料标题')
  if (!form.value.subject_id) return ElMessage.warning('请选择所属科目')
  if (!form.value.file_url) return ElMessage.warning('请上传附件文件')

  saving.value = true
  try {
    if (isEdit.value) {
      await updateLearningMaterial(editId.value, form.value)
      ElMessage.success('更新成功')
    } else {
      await createLearningMaterial(form.value)
      ElMessage.success('添加成功')
    }
    dialogVisible.value = false
    loadData()
  } catch (e) {
    ElMessage.error('保存失败: ' + (e?.response?.data?.detail || e.message))
  } finally {
    saving.value = false
  }
}

async function remove(id) {
  try {
    await deleteLearningMaterial(id)
    ElMessage.success('删除成功')
    loadData()
  } catch (e) {
    ElMessage.error('删除失败')
  }
}

async function batchRemove() {
  if (!selectedRows.value.length) return
  try {
    const ids = selectedRows.value.map(r => r.id)
    const res = await batchDeleteLearningMaterials(ids)
    ElMessage.success(res.message || `成功删除 ${ids.length} 条`)
    selectedRows.value = []
    loadData()
  } catch (e) {
    ElMessage.error('批量删除失败')
  }
}

function previewFile(row) {
  if (!row.file_url) return ElMessage.warning('没有附件')
  const imgTypes = ['jpg', 'jpeg', 'png', 'gif']
  if (imgTypes.includes((row.file_type || '').toLowerCase())) {
    window.open(row.file_url, '_blank')
  } else {
    const a = document.createElement('a')
    a.href = row.file_url
    a.download = row.file_name || 'download'
    a.click()
    ElMessage.success(`正在下载: ${row.file_name}`)
  }
}

function formatDate(d) {
  if (!d) return ''
  try {
    const dt = new Date(d)
    return dt.toISOString().slice(0, 10)
  } catch { return '' }
}

function formatFileSize(bytes) {
  if (!bytes) return '0 B'
  const k = 1024
  const sizes = ['B', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i]
}

onMounted(() => {
  loadSubjects()
  loadData()
})
</script>

<style scoped>
.page {
  padding: 24px;
  height: 100%;
  display: flex;
  flex-direction: column;
}
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}
.page-title {
  font-size: 22px;
  color: #1a3a5c;
  margin: 0;
}
.main-card {
  flex: 1;
  display: flex;
  flex-direction: column;
}
.main-card :deep(.el-card__body) {
  flex: 1;
  display: flex;
  flex-direction: column;
}
.toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
  flex-wrap: wrap;
  gap: 10px;
}
.toolbar-left {
  display: flex;
  gap: 10px;
  align-items: center;
  flex-wrap: wrap;
}
.toolbar-right {
  display: flex;
  gap: 10px;
}
.uploaded-file {
  display: flex;
  align-items: center;
  gap: 8px;
}
.file-cell {
  display: flex;
  align-items: center;
  gap: 6px;
}
.file-name-text {
  max-width: 60px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 12px;
  color: #606266;
}
.pagination-wrap {
  margin-top: 16px;
  display: flex;
  justify-content: flex-end;
}

@media (max-width: 768px) {
  .page { padding: 12px; }
  .toolbar { flex-direction: column; align-items: flex-start; }
  .toolbar-left { width: 100%; }
  .toolbar-left .el-input { width: 100% !important; }
  .toolbar-left .el-select { flex: 1; }
}
</style>
