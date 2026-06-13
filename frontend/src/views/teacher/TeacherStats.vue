<template>
  <div class="teacher-stats">
    <!-- 加载态 -->
    <div v-if="loading" class="loading-state">
      <el-skeleton :rows="6" animated />
    </div>

    <template v-else>
      <!-- 顶部：标题 + 班级选择 -->
      <div class="page-header">
        <div>
          <h2 class="page-title">📊 班级概况</h2>
          <p class="date-text">查看班级学习数据统计</p>
        </div>
        <el-select v-model="selectedClass" placeholder="选择班级" style="width: 200px;" @change="loadStats">
          <el-option
            v-for="cls in classOptions"
            :key="cls.id"
            :label="cls.name"
            :value="cls.id"
          />
        </el-select>
      </div>

      <!-- 统计数据加载中 -->
      <div v-if="statsLoading" class="loading-state">
        <el-skeleton :rows="4" animated />
      </div>

      <template v-else-if="selectedClass">
        <!-- 统计卡片 -->
        <div class="stat-cards">
          <el-card class="stat-card" shadow="hover">
            <div class="stat-icon" style="background: #E8F5E9; color: #1a6b3c;">👥</div>
            <el-statistic title="班级总人数" :value="statsData.total_students || 0" suffix="人" />
          </el-card>
          <el-card class="stat-card" shadow="hover">
            <div class="stat-icon" style="background: #E3F2FD; color: #4A90D9;">🔥</div>
            <el-statistic title="今日活跃" :value="statsData.today_active || 0" suffix="人" />
          </el-card>
          <el-card class="stat-card" shadow="hover">
            <div class="stat-icon" style="background: #FFF3E0; color: #f5a623;">⏱️</div>
            <el-statistic title="平均学习时长" :value="statsData.avg_study_minutes || statsData.avg_minutes || 0" suffix="分钟/人" />
          </el-card>
          <el-card class="stat-card" shadow="hover">
            <div class="stat-icon" style="background: #F3E5F5; color: #9b59b6;">✅</div>
            <el-statistic title="任务完成率" :value="statsData.task_completion || 0" suffix="%" />
          </el-card>
        </div>

        <!-- 学习时长排行 -->
        <el-card class="rank-card" shadow="hover">
          <template #header>
            <div class="card-header">
              <span>🏆 本周学习时长排行（前5）</span>
            </div>
          </template>
          <el-table
            :data="statsData.top_students || statsData.leaderboard || []"
            style="width: 100%;"
            empty-text="暂无数据"
          >
            <el-table-column label="排名" width="80">
              <template #default="{ $index }">
                <span :class="['rank-badge', `rank-${$index + 1}`]">{{ $index + 1 }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="username" label="学生姓名" />
            <el-table-column prop="weekly_minutes" label="本周学习时长" width="180">
              <template #default="{ row }">
                {{ row.weekly_minutes || row.study_minutes || 0 }} 分钟
              </template>
            </el-table-column>
            <el-table-column label="学习进度" min-width="200">
              <template #default="{ row }">
                <el-progress
                  :percentage="calcRankProgress(row)"
                  :stroke-width="14"
                  :format="() => `${row.weekly_minutes || row.study_minutes || 0}分钟`"
                />
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </template>
    </template>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { getTeacherClasses, getClassStats } from '@/api'

const loading = ref(false)
const statsLoading = ref(false)
const selectedClass = ref(null)
const classOptions = ref([])
const statsData = ref({})

const maxMinutes = computed(() => {
  const list = statsData.value.top_students || statsData.value.leaderboard || []
  if (list.length === 0) return 1
  return Math.max(...list.map(s => s.weekly_minutes || s.study_minutes || 0))
})

function calcRankProgress(row) {
  const minutes = row.weekly_minutes || row.study_minutes || 0
  return Math.min(100, Math.round(minutes / maxMinutes.value * 100))
}

async function loadClasses() {
  loading.value = true
  try {
    const res = await getTeacherClasses()
    classOptions.value = Array.isArray(res) ? res : res?.classes || []
    if (classOptions.value.length > 0) {
      selectedClass.value = classOptions.value[0].id
      await loadStats()
    }
  } catch (err) {
    console.error('加载班级列表失败:', err)
    ElMessage.error('加载班级列表失败')
  } finally {
    loading.value = false
  }
}

async function loadStats() {
  if (!selectedClass.value) return
  statsLoading.value = true
  try {
    const res = await getClassStats(selectedClass.value)
    statsData.value = res || {}
  } catch (err) {
    console.error('加载统计数据失败:', err)
    ElMessage.error('加载统计数据失败')
    statsData.value = {}
  } finally {
    statsLoading.value = false
  }
}

onMounted(() => {
  loadClasses()
})
</script>

<style scoped>
.teacher-stats {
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

.stat-cards {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 16px;
  margin-bottom: 20px;
}

.stat-card {
  text-align: center;
  transition: transform 0.2s;
}

.stat-card:hover {
  transform: translateY(-2px);
}

.stat-card :deep(.el-statistic__head) {
  color: var(--text-secondary);
  font-size: 13px;
}

.stat-card :deep(.el-statistic__content) {
  color: var(--text-primary);
  font-size: 28px;
}

.stat-icon {
  width: 48px;
  height: 48px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 24px;
  margin: 0 auto 12px;
}

.rank-card {
  margin-bottom: 20px;
}

.card-header {
  font-weight: bold;
  color: var(--text-primary);
}

.rank-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: 50%;
  font-weight: bold;
  font-size: 14px;
}

.rank-1 { background: #FFF3E0; color: #f5a623; }
.rank-2 { background: #E8F5E9; color: #1a6b3c; }
.rank-3 { background: #E3F2FD; color: #4A90D9; }
.rank-4, .rank-5 { background: var(--bg-page); color: var(--text-secondary); }

@media (max-width: 767px) {
  .stat-cards { grid-template-columns: repeat(2, 1fr); }
  .page-header { flex-direction: column; }
}
</style>
