/**
 * ECharts 图表配置工厂
 * 提供统一的图表 option 生成函数和主题色获取
 */

/**
 * 获取当前主题色（从 CSS 变量读取）
 * 用于在 JS 中获取当前亮色/暗色模式下的颜色
 */
export function getChartTheme() {
  const style = getComputedStyle(document.documentElement)
  const isDark = document.documentElement.classList.contains('dark')

  const colors = {
    textPrimary: style.getPropertyValue('--text-primary').trim() || '#333333',
    textSecondary: style.getPropertyValue('--text-secondary').trim() || '#666666',
    textHint: style.getPropertyValue('--text-hint').trim() || '#999999',
    bgCard: style.getPropertyValue('--bg-card').trim() || '#ffffff',
    borderColor: style.getPropertyValue('--border-color').trim() || '#e0e0e0',
    bgPage: style.getPropertyValue('--bg-page').trim() || '#f5f7ff'
  }

  // 系列配色（亮色/暗色通用）
  const seriesColors = ['#1a6b3c', '#4A90D9', '#f5a623', '#e74c3c', '#9b59b6', '#1abc9c', '#e67e22', '#3498db']

  return {
    isDark,
    ...colors,
    seriesColors
  }
}

/**
 * 创建折线图 option（用于学习趋势等）
 * @param {string} title - 图表标题
 * @param {string[]} xData - X 轴数据
 * @param {Array<{name: string, data: number[]}>} seriesData - 系列数据
 * @param {string[]} [colors] - 自定义颜色数组（可选）
 * @returns {Object} ECharts option
 */
export function createLineChartOption(title, xData, seriesData, colors) {
  const theme = getChartTheme()
  const c = colors || theme.seriesColors

  return {
    title: {
      text: title,
      left: 'center',
      textStyle: { fontSize: 16, fontWeight: 600 }
    },
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' }
    },
    legend: {
      data: seriesData.map(s => s.name),
      bottom: 0
    },
    grid: {
      top: 50,
      right: 20,
      bottom: 40,
      left: 50,
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: xData,
      boundaryGap: false,
      axisLine: { lineStyle: { color: theme.borderColor } },
      axisLabel: { color: theme.textSecondary }
    },
    yAxis: {
      type: 'value',
      splitLine: { lineStyle: { color: theme.borderColor, type: 'dashed' } },
      axisLabel: { color: theme.textSecondary }
    },
    series: seriesData.map((s, i) => ({
      name: s.name,
      type: 'line',
      data: s.data,
      smooth: true,
      symbol: 'circle',
      symbolSize: 6,
      lineStyle: { width: 2, color: c[i % c.length] },
      itemStyle: { color: c[i % c.length] },
      areaStyle: {
        color: {
          type: 'linear',
          x: 0, y: 0, x2: 0, y2: 1,
          colorStops: [
            { offset: 0, color: c[i % c.length] + '40' },
            { offset: 1, color: c[i % c.length] + '05' }
          ]
        }
      },
      ...(s.area !== false ? {} : { areaStyle: undefined })
    }))
  }
}

/**
 * 创建柱状图 option（用于科目对比等）
 * @param {string} title - 图表标题
 * @param {string[]} xData - X 轴数据
 * @param {Array<{name: string, data: number[]}>} seriesData - 系列数据
 * @param {string[]} [colors] - 自定义颜色数组（可选）
 * @returns {Object} ECharts option
 */
