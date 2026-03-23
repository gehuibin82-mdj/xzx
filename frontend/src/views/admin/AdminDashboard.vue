<template>
  <div class="dashboard">
    <h2 class="page-title">系统总览</h2>

    <el-row :gutter="16" class="stats-row">
      <el-col :span="6" v-for="item in statCards" :key="item.label">
        <el-card class="stat-card" shadow="hover">
          <div class="stat-icon" :style="{ background: item.bg }">
            <el-icon size="24" :color="item.color"><component :is="item.icon" /></el-icon>
          </div>
          <div class="stat-info">
            <p class="stat-value">{{ item.value }}</p>
            <p class="stat-label">{{ item.label }}</p>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="16">
      <el-col :span="12">
        <el-card>
          <template #header><span>学生列表</span></template>
          <el-table :data="students" size="small" stripe>
            <el-table-column prop="username" label="用户名" />
            <el-table-column prop="real_name" label="姓名" />
            <el-table-column label="状态">
              <template #default="{ row }">
                <el-tag :type="row.is_active ? 'success' : 'danger'" size="small">
                  {{ row.is_active ? '正常' : '禁用' }}
                </el-tag>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-col>
      <el-col :span="12">
        <el-card>
          <template #header><span>科目列表</span></template>
          <el-table :data="subjects" size="small" stripe>
            <el-table-column prop="name" label="科目名" />
            <el-table-column prop="description" label="描述" />
          </el-table>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { getUsers, getSubjects } from '@/api/index'

const allUsers = ref([])
const subjects = ref([])
const students = computed(() => allUsers.value.filter(u => u.role === 'student'))

const statCards = computed(() => [
  { label: '学生数量', value: students.value.length, icon: 'UserFilled', bg: '#e3f2fd', color: '#409eff' },
  { label: '科目数量', value: subjects.value.length, icon: 'Collection', bg: '#e8f5e9', color: '#67c23a' },
  { label: '系统上限', value: '10人', icon: 'SetUp', bg: '#fff8e1', color: '#e6a23c' },
  { label: '剩余名额', value: 10 - students.value.length, icon: 'Plus', bg: '#ffeef0', color: '#f56c6c' },
])

onMounted(async () => {
  allUsers.value = await getUsers() || []
  subjects.value = await getSubjects() || []
})
</script>

<style scoped>
.dashboard { padding: 24px; }
.page-title { font-size: 22px; color: #1a3a5c; margin-bottom: 20px; }
.stats-row { margin-bottom: 20px; }
.stat-card :deep(.el-card__body) { display: flex; align-items: center; gap: 16px; padding: 20px; }
.stat-icon { width: 48px; height: 48px; border-radius: 12px; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
.stat-value { font-size: 28px; font-weight: bold; color: #303133; line-height: 1; }
.stat-label { font-size: 13px; color: #909399; margin-top: 4px; }
</style>
