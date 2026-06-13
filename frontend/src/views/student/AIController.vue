<template>
  <div class="ai-assistant-page">
    <div class="page-header">
      <h1>🤖 AI智能助手</h1>
      <p class="subtitle">基于您的学习数据，智能分析薄弱知识点，制定个性化学习计划</p>
    </div>

    <div class="assistant-container">
      <!-- 左侧菜单 -->
      <div class="menu-panel">
        <div
          v-for="item in menuItems"
          :key="item.key"
          class="menu-item"
          :class="{ active: activeMenu === item.key }"
          @click="switchMenu(item.key)"
        >
          <div class="menu-icon">{{ item.icon }}</div>
          <div class="menu-text">
            <div class="menu-title">{{ item.title }}</div>
            <div class="menu-desc">{{ item.desc }}</div>
          </div>
        </div>
      </div>

      <!-- 右侧主区域 -->
      <div class="content-panel">
        <!-- 薄弱点分析 -->
        <div v-if="activeMenu === 'weak'" class="content-section">
          <div class="section-header">
            <h2>📊 薄弱点分析</h2>
            <el-button type="primary" @click="loadWeakPoints" :loading="loading">
              {{ weakPoints.length ? '重新分析' : '开始分析' }}
            </el-button>
          </div>

          <!-- 加载状态 -->
          <div v-if="loading && activeMenu === 'weak'" class="loading-state">
            <el-icon class="is-loading" size="32"><Loading /></el-icon>
            <span>AI正在分析您的学习数据...</span>
          </div>

          <!-- 结果展示 -->
          <div v-else-if="weakPoints.length > 0" class="weak-points-grid">
            <div
              v-for="(wp, index) in weakPoints"
              :key="wp.id || index"
              class="weak-point-card"
            >
              <div class="wp-rank" :style="{ background: getRankColor(index) }">
                {{ index + 1 }}
              </div>
              <div class="wp-content">
                <div class="wp-title">{{ wp.title || wp.name || '未知知识点' }}</div>
                <div class="wp-meta">
                  <span class="wp-subject">{{ wp.subject_name || '未分类' }}</span>
                  <span class="wp-count">错题 {{ wp.wrong_count || 0 }} 道</span>
                </div>
                <div class="wp-progress">
                  <div class="progress-label">
                    <span>掌握度</span>
                    <span>{{ Math.round((1 - (wp.wrong_count || 0) / 10) * 100) || 0 }}%</span>
                  </div>
                  <el-progress
                    :percentage="Math.max(0, Math.min(100, Math.round((1 - (wp.wrong_count || 0) / 10) * 100)))"
                    :color="getProgressColor((1 - (wp.wrong_count || 0) / 10) * 100)"
                    :show-text="false"
                  />
                </div>
              </div>
              <el-button type="primary" size="small" @click="goToPractice(wp.id)">
                去练习
              </el-button>
            </div>
          </div>

          <!-- 空状态 -->
          <div v-else class="empty-state">
            <el-empty description="暂无薄弱点数据，请先完成一些练习">
              <el-button type="primary" @click="$router.push('/student/practice')">
                去练习
              </el-button>
            </el-empty>
          </div>
        </div>

        <!-- 智能推荐 -->
        <div v-if="activeMenu === 'recommend'" class="content-section">
          <div class="section-header">
            <h2>💡 智能推荐</h2>
            <el-button type="primary" @click="loadRecommend" :loading="loading">
              {{ recommendList.length ? '换一批' : '获取推荐' }}
            </el-button>
          </div>

          <!-- 加载状态 -->
          <div v-if="loading && activeMenu === 'recommend'" class="loading-state">
            <el-icon class="is-loading" size="32"><Loading /></el-icon>
            <span>AI正在为您推荐...</span>
          </div>

          <!-- 推荐结果 -->
          <div v-else-if="recommendList.length > 0" class="recommend-list">
            <div
              v-for="(item, index) in recommendList"
              :key="index"
              class="recommend-card"
            >
              <div class="recommend-header">
                <span class="recommend-type">{{ item.type || '练习' }}</span>
                <span class="recommend-difficulty" v-if="item.difficulty">
                  {{ getDifficultyText(item.difficulty) }}
                </span>
              </div>
              <div class="recommend-title">{{ item.title || item.name || '推荐练习' }}</div>
              <div class="recommend-desc">{{ item.description || item.reason || '根据您的学习情况推荐' }}</div>
              <div class="recommend-footer">
                <span class="recommend-subject" v-if="item.subject_name">{{ item.subject_name }}</span>
                <span class="recommend-count" v-if="item.question_count">
                  {{ item.question_count }}道题
                </span>
                <el-button type="primary" size="small" @click="startPractice(item)">
                  开始练习
                </el-button>
              </div>
            </div>
          </div>

          <!-- 空状态 -->
          <div v-else class="empty-state">
            <el-empty description="暂无推荐内容">
              <el-button type="primary" @click="loadRecommend">
                获取推荐
              </el-button>
            </el-empty>
          </div>
        </div>

        <!-- 学习计划 -->
        <div v-if="activeMenu === 'plan'" class="content-section">
          <div class="section-header">
            <h2>📅 学习计划</h2>
            <el-button type="primary" @click="loadPlan" :loading="loading">
              {{ learningPlan.length ? '重新生成' : '生成计划' }}
            </el-button>
          </div>

          <!-- 加载状态 -->
          <div v-if="loading && activeMenu === 'plan'" class="loading-state">
            <el-icon class="is-loading" size="32"><Loading /></el-icon>
            <span>AI正在为您制定学习计划...</span>
          </div>

          <!-- 7天日历视图 -->
          <div v-else-if="learningPlan.length > 0" class="plan-calendar">
            <div class="calendar-header">
              <div class="calendar-weekday" v-for="(day, i) in weekDays" :key="i">
                {{ day }}
              </div>
            </div>
            <div class="calendar-grid">
              <div
                v-for="(day, index) in learningPlan"
                :key="index"
                class="calendar-day"
              >
                <div class="day-header">
                  <span class="day-number">{{ index + 1 }}</span>
                  <span class="day-status" v-if="day.completed">✓</span>
                </div>
                <div class="day-content">
                  <div class="day-title">{{ day.title || day.task || '学习任务' }}</div>
                  <div class="day-subject" v-if="day.subject">{{ day.subject }}</div>
                  <div class="day-duration" v-if="day.duration">
                    {{ day.duration }}分钟
                  </div>
                </div>
              </div>
            </div>
          </div>

          <!-- 计划详情卡片 -->
          <div v-else-if="planDetail" class="plan-detail">
            <el-card v-for="(item, index) in planDetail" :key="index" class="plan-item-card">
              <template #header>
                <div class="plan-item-header">
                  <span class="plan-day">第{{ index + 1 }}天</span>
                  <el-tag :type="getTagType(item.priority)" size="small">
                    {{ item.priority || '常规' }}
                  </el-tag>
                </div>
              </template>
              <div class="plan-item-content">
                <div class="plan-item-title">{{ item.title }}</div>
                <div class="plan-item-desc">{{ item.description || item.content || '' }}</div>
              </div>
            </el-card>
          </div>

          <!-- 空状态 -->
          <div v-else class="empty-state">
            <el-empty description="暂无学习计划">
              <el-button type="primary" @click="loadPlan">
                生成学习计划
              </el-button>
            </el-empty>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useUserStore } from '@/stores/user'
