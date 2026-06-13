﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿<template>
  <div class="dashboard">
    <el-skeleton :loading="loading" animated>
      <template #template>
        <div style="padding: 20px;">
          <el-skeleton-item variant="text" style="width: 30%; height: 32px;" />
          <el-row :gutter="16" style="margin-top: 20px;">
            <el-col :span="6" v-for="i in 4" :key="i">
              <el-card style="margin-bottom: 16px;"><el-skeleton-item variant="rect" style="height: 80px;" /></el-card>
            </el-col>
          </el-row>
        </div>
      </template>
      <template #default>
        <!-- 第一段：顶部导航 + 核心数据 -->
        <div class="dash-header">
          <div class="header-top">
            <div class="greeting"><span class="greeting-icon">🌅</span><span class="greeting-text">{{ greetingText }}，</span><span class="greeting-name">{{ userName }}</span></div>
            <div class="date-info"><span class="date-icon">📅</span><span>{{ todayStr }} · {{ weekdayStr }}</span></div>
          </div>
          <div class="stats-row">
            <div class="stat-card-compact" v-for="item in stats" :key="item.label" @click="item.onClick">
              <div class="stat-icon-small" :style="{ background: item.bg }"><el-icon size="18" :color="item.color"><component :is="item.icon" /></el-icon></div>
              <div class="stat-content">
                <span class="stat-value-small">{{ item.value }}</span>
                <span class="stat-label-small">{{ item.label }}</span>
                <span v-if="item.trend" class="stat-trend" :class="item.trend > 0 ? 'up' : 'down'">{{ item.trend > 0 ? '↑' : '↓' }} {{ Math.abs(item.trend) }}</span>
              </div>
            </div>
          </div>
        </div>

        <!-- 第二段：复习任务 + 快捷入口 -->
        <el-row :gutter="16" class="main-content-row">
          <el-col :span="14">
            <el-card class="review-card" shadow="hover">
              <template #header>
                <div class="card-header-compact">
                  <div class="header-left"><span class="header-icon">🧠</span><span class="header-title">今日复习</span><el-tag v-if="reviewOverview.is_weekend" type="warning" size="small" effect="dark">🔥 周末翻倍</el-tag></div>
                  <div class="header-right" style="display:flex;align-items:center;gap:8px;">
                    <el-tooltip content="复习设置" placement="top"><el-button :icon="Setting" circle size="small" @click="showReviewSettings" /></el-tooltip>
                    <span class="progress-text" v-if="reviewOverview.total > 0">{{ Math.min(reviewOverview.completed, reviewOverview.total) }}/{{ reviewOverview.total }}</span>
                    <span class="progress-text" v-else-if="reviewSubjects.length > 0">{{ reviewSubjects.length }} 个学科</span>
                  </div>
                </div>
              </template>
              <div class="review-progress-bar" v-if="reviewOverview.total > 0">
                <el-progress :percentage="reviewPercentage" :stroke-width="10" :color="reviewPercentage === 100 ? '#67c23a' : '#409eff'" :show-text="false" />
                <div class="progress-info"><span>{{ reviewPercentage }}% 完成</span><span v-if="reviewOverview.streak > 0" class="streak">🔥 连续{{ reviewOverview.streak }}天</span></div>
              </div>
              <div v-else class="no-review">
                <div class="no-review-icon">📚</div>
                <p>今日暂无复习任务</p>
                <p class="no-review-hint">新错题会自动加入复习队列</p>
              </div>
              <!-- 科目折叠面板 -->
              <el-collapse v-model="activeSubjects" v-if="reviewSubjects.length > 0" class="subject-collapse">
                <el-collapse-item v-for="subject in reviewSubjects" :key="subject.subject_id" :name="subject.subject_id">
                  <template #title>
                    <div class="collapse-title">
                      <div class="collapse-left">
                        <span class="subject-name">{{ subjectIcons[subject.subject_name] || '📚' }} {{ subject.subject_name }}</span>
                        <span class="subject-queue">{{ subject.completed || 0 }}/{{ subject.total || reviewOverview.total }}</span>
                      </div>
                      <div class="collapse-right">
                        <el-tag v-if="subject.new_count > 0" type="danger" size="small" effect="plain">🆕 {{ subject.new_count }}</el-tag>
                        <el-button type="primary" size="small" @click.stop="startSubjectReview(subject)">开始</el-button>
                      </div>
                    </div>
                  </template>
                  <div class="subject-items">
                    <div class="review-item" v-for="item in subject.items.filter(i => !i.is_completed)" :key="item.review_id">
                      <div class="item-header">
                        <span class="item-badge new" v-if="item.is_new">新增</span>
                        <span class="item-badge round" v-else>第{{ item.review_count + 1 }}轮</span>
                        <span class="item-status" v-if="item.is_completed">✓ 已完成</span>
                      </div>
                      <div class="item-question"><MarkdownKatex :content="item.question || '（图片题）'" /></div>
                      <div class="item-sm2" v-if="item.current_interval">
                        <span class="sm2-tag" :class="'sm2-' + (item.current_interval <= 3 ? 'soon' : item.current_interval <= 14 ? 'mid' : 'far')">
                          间隔{{ item.current_interval }}天
                        </span>
                        <span class="sm2-ef" v-if="item.easiness_factor">记忆强度{{ Math.round((item.easiness_factor - 1.3) / 1.2 * 100) }}%</span>
                        <span class="sm2-cc" v-if="item.consecutive_correct > 0">连续✓{{ item.consecutive_correct }}</span>
                      </div>
                      <div class="item-actions" v-if="!item.is_completed">
                        <div class="quality-buttons">
                          <el-button size="small" :type="q === 0 ? 'danger' : 'default'" @click="handleCompleteReview(item.wrong_question_id, q)" v-for="q in [0,1,2,3,4]" :key="q" :title="qualityLabels[q]">{{ qualityIcons[q] }}</el-button>
                        </div>
                        <el-button size="small" @click="goToWrongQuestion(item)">去复习</el-button>
                      </div>
                    </div>
                  </div>
                </el-collapse-item>
              </el-collapse>
            </el-card>
          </el-col>
          <el-col :span="10">
             <el-card class="quick-actions-card" shadow="hover">
              <template #header><div class="card-header-compact"><span class="header-icon">🎯</span><span class="header-title">快捷入口</span></div></template>
              <div class="quick-actions">
                <div class="action-item" @click="addWrongDialogVisible = true">
                  <div class="action-icon" style="background: #fef0f0;">📝</div>
                  <div class="action-info"><h4>添加错题</h4><p>快速录入今日错题</p></div>
                </div>
                <div class="action-item" @click="router.push('/student/english-player')">
                  <div class="action-icon" style="background: #f0f9eb;">🎧</div>
                  <div class="action-info"><h4>英语播放器</h4><p>一句一停，点击查词</p></div>
                </div>
                <div class="action-item" @click="router.push('/student/wrong-questions')">
                  <div class="action-icon" style="background: #ecf5ff;">📊</div>
                  <div class="action-info"><h4>学习报告</h4><p>查看详细统计数据</p></div>
                </div>
              </div>
            </el-card>
          </el-col>
        </el-row>

        <!-- 第三段：数据详情（默认折叠） -->
        <div class="data-section">
          <div class="section-toggle" @click="showDataSection = !showDataSection">
            <span>📊 数据详情</span>
            <el-icon><ArrowDown v-if="!showDataSection" /><ArrowUp v-else /></el-icon>
          </div>
          <el-collapse-transition>
            <div v-show="showDataSection" class="data-content">
              <el-row :gutter="16" class="chart-row">
                <el-col :span="14"><el-card shadow="hover"><template #header><div class="card-header-compact"><span>📉 艾宾浩斯遗忘曲线</span></div></template><div ref="forgettingChartRef" class="chart-container"></div></el-card></el-col>
                <el-col :span="10"><el-card shadow="hover"><template #header><div class="card-header-compact"><span>📅 近期复习计划</span></div></template><div ref="scheduleChartRef" class="chart-container"></div></el-card></el-col>
              </el-row>
              <el-card class="ai-report-card" shadow="hover">
                <template #header>
                  <div class="card-header-compact">
                    <span>🤖 AI学习分析</span>
                    <div class="ai-header-actions">
                      <el-radio-group v-model="activeReportTab" size="small">
                        <el-radio-button value="day">日报</el-radio-button>
                        <el-radio-button value="week">周报</el-radio-button>
                        <el-radio-button value="month">月报</el-radio-button>
                      </el-radio-group>
                    </div>
                  </div>
                </template>
                <div v-loading="reportLoading" class="ai-report-body">
                  <div v-if="studyReportData?.stats" class="report-stats">
                    <div class="report-stat-item" v-for="(val, key) in reportStatItems" :key="key">
                      <span class="rs-value">{{ studyReportData.stats[key] || 0 }}</span>
                      <span class="rs-label">{{ val }}</span>
                    </div>
                  </div>
                  <div v-if="trendChartOption" class="trend-chart-wrapper"><div ref="trendChartRef" class="chart-container"></div></div>
                  <div v-if="aiAnalysisHtml" class="ai-result" v-html="aiAnalysisHtml"></div>
                  <div class="ai-action-bar">
                    <el-button type="primary" :loading="aiAnalyzing" @click="analyzeWithAI" :disabled="!studyReportData?.stats || reportLoading">{{ aiAnalyzing ? 'AI分析中...' : '🤖 AI智能分析' }}</el-button>
                    <el-button v-if="aiAnalysisHtml" @click="downloadReportPdf('txt')" size="small">📥 导出报告</el-button>
                  </div>
                </div>
              </el-card>
            </div>
          </el-collapse-transition>
        </div>
      </template>
    </el-skeleton>

    <!-- 复习设置对话框 -->
    <el-dialog v-model="settingsVisible" title="复习设置" width="420px" :close-on-click-modal="false">
      <div class="settings-form">
        <div class="settings-tip">
          <el-icon color="#e6a23c" size="16"><WarnTriangleFilled /></el-icon>
          <span>设置每科每日复习错题数上限，修改后可重新生成今日复习</span>
        </div>
        <el-form label-width="120px" label-position="left">
          <el-form-item label="每科每日上限">
            <el-input-number v-model="settingsDailyLimit" :min="1" :max="50" :step="1" />
            <span class="settings-hint">{{ settingsDailyLimit === 0 ? '默认（工作日10/周末15）' : `每科每天最多${settingsDailyLimit}题` }}</span>
          </el-form-item>
        </el-form>
        <div class="settings-current" v-if="currentDailyLimit > 0">
          <span>当前设置：每科每天 {{ currentDailyLimit }} 题</span>
        </div>
      </div>
      <template #footer>
        <el-button @click="settingsVisible = false">取消</el-button>
        <el-button type="primary" :loading="settingsSaving" @click="saveReviewSettings">保存设置</el-button>
        <el-button type="warning" :loading="regenerating" @click="regenerateReview">保存并重新生成今日复习</el-button>
      </template>
    </el-dialog>

    <!-- 今日复习弹窗 -->
    <TodayReviewDialog
      v-model="reviewDialogVisible"
      :subjectId="reviewDialogSubject.id"
      :subjectName="reviewDialogSubject.name"
      :reviewItems="reviewDialogItems"
      @refresh="loadReviewData"
    />

    <!-- 单题复习弹窗 -->
    <WrongQuestionDrawer
      v-model="singleReviewVisible"
      :item="singleReviewQuestion"
      :aiResult="singleReviewAiResult"
      @submitRedo="handleSingleSubmitRedo"
      @goToKnowledge="(kpId) => router.push({ path: '/student/knowledge', query: { kp: kpId } })"
    />

    <!-- 添加错题弹窗 -->
    <FullAddWrongQuestionDialog
      v-model="addWrongDialogVisible"
      @success="loadReviewData"
    />

  </div>
