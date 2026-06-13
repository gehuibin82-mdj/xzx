<template>
  <el-container class="layout">
    <!-- 移动端顶部栏 -->
    <div class="mobile-header" v-if="isMobile">
      <el-icon size="24" color="white" @click="sidebarVisible = !sidebarVisible">
        <Fold v-if="sidebarVisible" /><Expand v-else />
      </el-icon>
      <span class="mobile-title">小自习室</span>
      <div class="theme-toggle-mobile" @click="toggleTheme">
        {{ isDark ? '☀️' : '🌙' }}
      </div>
    </div>

    <!-- 侧边栏 -->
    <el-aside width="220px" class="sidebar" :class="{ 'sidebar-hidden': isMobile && !sidebarVisible }">
      <div class="sidebar-header">
        <el-icon size="28" color="#67c23a"><Reading /></el-icon>
        <span>小自习室</span>
      </div>
      <div class="user-info">
        <el-avatar :size="48" style="background:#67c23a">{{ (userStore.userInfo?.real_name || userStore.userInfo?.username || '?')[0]?.toUpperCase() }}</el-avatar>
        <div>
          <p class="username">{{ userStore.userInfo?.real_name || userStore.userInfo?.username || '加载中...' }}</p>
          <p class="role-tag">学生</p>
        </div>
      </div>
      <el-menu
        :default-active="activeMenu"
        router
        class="sidebar-menu"
        :background-color="isDark ? '#0f3460' : '#2d5a27'"
        :text-color="isDark ? '#b0d4f1' : '#c8e6c9'"
        active-text-color="#ffffff"
      >
        <!-- 📚 学习 -->
        <div class="menu-group-label">📚 学习</div>
        <el-menu-item index="/student/dashboard">
          <el-icon><DataLine /></el-icon>
          <span>学习总览</span>
        </el-menu-item>
        <el-menu-item index="/student/knowledge">
          <el-icon><Collection /></el-icon>
          <span>学习中心</span>
        </el-menu-item>
        <!-- ✏️ 练习 -->
        <div class="menu-group-label">✏️ 练习</div>
        <el-menu-item index="/student/practice">
          <el-icon><Memo /></el-icon>
          <span>题库练习</span>
        </el-menu-item>
        <el-menu-item index="/student/wrong-questions">
          <el-icon><Document /></el-icon>
          <span>错题本</span>
        </el-menu-item>
        <el-menu-item index="/student/homeworks">
          <el-icon><Timer /></el-icon>
          <span>我的作业</span>
        </el-menu-item>

        <!-- 🎧 英语听说 -->
        <div class="menu-group-label">🎧 英语听说</div>
        <el-menu-item index="/student/english-player">
          <el-icon><VideoPlay /></el-icon>
          <span>英语播放器</span>
        </el-menu-item>
        <el-menu-item index="/student/word-book">
          <el-icon><Notebook /></el-icon>
          <span>📖 生词本</span>
        </el-menu-item>

        <!-- 🤖 AI助手 -->
        <div class="menu-group-label">🤖 AI助手</div>
        <!-- AI智能推荐需配置DeepSeek API，暂时隐藏 -->
        <!-- <el-menu-item index="/student/recommendations">
          <el-icon><ChatDotRound /></el-icon>
          <span>AI智能推荐</span>
        </el-menu-item> -->

        <!-- 🏆 激励 -->
        <div class="menu-group-label">🏆 激励</div>
        <!-- 荣誉殿堂功能待开发，暂时隐藏 -->
        <!-- <el-menu-item index="/student/glory">
          <el-icon><Trophy /></el-icon>
          <span>荣誉殿堂</span>
        </el-menu-item> -->
        <el-menu-item index="/student/profile">
          <el-icon><User /></el-icon>
          <span>个人中心</span>
        </el-menu-item>
      </el-menu>
      <div class="theme-toggle" @click="toggleTheme">
        {{ isDark ? '☀️ 亮色模式' : '🌙 护眼模式' }}
      </div>
      <div class="logout-btn" @click="handleLogout">
        <el-icon><SwitchButton /></el-icon>
        <span>退出登录</span>
      </div>
    </el-aside>

    <!-- 主内容区 -->
    <el-main class="main-content">
      <!-- Sprint 12: 首次登录引导 -->
      <OnboardingWizard @complete="onOnboardingComplete" />
      <router-view v-slot="{ Component }">
        <keep-alive include="EnglishPlayer">
          <component :is="Component" />
        </keep-alive>
      </router-view>
    </el-main>
  </el-container>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useUserStore } from '@/stores/user'
import { getReviewSchedulesToday as getTodayReviews, getUserInfo } from '@/api/index'
import {
  DataLine, Collection, EditPen, AlarmClock, WarnTriangleFilled,
  Calendar, Memo, Trophy, Medal, Checked, User, SwitchButton,
  Reading, Fold, Expand, TrendCharts, Document, Sunny,
  ChatDotRound, Bell, Timer, Headset, VideoCamera, VideoPlay, Notebook

} from '@element-plus/icons-vue'
import OnboardingWizard from '@/components/OnboardingWizard.vue'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()
const reviewCount = ref(0)
let pollTimer = null

