<template>
  <div class="dashboard">
    <!-- 加载状态 -->
    <el-skeleton :loading="loading" animated>
      <template #template>
        <div style="padding: 20px;">
          <el-skeleton-item variant="text" style="width: 30%; height: 32px;" />
          <el-skeleton-item variant="text" style="width: 50%; margin-top: 10px;" />
          
          <!-- 统计卡片骨架 -->
          <el-row :gutter="16" style="margin-top: 20px;">
            <el-col :span="6" v-for="i in 4" :key="i">
              <el-card style="margin-bottom: 16px;">
                <el-skeleton-item variant="rect" style="height: 80px;" />
              </el-card>
            </el-col>
          </el-row>
          
          <!-- 卡片骨架 -->
          <el-card style="margin-top: 20px;">
            <el-skeleton-item variant="h3" style="width: 40%;" />
            <el-skeleton-item variant="text" style="margin-top: 10px;" />
            <el-skeleton-item variant="text" style="width: 70%;" />
          </el-card>
          
          <el-row :gutter="16" style="margin-top: 20px;">
            <el-col :span="14">
              <el-card>
                <el-skeleton-item variant="h3" style="width: 50%;" />
                <el-skeleton-item variant="rect" style="height: 260px; margin-top: 10px;" />
              </el-card>
            </el-col>
            <el-col :span="10">
              <el-card>
                <el-skeleton-item variant="h3" style="width: 50%;" />
                <el-skeleton-item variant="rect" style="height: 260px; margin-top: 10px;" />
              </el-card>
            </el-col>
          </el-row>
        </div>
      </template>
      
      <template #default>
        <div>
          <h2 class="page-title">学习总览</h2>
          <p class="date-text">{{ todayStr }}，加油！每天进步一点点 🌱</p>

          <!-- 统计卡片 -->
          <el-row :gutter="16" class="stats-row">
            <el-col :span="6" v-for="item in stats" :key="item.label">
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

          <!-- 今日复习提醒 -->
          <el-card class="review-card" v-if="todayReviews.length > 0">
            <template #header>
              <div class="card-header">
                <span>📚 今日需复习 ({{ todayReviews.length }} 个知识点)</span>
                <el-button type="primary" size="small" @click="$router.push('/student/reviews')">去复习</el-button>
              </div>
            </template>
            <div class="review-list">
              <el-tag
                v-for="item in todayReviews.slice(0, 8)"
                :key="item.id"
                type="warning"
                style="margin: 4px"
              >
                {{ item.knowledge_point_title || '知识点复习' }}
              </el-tag>
              <span v-if="todayReviews.length > 8" style="color: #909399; font-size: 13px"> 等...</span>
            </div>
          </el-card>

          <el-card v-else class="review-card good">
            <div style="text-align: center; padding: 12px; color: #67c23a">
              <el-icon size="32"><CircleCheck /></el-icon>
              <p style="margin-top: 8px">太棒了！今天的复习任务已全部完成 ✨</p>
            </div>
          </el-card>

          <!-- 遗忘曲线区域 -->
          <el-row :gutter="16" class="chart-row">
            <!-- 遗忘曲线图 -->
            <el-col :span="14">
              <el-card shadow="hover">
                <template #header>
                  <div class="card-header">
                    <span>📉 艾宾浩斯遗忘曲线</span>
                    <el-tooltip content="展示记忆强度随时间衰减的规律，复习节点处记忆强度恢复到高点" placement="top">
                      <el-icon style="cursor:pointer; color:#909399"><QuestionFilled /></el-icon>
                    </el-tooltip>
                  </div>
                </template>
                <div ref="forgettingChartRef" class="chart-container"></div>
              </el-card>
            </el-col>

            <!-- 复习计划分布 -->
            <el-col :span="10">
              <el-card shadow="hover">
                <template #header>
                  <span>📅 近期复习计划</span>
                </template>
                <div ref="scheduleChartRef" class="chart-container"></div>
              </el-card>
            </el-col>
          </el-row>

          <!-- 最近费曼笔记 -->
          <el-card v-if="recentFeynman.length > 0" class="recent-card" shadow="hover">
            <template #header>
              <div class="card-header">
                <span>✏️ 最近费曼笔记</span>
                <el-button type="text" @click="$router.push('/student/feynman')">查看全部</el-button>
              </div>
            </template>
            <div class="recent-list">
              <div v-for="item in recentFeynman" :key="item.id" class="recent-item">
                <span class="recent-title">{{ item.knowledge_point_title }}</span>
                <el-tag :type="item.step >= 4 ? 'success' : 'info'" size="small">
                  {{ item.step >= 4 ? '已完成' : `第${item.step}步` }}
                </el-tag>
              </div>
            </div>
          </el-card>
        </div>
      </template>
    </el-skeleton>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, nextTick } from 'vue'