import { aiAnalyzeWeakPoints, aiRecommendExercises, aiCreateLearningPlan } from '@/api'
import { ElMessage } from 'element-plus'
import { Loading } from '@element-plus/icons-vue'

const router = useRouter()
const userStore = useUserStore()

// 菜单配置
const menuItems = [
  { key: 'weak', icon: '📊', title: '薄弱点分析', desc: '分析您的错题，找出薄弱环节' },
  { key: 'recommend', icon: '💡', title: '智能推荐', desc: '推荐最适合您的练习内容' },
  { key: 'plan', icon: '📅', title: '学习计划', desc: '制定个性化7天学习计划' }
]

const weekDays = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']

// 状态
const activeMenu = ref('weak')
const loading = ref(false)
const weakPoints = ref([])
const recommendList = ref([])
const learningPlan = ref([])
const planDetail = ref(null)

// 获取用户ID
const userId = computed(() => userStore.userInfo?.id)

// 切换菜单
function switchMenu(key) {
  activeMenu.value = key
  // 切换时加载对应数据
  if (key === 'weak' && weakPoints.value.length === 0) {
    loadWeakPoints()
  } else if (key === 'recommend' && recommendList.value.length === 0) {
    loadRecommend()
  } else if (key === 'plan' && learningPlan.value.length === 0 && !planDetail.value) {
    loadPlan()
  }
}

