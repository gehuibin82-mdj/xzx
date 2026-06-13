<template>
  <div class="dashboard">
    <h2 class="page-title">📊 系统总览</h2>

    <div v-if="loading" style="padding: 40px 0;">
      <el-skeleton :rows="8" animated />
    </div>

    <template v-else>
      <!-- 顶部统计卡片 -->
      <div class="stats-row">
        <div class="stat-card">
          <div class="stat-icon" style="background: #E3F2FD; color: #4A90D9;">👥</div>
          <div class="stat-value">{{ overview.total_students }}</div>
          <div class="stat-label">学生总数</div>
          <div class="stat-sub">今日活跃 {{ overview.active_today }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-icon" style="background: #E8F5E9; color: #1a6b3c;">📅</div>
          <div class="stat-value">{{ overview.active_month }}</div>
          <div class="stat-label">本月活跃</div>
          <div class="stat-sub">本周 {{ overview.active_week }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-icon" style="background: #FFF3E0; color: #f5a623;">⏱️</div>
          <div class="stat-value">{{ overview.total_study_hours?.toFixed(1) }}</div>
          <div class="stat-label">总学习时长（小时）</div>
          <div class="stat-sub">答题 {{ overview.total_questions_answered }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-icon" style="background: #FCE4EC; color: #e74c3c;">📚</div>
          <div class="stat-value">{{ overview.total_knowledge_points }}</div>
          <div class="stat-label">知识点总数</div>
          <div class="stat-sub">费曼笔记 {{ overview.total_feynman_records }}</div>
        </div>
      </div>

      <!-- 活跃趋势图 -->
      <div class="chart-card">
        <div class="card-header">
          <h3 class="section-title">📈 活跃趋势</h3>
          <el-radio-group v-model="trendPeriod" size="small" @change="fetchTrend">
            <el-radio-button value="week">近7天</el-radio-button>
            <el-radio-button value="month">近30天</el-radio-button>
          </el-radio-group>
        </div>
        <EChart :option="trendOption" height="300px" />
      </div>

      <!-- 排行榜 + 科目覆盖度 -->
      <div class="two-col-row">
        <!-- 排行榜 -->
        <div class="chart-card">
          <div class="card-header">
            <h3 class="section-title">🏆 排行榜</h3>
          </div>
          <el-radio-group v-model="lbType" size="small" @change="fetchLeaderboard" style="margin-bottom: 16px;">
            <el-radio-button value="study_time">学习时长</el-radio-button>
            <el-radio-button value="questions">答题数</el-radio-button>
            <el-radio-button value="streak">打卡</el-radio-button>
          </el-radio-group>
          <div class="lb-list">
            <div v-for="(item, i) in leaderboard" :key="item.user_id" class="lb-item">
              <div class="lb-rank" :class="'rank-' + (i + 1)">
                <span v-if="i === 0" class="medal">🥇</span>
                <span v-else-if="i === 1" class="medal">🥈</span>
                <span v-else-if="i === 2" class="medal">🥉</span>
                <span v-else class="medal-num">{{ i + 1 }}</span>
              </div>
              <el-avatar :size="32" style="background: #1a6b3c; flex-shrink: 0;">
                {{ item.username?.[0]?.toUpperCase() }}
              </el-avatar>
              <span class="lb-name">{{ item.username }}</span>
              <span class="lb-value">{{ formatLbValue(item.value) }}</span>
            </div>
            <div v-if="leaderboard.length === 0" class="empty-tip">暂无数据</div>
          </div>
        </div>

        <!-- 科目覆盖度 -->
        <div class="chart-card">
          <h3 class="section-title">📊 科目覆盖度</h3>
          <EChart :option="coverageOption" height="350px" />
        </div>
      </div>
    </template>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import EChart from '@/components/EChart.vue'
import { createLineChartOption, createBarChartOption } from '@/utils/chart-options'
import { getAdminOverview, getAdminActivityTrend, getAdminLeaderboard, getAdminSubjectCoverage } from '@/api/index'

const loading = ref(true)
const overview = ref({})
const trendPeriod = ref('week')
const trendData = ref({})
const lbType = ref('study_time')
const leaderboard = ref([])
const coverageData = ref([])

// Mock 数据
const mockOverview = {
  total_students: 50, active_today: 12, active_week: 35, active_month: 45,
  total_study_hours: 1200.5, total_questions_answered: 5000,
  total_feynman_records: 800, total_knowledge_points: 1209
}
const mockTrend = {
  dates: ['3/19', '3/20', '3/21', '3/22', '3/23', '3/24', '3/25'],
  daily_active_users: [12, 15, 10, 18, 22, 14, 12],
  daily_study_hours: [30.5, 45.2, 28.0, 52.1, 60.3, 35.8, 40.0],
  daily_questions: [200, 350, 180, 420, 500, 280, 320]
}
const mockLeaderboard = [
  { user_id: 1, username: '张三', value: 120.5 },
  { user_id: 2, username: '李四', value: 98.2 },
  { user_id: 3, username: '王五', value: 85.0 },
  { user_id: 4, username: '赵六', value: 72.3 },
  { user_id: 5, username: '孙七', value: 65.1 }
]
const mockCoverage = [
  { id: 1, name: '小学语文', total_kps: 161, studied_kps: 45, coverage_rate: 27.9 },
  { id: 2, name: '小学数学', total_kps: 31, studied_kps: 20, coverage_rate: 64.5 },
  { id: 3, name: '初中物理', total_kps: 152, studied_kps: 60, coverage_rate: 39.5 },
  { id: 4, name: '初中数学', total_kps: 80, studied_kps: 55, coverage_rate: 68.8 },
  { id: 5, name: '初中英语', total_kps: 36, studied_kps: 18, coverage_rate: 50.0 }
]

async function fetchOverview() {
  try {
    overview.value = await getAdminOverview() || mockOverview
  } catch {
    overview.value = mockOverview
  }
}

async function fetchTrend() {
  try {
    trendData.value = await getAdminActivityTrend(trendPeriod.value) || mockTrend
  } catch {
    trendData.value = mockTrend
  }
}

async function fetchLeaderboard() {
  try {
    const res = await getAdminLeaderboard(lbType.value, 10)
    leaderboard.value = res?.leaderboard || mockLeaderboard
  } catch {
    leaderboard.value = mockLeaderboard
  }
}

async function fetchCoverage() {
  try {
    const res = await getAdminSubjectCoverage()
    coverageData.value = res?.subjects || mockCoverage
  } catch {
    coverageData.value = mockCoverage
  }
}

function formatLbValue(val) {
  if (lbType.value === 'study_time') return val + ' 小时'
  if (lbType.value === 'streak') return val + ' 天'
  return val + ' 题'
}

// 趋势折线图
const trendOption = computed(() => {
  const d = trendData.value
  if (!d.dates) return {}
  return createLineChartOption(
    '活跃趋势',
    d.dates,
    [
      { name: '活跃用户', data: d.daily_active_users, area: false },
      { name: '学习时长(h)', data: d.daily_study_hours, area: false },
      { name: '答题数', data: d.daily_questions, area: false }
    ]
  )
})

// 科目覆盖度柱状图
const coverageOption = computed(() => {
  const subjects = coverageData.value.map(s => s.name)
  return createBarChartOption(
    '科目覆盖率（%）',
    subjects,
    [
      { name: '覆盖率', data: coverageData.value.map(s => s.coverage_rate) }
    ]
  )
})

onMounted(async () => {
  await Promise.all([fetchOverview(), fetchTrend(), fetchLeaderboard(), fetchCoverage()])
  loading.value = false
})
</script>

<style scoped>
.dashboard { padding: 24px; max-width: 1200px; margin: 0 auto; }
.page-title { font-size: 22px; color: var(--text-primary); margin-bottom: 20px; }

/* 统计卡片 */
.stats-row {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
  margin-bottom: 20px;
}
.stat-card {
  background: var(--bg-card);
  border-radius: 12px;
  padding: 20px;
  box-shadow: var(--shadow-card);
}
.stat-icon {
  width: 44px; height: 44px; border-radius: 10px;
  display: flex; align-items: center; justify-content: center;
  font-size: 20px; margin-bottom: 12px;
}
.stat-value { font-size: 28px; font-weight: 700; color: var(--text-primary); line-height: 1; }
.stat-label { font-size: 13px; color: var(--text-secondary); margin-top: 6px; }
.stat-sub { font-size: 12px; color: var(--text-hint); margin-top: 8px; }

/* 图表卡片 */
.chart-card {
  background: var(--bg-card);
  border-radius: 12px;
  padding: 20px;
  box-shadow: var(--shadow-card);
  margin-bottom: 20px;
}
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}
.section-title { font-size: 16px; color: var(--text-primary); margin: 0; }

/* 两列 */
.two-col-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 20px;
  margin-bottom: 20px;
}

/* 排行榜 */
.lb-list { display: flex; flex-direction: column; gap: 8px; }
.lb-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 8px 12px;
  border-radius: 8px;
  background: var(--bg-page);
  transition: all 0.2s;
}
.lb-item:hover { background: var(--option-hover); }
.lb-rank { width: 32px; text-align: center; flex-shrink: 0; }
.medal { font-size: 18px; }
.medal-num { font-size: 14px; font-weight: 700; color: var(--text-hint); }
.lb-name { flex: 1; font-size: 14px; color: var(--text-primary); }
.lb-value { font-size: 14px; font-weight: 600; color: #1a6b3c; }

.empty-tip { text-align: center; color: var(--text-hint); font-size: 13px; padding: 20px 0; }

/* 响应式 */
@media (max-width: 1024px) {
  .stats-row { grid-template-columns: repeat(2, 1fr); }
}
@media (max-width: 768px) {
  .dashboard { padding: 12px !important; }
  .stats-row { grid-template-columns: repeat(2, 1fr); gap: 10px; }
  .stat-card { padding: 14px; }
  .stat-value { font-size: 22px; }
  .stat-icon { width: 36px; height: 36px; font-size: 16px; }
  .two-col-row { grid-template-columns: 1fr; }
  .chart-card { padding: 14px; }
  .card-header { flex-direction: column; gap: 8px; align-items: flex-start; }
  .section-title { font-size: 15px; }
}
@media (max-width: 480px) {
  .dashboard { padding: 10px !important; }
  .stats-row { grid-template-columns: 1fr 1fr; gap: 8px; }
  .stat-card { padding: 10px; }
  .stat-value { font-size: 18px; }
  .stat-label { font-size: 11px; }
  .stat-sub { font-size: 10px; }
  .lb-item { padding: 6px 8px; gap: 8px; }
  .lb-name { font-size: 13px; }
}
</style>