// Sprint 12: 引导完成回调
function onOnboardingComplete() {
  // 刷新用户信息
  getUserInfo().then(info => {
    if (info && userStore.userInfo) {
      userStore.userInfo.grade = info.grade
      userStore.userInfo.semester = info.semester
      userStore.userInfo.onboarding_completed = true
    }
  }).catch(() => {})
}

// 护眼模式
const isDark = ref(false)

// 响应式
const isMobile = ref(false)
const sidebarVisible = ref(false)

const activeMenu = computed(() => route.path)

function toggleTheme() {
  isDark.value = !isDark.value
  document.documentElement.classList.toggle('dark', isDark.value)
  localStorage.setItem('theme', isDark.value ? 'dark' : 'light')
}

function checkMobile() {
  isMobile.value = window.innerWidth < 768
  if (!isMobile.value) sidebarVisible.value = false
}

async function refreshReviewCount() {
  try {
    const res = await getTodayReviews(userStore.userInfo?.id)
    reviewCount.value = res?.length || 0
  } catch {
    reviewCount.value = 0
  }
}

onMounted(async () => {
  // 读取保存的主题
  const savedTheme = localStorage.getItem('theme')
  if (savedTheme === 'dark') {
    isDark.value = true
    document.documentElement.classList.add('dark')
  }
  checkMobile()
  window.addEventListener('resize', checkMobile)

  // 兜底：若 store 里没有用户名，从 /users/me 拉取并更新
  if (!userStore.userInfo?.username) {
    try {
      const info = await getUserInfo()
      if (info && info.username) {
        const merged = { ...(userStore.userInfo || {}), ...info }
        userStore.userInfo = merged
        localStorage.setItem('userInfo', JSON.stringify(merged))
      }
    } catch (e) {
      console.warn('获取用户信息失败:', e)
    }
  }

  await refreshReviewCount()
  pollTimer = setInterval(refreshReviewCount, 5 * 60 * 1000)
})

onUnmounted(() => {
  if (pollTimer) clearInterval(pollTimer)
  window.removeEventListener('resize', checkMobile)
})

watch(
  () => route.path,
  (newPath, oldPath) => {
    // 移动端切页面时自动收起侧边栏
    if (isMobile.value) sidebarVisible.value = false
  }
)

function handleLogout() {
  userStore.logout()
  router.push('/login')
}
</script>

<style scoped>
.layout {
  height: 100vh;
}