</template>

<script setup>
import { ref, computed, onMounted, nextTick, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useUserStore } from '@/stores/user'
import { ArrowDown, ArrowUp, Setting, WarnTriangleFilled } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { getStudyStats, getReviewSchedules } from '@/api/index'
import { generateTodayReview, getReviewOverview, getTodayReviews, completeReview, failReview, submitRedo, getReviewSettings, updateReviewSettings, regenerateTodayReview } from '@/api/index'
import MarkdownKatex from '@/components/MarkdownKatex.vue'
import * as echarts from 'echarts'
import { useStudyReport } from '@/composables/useStudyReport'
import TodayReviewDialog from '@/components/student/TodayReviewDialog.vue'
import WrongQuestionDrawer from '@/components/student/WrongQuestionDrawer.vue'
import FullAddWrongQuestionDialog from '@/components/student/FullAddWrongQuestionDialog.vue'

const router = useRouter()
const userStore = useUserStore()

const { activeReportTab, reportLoading, studyReportData, aiAnalysisHtml, aiAnalyzing, trendChartOption, analyzeWithAI, downloadReportPdf } = useStudyReport()

const loading = ref(true)
const statsData = ref({})
const forgettingChartRef = ref(null)
const scheduleChartRef = ref(null)
const trendChartRef = ref(null)
const showDataSection = ref(false)
const activeSubjects = ref([])

