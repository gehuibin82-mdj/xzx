import { ref, computed, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { getStudyReport, analyzeStudyReport, getAiAnalysisFull, getSubjects } from '@/api/index'
import jsPDF from 'jspdf'
import html2canvas from 'html2canvas'

export function useStudyReport() {
  // 报告状态
  const activeReportTab = ref('day')
  const reportLoading = ref(false)
  const studyReportData = ref(null)
  const aiAnalysis = ref('')
  const aiAnalysisHtml = ref('')
  const aiAnalyzing = ref(false)
  const aiAnalysisProgress = ref(0)
  const downloadingPdf = ref(false)
  
  // 自定义时间范围
  const showCustomDateRange = computed(() => activeReportTab.value === 'custom')
  const customDateMode = ref('range') // 'single' | 'range'
  const customDate = ref('') // 单日
  const dateRange = ref([]) // 日期范围
  
  // 趋势分析
  const trendLoading = ref(false)
  const trendData = ref(null)
  const trendChartOption = ref(null)
  
  // 学科筛选
  const selectedSubjectId = ref('')
  const subjectList = ref([])
  const subjectNameMap = ref({})
  
  // 缓存
  const reportCache = ref(new Map())
  const CACHE_DURATION = 5 * 60 * 1000 // 5分钟缓存
  
  // 过滤后的知识点
  const filteredKnowledgePoints = computed(() => {
    if (!studyReportData.value?.knowledge_points) return []
    if (!selectedSubjectId.value) return studyReportData.value.knowledge_points
    return studyReportData.value.knowledge_points.filter(kp => {
      if (kp.subject_id && kp.subject_id === selectedSubjectId.value) return true
      const selectedName = subjectNameMap.value[selectedSubjectId.value]
      if (selectedName && kp.subject_name === selectedName) return true
      return false
    })
  })
  
  // 学科选择变化
  function onSubjectChange(val) {
    selectedSubjectId.value = val || ''
  }
  
  // 获取学科列表
  async function loadSubjects() {
    try {
      const res = await getSubjects()
      if (Array.isArray(res)) {
        subjectList.value = res
        subjectNameMap.value = {}
        res.forEach(sub => {
          subjectNameMap.value[sub.id] = sub.name
        })
      } else if (res?.data) {
        subjectList.value = res.data
        subjectNameMap.value = {}
        res.data.forEach(sub => {
          subjectNameMap.value[sub.id] = sub.name
        })
      }
    } catch (e) {
      console.warn('获取学科列表失败:', e)
      ElMessage.warning('获取学科列表失败')
    }
  }
  
  // 加载学习报告（带缓存）
  async function loadStudyReport(period = activeReportTab.value, retries = 3) {
    let cacheKey = `report_${period}`
    let params = { period }
    
    // 处理自定义时间范围（支持单日或日期范围）
    if (period === 'custom') {
      if (customDateMode.value === 'single' && customDate.value) {
        // 单日模式
        cacheKey = `report_custom_single_${customDate.value}`
        params.start_date = customDate.value
        params.end_date = customDate.value
      } else if (customDateMode.value === 'range' && dateRange.value && dateRange.value.length === 2) {
        // 范围模式
        cacheKey = `report_custom_range_${dateRange.value[0]}_${dateRange.value[1]}`
        params.start_date = dateRange.value[0]
        params.end_date = dateRange.value[1]
      } else {
        // 没有选日期时不做任何操作（用户正在选日期）
        return
      }
    }
    
    const cachedData = reportCache.value.get(cacheKey)
    
    // 检查缓存是否有效
    if (cachedData && (Date.now() - cachedData.timestamp) < CACHE_DURATION) {
      studyReportData.value = cachedData.data
      if (cachedData.data.ai_analysis) {
        aiAnalysis.value = cachedData.data.ai_analysis
      }
      return
    }
    
    reportLoading.value = true
    studyReportData.value = null
    aiAnalysis.value = ''
    aiAnalysisHtml.value = ''
    
    try {
      // 构建额外参数对象（只包含需要传给后端的字段）
      const extraParams = {}
      if (period === 'custom' && params.start_date) {
        extraParams.start_date = params.start_date
        extraParams.end_date = params.end_date
      }
      console.log('[DEBUG loadStudyReport] period:', period, 'extraParams:', extraParams, 'activeReportTab:', activeReportTab.value)
      const res = await getStudyReport(period, Object.keys(extraParams).length > 0 ? extraParams : null)
      console.log('[DEBUG loadStudyReport] response status:', res)
      if (res?.data) {
        studyReportData.value = res.data
        if (res.data.ai_analysis) {
          aiAnalysis.value = res.data.ai_analysis
        }
        // 缓存数据
        reportCache.value.set(cacheKey, {
          data: res.data,
          timestamp: Date.now()
        })
      } else {
        throw new Error('获取报告数据失败：无数据返回')
      }
    } catch (e) {
      console.error('加载学习报告失败:', e)
      // 打印详细错误信息
      if (e.response?.data?.detail) {
        console.error('[DEBUG] 后端返回详情:', e.response.data.detail)
      }
      if (retries > 0) {
        // 重试机制
        await new Promise(resolve => setTimeout(resolve, 1000))
        return loadStudyReport(period, retries - 1)
      }
      const detail = e.response?.data?.detail || e.message
      ElMessage.error(`加载${getPeriodText(period)}失败: ${detail}`)
    } finally {
      reportLoading.value = false
    }
  }
  
  // 切换到自定义时间范围
  function switchToCustomRange() {
    activeReportTab.value = 'custom'
  }
  
  // 应用自定义时间范围（支持单日或日期范围）
  function applyDateRange() {
    if (customDateMode.value === 'single') {
      if (!customDate.value) {
        ElMessage.warning('请选择日期')
        return
      }
    } else {
      if (dateRange.value.length !== 2) {
        ElMessage.warning('请选择完整的时间范围')
        return
      }
    }
    loadStudyReport('custom')
  }
  
  // 取消自定义时间范围
  function cancelCustomRange() {
    activeReportTab.value = 'day'
  }
  
  // 获取学习趋势数据
  async function loadTrendData(period = activeReportTab.value) {
    trendLoading.value = true
    try {
      // 模拟趋势数据（实际项目中应该调用后端API）
      const mockTrendData = generateMockTrendData(period)
      trendData.value = mockTrendData
      generateTrendChartOption(mockTrendData)
    } catch (e) {
      console.error('加载趋势数据失败:', e)
      ElMessage.error('加载趋势数据失败，请稍后重试')
    } finally {
      trendLoading.value = false
    }
  }
  
  // 生成模拟趋势数据
  function generateMockTrendData(period) {
    const data = {
      labels: [],
      wrongQuestions: [],
      feynmanNotes: [],
      reviewTime: []
    }
    
    const now = new Date()
    let days = 7
    
    if (period === 'day') {
      days = 1
    } else if (period === 'week') {
      days = 7
    } else if (period === 'month') {
      days = 30
    }
    
    for (let i = days - 1; i >= 0; i--) {
      const date = new Date(now)
      date.setDate(date.getDate() - i)
      data.labels.push(`${date.getMonth() + 1}/${date.getDate()}`)
      
      // 生成随机数据
      data.wrongQuestions.push(Math.floor(Math.random() * 10) + 1)
      data.feynmanNotes.push(Math.floor(Math.random() * 5) + 1)
      data.reviewTime.push(Math.floor(Math.random() * 60) + 30)
    }
    
    return data
  }
  
  // 生成趋势图表配置
  function generateTrendChartOption(data) {
    // 创建新的图表配置对象，避免循环引用
    const newOption = {
      title: {
        text: '学习趋势分析',
        left: 'center'
      },
      tooltip: {
        trigger: 'axis'
      },
      legend: {
        data: ['错题数', '费曼笔记', '复习时长(分钟)'],
        bottom: 0
      },
      grid: {
        left: '3%',
        right: '4%',
        bottom: '15%',
        containLabel: true
      },
      xAxis: {
        type: 'category',
        boundaryGap: false,
        data: [...data.labels] // 深拷贝数组
      },
      yAxis: [
        {
          type: 'value',
          name: '数量',
          position: 'left'
        },
        {
          type: 'value',
          name: '时长(分钟)',
          position: 'right'
        }
      ],
      series: [
        {
          name: '错题数',
          type: 'line',
          data: [...data.wrongQuestions], // 深拷贝数组
          smooth: true,
          itemStyle: {
            color: '#f56c6c'
          }
        },
        {
          name: '费曼笔记',
          type: 'line',
          data: [...data.feynmanNotes], // 深拷贝数组
          smooth: true,
          itemStyle: {
            color: '#67c23a'
          }
        },
        {
          name: '复习时长(分钟)',
          type: 'line',
          yAxisIndex: 1,
          data: [...data.reviewTime], // 深拷贝数组
          smooth: true,
          itemStyle: {
            color: '#409eff'
          }
        }
      ]
    }
    
    // 确保设置为新对象，避免响应式对象的循环引用
    trendChartOption.value = newOption
  }
  
  // AI分析学习报告
  async function analyzeWithAI() {
    if (!studyReportData.value?.stats || aiAnalyzing.value) return
    
    aiAnalyzing.value = true
    aiAnalysisProgress.value = 0
    
    const progressInterval = setInterval(() => {
      if (aiAnalysisProgress.value < 90) {
        aiAnalysisProgress.value += Math.random() * 10
        if (aiAnalysisProgress.value > 90) {
          aiAnalysisProgress.value = 90
        }
      }
    }, 1000)
    
    try {
      // 对月报数据进行优化处理，避免数据量过大
      let analysisData = {
        period: activeReportTab.value,
        stats: studyReportData.value.stats,
        knowledge_points: studyReportData.value.knowledge_points || []
      }
      
      // 如果是月报且知识点数量过多，只取前50个最重要的知识点
      if (activeReportTab.value === 'month' && analysisData.knowledge_points.length > 50) {
        // 按错题数排序，取前50个
        analysisData.knowledge_points = analysisData.knowledge_points
          .sort((a, b) => (b.wrong_count || 0) - (a.wrong_count || 0))
          .slice(0, 50)
      }
      
      const res = await analyzeStudyReport(analysisData)
      
      // 增强的结果处理逻辑
      if (res) {
        // 检查后端返回的success标记
        const backendSuccess = res.data?.success !== false && res.code !== 500
        
        if (res.ai_analysis_html && backendSuccess) {
          // 使用HTML格式的分析结果
          aiAnalysisHtml.value = res.ai_analysis_html
          aiAnalysis.value = res.data?.analysis || ''
          // 更新缓存
          const cacheKey = `report_${activeReportTab.value}`
          const cachedData = reportCache.value.get(cacheKey)
          if (cachedData) {
            cachedData.data.ai_analysis = res.ai_analysis_html
            cachedData.timestamp = Date.now()
          }
          ElMessage.success('AI分析成功完成')
        } else if (res.ai_analysis_html && !backendSuccess) {
          // 后端返回success=False，显示错误HTML
          aiAnalysisHtml.value = res.ai_analysis_html
          aiAnalysis.value = res.data?.analysis || ''
          ElMessage.warning(res.data?.analysis || 'AI分析结果格式异常，请重新尝试')
        } else if (res.data?.ai_analysis) {
          // 兼容旧格式
          aiAnalysis.value = res.data.ai_analysis
          ElMessage.success('AI分析成功完成')
        } else if (res.analysis) {
          // 兼容其他格式
          aiAnalysis.value = res.analysis
          ElMessage.success('AI分析成功完成')
        } else {
          // 处理异常情况
          console.warn('AI分析结果格式异常:', res)
          aiAnalysisHtml.value = `
            <div class="ai-error">
              <h4>⚠️ 分析结果格式异常</h4>
              <p>系统已尝试处理，但分析结果可能不完整</p>
              <p>请尝试重新分析，或联系管理员</p>
            </div>
          `
          ElMessage.warning('AI分析结果格式异常，但系统已尝试处理')
        }
      } else {
        // 无返回结果
        console.error('AI分析无返回结果')
        aiAnalysisHtml.value = `
          <div class="ai-error">
            <h4>❌ 分析失败</h4>
            <p>AI分析未返回结果，请稍后重试</p>
          </div>
        `
        ElMessage.error('AI分析未返回结果，请稍后重试')
      }
    } catch (e) {
      console.error('AI分析失败:', e)
      // 更详细的错误提示
      let errorMessage = 'AI分析失败，请稍后重试'
      if (e.message.includes('timeout')) {
        errorMessage = 'AI分析超时，可能是网络问题或AI服务负载较高，请稍后重试'
      } else if (e.message.includes('API')) {
        errorMessage = 'AI API配置错误，请检查个人中心的AI设置'
      } else if (e.message.includes('无结果返回')) {
        errorMessage = 'AI分析未返回结果，请稍后重试'
      }
      
      // 生成详细的错误提示HTML
      aiAnalysisHtml.value = `
        <div class="ai-error">
          <h4>❌ AI分析失败</h4>
          <p>${errorMessage}</p>
          <p>错误详情: ${e.message}</p>
          <p>建议：</p>
          <ul>
            <li>检查网络连接</li>
            <li>稍后重新尝试分析</li>
            <li>如果问题持续，请联系管理员</li>
          </ul>
        </div>
      `
      
      // 针对月报分析失败的特殊处理
      if (activeReportTab.value === 'month') {
        ElMessage.error(`月报AI分析失败: ${errorMessage}`)
      } else {
        ElMessage.error(`AI分析失败: ${errorMessage}`)
      }
    } finally {
      clearInterval(progressInterval)
      aiAnalysisProgress.value = 100
      setTimeout(() => {
        aiAnalysisProgress.value = 0
        aiAnalyzing.value = false
      }, 500)
    }
  }
  
  // 下载报告
  async function downloadReportPdf(format = 'txt') {
    if (!studyReportData.value || downloadingPdf.value) return
    
    downloadingPdf.value = true
    try {
      const aiResult = await getAiAnalysisFull({
        period: activeReportTab.value,
        stats: studyReportData.value.stats || {},
        knowledge_points: studyReportData.value.knowledge_points || []
      })
      
      const aiData = aiResult?.data || {}
      const data = studyReportData.value
      const periodText = getPeriodText(data.period || activeReportTab.value)
      const now = new Date().toLocaleString('zh-CN')
      
      if (format === 'pdf') {
        // PDF导出
        await exportAsPdf(data, aiData, periodText, now)
      } else {
        // 文本导出（原有功能）
        let content = `╔══════════════════════════════════════════════════════╗\n`
        content += `║              AI学习报告分析                    ║\n`
        content += `╚══════════════════════════════════════════════════════╝\n\n`
        content += `📅 报告类型: ${periodText}\n`
        content += `📆 生成时间: ${now}\n`
        content += `📊 日期范围: ${data.date_range || '未知'}\n\n`
        
        content += `══════════════════════════════════════════════════════════\n`
        content += `【学习统计】\n`
        content += `══════════════════════════════════════════════════════════\n`
        content += `  • 错题数: ${data.stats?.wrong_questions_count || 0} 题\n`
        content += `  • 重做数: ${data.stats?.redo_count || 0} 次\n`
        content += `  • 费曼笔记: ${data.stats?.feynman_count || 0} 篇\n`
        content += `  • AI评判: ${data.stats?.ai_judgment_count || 0} 次\n`
        content += `  • 掌握数: ${data.stats?.mastered_count || 0} 题\n`
        content += `  • 复习时长: ${data.stats?.total_review_time || 0} 分钟\n\n`
        
        if (aiData.efficiency_score !== undefined) {
          content += `══════════════════════════════════════════════════════════\n`
          content += `【学习效率评分】\n`
          content += `══════════════════════════════════════════════════════════\n`
          const score = aiData.efficiency_score
          const scorePercent = Math.round(score * 100)
          const scoreText = score >= 0.9 ? '优秀' : score >= 0.7 ? '良好' : score >= 0.5 ? '中等' : '待提升'
          content += `  ⭐ 效率评分: ${scorePercent}/100 (${scoreText})\n\n`
        }
        
        if (aiData.analysis) {
          content += `══════════════════════════════════════════════════════════\n`
          content += `【综合学习分析】\n`
          content += `══════════════════════════════════════════════════════════\n`
          content += aiData.analysis + '\n\n'
        }
        
        if (aiData.problems?.length) {
          content += `══════════════════════════════════════════════════════════\n`
          content += `【存在的问题】\n`
          content += `══════════════════════════════════════════════════════════\n`
          aiData.problems.forEach((p, idx) => {
            content += `  ${idx + 1}. ${p}\n`
          })
          content += '\n'
        }
        
        if (aiData.solutions?.length) {
          content += `══════════════════════════════════════════════════════════\n`
          content += `【解决方案】\n`
          content += `══════════════════════════════════════════════════════════\n`
          aiData.solutions.forEach((s, idx) => {
            content += `  ${idx + 1}. ${s}\n`
          })
          content += '\n'
        }
        
        if (aiData.recommendations?.length) {
          content += `══════════════════════════════════════════════════════════\n`
          content += `【学习建议】\n`
          content += `══════════════════════════════════════════════════════════\n`
          aiData.recommendations.forEach((r, idx) => {
            content += `  ${idx + 1}. ${r}\n`
          })
          content += '\n'
        }
        
        const studyPlan = aiData.study_plan
        if (studyPlan && (studyPlan.daily || studyPlan.weekly || studyPlan.monthly)) {
          content += `══════════════════════════════════════════════════════════\n`
          content += `【学习规划】\n`
          content += `══════════════════════════════════════════════════════════\n`
          if (studyPlan.daily) {
            content += `\n  📅 每日计划:\n`
            content += `     ${studyPlan.daily}\n`
          }
          if (studyPlan.weekly) {
            content += `\n  📆 每周计划:\n`
            content += `     ${studyPlan.weekly}\n`
          }
          if (studyPlan.monthly) {
            content += `\n  📆📆 每月目标:\n`
            content += `     ${studyPlan.monthly}\n`
          }
          content += '\n'
        }
        
        if (aiData.encouragement) {
          content += `══════════════════════════════════════════════════════════\n`
          content += `【鼓励话语】\n`
          content += `══════════════════════════════════════════════════════════\n`
          content += `  💪 ${aiData.encouragement}\n\n`
        }
        
        if (data.knowledge_points?.length) {
          content += `══════════════════════════════════════════════════════════\n`
          content += `【知识点掌握情况】\n`
          content += `══════════════════════════════════════════════════════════\n`
          data.knowledge_points.slice(0, 10).forEach((kp, idx) => {
            const status = kp.mastered ? '✅ 已掌握' : '📝 学习中'
            content += `  ${idx + 1}. ${kp.title} (${kp.subject_name || '未分类'})\n`
            content += `     错题: ${kp.wrong_count} | 重做: ${kp.redo_count}次 | ${status}\n`
          })
          if (data.knowledge_points.length > 10) {
            content += `\n  ... 还有 ${data.knowledge_points.length - 10} 个知识点\n`
          }
          content += '\n'
        }
        
        content += `══════════════════════════════════════════════════════════\n`
        content += `  小紫希自习平台 - 让学习更高效\n`
        content += `══════════════════════════════════════════════════════════\n`
        
        const blob = new Blob([content], { type: 'text/plain;charset=utf-8' })
        const url = URL.createObjectURL(blob)
        const link = document.createElement('a')
        link.href = url
        link.download = `AI学习报告分析_${periodText}_${new Date().toISOString().slice(0, 10)}.txt`
        document.body.appendChild(link)
        link.click()
        document.body.removeChild(link)
        URL.revokeObjectURL(url)
      }
      
      ElMessage.success('报告下载成功')
    } catch (e) {
      console.error('下载报告失败:', e)
      ElMessage.error(`下载失败: ${e.message || '未知错误'}`)
    } finally {
      downloadingPdf.value = false
    }
  }
  
  // 导出为PDF
  async function exportAsPdf(data, aiData, periodText, now) {
    // 创建临时DOM元素用于生成PDF
    const reportElement = document.createElement('div')
    reportElement.style.width = '800px'
    reportElement.style.padding = '40px'
    reportElement.style.background = '#fff'
    reportElement.style.fontFamily = 'Arial, sans-serif'
    
    // 构建HTML内容
    let htmlContent = `
      <div style="text-align: center; margin-bottom: 40px;">
        <h1 style="color: #333; margin-bottom: 10px;">AI学习报告分析</h1>
        <p style="color: #666;">${periodText}</p>
        <p style="color: #999; font-size: 14px;">生成时间: ${now}</p>
        <p style="color: #999; font-size: 14px;">日期范围: ${data.date_range || '未知'}</p>
      </div>
      
      <div style="margin-bottom: 30px;">
        <h2 style="color: #333; border-bottom: 2px solid #409eff; padding-bottom: 10px; margin-bottom: 20px;">学习统计</h2>
        <table style="width: 100%; border-collapse: collapse;">
          <tr>
            <td style="padding: 10px; border: 1px solid #ddd;">错题数</td>
            <td style="padding: 10px; border: 1px solid #ddd;">${data.stats?.wrong_questions_count || 0} 题</td>
            <td style="padding: 10px; border: 1px solid #ddd;">重做数</td>
            <td style="padding: 10px; border: 1px solid #ddd;">${data.stats?.redo_count || 0} 次</td>
          </tr>
          <tr>
            <td style="padding: 10px; border: 1px solid #ddd;">费曼笔记</td>
            <td style="padding: 10px; border: 1px solid #ddd;">${data.stats?.feynman_count || 0} 篇</td>
            <td style="padding: 10px; border: 1px solid #ddd;">AI评判</td>
            <td style="padding: 10px; border: 1px solid #ddd;">${data.stats?.ai_judgment_count || 0} 次</td>
          </tr>
          <tr>
            <td style="padding: 10px; border: 1px solid #ddd;">掌握数</td>
            <td style="padding: 10px; border: 1px solid #ddd;">${data.stats?.mastered_count || 0} 题</td>
            <td style="padding: 10px; border: 1px solid #ddd;">复习时长</td>
            <td style="padding: 10px; border: 1px solid #ddd;">${data.stats?.total_review_time || 0} 分钟</td>
          </tr>
        </table>
      </div>
    `
    
    if (aiData.efficiency_score !== undefined) {
      const score = aiData.efficiency_score
      const scorePercent = Math.round(score * 100)
      const scoreText = score >= 0.9 ? '优秀' : score >= 0.7 ? '良好' : score >= 0.5 ? '中等' : '待提升'
      htmlContent += `
        <div style="margin-bottom: 30px;">
          <h2 style="color: #333; border-bottom: 2px solid #409eff; padding-bottom: 10px; margin-bottom: 20px;">学习效率评分</h2>
          <p style="font-size: 18px; font-weight: bold; color: #409eff;">⭐ 效率评分: ${scorePercent}/100 (${scoreText})</p>
        </div>
      `
    }
    
    if (aiData.analysis) {
      htmlContent += `
        <div style="margin-bottom: 30px;">
          <h2 style="color: #333; border-bottom: 2px solid #409eff; padding-bottom: 10px; margin-bottom: 20px;">综合学习分析</h2>
          <p style="line-height: 1.6;">${aiData.analysis}</p>
        </div>
      `
    }
    
    if (aiData.problems?.length) {
      htmlContent += `
        <div style="margin-bottom: 30px;">
          <h2 style="color: #333; border-bottom: 2px solid #409eff; padding-bottom: 10px; margin-bottom: 20px;">存在的问题</h2>
          <ul style="line-height: 1.6;">
            ${aiData.problems.map((p, idx) => `<li>${idx + 1}. ${p}</li>`).join('')}
          </ul>
        </div>
      `
    }
    
    if (aiData.solutions?.length) {
      htmlContent += `
        <div style="margin-bottom: 30px;">
          <h2 style="color: #333; border-bottom: 2px solid #409eff; padding-bottom: 10px; margin-bottom: 20px;">解决方案</h2>
          <ul style="line-height: 1.6;">
            ${aiData.solutions.map((s, idx) => `<li>${idx + 1}. ${s}</li>`).join('')}
          </ul>
        </div>
      `
    }
    
    if (aiData.recommendations?.length) {
      htmlContent += `
        <div style="margin-bottom: 30px;">
          <h2 style="color: #333; border-bottom: 2px solid #409eff; padding-bottom: 10px; margin-bottom: 20px;">学习建议</h2>
          <ul style="line-height: 1.6;">
            ${aiData.recommendations.map((r, idx) => `<li>${idx + 1}. ${r}</li>`).join('')}
          </ul>
        </div>
      `
    }
    
    const studyPlan = aiData.study_plan
    if (studyPlan && (studyPlan.daily || studyPlan.weekly || studyPlan.monthly)) {
      htmlContent += `
        <div style="margin-bottom: 30px;">
          <h2 style="color: #333; border-bottom: 2px solid #409eff; padding-bottom: 10px; margin-bottom: 20px;">学习规划</h2>
          ${studyPlan.daily ? `<p><strong>📅 每日计划:</strong> ${studyPlan.daily}</p>` : ''}
          ${studyPlan.weekly ? `<p><strong>📆 每周计划:</strong> ${studyPlan.weekly}</p>` : ''}
          ${studyPlan.monthly ? `<p><strong>📆📆 每月目标:</strong> ${studyPlan.monthly}</p>` : ''}
        </div>
      `
    }
    
    if (aiData.encouragement) {
      htmlContent += `
        <div style="margin-bottom: 30px;">
          <h2 style="color: #333; border-bottom: 2px solid #409eff; padding-bottom: 10px; margin-bottom: 20px;">鼓励话语</h2>
          <p style="font-size: 16px; color: #67c23a;">💪 ${aiData.encouragement}</p>
        </div>
      `
    }
    
    if (data.knowledge_points?.length) {
      htmlContent += `
        <div style="margin-bottom: 30px;">
          <h2 style="color: #333; border-bottom: 2px solid #409eff; padding-bottom: 10px; margin-bottom: 20px;">知识点掌握情况</h2>
          <table style="width: 100%; border-collapse: collapse;">
            <tr style="background-color: #f5f7fa;">
              <th style="padding: 10px; border: 1px solid #ddd; text-align: left;">序号</th>
              <th style="padding: 10px; border: 1px solid #ddd; text-align: left;">知识点</th>
              <th style="padding: 10px; border: 1px solid #ddd; text-align: left;">学科</th>
              <th style="padding: 10px; border: 1px solid #ddd; text-align: left;">错题数</th>
              <th style="padding: 10px; border: 1px solid #ddd; text-align: left;">重做数</th>
              <th style="padding: 10px; border: 1px solid #ddd; text-align: left;">状态</th>
            </tr>
            ${data.knowledge_points.slice(0, 10).map((kp, idx) => {
              const status = kp.mastered ? '已掌握' : '学习中'
              return `
                <tr>
                  <td style="padding: 10px; border: 1px solid #ddd;">${idx + 1}</td>
                  <td style="padding: 10px; border: 1px solid #ddd;">${kp.title}</td>
                  <td style="padding: 10px; border: 1px solid #ddd;">${kp.subject_name || '未分类'}</td>
                  <td style="padding: 10px; border: 1px solid #ddd;">${kp.wrong_count}</td>
                  <td style="padding: 10px; border: 1px solid #ddd;">${kp.redo_count}</td>
                  <td style="padding: 10px; border: 1px solid #ddd;">${status}</td>
                </tr>
              `
            }).join('')}
          </table>
          ${data.knowledge_points.length > 10 ? `<p style="margin-top: 10px; color: #999;">... 还有 ${data.knowledge_points.length - 10} 个知识点</p>` : ''}
        </div>
      `
    }
    
    htmlContent += `
      <div style="text-align: center; margin-top: 50px; padding-top: 20px; border-top: 1px solid #ddd; color: #999;">
        <p>小紫希自习平台 - 让学习更高效</p>
      </div>
    `
    
    reportElement.innerHTML = htmlContent
    document.body.appendChild(reportElement)
    
    // 使用html2canvas将HTML转换为图片
    const canvas = await html2canvas(reportElement, {
      scale: 2, // 提高清晰度
      useCORS: true,
      logging: false
    })
    
    // 移除临时元素
    document.body.removeChild(reportElement)
    
    // 创建PDF
    const pdf = new jsPDF({
      orientation: 'portrait',
      unit: 'mm',
      format: 'a4'
    })
    
    const imgData = canvas.toDataURL('image/png')
    const imgWidth = 210
    const imgHeight = (canvas.height * imgWidth) / canvas.width
    
    pdf.addImage(imgData, 'PNG', 0, 0, imgWidth, imgHeight)
    pdf.save(`AI学习报告分析_${periodText}_${new Date().toISOString().slice(0, 10)}.pdf`)
  }
  
  // 获取周期文本
  function getPeriodText(period) {
    const periodMap = { day: '日报', week: '周报', month: '月报', custom: '自定义报告' }
    return periodMap[period] || '报告'
  }
  
  // 监听Tab切换
  watch(activeReportTab, (newPeriod) => {
    // custom 模式需要用户手动选日期后点击"应用"，不由 watch 自动触发
    if (newPeriod === 'custom') return
    loadStudyReport(newPeriod)
    loadTrendData(newPeriod)
  })
  
  // 初始化
  function init() {
    loadSubjects()
    loadStudyReport()
    loadTrendData()
  }
  
  return {
    // 状态
    activeReportTab,
    reportLoading,
    studyReportData,
    aiAnalysis,
    aiAnalysisHtml,
    aiAnalyzing,
    aiAnalysisProgress,
    downloadingPdf,
    selectedSubjectId,
    subjectList,
    filteredKnowledgePoints,
    showCustomDateRange,
    customDateMode,
    customDate,
    dateRange,
    trendLoading,
    trendData,
    trendChartOption,
    
    // 方法
    onSubjectChange,
    loadSubjects,
    loadStudyReport,
    analyzeWithAI,
    downloadReportPdf,
    switchToCustomRange,
    applyDateRange,
    cancelCustomRange,
    loadTrendData,
    init
  }
}
