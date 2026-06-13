<template>
  <div class="chart-demo">
    <h2>ECharts 图表组件演示</h2>
    <p class="desc">切换亮色/暗色模式可查看图表主题自动适配效果</p>

    <div class="chart-grid">
      <!-- 折线图 -->
      <div class="chart-card">
        <EChart :option="lineOption" height="320px" />
      </div>

      <!-- 柱状图 -->
      <div class="chart-card">
        <EChart :option="barOption" height="320px" />
      </div>

      <!-- 饼图 -->
      <div class="chart-card">
        <EChart :option="pieOption" height="320px" />
      </div>

      <!-- 雷达图 -->
      <div class="chart-card">
        <EChart :option="radarOption" height="320px" />
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import {
  createLineChartOption,
  createBarChartOption,
  createPieChartOption,
  createRadarChartOption
} from '@/utils/chart-options'

// Mock 数据
const weekDays = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']

const lineOption = computed(() =>
  createLineChartOption(
    '本周学习时长趋势（分钟）',
    weekDays,
    [
      { name: '语文', data: [45, 60, 30, 75, 50, 90, 40] },
      { name: '数学', data: [60, 45, 80, 55, 70, 85, 65] },
      { name: '英语', data: [30, 50, 40, 60, 35, 70, 55] }
    ]
  )
)

const barOption = computed(() =>
  createBarChartOption(
    '各科目平均正确率（%）',
    ['语文', '数学', '英语', '物理', '化学', '生物'],
    [
      { name: '本周', data: [78, 85, 72, 68, 75, 80] },
      { name: '上周', data: [72, 80, 68, 62, 70, 75] }
    ]
  )
)

const pieOption = computed(() =>
  createPieChartOption(
    '知识点掌握度分布',
    [
      { name: '已掌握', value: 156 },
      { name: '学习中', value: 89 },
      { name: '待复习', value: 45 },
      { name: '未开始', value: 32 }
    ]
  )
)

const radarOption = computed(() =>
  createRadarChartOption(
    '学科能力分析',
    [
      { name: '语文', max: 100 },
      { name: '数学', max: 100 },
      { name: '英语', max: 100 },
      { name: '物理', max: 100 },
      { name: '化学', max: 100 },
      { name: '生物', max: 100 }
    ],
    [
      { name: '当前水平', value: [82, 90, 75, 68, 78, 85] },
      { name: '目标水平', value: [90, 95, 85, 80, 85, 90] }
    ]
  )
)
</script>

<style scoped>
.chart-demo {
  max-width: 1200px;
  margin: 0 auto;
  padding: 24px;
}

.chart-demo h2 {
  font-size: 22px;
  color: var(--text-primary);
  margin-bottom: 8px;
}

.desc {
  color: var(--text-secondary);
  margin-bottom: 24px;
  font-size: 14px;
}

.chart-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 20px;
}

.chart-card {
  background: var(--bg-card);
  border-radius: 12px;
  padding: 16px;
  box-shadow: var(--shadow-card);
}

@media (max-width: 768px) {
  .chart-grid {
    grid-template-columns: 1fr;
  }
}
</style>