const reviewOverview = ref({ total: 0, completed: 0, by_subject: [], is_weekend: false, streak: 0 })
const reviewSubjects = ref([])
const reviewLoading = ref(false)

const subjectIcons = { '数学': '📐', '英语': '📝', '物理': '⚛️', '化学': '⚗️', '生物': '🧬', '历史': '📜', '地理': '🌍', '政治': '🏛️' }

// 复习设置相关
const settingsVisible = ref(false)
const settingsDailyLimit = ref(10)
const currentDailyLimit = ref(0)
const settingsSaving = ref(false)
const regenerating = ref(false)

// 复习弹窗相关
const reviewDialogVisible = ref(false)
const reviewDialogSubject = ref({ id: null, name: '' })
const reviewDialogItems = ref([])

// 单题复习弹窗相关
const singleReviewVisible = ref(false)
const singleReviewQuestion = ref(null)
const singleReviewAiResult = ref(null)

// 添加错题弹窗相关
const addWrongDialogVisible = ref(false)



async function showReviewSettings() {
  try {
    const res = await getReviewSettings()
    if (res?.data) {
      currentDailyLimit.value = res.data.daily_limit || 0
      settingsDailyLimit.value = res.data.daily_limit || 10
    }
  } catch (e) { console.warn('获取设置失败:', e) }
  settingsVisible.value = true
}