// 加载薄弱点分析
async function loadWeakPoints() {
  if (!userId.value) {
    ElMessage.warning('请先登录')
    return
  }
  loading.value = true
  try {
    const res = await aiAnalyzeWeakPoints(userId.value)
    // 兼容多种返回格式
    if (res?.data?.weak_points) {
      weakPoints.value = res.data.weak_points
    } else if (res?.weak_points) {
      weakPoints.value = res.weak_points
    } else if (Array.isArray(res?.data)) {
      weakPoints.value = res.data
    } else if (Array.isArray(res)) {
      weakPoints.value = res
    } else {
      weakPoints.value = []
    }
  } catch (e) {
    console.error('加载薄弱点失败:', e)
    ElMessage.error('分析失败，请稍后重试')
    weakPoints.value = []
  } finally {
    loading.value = false
  }
}

// 加载智能推荐
async function loadRecommend() {
  if (!userId.value) {
    ElMessage.warning('请先登录')
    return
  }
  loading.value = true
  try {
    const res = await aiRecommendExercises(userId.value)
    // 兼容多种返回格式
    if (res?.data?.recommendations) {
      recommendList.value = res.data.recommendations
    } else if (res?.recommendations) {
      recommendList.value = res.recommendations
    } else if (Array.isArray(res?.data)) {
      recommendList.value = res.data
    } else if (Array.isArray(res)) {
      recommendList.value = res
    } else {
      recommendList.value = []
    }
  } catch (e) {
    console.error('加载推荐失败:', e)
    ElMessage.error('获取推荐失败，请稍后重试')
    recommendList.value = []
  } finally {
    loading.value = false
  }
}

// 加载学习计划
async function loadPlan() {
  if (!userId.value) {
    ElMessage.warning('请先登录')
    return
  }
  loading.value = true
  try {
    const res = await aiCreateLearningPlan(userId.value)
    // 兼容多种返回格式
    if (res?.data?.plan) {
      learningPlan.value = res.data.plan
      planDetail.value = res.data.detail
    } else if (res?.plan) {
      learningPlan.value = res.plan
      planDetail.value = res.detail
    } else if (res?.data) {
      // 尝试将data作为计划数组
      if (Array.isArray(res.data)) {
        learningPlan.value = res.data
      } else {
        learningPlan.value = []
        planDetail.value = res.data
      }
    } else if (Array.isArray(res)) {
      learningPlan.value = res
    } else {
      learningPlan.value = []
      planDetail.value = null
    }
  } catch (e) {
    console.error('加载学习计划失败:', e)
    ElMessage.error('生成计划失败，请稍后重试')
    learningPlan.value = []
    planDetail.value = null
  } finally {
    loading.value = false
  }
}

// 跳转到练习
function goToPractice(kpId) {
  router.push(`/student/practice?kp=${kpId}`)
}

// 开始练习
function startPractice(item) {
  if (item.knowledge_point_id) {
    router.push(`/student/practice?kp=${item.knowledge_point_id}`)
  } else {
    router.push('/student/practice')
  }
}

// 获取排名颜色
function getRankColor(index) {
  const colors = [
    'linear-gradient(135deg, #f56c6c 0%, #e64a4a 100%)',
    'linear-gradient(135deg, #e6a23c 0%, #d38a00 100%)',
    'linear-gradient(135deg, #409eff 0%, #3078d6 100%)',
    'linear-gradient(135deg, #67c23a 0%, #4da32b 100%)',
    'linear-gradient(135deg, #909399 0%, #737780 100%)'
  ]
  return colors[index % colors.length]
}

// 获取进度条颜色
function getProgressColor(percentage) {
  if (percentage >= 70) return '#67c23a'
  if (percentage >= 40) return '#e6a23c'
  return '#f56c6c'
}