import { useUserStore } from '@/stores/user'
import { getStudyStats, getTodayReviews, getFeynmanRecords, getReviewSchedules } from '@/api/index'
// 完整引入ECharts
import * as echarts from 'echarts';
import { ElMessage } from 'element-plus'

const userStore = useUserStore()
const loading = ref(true)  // ✅ 新增：页面加载状态
const statsData = ref({})
const todayReviews = ref([])
const recentFeynman = ref([])
const forgettingChartRef = ref(null)
const scheduleChartRef = ref(null)

const todayStr = computed(() => {
  const d = new Date()
  return `${d.getFullYear()}年${d.getMonth()+1}月${d.getDate()}日`
})

const stats = computed(() => [
  { label: '学习知识点', value: statsData.value.total_knowledge || 0, icon: 'Collection', bg: '#e8f5e9', color: '#67c23a' },
  { label: '费曼笔记', value: statsData.value.total_feynman || 0, icon: 'EditPen', bg: '#e3f2fd', color: '#409eff' },
  { label: '累计复习', value: statsData.value.total_reviews || 0, icon: 'AlarmClock', bg: '#fff8e1', color: '#e6a23c' },
  { label: '错题数量', value: statsData.value.total_wrong || 0, icon: 'WarnTriangleFilled', bg: '#ffeef0', color: '#f56c6c' },
])

onMounted(async () => {
  // ✅ 优化：使用Promise.all并行加载数据，减少等待时间
  try {
    const [statsResult, reviewsResult, feynmanResult, schedulesResult] = await Promise.allSettled([
      getStudyStats(userStore.userInfo?.id),
      getTodayReviews(),
      getFeynmanRecords(),
      getReviewSchedules()
    ])

    // 处理统计结果
    if (statsResult.status === 'fulfilled') {
      statsData.value = statsResult.value || {}
    } else {
      console.error('获取统计数据失败:', statsResult.reason)
    }

    // 处理今日复习
    if (reviewsResult.status === 'fulfilled') {
      todayReviews.value = reviewsResult.value || []
    } else {
      console.error('获取今日复习失败:', reviewsResult.reason)
    }

    // 处理费曼笔记
    if (feynmanResult.status === 'fulfilled') {
      const records = feynmanResult.value || []
      recentFeynman.value = records.slice(0, 5)
    } else {
      console.error('获取费曼笔记失败:', feynmanResult.reason)
    }

    // 处理复习计划（用于图表）
    let schedules = []
    if (schedulesResult.status === 'fulfilled') {
      schedules = schedulesResult.value || []
    } else {
      console.error('获取复习计划失败:', schedulesResult.reason)
    }

    await nextTick()
    // 延迟一点确保DOM渲染完成
    setTimeout(() => {
      initForgettingCurve()
      initScheduleChart(schedules)
    }, 300)
  } catch (error) {
    console.error('数据加载异常:', error)
    ElMessage.error('数据加载失败，请刷新页面重试')
  } finally {
    // ✅ 无论成功还是失败，都要关闭loading状态
    loading.value = false
  }
})