async function saveReviewSettings() {
  settingsSaving.value = true
  try {
    const res = await updateReviewSettings(settingsDailyLimit.value)
    if (res?.code === 200) {
      currentDailyLimit.value = settingsDailyLimit.value
      ElMessage.success('设置已保存，正在重新生成今日复习...')
      // 保存后自动重新生成复习计划（这会清除旧队列并生成新的）
      const regenRes = await regenerateTodayReview()
      if (regenRes?.code === 200) {
        ElMessage.success(`已重新生成今日复习，新增 ${regenRes.data?.generated || 0} 题（清除 ${regenRes.data?.cleared || 0} 条）`)
      }
      // 重新加载复习数据（不用再调用generateTodayReview，因为regenerateTodayReview已经处理过了）
      const overview = await getReviewOverview()
      if (overview?.data) {
        reviewOverview.value = overview.data
      }
      const list = await getTodayReviews()
      if (list?.data?.subjects) reviewSubjects.value = list.data.subjects
      settingsVisible.value = false
    } else {
      ElMessage.error(res?.message || '保存失败')
    }
  } catch (e) { ElMessage.error('保存失败') }
  finally { settingsSaving.value = false }
}

async function regenerateReview() {
  regenerating.value = true
  try {
    // 先保存设置
    const saveRes = await updateReviewSettings(settingsDailyLimit.value)
    if (saveRes?.code === 200) {
      currentDailyLimit.value = settingsDailyLimit.value
    }
    // 重新生成复习队列
    const regenRes = await regenerateTodayReview()
    if (regenRes?.code === 200) {
      ElMessage.success(`已重新生成今日复习，新增 ${regenRes.data?.generated || 0} 题（清除 ${regenRes.data?.cleared || 0} 条）`)
    }
    // 重新加载复习数据
    const overview = await getReviewOverview()
    if (overview?.data) {
      reviewOverview.value = overview.data
    }
    const list = await getTodayReviews()
    if (list?.data?.subjects) reviewSubjects.value = list.data.subjects
    settingsVisible.value = false
  } catch (e) { ElMessage.error('操作失败') }
  finally { regenerating.value = false }
}