// 获取难度文本
function getDifficultyText(difficulty) {
  const map = { easy: '简单', medium: '中等', hard: '困难' }
  return map[difficulty] || difficulty
}

// 获取标签类型
function getTagType(priority) {
  const map = { high: 'danger', medium: 'warning', low: 'success' }
  return map[priority] || 'info'
}

onMounted(() => {
  // 初始加载薄弱点分析
  loadWeakPoints()
})
</script>

<style scoped>
.ai-assistant-page {
  padding: 24px;
  max-width: 1400px;
  margin: 0 auto;
  min-height: calc(100vh - 48px);
}

.page-header {
  margin-bottom: 24px;
}

.page-header h1 {
  font-size: 24px;
  font-weight: 600;
  margin: 0 0 8px;
  color: var(--text-primary, #303133);
}

.subtitle {
  color: var(--text-secondary, #909399);
  margin: 0;
}

.assistant-container {
  display: flex;
  gap: 24px;
  min-height: 600px;
}

/* 左侧菜单 */
.menu-panel {
  width: 260px;
  flex-shrink: 0;
  background: var(--bg-card, #fff);
  border-radius: 16px;
  padding: 16px;
  border: 1px solid var(--border-color, #ebeef5);
  height: fit-content;
}

.menu-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 16px;
  border-radius: 12px;
  cursor: pointer;
  transition: all 0.3s ease;
  margin-bottom: 8px;
}

.menu-item:last-child {
  margin-bottom: 0;
}

.menu-item:hover {
  background: var(--bg-light, #f5f7fa);
}

.menu-item.active {
  background: linear-gradient(135deg, #667eea15 0%, #764ba215 100%);
  border: 1px solid #667eea30;
}

.menu-icon {
  font-size: 28px;
  width: 44px;
  height: 44px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--bg-light, #f5f7fa);
  border-radius: 12px;
}

.menu-item.active .menu-icon {
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  font-size: 24px;
}

.menu-text {
  flex: 1;
}

.menu-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary, #303133);
  margin-bottom: 4px;
}

.menu-desc {
  font-size: 12px;
  color: var(--text-secondary, #909399);
}

/* 右侧内容区 */
.content-panel {
  flex: 1;
  background: var(--bg-card, #fff);
  border-radius: 16px;
  padding: 24px;
  border: 1px solid var(--border-color, #ebeef5);
}

.content-section {
  height: 100%;
}

.section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 24px;
}

.section-header h2 {
  font-size: 20px;
  font-weight: 600;
  margin: 0;
  color: var(--text-primary, #303133);
}

/* 加载状态 */
.loading-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 60px 20px;
  color: var(--text-secondary, #909399);
  gap: 16px;
}

/* 空状态 */
.empty-state {
  padding: 40px 20px;
}

/* 薄弱点卡片 */
.weak-points-grid {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.weak-point-card {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 16px;
  background: var(--bg-light, #f5f7fa);
  border-radius: 12px;
  transition: all 0.3s ease;
}

.weak-point-card:hover {
  transform: translateX(4px);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08);
}

.wp-rank {
  width: 40px;
  height: 40px;
  color: #fff;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
  font-size: 16px;
  flex-shrink: 0;
}

.wp-content {
  flex: 1;
  min-width: 0;
}

.wp-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary, #303133);
  margin-bottom: 8px;
}

.wp-meta {
  display: flex;
  gap: 12px;
  font-size: 12px;
  color: var(--text-secondary, #909399);
  margin-bottom: 8px;
}

.wp-subject {
  background: var(--bg-tag, #f0f9eb);
  color: var(--color-success, #67c23a);
  padding: 2px 8px;
  border-radius: 4px;
}

.wp-progress {
  max-width: 300px;
}

.progress-label {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
  color: var(--text-secondary, #909399);
  margin-bottom: 4px;
}

/* 推荐卡片 */
.recommend-list {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 16px;
}

.recommend-card {
  background: var(--bg-light, #f5f7fa);
  border-radius: 12px;
  padding: 16px;
  transition: all 0.3s ease;
}

.recommend-card:hover {
  transform: translateY(-4px);
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.12);
}

.recommend-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.recommend-type {
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: #fff;
  padding: 4px 12px;
  border-radius: 12px;
  font-size: 12px;
  font-weight: 500;
}

.recommend-difficulty {
  font-size: 12px;
  color: var(--text-secondary, #909399);
}

.recommend-title {
  font-size: 16px;
  font-weight: 600;
  color: var(--text-primary, #303133);
  margin-bottom: 8px;
}

.recommend-desc {
  font-size: 13px;
  color: var(--text-secondary, #909399);
  margin-bottom: 12px;
  line-height: 1.5;
}

.recommend-footer {
  display: flex;
  align-items: center;
  gap: 12px;
}

.recommend-subject {
  font-size: 12px;
  color: var(--color-success, #67c23a);
  background: var(--bg-tag, #f0f9eb);
  padding: 2px 8px;
  border-radius: 4px;
}

.recommend-count {
  font-size: 12px;
  color: var(--text-secondary, #909399);
  flex: 1;
}

/* 学习计划日历 */
.plan-calendar {
  margin-bottom: 24px;
}

.calendar-header {
  display: grid;
  grid-template-columns: repeat(7, 1fr);
  gap: 8px;
  margin-bottom: 8px;
}

.calendar-weekday {
  text-align: center;
  font-size: 13px;
  font-weight: 600;
  color: var(--text-secondary, #909399);
  padding: 8px;
}

.calendar-grid {
  display: grid;
  grid-template-columns: repeat(7, 1fr);
  gap: 8px;
}

.calendar-day {
  background: var(--bg-light, #f5f7fa);
  border-radius: 12px;
  padding: 12px;
  min-height: 120px;
  transition: all 0.3s ease;
}

.calendar-day:hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08);
}

.day-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}

.day-number {
  width: 28px;
  height: 28px;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: #fff;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 600;
  font-size: 14px;
}

.day-status {
  color: var(--color-success, #67c23a);
  font-weight: 700;
}

.day-content {
  font-size: 12px;
}

.day-title {
  color: var(--text-primary, #303133);
  font-weight: 500;
  margin-bottom: 4px;
  overflow: hidden;
  text-overflow: ellipsis;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}

.day-subject {
  color: var(--text-secondary, #909399);
  margin-bottom: 4px;
}

.day-duration {
  color: var(--color-primary, #409eff);
}

/* 计划详情卡片 */
.plan-detail {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 16px;
}

.plan-item-card {
  margin-bottom: 0;
}

.plan-item-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.plan-day {
  font-weight: 600;
  color: var(--text-primary, #303133);
}

.plan-item-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary, #303133);
  margin-bottom: 8px;
}

.plan-item-desc {
  font-size: 13px;
  color: var(--text-secondary, #909399);
  line-height: 1.5;
}

/* 暗色模式 */
html.dark .menu-item:hover,
html.dark .weak-point-card:hover,
html.dark .recommend-card:hover,
html.dark .calendar-day:hover {
  background: #252525;
}

html.dark .menu-item.active {
  background: linear-gradient(135deg, #667eea10 0%, #764ba210 100%);
}

html.dark .menu-icon {
  background: #252525;
}

html.dark .wp-subject,
html.dark .recommend-subject {
  background: #2d4a2d;
}

/* 响应式 */
@media (max-width: 1024px) {
  .assistant-container {
    flex-direction: column;
  }

  .menu-panel {
    width: 100%;
    display: flex;
    gap: 8px;
    overflow-x: auto;
    padding: 12px;
  }

  .menu-item {
    flex-shrink: 0;
    margin-bottom: 0;
    padding: 12px;
  }

  .menu-text {
    display: none;
  }

  .calendar-grid {
    grid-template-columns: repeat(4, 1fr);
  }

  .calendar-header {
    grid-template-columns: repeat(4, 1fr);
  }
}

@media (max-width: 600px) {
  .ai-assistant-page {
    padding: 16px;
  }

  .content-panel {
    padding: 16px;
  }

  .recommend-list {
    grid-template-columns: 1fr;
  }

  .plan-detail {
    grid-template-columns: 1fr;
  }

  .calendar-grid {
    grid-template-columns: repeat(2, 1fr);
  }

  .calendar-header {
    grid-template-columns: repeat(2, 1fr);
  }
}
</style>