.sidebar {
  background: linear-gradient(135deg, #2d5a27 0%, #1a472a 100%);
  display: flex;
  flex-direction: column;
  box-shadow: 2px 0 12px rgba(0,0,0,0.2);
  transition: transform 0.3s ease, box-shadow 0.3s ease;
  position: relative;
  overflow: hidden;
}

.sidebar::before {
  content: '';
  position: absolute;
  top: 0;
  right: 0;
  width: 100%;
  height: 100%;
  background: radial-gradient(circle at top right, rgba(103, 194, 58, 0.1) 0%, transparent 70%);
  pointer-events: none;
}

.sidebar-header {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 24px 24px 20px;
  color: white;
  font-size: 20px;
  font-weight: 700;
  border-bottom: 1px solid rgba(255,255,255,0.1);
  position: relative;
  z-index: 1;
  animation: fadeInDown 0.6s ease-out;
}

.sidebar-header .el-icon {
  background: linear-gradient(45deg, #67c23a, #85ce61);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
  font-size: 32px;
  transition: transform 0.3s ease;
}

.sidebar-header:hover .el-icon {
  transform: rotate(10deg) scale(1.1);
}

.user-info {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 20px 24px;
  border-bottom: 1px solid rgba(255,255,255,0.1);
  position: relative;
  z-index: 1;
  animation: fadeInUp 0.6s ease-out 0.2s both;
  background: rgba(255, 255, 255, 0.05);
  margin: 0 12px;
  border-radius: 12px;
  border: none;
  transition: all 0.3s ease;
}

.user-info:hover {
  background: rgba(255, 255, 255, 0.1);
  transform: translateY(-2px);
}

.user-info .el-avatar {
  width: 56px;
  height: 56px;
  font-size: 20px;
  background: linear-gradient(135deg, #67c23a, #409eff);
  box-shadow: 0 4px 12px rgba(103, 194, 58, 0.3);
  transition: all 0.3s ease;
}

.user-info:hover .el-avatar {
  transform: scale(1.1);
  box-shadow: 0 6px 16px rgba(103, 194, 58, 0.4);
}

.username {
  color: white;
  font-weight: 600;
  font-size: 16px;
  margin: 0;
}

.role-tag {
  color: #a5d6a7;
  font-size: 13px;
  margin: 4px 0 0;
  font-weight: 500;
}

.sidebar-menu {
  flex: 1;
  border-right: none;
  padding: 16px 8px;
  overflow-y: auto;
  position: relative;
  z-index: 1;
}

.sidebar-menu::-webkit-scrollbar {
  width: 6px;
}

.sidebar-menu::-webkit-scrollbar-track {
  background: rgba(255, 255, 255, 0.05);
  border-radius: 3px;
}

.sidebar-menu::-webkit-scrollbar-thumb {
  background: rgba(255, 255, 255, 0.2);
  border-radius: 3px;
  transition: background 0.3s ease;
}

.sidebar-menu::-webkit-scrollbar-thumb:hover {
  background: rgba(255, 255, 255, 0.3);
}

.sidebar-menu :deep(.el-menu-item) {
  height: 56px;
  margin: 4px 8px;
  border-radius: 12px;
  font-size: 14px;
  font-weight: 500;
  transition: all 0.3s ease;
  border: 1px solid transparent;
}

.sidebar-menu :deep(.el-menu-item:hover) {
  background-color: rgba(103, 194, 58, 0.2) !important;
  border-color: rgba(103, 194, 58, 0.3);
  transform: translateX(4px);
}

.sidebar-menu :deep(.el-menu-item.is-active) {
  background-color: rgba(103, 194, 58, 0.3) !important;
  border-color: rgba(103, 194, 58, 0.5);
  box-shadow: 0 4px 12px rgba(103, 194, 58, 0.3);
  transform: translateX(6px);
}

.sidebar-menu :deep(.el-menu-item .el-icon) {
  font-size: 18px;
  margin-right: 12px;
  transition: transform 0.3s ease;
}

.sidebar-menu :deep(.el-menu-item:hover .el-icon) {
  transform: scale(1.1);
}

.review-badge {
  margin-left: auto;
  background: linear-gradient(135deg, #f56c6c, #f093fb);
  color: white;
  font-size: 12px;
  font-weight: 600;
  min-width: 20px;
  height: 20px;
  line-height: 20px;
  text-align: center;
  border-radius: 10px;
  padding: 0 6px;
  box-shadow: 0 2px 8px rgba(245, 108, 108, 0.3);
}

.notif-badge {
  margin-left: auto;
  background: linear-gradient(135deg, #409eff, #667eea);
  color: white;
  font-size: 12px;
  font-weight: 600;
  min-width: 20px;
  height: 20px;
  line-height: 20px;
  text-align: center;
  border-radius: 10px;
  padding: 0 6px;
  box-shadow: 0 2px 8px rgba(64, 158, 255, 0.3);
}

/* 主题切换按钮 */
.theme-toggle {
  padding: 16px 24px;
  color: var(--text-sidebar, #c8e6c9);
  cursor: pointer;
  font-size: 14px;
  border-top: 1px solid rgba(255,255,255,0.1);
  transition: all 0.3s ease;
  user-select: none;
  position: relative;
  z-index: 1;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.theme-toggle:hover {
  color: var(--text-sidebar-active, #ffffff);
  background: rgba(103, 194, 58, 0.3);
  transform: translateY(-2px);
}

.logout-btn {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 20px 24px;
  color: #a5d6a7;
  cursor: pointer;
  font-size: 14px;
  font-weight: 500;
  border-top: 1px solid rgba(255,255,255,0.1);
  transition: all 0.3s ease;
  position: relative;
  z-index: 1;
}

.logout-btn:hover {
  color: white;
  background: rgba(245, 108, 108, 0.2);
  transform: translateY(-2px);
  border-color: rgba(245, 108, 108, 0.3);
}

.logout-btn .el-icon {
  transition: transform 0.3s ease;
}

.logout-btn:hover .el-icon {
  transform: rotate(180deg);
}

.main-content {
  background-color: var(--bg-page, #f5f7ff);
  overflow-y: auto;
}

/* 动画关键帧 */
@keyframes fadeInDown {
  from {
    opacity: 0;
    transform: translateY(-20px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@keyframes fadeInUp {
  from {
    opacity: 0;
    transform: translateY(20px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.menu-group-label {
  padding: 16px 24px 8px;
  font-size: 12px;
  color: var(--text-sidebar-label, rgba(255,255,255,0.5));
  letter-spacing: 1px;
  text-transform: uppercase;
  user-select: none;
  font-weight: 600;
  position: relative;
  z-index: 1;
  transition: all 0.3s ease;
}

.menu-group-label:hover {
  color: rgba(255,255,255,0.7);
}

/* ===== 移动端适配 ===== */
.mobile-header {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  height: 56px;
  background: var(--bg-sidebar, #2d5a27);
  color: white;
  display: flex;
  align-items: center;
  padding: 0 16px;
  z-index: 1001;
  gap: 12px;
}
.mobile-title {
  font-size: 18px;
  font-weight: bold;
}
.mobile-header .el-icon {
  cursor: pointer;
}
.theme-toggle-mobile {
  margin-left: auto;
  cursor: pointer;
  font-size: 20px;
}

@media (max-width: 767px) {
  .sidebar {
    position: fixed;
    top: 56px;
    left: 0;
    bottom: 0;
    z-index: 1000;
  }
  .sidebar-hidden {
    transform: translateX(-100%);
  }
  .main-content {
    margin-top: 56px;
  }
  .user-info {
    display: none;
  }
}
</style>