const reviewPercentage = computed(() => {
  const total = reviewOverview.value.total || 0
  const completed = Math.min(reviewOverview.value.completed || 0, total)
  return total === 0 ? 0 : Math.round((completed / total) * 100)
})

const userName = computed(() => userStore.userInfo?.real_name || userStore.userInfo?.name || userStore.userInfo?.username || '同学')
const todayStr = computed(() => { const d = new Date(); return `${d.getFullYear()}年${d.getMonth()+1}月${d.getDate()}日` })
const weekdays = ['周日', '周一', '周二', '周三', '周四', '周五', '周六']
const weekdayStr = computed(() => weekdays[new Date().getDay()])
const greetingText = computed(() => { const h = new Date().getHours(); return h < 6 ? '夜深了' : h < 12 ? '早上好' : h < 14 ? '中午好' : h < 18 ? '下午好' : '晚上好' })

const stats = computed(() => [
  { label: '知识点', value: statsData.value.total_knowledge || 0, icon: 'Collection', bg: '#e8f5e9', color: '#67c23a', trend: statsData.value.knowledge_trend, onClick: () => router.push('/student/knowledge') },
  { label: '费曼笔记', value: statsData.value.total_feynman || 0, icon: 'EditPen', bg: '#e3f2fd', color: '#409eff', trend: statsData.value.feynman_trend, onClick: () => router.push('/student/feynman') },
  { label: '累计复习', value: statsData.value.total_reviews || 0, icon: 'AlarmClock', bg: '#fff8e1', color: '#e6a23c', trend: statsData.value.reviews_trend, onClick: () => {} },
  { label: '错题数量', value: statsData.value.total_wrong || 0, icon: 'WarnTriangleFilled', bg: '#ffeef0', color: '#f56c6c', trend: statsData.value.wrong_trend, onClick: () => router.push('/student/wrong-questions') },
])

const reportStatItems = { wrong_questions_count: '错题数', redo_count: '重做数', feynman_count: '费曼笔记', mastered_count: '已掌握', total_review_time: '复习(分钟)' }

watch(trendChartOption, (opt) => { if (opt && trendChartRef.value) { nextTick(() => { const c = echarts.init(trendChartRef.value); c.setOption(opt); window.addEventListener('resize', () => c.resize()) }) } })

const chartsInited = ref(false)
const schedulesData = ref([])

watch(showDataSection, (visible) => {
  if (visible && !chartsInited.value) {
    nextTick(() => { setTimeout(() => { initForgettingCurve(); initScheduleChart(schedulesData.value); chartsInited.value = true }, 300) })
  }
})

onMounted(async () => {
  try {
    await loadStats()
    await loadReviewData()
  } catch (e) { console.error('加载失败:', e) }
  finally { loading.value = false }
})

async function loadStats() {
  const [statsRes, schedulesRes] = await Promise.allSettled([getStudyStats(userStore.userInfo?.id), getReviewSchedules()])
  if (statsRes.status === 'fulfilled') statsData.value = statsRes.value || {}
  if (schedulesRes.status === 'fulfilled') schedulesData.value = schedulesRes.value || []
}

async function loadReviewData() {
  reviewLoading.value = true
  try {
    await generateTodayReview()
    const overview = await getReviewOverview()
    if (overview?.data) {
      reviewOverview.value = overview.data
    }
    const list = await getTodayReviews()
    if (list?.data?.subjects) reviewSubjects.value = list.data.subjects
  } catch (e) { console.warn('加载复习数据失败:', e) }
  finally { reviewLoading.value = false }
}

function startSubjectReview(subject) {
  if (!subject.items || subject.items.length === 0) {
    ElMessage.warning('该科目今日没有需要复习的错题')
    return
  }
  const uncompleted = subject.items.filter(i => !i.is_completed)
  if (uncompleted.length === 0) {
    ElMessage.success('该科目今日复习已全部完成！')
    return
  }
  reviewDialogSubject.value = { id: subject.subject_id, name: subject.subject_name }
  reviewDialogItems.value = uncompleted
  reviewDialogVisible.value = true
}

const qualityLabels = { 0: '完全忘了', 1: '有印象但错了', 2: '想了一会儿才对', 3: '比较轻松', 4: '秒答' }
const qualityIcons = { 0: '😵', 1: '🤔', 2: '😐', 3: '😊', 4: '🤩' }

