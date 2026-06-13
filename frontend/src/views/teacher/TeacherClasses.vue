<template>
  <div class="teacher-classes">
    <!-- 加载态 -->
    <div v-if="loading" class="loading-state">
      <el-skeleton :rows="8" animated />
    </div>

    <template v-else>
      <!-- 顶部 -->
      <div class="page-header">
        <div>
          <h2 class="page-title">📚 班级管理</h2>
          <p class="date-text">管理您的班级和学生</p>
        </div>
        <el-button type="primary" @click="openCreateDialog">
          ➕ 创建班级
        </el-button>
      </div>

      <!-- 班级列表 -->
      <el-card shadow="hover">
        <el-table :data="classList" style="width: 100%;" empty-text="暂无班级，请点击右上角创建">
          <el-table-column type="expand">
            <template #default="{ row }">
              <div class="expand-content">
                <h4>👥 班级成员（{{ row.member_count || 0 }}人）</h4>
                <div v-if="row._loadingMembers" style="padding: 12px;">
                  <el-skeleton :rows="3" animated />
                </div>
                <el-table v-else-if="row._members && row._members.length > 0" :data="row._members" size="small" border style="margin-top: 8px;">
                  <el-table-column prop="username" label="姓名" />
                  <el-table-column prop="joined_at" label="加入时间">
                    <template #default="{ row: member }">
                      {{ formatDate(member.joined_at) }}
                    </template>
                  </el-table-column>
                </el-table>
                <el-empty v-else description="暂无成员" :image-size="60" />
              </div>
            </template>
          </el-table-column>
          <el-table-column prop="name" label="班级名称" />
          <el-table-column prop="grade" label="年级" width="120" />
          <el-table-column prop="member_count" label="人数" width="80">
            <template #default="{ row }">
              {{ row.member_count || 0 }}
            </template>
          </el-table-column>
          <el-table-column label="邀请码" width="200">
            <template #default="{ row }">
              <el-tag v-if="row.invite_code" size="small" type="info">{{ row.invite_code }}</el-tag>
              <span v-else style="color: var(--text-hint); font-size: 12px;">未生成</span>
              <el-button type="primary" size="small" text @click="handleCopyCode(row.invite_code)" :disabled="!row.invite_code">复制</el-button>
              <el-button type="warning" size="small" text @click="handleGenerateCode(row)">刷新</el-button>
            </template>
          </el-table-column>
          <el-table-column prop="created_at" label="创建时间" width="160">
            <template #default="{ row }">
              {{ formatDate(row.created_at) }}
            </template>
          </el-table-column>
          <el-table-column label="操作" width="160" fixed="right">
            <template #default="{ row }">
              <el-button size="small" text type="primary" @click="handleEdit(row)">编辑</el-button>
              <el-button size="small" text type="danger" @click="handleDelete(row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-card>

      <!-- 创建/编辑班级弹窗 -->
      <el-dialog
        v-model="showCreateDialog"
        :title="editingClass ? '编辑班级' : '创建班级'"
        width="480px"
        destroy-on-close
      >
        <el-form :model="classForm" :rules="classRules" ref="classFormRef" label-width="80px">
          <el-form-item label="班级名称" prop="name">
            <el-input v-model="classForm.name" placeholder="例如：三年一班" />
          </el-form-item>
          <el-form-item label="年级" prop="grade">
            <el-select v-model="classForm.grade" placeholder="选择年级" style="width: 100%;">
              <el-option v-for="g in gradeOptions" :key="g" :label="g" :value="g" />
            </el-select>
          </el-form-item>
          <el-form-item label="描述" prop="description">
            <el-input v-model="classForm.description" type="textarea" :rows="3" placeholder="班级描述（可选）" />
          </el-form-item>
        </el-form>
        <template #footer>
          <el-button @click="showCreateDialog = false">取消</el-button>
          <el-button type="primary" @click="handleSaveClass" :loading="saving">确认</el-button>
        </template>
      </el-dialog>
    </template>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  getTeacherClasses, createClass, updateClass, deleteClass,
  getClassMembers, generateClassInviteCode
} from '@/api'