// ---------- 遗忘曲线图 ----------
function initForgettingCurve() {
  try {
    if (!forgettingChartRef.value) {
      console.warn('遗忘曲线图DOM未找到')
      return
    }
    console.log('初始化遗忘曲线图, 容器尺寸:', forgettingChartRef.value.offsetWidth, forgettingChartRef.value.offsetHeight)
    const chart = echarts.init(forgettingChartRef.value)
    console.log('ECharts实例:', chart)

    // 艾宾浩斯遗忘函数 R = e^(-t/S)，S=1（简化），标准衰减曲线
    const days = Array.from({ length: 31 }, (_, i) => i)
    const forgetting = days.map(t => Math.round(Math.exp(-t / 2.5) * 100))

    // 复习后记忆恢复点（复习节点：1、3、7、15、30天）
    const reviewDays = [1, 3, 7, 15, 30]
    const reviewPoints = reviewDays.map(d => ({
      coord: [d, Math.round(Math.exp(-d / 2.5) * 100)],
      symbol: 'circle',
      symbolSize: 10,
      itemStyle: { color: '#67c23a' }
    }))

    chart.setOption({
      tooltip: {
        trigger: 'axis',
        formatter: (params) => {
          const p = params[0]
          return `第${p.axisValue}天<br/>记忆强度：${p.value}%`
        }
      },
      grid: { top: 20, right: 20, bottom: 40, left: 50 },
      xAxis: {
        type: 'category',
        data: days,
        name: '天数',
        axisLabel: { formatter: val => `${val}天` }
      },
      yAxis: {
        type: 'value',
        name: '记忆强度',
        min: 0,
        max: 100,
        axisLabel: { formatter: val => `${val}%` }
      },
      series: [
        {
          name: '遗忘曲线',
          type: 'line',
          data: forgetting,
          smooth: true,
          lineStyle: { color: '#409eff', width: 2 },
          areaStyle: {
            color: 'rgba(64,158,255,0.2)'
          },
          markPoint: {
            data: reviewPoints,
            label: { show: false }
          },
          markLine: {
            silent: true,
            lineStyle: { color: '#67c23a', type: 'dashed', opacity: 0.6 },
            data: reviewDays.map(d => ({ xAxis: d })),
            label: { show: false }
          }
        }
      ]
    })
  } catch (e) {
    console.error('绘制遗忘曲线失败:', e)
  }
}

// ---------- 近期复习计划分布图 ----------
function initScheduleChart(schedules) {
  try {
    if (!scheduleChartRef.value) return
    const chart = echarts.init(scheduleChartRef.value)

    // 统计未来7天每天的复习数量
    const today = new Date()
    today.setHours(0, 0, 0, 0)
    const labels = []
    const counts = []

    for (let i = 0; i < 7; i++) {
      const d = new Date(today)
      d.setDate(today.getDate() + i)
      const dateStr = d.toISOString().split('T')[0]
      labels.push(i === 0 ? '今天' : `+${i}天`)
      const cnt = schedules.filter(s => {
        if (!s.next_review_date) return false
        return s.next_review_date.split('T')[0] === dateStr
      }).length
      counts.push(cnt)
    }

    chart.setOption({
      tooltip: { trigger: 'axis', formatter: params => `${params[0].axisValue}<br/>复习：${params[0].value} 个` },
      grid: { top: 20, right: 20, bottom: 40, left: 40 },
      xAxis: {
        type: 'category',
        data: labels
      },
      yAxis: {
        type: 'value',
        name: '知识点数',
        minInterval: 1
      },
      series: [
        {
          type: 'bar',
          data: counts,
          itemStyle: {
            color: (params) => {
              return params.dataIndex === 0 ? '#f56c6c' : '#67c23a'
            },
            borderRadius: [4, 4, 0, 0]
          },
          label: {
            show: true,
            position: 'top',
            formatter: val => val.value > 0 ? val.value : ''
          }
        }
      ]
    })
  } catch (e) {
    console.error('绘制复习计划图表失败:', e)
  }
}
</script>

<style scoped>
.dashboard { padding: 24px; }
.page-title { font-size: 22px; color: #2d5a27; margin-bottom: 4px; }
.date-text { color: #8a9e85; margin-bottom: 20px; }

.stats-row { margin-bottom: 16px; }
.stat-card { cursor: default; }
.stat-card :deep(.el-card__body) { display: flex; align-items: center; gap: 16px; padding: 20px; }
.stat-icon { width: 48px; height: 48px; border-radius: 12px; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
.stat-value { font-size: 28px; font-weight: bold; color: #303133; line-height: 1; }
.stat-label { font-size: 13px; color: #909399; margin-top: 4px; }

.review-card { margin-bottom: 16px; }
.card-header { display: flex; justify-content: space-between; align-items: center; }

.chart-row { margin-bottom: 16px; }
.chart-container { width: 100%; height: 260px; min-height: 200px; }

.recent-card {}
.recent-list { display: flex; flex-direction: column; gap: 10px; }
.recent-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 12px;
  background: #f9fbe7;
  border-radius: 8px;
}
.recent-title { font-size: 14px; color: #303133; }
</style>
