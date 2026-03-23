<template>
  <el-container class="layout">
    <!-- 侧边栏 -->
    <el-aside width="220px" class="sidebar">
      <div class="sidebar-header">
        <el-icon size="28" color="#67c23a"><Reading /></el-icon>
        <span>小自习室</span>
      </div>
      <div class="user-info">
        <el-avatar :size="48" style="background:#67c23a">{{ userStore.userInfo?.username?.[0]?.toUpperCase() }}</el-avatar>
        <div>
          <p class="username">{{ userStore.userInfo?.username }}</p>
          <p class="role-tag">学生</p>
        </div>
      </div>
      <el-menu
        :default-active="activeMenu"
        router
        class="sidebar-menu"
        background-color="#2d5a27"
        text-color="#c8e6c9"
        active-text-color="#ffffff"
      >
        <el-menu-item index="/student/dashboard">
          <el-icon><DataLine /></el-icon>
          <span>学习总览</span>
        </el-menu-item>
        <el-menu-item index="/student/subjects">
          <el-icon><Collection /></el-icon>
          <span>我的科目</span>
        </el-menu-item>
        <el-menu-item index="/student/feynman">
          <el-icon><EditPen /></el-icon>
          <span>费曼笔记</span>
        </el-menu-item>
        <el-menu-item index="/student/reviews">
          <el-icon><AlarmClock /></el-icon>
          <span>今日复习</span>
          <el-badge v-if="reviewCount > 0" :value="reviewCount" class="review-badge" />
        </el-menu-item>
        <el-menu-item index="/student/wrong-questions">
          <el-icon><WarnTriangleFilled /></el-icon>
          <span>错题本</span>
        </el-menu-item>
      </el-menu>
      <div class="logout-btn" @click="handleLogout">
        <el-icon><SwitchButton /></el-icon>
        <span>退出登录</span>
      </div>
    </el-aside>

    <!-- 主内容区 -->
    <el-main class="main-content">
      <router-view />
    </el-main>
  </el-container>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useUserStore } from '@/stores/user'
import { getTodayReviews } from '@/api/index'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()
const reviewCount = ref(0)
let pollTimer = null

const activeMenu = computed(() => route.path)

// 刷新复习数量（从复习计划接口获取今日待复习数）
async function refreshReviewCount() {
  try {
    const res = await getTodayReviews(userStore.userInfo?.id)
    reviewCount.value = res?.length || 0
  } catch {
    reviewCount.value = 0
  }
}

onMounted(async () => {
  await refreshReviewCount()
  // 轮询机制：每5分钟自动刷新一次，确保数据不长期过期
  pollTimer = setInterval(refreshReviewCount, 5 * 60 * 1000)
})

onUnmounted(() => {
  if (pollTimer) clearInterval(pollTimer)
})

// 智能刷新：当用户从复习页面导航到其他页面时，刷新数据（可能已完成复习）
watch(
  () => route.path,
  (newPath, oldPath) => {
    if (oldPath === '/student/reviews' && newPath !== '/student/reviews') {
      refreshReviewCount()
    }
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
  background-color: #2d5a27;
  display: flex;
  flex-direction: column;
  box-shadow: 2px 0 8px rgba(0,0,0,0.15);
}

.sidebar-header {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 20px 20px 16px;
  color: white;
  font-size: 18px;
  font-weight: bold;
  border-bottom: 1px solid rgba(255,255,255,0.1);
}

.user-info {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 16px 20px;
  border-bottom: 1px solid rgba(255,255,255,0.1);
}

.username {
  color: white;
  font-weight: bold;
  font-size: 14px;
}

.role-tag {
  color: #a5d6a7;
  font-size: 12px;
  margin-top: 2px;
}

.sidebar-menu {
  flex: 1;
  border-right: none;
  padding-top: 8px;
}

.sidebar-menu :deep(.el-menu-item) {
  height: 50px;
  margin: 2px 8px;
  border-radius: 8px;
}

.sidebar-menu :deep(.el-menu-item.is-active) {
  background-color: rgba(103, 194, 58, 0.3) !important;
}

.review-badge {
  margin-left: auto;
}

.logout-btn {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 16px 24px;
  color: #a5d6a7;
  cursor: pointer;
  font-size: 14px;
  border-top: 1px solid rgba(255,255,255,0.1);
}

.logout-btn:hover {
  color: white;
}

.main-content {
  background-color: #f0f4f0;
  overflow-y: auto;
}
</style>
