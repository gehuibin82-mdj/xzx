<template>
  <div class="page">
    <div class="page-header">
      <h2 class="page-title">科目管理</h2>
      <el-button type="primary" @click="openAdd">
        <el-icon><Plus /></el-icon> 添加科目
      </el-button>
    </div>

    <el-table :data="subjects" stripe border>
      <el-table-column type="index" label="#" width="50" />
      <el-table-column prop="name" label="科目名称" />
      <el-table-column prop="description" label="描述" />
      <el-table-column label="操作" width="120">
        <template #default="{ row }">
          <el-popconfirm title="确定删除该科目吗？" @confirm="remove(row.id)">
            <template #reference>
              <el-button size="small" type="danger">删除</el-button>
            </template>
          </el-popconfirm>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="dialogVisible" title="添加科目" width="400px">
      <el-form :model="form" label-width="80px">
        <el-form-item label="科目名称">
          <el-input v-model="form.name" placeholder="如：数学、英语、物理..." />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="form.description" placeholder="（可选）" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="save">添加</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { getSubjects, createSubject, deleteSubject } from '@/api/index'
import { ElMessage } from 'element-plus'

const subjects = ref([])
const dialogVisible = ref(false)
const form = ref({ name: '', description: '' })

onMounted(async () => {
  subjects.value = await getSubjects() || []
})

function openAdd() {
  form.value = { name: '', description: '' }
  dialogVisible.value = true
}

async function save() {
  if (!form.value.name) return ElMessage.warning('请输入科目名称')
  await createSubject(form.value)
  ElMessage.success('科目添加成功！')
  dialogVisible.value = false
  subjects.value = await getSubjects() || []
}

async function remove(id) {
  await deleteSubject(id)
  ElMessage.success('已删除')
  subjects.value = await getSubjects() || []
}
</script>

<style scoped>
.page { padding: 24px; }
.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
.page-title { font-size: 22px; color: #1a3a5c; }
</style>
