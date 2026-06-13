<template>
  <el-container class="layout">
    <!-- 移动端顶部栏 -->
    <div class="mobile-header" v-if="isMobile">
      <el-icon size="24" color="white" @click="sidebarVisible = !sidebarVisible">
        <Fold v-if="sidebarVisible" /><Expand v-else />
      </el-icon>
      <span class="mobile-title">教师端</span>
      <div class="theme-toggle-mobile" @click="toggleTheme">
        {{ isDark ? '☀️' : '🌙' }}
      </div>
    </div>

    <!-- 侧边栏 -->
    <el-aside width="220px" class="sidebar" :class="{ 'sidebar-hidden': isMobile && !sidebarVisible }">
      <div class="sidebar-header">
        <el-icon size="28" color="#90caf9"><Notebook /></el-icon>
        <span>教师端</span>
      </div>
      <div class="user-info">
        <el-avatar :size="48" style="background:#4a6fa5">{{ userStore.userInfo?.username?.[0]?.toUpperCase() || 'T' }}</el-avatar>
        <div>
          <p class="username">{{ userStore.userInfo?.real_name || userStore.userInfo?.username || '教师' }}</p>
          <p class="role-tag">教师</p>
        </div>
      </div>
      <el-menu
        :default-active="activeMenu"
        router
        class="sidebar-menu"
        :background-color="isDark ? '#2a3f5f' : '#4a6fa5'"
        :text-color="isDark ? '#b0d0f0' : '#c8ddf0'"
        active-text-color="#ffffff"
      >
        <!-- 📚 教学管理 -->
        <div class="menu-group-label">📚 教学管理</div>
        <el-menu-item index="/teacher/classes">
          <el-icon><School /></el-icon>
          <span>班级管理</span>
        </el-menu-item>
        <el-menu-item index="/teacher/tasks">
          <el-icon><EditPen /></el-icon>
          <span>学习任务</span>
        </el-menu-item>
        <el-menu-item index="/teacher/homework">
          <el-icon><Document /></el-icon>
          <span>作业管理</span>
        </el-menu-item>
        <el-menu-item index="/teacher/stats">
          <el-icon><DataLine /></el-icon>
          <span>班级概况</span>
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
      <router-view />
    </el-main>
  </el-container>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useUserStore } from '@/stores/user'
import {
  School, EditPen, DataLine, SwitchButton,
  Notebook, Fold, Expand, Document
} from '@element-plus/icons-vue'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()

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

onMounted(() => {
  const savedTheme = localStorage.getItem('theme')
  if (savedTheme === 'dark') {
    isDark.value = true
    document.documentElement.classList.add('dark')
  }
  checkMobile()
  window.addEventListener('resize', checkMobile)
})

onUnmounted(() => {
  window.removeEventListener('resize', checkMobile)
})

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
  background-color: var(--bg-sidebar, #4a6fa5);
  display: flex;
  flex-direction: column;
  box-shadow: 2px 0 8px rgba(0,0,0,0.15);
  transition: transform 0.3s ease;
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
  color: #c8ddf0;
  font-size: 12px;
  margin-top: 2px;
}

.sidebar-menu {
  flex: 1;
  border-right: none;
  padding-top: 8px;
  overflow-y: auto;
}

.sidebar-menu :deep(.el-menu-item) {
  height: 50px;
  margin: 2px 8px;
  border-radius: 8px;
}

.sidebar-menu :deep(.el-menu-item.is-active) {
  background-color: var(--bg-sidebar-hover, rgba(144, 202, 249, 0.35)) !important;
}

.theme-toggle {
  padding: 12px 24px;
  color: var(--text-sidebar, #c8ddf0);
  cursor: pointer;
  font-size: 13px;
  border-top: 1px solid rgba(255,255,255,0.1);
  transition: all 0.2s;
  user-select: none;
}
.theme-toggle:hover {
  color: var(--text-sidebar-active, #ffffff);
  background: var(--bg-sidebar-hover, rgba(144, 202, 249, 0.35));
}

.logout-btn {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 16px 24px;
  color: #c8ddf0;
  cursor: pointer;
  font-size: 14px;
  border-top: 1px solid rgba(255,255,255,0.1);
}
.logout-btn:hover {
  color: white;
}

.main-content {
  background-color: var(--bg-page, #f5f7ff);
  overflow-y: auto;
}

.menu-group-label {
  padding: 12px 20px 4px;
  font-size: 11px;
  color: var(--text-sidebar-label, rgba(255,255,255,0.45));
  letter-spacing: 0.5px;
  text-transform: uppercase;
  user-select: none;
}

/* ===== 移动端适配 ===== */
.mobile-header {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  height: 56px;
  background: var(--bg-sidebar, #4a6fa5);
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
