<template>
  <div
    ref="chartRef"
    :style="{ width: width, height: height }"
    class="e-chart-container"
  ></div>
</template>

<script setup>
import { ref, shallowRef, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
import * as echarts from 'echarts/core'
import { LineChart, BarChart, PieChart, RadarChart } from 'echarts/charts'
import {
  TitleComponent,
  TooltipComponent,
  LegendComponent,
  GridComponent,
  RadarComponent,
  DataZoomComponent,
  ToolboxComponent
} from 'echarts/components'
import { LegacyGridContainLabel } from 'echarts/features'
import { CanvasRenderer } from 'echarts/renderers'
import { use } from 'echarts/core'

// 注册必须的组件
use([
  LineChart,
  BarChart,
  PieChart,
  RadarChart,
  TitleComponent,
  TooltipComponent,
  LegendComponent,
  GridComponent,
  RadarComponent,
  DataZoomComponent,
  ToolboxComponent,
  CanvasRenderer,
  LegacyGridContainLabel
])

const props = defineProps({
  /** ECharts option 配置对象 */
  option: {
    type: Object,
    default: () => ({})
  },
  /** 图表高度，默认 300px */
  height: {
    type: String,
    default: '300px'
  },
  /** 图表宽度，默认 100% */
  width: {
    type: String,
    default: '100%'
  },
  /** 是否自动 resize，默认 true */
  autoResize: {
    type: Boolean,
    default: true
  }
})

const chartRef = ref(null)
const chartInstance = shallowRef(null)
let resizeObserver = null

/**
 * 获取当前主题色（从 CSS 变量读取）
 */
function getThemeColors() {
  const style = getComputedStyle(document.documentElement)
  return {
    textPrimary: style.getPropertyValue('--text-primary').trim() || '#333333',
    textSecondary: style.getPropertyValue('--text-secondary').trim() || '#666666',
    textHint: style.getPropertyValue('--text-hint').trim() || '#999999',
    bgCard: style.getPropertyValue('--bg-card').trim() || '#ffffff',
    borderColor: style.getPropertyValue('--border-color').trim() || '#e0e0e0'
  }
}

/**
 * 将主题色注入到 option 中
 */
function injectTheme(option) {
  const colors = getThemeColors()
  return {
    ...option,
    textStyle: {
      color: colors.textPrimary,
      ...(option.textStyle || {})
    },
    title: {
      textStyle: { color: colors.textPrimary },
      ...(option.title || {})
    },
    legend: {
      textStyle: { color: colors.textSecondary },
      ...(option.legend || {})
    },
    tooltip: {
      ...(option.tooltip || {}),
      textStyle: {
        color: colors.textPrimary,
        ...(option.tooltip?.textStyle || {})
      },
      backgroundColor: colors.bgCard,
      borderColor: colors.borderColor
    },
    // 饼图和雷达图需要额外处理
    ...(option.radar ? {
      radar: {
        ...(option.radar || {}),
        axisName: {
          color: colors.textSecondary,
          ...(option.radar?.axisName || {})
        },
        splitLine: {
          lineStyle: { color: colors.borderColor },
          ...(option.radar?.splitLine || {})
        },
        splitArea: {
          ...(option.radar?.splitArea || {})
        }
      }
    } : {})
  }
}

/**
 * 初始化或更新图表
 */
function renderChart() {
  if (!chartRef.value) return

  if (!chartInstance.value) {
    chartInstance.value = echarts.init(chartRef.value)
  }

  const themedOption = injectTheme(props.option)
  chartInstance.value.setOption(themedOption, true)
}

/**
 * 处理 resize
 */
function handleResize() {
  chartInstance.value?.resize()
}

onMounted(() => {
  nextTick(() => {
    renderChart()
  })

  // 监听 resize
  if (props.autoResize && window.ResizeObserver) {
    resizeObserver = new ResizeObserver(() => {
      handleResize()
    })
    resizeObserver.observe(chartRef.value)
  } else if (props.autoResize) {
    window.addEventListener('resize', handleResize)
  }

  // 监听暗色模式切换（MutationObserver 监听 class 变化）
  const observer = new MutationObserver(() => {
    // 主题切换后重新渲染以更新颜色
    if (chartInstance.value) {
      const themedOption = injectTheme(props.option)
      chartInstance.value.setOption(themedOption, true)
    }
  })
  observer.observe(document.documentElement, {
    attributes: true,
    attributeFilter: ['class']
  })
  // 保存 observer 以便清理
  chartRef.value._themeObserver = observer
})

watch(
  () => props.option,
  () => {
    renderChart()
  },
  { deep: true }
)

onBeforeUnmount(() => {
  if (resizeObserver) {
    resizeObserver.disconnect()
    resizeObserver = null
  } else if (props.autoResize) {
    window.removeEventListener('resize', handleResize)
  }

  if (chartRef.value?._themeObserver) {
    chartRef.value._themeObserver.disconnect()
  }

  if (chartInstance.value) {
    chartInstance.value.dispose()
    chartInstance.value = null
  }
})
</script>

<style scoped>
.e-chart-container {
  width: 100%;
}
</style>