async function handleCompleteReview(id, quality = 3) {
  try {
    const res = await completeReview(id, quality)
    if (res?.code === 200) {
      const msg = res.data?.is_mastered
        ? `已掌握！连续${res.data.consecutive_correct}次答对`
        : `复习完成，${res.data.next_review || ''}`
      ElMessage.success(msg)
      await Promise.all([loadReviewData(), loadStats()])
    }
  } catch (e) { ElMessage.error('操作失败') }
}

async function handleFailReview(id) {
  try { const res = await failReview(id); if (res?.code === 200) { ElMessage.warning('已回退，明天继续加油！'); await Promise.all([loadReviewData(), loadStats()]) } }
  catch (e) { ElMessage.error('操作失败') }
}

async function goToWrongQuestion(item) {
  singleReviewQuestion.value = {
    id: item.wrong_question_id,
    question: item.question || '',
    image_url: item.image_url || '',
    my_answer: item.my_answer || '',
    correct_answer: item.correct_answer || '',
    analysis: item.analysis || '',
    subject_name: item.subject_name || '',
    subject_id: item.subject_id
  }
  singleReviewAiResult.value = null
  singleReviewVisible.value = true
}

async function handleSingleSubmitRedo(payload) {
  if (payload.type === 'appeal-updated') {
    if (payload.judgment) {
      singleReviewAiResult.value = { ...singleReviewAiResult.value, ...payload.judgment }
      ElMessage.success('AI已根据你的申辩更新了评判结果！')
    }
    return
  }
  try {
    const res = await submitRedo(payload.wrong_question_id, {
      redo_answer: payload.redo_answer,
      redo_answer_image_url: payload.redo_answer_image_url || '',
      explanation: payload.redo_explanation
    })
    if (res?.ai_analysis) {
      singleReviewAiResult.value = res.ai_analysis
    }
    await completeReview(payload.wrong_question_id)
    ElMessage.success('复习完成！')
    singleReviewVisible.value = false
    await Promise.all([loadReviewData(), loadStats()])
  } catch (e) {
    ElMessage.error('提交失败: ' + (e.response?.data?.detail || e.message))
  }
}

function initForgettingCurve() {
  if (!forgettingChartRef.value) return
  const chart = echarts.init(forgettingChartRef.value)
  chart.setOption({
    tooltip: { trigger: 'axis' },
    grid: { top: 20, right: 20, bottom: 40, left: 50 },
    xAxis: { type: 'category', data: ['刚学', '1h', '8h', '1天', '2天', '3天', '7天', '14天', '30天'] },
    yAxis: { type: 'value', name: '记忆保持率(%)', min: 0, max: 100 },
    series: [
      { name: '不复习', type: 'line', data: [100, 44, 36, 33, 28, 25, 20, 15, 10], smooth: true, lineStyle: { color: '#f56c6c' } },
      { name: '按遗忘曲线复习', type: 'line', data: [100, 70, 65, 60, 55, 50, 45, 40, 35], smooth: true, lineStyle: { color: '#67c23a', type: 'dashed' } }
    ],
    legend: { data: ['不复习', '按遗忘曲线复习'], bottom: 0 }
  })
  window.addEventListener('resize', () => chart.resize())
}

function initScheduleChart(schedules) {
  if (!scheduleChartRef.value) return
  const chart = echarts.init(scheduleChartRef.value)
  const dateMap = {}; const today = new Date()
  for (let i = 0; i < 7; i++) { const d = new Date(today); d.setDate(d.getDate() + i); dateMap[d.toISOString().split('T')[0]] = 0 }
  if (Array.isArray(schedules)) { for (const s of schedules) { const d = s.next_review_date?.split('T')[0]; if (d in dateMap) dateMap[d]++ } }
  const labels = Object.keys(dateMap).map(d => { const dt = new Date(d); return `${dt.getMonth()+1}/${dt.getDate()}` })
  chart.setOption({
    tooltip: { trigger: 'axis' },
    grid: { top: 20, right: 20, bottom: 40, left: 40 },
    xAxis: { type: 'category', data: labels },
    yAxis: { type: 'value', name: '知识点数', minInterval: 1 },
    series: [{ type: 'bar', data: Object.values(dateMap), itemStyle: { color: (p) => p.dataIndex === 0 ? '#f56c6c' : '#67c23a', borderRadius: [4, 4, 0, 0] }, label: { show: true, position: 'top', formatter: v => v.value > 0 ? v.value : '' } }]
  })
  window.addEventListener('resize', () => chart.resize())
}
</script>

