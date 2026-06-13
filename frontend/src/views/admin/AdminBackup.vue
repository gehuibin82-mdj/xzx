<template>
  <div class="backup-page">
    <div class="page-header">
      <h2>数据备份与恢复</h2>
      <p class="subtitle">备份和恢复系统数据，防止数据丢失</p>
    </div>

    <!-- 操作面板 -->
    <el-card class="action-card">
      <div class="action-buttons">
        <el-button type="primary" :icon="FolderAdd" @click="showCreateDialog">
          创建备份
        </el-button>
        <el-button type="success" :icon="Upload" @click="showImportDialog">
          导入数据
        </el-button>
        <el-button type="warning" :icon="Document" @click="backupSqliteDb">
          备份数据库文件
        </el-button>
      </div>
    </el-card>

    <!-- 备份列表 -->
    <el-card class="table-card">
      <template #header>
        <div class="card-header">
          <span>备份列表</span>
          <el-button text @click="loadBackups">
            <el-icon><Refresh /></el-icon>
            刷新
          </el-button>
        </div>
      </template>
      
      <el-table :data="backups" v-loading="loading" empty-text="暂无备份">
        <el-table-column prop="filename" label="文件名" min-width="200" />
        <el-table-column prop="created_at" label="创建时间" width="180">
          <template #default="{ row }">
            {{ formatTime(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column prop="total_records" label="记录数" width="100" />
        <el-table-column prop="size_kb" label="大小" width="100">
          <template #default="{ row }">
            {{ row.size_kb }} KB
          </template>
        </el-table-column>
        <el-table-column label="操作" width="180" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" link :icon="Download" @click="handleDownload(row)">
              下载
            </el-button>
            <el-button type="danger" link :icon="Delete" @click="handleDelete(row)">
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 创建备份对话框 -->
    <el-dialog v-model="createDialogVisible" title="创建备份" :width="isMobile ? '95%' : '500px'" :fullscreen="isMobile">
      <el-form :model="backupForm" label-width="100px">
        <el-form-item label="备份内容">
          <el-checkbox v-model="backupForm.include_users">包含用户账号</el-checkbox>
          <div class="form-tip">包含管理员和学生账号信息</div>
        </el-form-item>
        <el-form-item label="">
          <el-checkbox v-model="backupForm.include_study_data">包含学习数据</el-checkbox>
          <div class="form-tip">包含错题、费曼记录、复习计划等学习数据</div>
        </el-form-item>
        <el-alert type="info" :closable="false" show-icon>
          备份文件将保存到服务器 backups 目录
        </el-alert>
      </el-form>
      <template #footer>
        <el-button @click="createDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="creating" @click="handleCreateBackup">
          开始备份
        </el-button>
      </template>
    </el-dialog>

    <!-- 导入数据对话框 -->
    <el-dialog v-model="importDialogVisible" title="导入数据" :width="isMobile ? '95%' : '500px'" :fullscreen="isMobile">
      <el-form label-width="100px">
        <el-form-item label="选择文件">
          <el-upload
            ref="uploadRef"
            :auto-upload="false"
            :limit="1"
            accept=".json"
            :on-change="handleFileChange"
          >
            <el-button type="primary">选择备份文件</el-button>
            <template #tip>
              <div class="upload-tip">仅支持 .json 格式的备份文件</div>
            </template>
          </el-upload>
        </el-form-item>
        <el-form-item label="导入模式">
          <el-radio-group v-model="importMode">
            <el-radio value="merge">合并（追加到现有数据）</el-radio>
            <el-radio value="replace">替换（先清空再导入）</el-radio>
          </el-radio-group>
          <div class="form-tip">建议使用"合并"模式，"替换"会清空现有数据</div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="importDialogVisible = false">取消</el-button>
        <el-button type="success" :loading="importing" @click="handleImport" :disabled="!selectedFile">
          开始导入
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { FolderAdd, Upload, Download, Delete, Refresh, Document } from '@element-plus/icons-vue'
import { createBackup, listBackups, downloadBackup, deleteBackup, importBackup, backupSqlite } from '@/api'

const loading = ref(false)
const creating = ref(false)
const importing = ref(false)
const backups = ref([])
const createDialogVisible = ref(false)
const importDialogVisible = ref(false)
const selectedFile = ref(null)
const uploadRef = ref(null)
const importMode = ref('merge')

// 响应式检测
const isMobile = ref(window.innerWidth < 768)
function checkMobile() { isMobile.value = window.innerWidth < 768 }

const backupForm = ref({
  include_users: true,
  include_study_data: true
})

onMounted(() => {
  window.addEventListener('resize', checkMobile)
  loadBackups()
})

onUnmounted(() => {
  window.removeEventListener('resize', checkMobile)
})

function formatTime(isoString) {
  if (!isoString) return '-'
  const date = new Date(isoString)
  return date.toLocaleString('zh-CN')
}

async function loadBackups() {
  loading.value = true
  try {
    const res = await listBackups()
    backups.value = res.backups || []
  } catch (e) {
    ElMessage.error('加载备份列表失败')
  } finally {
    loading.value = false
  }
}

function showCreateDialog() {
  backupForm.value = {
    include_users: true,
    include_study_data: true
  }
  createDialogVisible.value = true
}

async function handleCreateBackup() {
  creating.value = true
  try {
    const res = await createBackup(backupForm.value)
    ElMessage.success('备份创建成功: ' + res.filepath)
    createDialogVisible.value = false
    loadBackups()
  } catch (e) {
    ElMessage.error('创建备份失败')
  } finally {
    creating.value = false
  }
}

async function backupSqliteDb() {
  try {
    const res = await backupSqlite()
    ElMessage.success('数据库备份成功: ' + res.filepath)
    loadBackups()
  } catch (e) {
    ElMessage.error('数据库备份失败')
  }
}

function showImportDialog() {
  selectedFile.value = null
  importMode.value = 'merge'
  importDialogVisible.value = true
}

function handleFileChange(file) {
  selectedFile.value = file.raw
}

async function handleImport() {
  if (!selectedFile.value) {
    ElMessage.warning('请选择备份文件')
    return
  }

  try {
    await ElMessageBox.confirm(
      '导入数据会' + (importMode.value === 'replace' ? '清空现有数据并' : '') + '导入备份数据，确定继续吗？',
      '确认导入',
      { type: 'warning' }
    )
  } catch {
    return
  }

  importing.value = true
  try {
    const res = await importBackup(selectedFile.value, importMode.value)
    if (res.success) {
      ElMessage.success('导入成功！' + JSON.stringify(res.imported))
    } else {
      ElMessage.warning('导入部分成功，但有错误: ' + res.errors.join('; '))
    }
    importDialogVisible.value = false
  } catch (e) {
    ElMessage.error('导入失败')
  } finally {
    importing.value = false
  }
}

async function handleDownload(row) {
  try {
    const res = await downloadBackup(row.filename)
    // 创建下载链接
    const blob = new Blob([res.data], { type: 'application/json' })
    const url = window.URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = row.filename
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    window.URL.revokeObjectURL(url)
    ElMessage.success('下载成功')
  } catch (e) {
    ElMessage.error('下载失败')
  }
}

async function handleDelete(row) {
  try {
    await ElMessageBox.confirm(`确定要删除备份文件 "${row.filename}" 吗？`, '确认删除', {
      type: 'warning'
    })
    await deleteBackup(row.filename)
    ElMessage.success('删除成功')
    loadBackups()
  } catch (e) {
    if (e !== 'cancel') {
      ElMessage.error('删除失败')
    }
  }
}
</script>

<style scoped>
.backup-page {
  padding: 20px;
}

.page-header {
  margin-bottom: 20px;
}

.page-header h2 {
  margin: 0 0 8px 0;
  color: #303133;
}

.subtitle {
  margin: 0;
  color: #909399;
  font-size: 14px;
}

.action-card {
  margin-bottom: 20px;
}

.action-buttons {
  display: flex;
  gap: 12px;
}

.table-card .card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.form-tip {
  color: #909399;
  font-size: 12px;
  margin-top: 4px;
}

.upload-tip {
  color: #909399;
  font-size: 12px;
  margin-top: 8px;
}

/* ===== 移动端响应式适配 ===== */
@media (max-width: 768px) {
  .backup-page { padding: 12px !important; }
  .action-buttons { flex-direction: column; gap: 8px; }
  .action-buttons .el-button { width: 100%; }
  .el-table { font-size: 13px; }
  .el-table :deep(th), .el-table :deep(td) { padding-left: 6px !important; padding-right: 6px !important; }
}
</style>