export function createBarChartOption(title, xData, seriesData, colors) {
  const theme = getChartTheme()
  const c = colors || theme.seriesColors

  return {
    title: {
      text: title,
      left: 'center',
      textStyle: { fontSize: 16, fontWeight: 600 }
    },
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' }
    },
    legend: {
      data: seriesData.map(s => s.name),
      bottom: 0
    },
    grid: {
      top: 50,
      right: 20,
      bottom: 40,
      left: 50,
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: xData,
      axisLine: { lineStyle: { color: theme.borderColor } },
      axisLabel: { color: theme.textSecondary }
    },
    yAxis: {
      type: 'value',
      splitLine: { lineStyle: { color: theme.borderColor, type: 'dashed' } },
      axisLabel: { color: theme.textSecondary }
    },
    series: seriesData.map((s, i) => ({
      name: s.name,
      type: 'bar',
      data: s.data,
      barMaxWidth: 40,
      itemStyle: {
        color: {
          type: 'linear',
          x: 0, y: 0, x2: 0, y2: 1,
          colorStops: [
            { offset: 0, color: c[i % c.length] },
            { offset: 1, color: c[i % c.length] + 'AA' }
          ]
        },
        borderRadius: [4, 4, 0, 0]
      }
    }))
  }
}

/**
 * 创建饼图 option（用于知识点掌握度分布等）
 * @param {string} title - 图表标题
 * @param {Array<{name: string, value: number}>} data - 数据
 * @param {string[]} [colors] - 自定义颜色数组（可选）
 * @returns {Object} ECharts option
 */
export function createPieChartOption(title, data, colors) {
  const theme = getChartTheme()
  const c = colors || theme.seriesColors

  return {
    title: {
      text: title,
      left: 'center',
      textStyle: { fontSize: 16, fontWeight: 600 }
    },
    tooltip: {
      trigger: 'item',
      formatter: '{b}: {c} ({d}%)'
    },
    legend: {
      orient: 'horizontal',
      bottom: 0,
      data: data.map(d => d.name)
    },
    color: c,
    series: [
      {
        type: 'pie',
        radius: ['35%', '65%'],
        center: ['50%', '45%'],
        avoidLabelOverlap: true,
        itemStyle: {
          borderRadius: 6,
          borderColor: theme.bgCard,
          borderWidth: 2
        },
        label: {
          show: true,
          color: theme.textSecondary,
          formatter: '{b}\n{d}%'
        },
        emphasis: {
          label: {
            show: true,
            fontSize: 14,
            fontWeight: 'bold'
          }
        },
        data
      }
    ]
  }
}

/**
 * 创建雷达图 option（用于能力分析等）
 * @param {string} title - 图表标题
 * @param {Array<{name: string, max: number}>} indicators - 指标
 * @param {Array<{name: string, value: number[]}>} data - 数据
 * @param {string[]} [colors] - 自定义颜色数组（可选）
 * @returns {Object} ECharts option
 */
export function createRadarChartOption(title, indicators, data, colors) {
  const theme = getChartTheme()
  const c = colors || theme.seriesColors

  return {
    title: {
      text: title,
      left: 'center',
      textStyle: { fontSize: 16, fontWeight: 600 }
    },
    tooltip: {
      trigger: 'item'
    },
    legend: {
      data: data.map(d => d.name),
      bottom: 0
    },
    color: c,
    radar: {
      center: ['50%', '50%'],
      radius: '60%',
      indicator: indicators,
      axisName: {
        color: theme.textSecondary
      },
      splitLine: {
        lineStyle: { color: theme.borderColor }
      },
      splitArea: {
        areaStyle: {
          color: theme.isDark
            ? ['rgba(255,255,255,0.02)', 'rgba(255,255,255,0.04)']
            : ['rgba(0,0,0,0.02)', 'rgba(0,0,0,0.04)']
        }
      },
      axisLine: {
        lineStyle: { color: theme.borderColor }
      }
    },
    series: [
      {
        type: 'radar',
        data: data.map((d, i) => ({
          name: d.name,
          value: d.value,
          symbol: 'circle',
          symbolSize: 6,
          lineStyle: { width: 2, color: c[i % c.length] },
          itemStyle: { color: c[i % c.length] },
          areaStyle: {
            color: c[i % c.length] + '30'
          }
        }))
      }
    ]
  }
}