<style scoped>
.dashboard { padding: 16px 24px 40px; max-width: 1200px; margin: 0 auto; background: #f5f7fa; min-height: 100vh; }
.dash-header { background: #fff; border-radius: 12px; padding: 20px 24px; margin-bottom: 16px; box-shadow: 0 2px 12px rgba(0,0,0,0.06); }
.header-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px; }
.greeting { display: flex; align-items: center; gap: 4px; white-space: nowrap; flex-shrink: 0; }
.greeting-icon { font-size: 20px; }
.greeting-text { font-size: 18px; font-weight: 600; color: #303133; }
.greeting-name { font-size: 18px; font-weight: 700; color: #1a3a5c; }
.date-info { display: flex; align-items: center; gap: 6px; color: #909399; font-size: 14px; }
.stats-row { display: flex; gap: 10px; }
.stats-row .stat-card-compact { flex: 1; min-width: 0; display: flex; align-items: center; gap: 10px; padding: 12px 14px; background: #f5f7fa; border-radius: 10px; cursor: pointer; transition: all 0.2s; }
.stat-card-compact:hover { background: #ecf5ff; transform: translateY(-2px); }
.stat-icon-small { width: 40px; height: 40px; border-radius: 10px; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
.stat-content { display: flex; flex-direction: column; }
.stat-value-small { font-size: 22px; font-weight: 700; color: #303133; line-height: 1; }
.stat-label-small { font-size: 12px; color: #909399; margin-top: 4px; }
.stat-trend { font-size: 11px; margin-top: 2px; }
.stat-trend.up { color: #67c23a; }
.stat-trend.down { color: #f56c6c; }
.main-content-row { margin-bottom: 16px; }
.review-card { min-height: 400px; }
.card-header-compact { display: flex; justify-content: space-between; align-items: center; }
.header-left { display: flex; align-items: center; gap: 8px; }
.header-icon { font-size: 18px; }
.header-title { font-size: 16px; font-weight: 600; color: #303133; }
.progress-text { font-size: 14px; color: #409eff; font-weight: 500; }
.review-progress-bar { margin-bottom: 16px; }
.progress-info { display: flex; justify-content: space-between; margin-top: 8px; font-size: 13px; color: #909399; }
.streak { color: #e6a23c; }
.no-review { text-align: center; padding: 40px 20px; }
.no-review-icon { font-size: 48px; margin-bottom: 12px; }
.no-review p { margin: 4px 0; color: #303133; font-size: 16px; }
.no-review-hint { color: #909399 !important; font-size: 13px !important; }
.subject-collapse { border: none; }
.subject-collapse :deep(.el-collapse-item__header) { padding: 12px 0; border-bottom: 1px solid #ebeef5; }
.subject-collapse :deep(.el-collapse-item__content) { padding: 12px 0; }
.collapse-title { display: flex; justify-content: space-between; align-items: center; width: 100%; padding-right: 12px; }
.collapse-left { display: flex; align-items: center; gap: 12px; }
.collapse-right { display: flex; align-items: center; gap: 8px; }
.subject-name { font-size: 15px; font-weight: 500; color: #303133; }
.subject-queue { font-size: 14px; color: #606266; background: #f0f9eb; padding: 2px 8px; border-radius: 4px; }
.subject-meta { display: flex; align-items: center; gap: 8px; }
.subject-items { display: flex; flex-direction: column; gap: 10px; }
.review-item { background: #f5f7fa; border-radius: 10px; padding: 12px; border-left: 3px solid #409eff; }
.review-item.completed { border-left-color: #67c23a; opacity: 0.7; }
.item-header { display: flex; align-items: center; gap: 8px; margin-bottom: 8px; }
.item-badge { font-size: 11px; padding: 2px 8px; border-radius: 6px; font-weight: 500; }
.item-badge.new { background: #fef0f0; color: #f56c6c; }
.item-badge.round { background: #ecf5ff; color: #409eff; }
.item-status { font-size: 12px; color: #67c23a; margin-left: auto; }
.item-question { font-size: 13px; line-height: 1.5; color: #303133; max-height: 60px; overflow: hidden; }
.item-actions { display: flex; gap: 8px; margin-top: 10px; align-items: center; flex-wrap: wrap; }
.quality-buttons { display: flex; gap: 4px; }
.quality-buttons .el-button { padding: 4px 8px; font-size: 16px; line-height: 1; }
.item-sm2 { display: flex; gap: 8px; margin-top: 4px; font-size: 11px; align-items: center; }
.sm2-tag { padding: 1px 6px; border-radius: 4px; font-weight: 500; }
.sm2-soon { background: #fef0f0; color: #f56c6c; }
.sm2-mid { background: #fdf6ec; color: #e6a23c; }
.sm2-far { background: #f0f9eb; color: #67c23a; }
.sm2-ef { color: #409eff; }
.sm2-cc { color: #67c23a; }
.quick-actions-card { min-height: 400px; }
.quick-actions { display: flex; flex-direction: column; gap: 12px; }
.action-item { display: flex; align-items: center; gap: 12px; padding: 16px; background: #f5f7fa; border-radius: 10px; cursor: pointer; transition: all 0.2s; }
.action-item:hover { background: #ecf5ff; transform: translateX(4px); }
.action-icon { width: 44px; height: 44px; border-radius: 10px; display: flex; align-items: center; justify-content: center; font-size: 20px; flex-shrink: 0; }
.action-info h4 { font-size: 15px; font-weight: 600; color: #303133; margin: 0 0 4px; }
.action-info p { font-size: 12px; color: #909399; margin: 0; }
.data-section { background: #fff; border-radius: 12px; overflow: hidden; box-shadow: 0 2px 12px rgba(0,0,0,0.06); }
.section-toggle { display: flex; justify-content: space-between; align-items: center; padding: 16px 20px; cursor: pointer; font-size: 15px; font-weight: 500; color: #303133; transition: background 0.2s; }
.section-toggle:hover { background: #f5f7fa; }
.data-content { padding: 0 20px 20px; }
.chart-row { margin-bottom: 16px; }
.chart-container { width: 100%; height: 220px; }
.ai-report-card { margin-bottom: 0; }
.ai-header-actions { display: flex; align-items: center; gap: 8px; }
.report-stats { display: flex; gap: 16px; padding: 16px; background: linear-gradient(135deg, #f0f9eb 0%, #ecf5ff 100%); border-radius: 10px; margin-bottom: 16px; }
.report-stat-item { flex: 1; text-align: center; }
.rs-value { display: block; font-size: 22px; font-weight: 700; color: #303133; }
.rs-label { display: block; font-size: 12px; color: #909399; margin-top: 4px; }
.trend-chart-wrapper { margin-bottom: 16px; }
.ai-result { margin-bottom: 16px; padding: 16px; background: #fafafa; border-radius: 10px; border: 1px solid #ebeef5; font-size: 14px; line-height: 1.8; }
.ai-action-bar { display: flex; align-items: center; gap: 8px; padding-top: 8px; }
.settings-form { padding: 0 8px; }
.settings-tip { display: flex; align-items: center; gap: 6px; margin-bottom: 16px; padding: 10px 12px; background: #fdf6ec; border-radius: 8px; font-size: 13px; color: #e6a23c; }
.settings-hint { margin-left: 8px; font-size: 12px; color: #909399; }
.settings-current { margin-top: 8px; padding: 8px 12px; background: #f0f9eb; border-radius: 8px; font-size: 13px; color: #67c23a; }
@media (max-width: 768px) {
  .dashboard { padding: 12px 16px 24px; }
  .dash-header { padding: 16px; }
  .greeting-text, .greeting-name { font-size: 16px; }
  .stats-row { gap: 6px; }
  .stats-row .stat-card-compact { padding: 10px 6px; gap: 6px; }
  .stat-icon-small { width: 32px; height: 32px; border-radius: 8px; }
  .stat-value-small { font-size: 17px; }
  .stat-label-small { font-size: 10px; }
  .main-content-row .el-col { width: 100%; margin-bottom: 16px; }
  .review-card, .quick-actions-card { min-height: auto; }
}
</style>