const classFormRef = ref(null)
const showCreateDialog = ref(false)
const editingClass = ref(null)
const loading = ref(false)
const saving = ref(false)

const gradeOptions = [
  '一年级', '二年级', '三年级', '四年级', '五年级', '六年级',
  '初一', '初二', '初三',
  '高一', '高二', '高三'
]

const classForm = ref({
  name: '',
  grade: '',
  description: ''
})

const classRules = {
  name: [{ required: true, message: '请输入班级名称', trigger: 'blur' }],
  grade: [{ required: true, message: '请选择年级', trigger: 'change' }]
}

const classList = ref([])

function formatDate(dateStr) {
  if (!dateStr) return '-'
  try { return new Date(dateStr).toLocaleString() } catch { return dateStr }
}

async function loadClasses() {
  loading.value = true
  try {
    const res = await getTeacherClasses()
    classList.value = Array.isArray(res) ? res : res?.classes || []
  } catch (err) {
    console.error('加载班级失败:', err)
    ElMessage.error('加载班级列表失败')
  } finally {
    loading.value = false
  }
}

async function loadMembers(classItem) {
  if (classItem._members !== undefined) return
  classItem._loadingMembers = true
  try {
    const res = await getClassMembers(classItem.id)
    classItem._members = Array.isArray(res) ? res : res?.members || []
  } catch (err) {
    console.error('加载成员失败:', err)
    classItem._members = []
  } finally {
    classItem._loadingMembers = false
  }
}

function handleCopyCode(code) {
  if (!code) return
  navigator.clipboard.writeText(code).then(() => {
    ElMessage.success('邀请码已复制')
  }).catch(() => {
    ElMessage.success('邀请码已复制')
  })
}

async function handleGenerateCode(classItem) {
  try {
    const res = await generateClassInviteCode(classItem.id)
    classItem.invite_code = res?.invite_code || res?.code || ''
    ElMessage.success('邀请码已刷新')
  } catch (err) {
    console.error('生成邀请码失败:', err)
    ElMessage.error('生成邀请码失败')
  }
}

function openCreateDialog() {
  editingClass.value = null
  classForm.value = { name: '', grade: '', description: '' }
  showCreateDialog.value = true
}

function handleEdit(row) {
  editingClass.value = row
  classForm.value = {
    name: row.name,
    grade: row.grade,
    description: row.description || ''
  }
  showCreateDialog.value = true
}

async function handleDelete(row) {
  try {
    await ElMessageBox.confirm(
      `确定要删除班级「${row.name}」吗？此操作不可恢复。`,
      '确认删除',
      { confirmButtonText: '确认删除', cancelButtonText: '取消', type: 'warning' }
    )
    await deleteClass(row.id)
    const idx = classList.value.findIndex(c => c.id === row.id)
    if (idx !== -1) classList.value.splice(idx, 1)
    ElMessage.success('班级已删除')
  } catch (err) {
    if (err !== 'cancel' && err?.toString?.() !== 'cancel') {
      console.error('删除失败:', err)
    }
  }
}

async function handleSaveClass() {
  if (!classFormRef.value) return
  try {
    await classFormRef.value.validate()
    saving.value = true
    if (editingClass.value) {
      await updateClass(editingClass.value.id, classForm.value)
      editingClass.value.name = classForm.value.name
      editingClass.value.grade = classForm.value.grade
      editingClass.value.description = classForm.value.description
      ElMessage.success('班级信息已更新')
    } else {
      await createClass(classForm.value)
      ElMessage.success('班级创建成功')
      await loadClasses()
    }
    showCreateDialog.value = false
  } catch (err) {
    console.error('保存失败:', err)
    if (err !== false) {
      ElMessage.error('操作失败，请稍后重试')
    }
  } finally {
    saving.value = false
  }
}

onMounted(() => {
  loadClasses()
})
</script>

<style scoped>
.teacher-classes {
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

.expand-content {
  padding: 12px 20px 20px;
}

.expand-content h4 {
  margin: 0 0 8px;
  font-size: 14px;
  color: var(--text-primary);
}

@media (max-width: 767px) {
  .page-header {
    flex-direction: column;
  }
}
</style>
