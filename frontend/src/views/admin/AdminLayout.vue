<template>
  <el-container class="layout">
    <!-- 移动端顶部栏 -->
    <div class="mobile-header" v-if="isMobile">
      <el-icon size="24" color="white" @click="sidebarVisible = !sidebarVisible">
        <Fold v-if="sidebarVisible" /><Expand v-else />
      </el-icon>
      <span class="mobile-title">管理后台</span>
      <div class="theme-toggle-mobile" @click="toggleTheme">
        {{ isDark ? '☀️' : '🌙' }}
      </div>
    </div>

    <!-- 侧边栏 -->
    <el-aside width="220px" class="sidebar" :class="{ 'sidebar-hidden': isMobile && !sidebarVisible }">
      <div class="sidebar-header">
        <el-icon size="28" color="#409eff"><Setting /></el-icon>
        <span>管理后台</span>
      </div>
      <div class="user-info">
        <el-avatar :size="48" style="background:#409eff">{{ userStore.userInfo?.username?.[0]?.toUpperCase() || 'A' }}</el-avatar>
        <div>
          <p class="username">{{ userStore.userInfo?.real_name || userStore.userInfo?.username || '管理员' }}</p>
          <p class="role-tag">Administrator</p>
        </div>
      </div>
      <el-menu
        :default-active="activeMenu"
        router
        class="sidebar-menu"
        background-color="#1a3a5c"
        text-color="#b8d4f0"
        active-text-color="#ffffff"
      >
        <el-menu-item index="/admin/dashboard">
          <el-icon><DataLine /></el-icon>
          <span>系统总览</span>
        </el-menu-item>
        <el-menu-item index="/admin/students">
          <el-icon><UserFilled /></el-icon>
          <span>学生管理</span>
        </el-menu-item>
        <el-menu-item index="/admin/subjects">
          <el-icon><Collection /></el-icon>
          <span>科目管理</span>
        </el-menu-item>
        <el-menu-item index="/admin/knowledge">
          <el-icon><Document /></el-icon>
          <span>知识点管理</span>
        </el-menu-item>
        <el-menu-item index="/admin/questions">
          <el-icon><EditPen /></el-icon>
          <span>题库管理</span>
        </el-menu-item>
        <el-menu-item index="/admin/learning-materials">
          <el-icon><Reading /></el-icon>
          <span>学习中心</span>
        </el-menu-item>
        <el-menu-item index="/admin/exams">
          <el-icon><Timer /></el-icon>
          <span>考试管理</span>
        </el-menu-item>
        <el-menu-item index="/admin/backup">
          <el-icon><Folder /></el-icon>
          <span>数据备份</span>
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
import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useUserStore } from '@/stores/user'
import {
  DataLine, UserFilled, Collection, Document,
  EditPen, Timer, Folder, SwitchButton,
  Setting, Fold, Expand, Reading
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
  // 读取保存的主题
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

watch(
  () => route.path,
  () => {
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
  background-color: #1a3a5c;
  display: flex;
  flex-direction: column;
  box-shadow: 2px 0 8px rgba(0,0,0,0.2);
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
  color: #90c4f0;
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
  background-color: rgba(64, 158, 255, 0.3) !important;
}

/* 主题切换按钮 */
.theme-toggle {
  padding: 12px 24px;
  color: #90c4f0;
  cursor: pointer;
  font-size: 13px;
  border-top: 1px solid rgba(255,255,255,0.1);
  transition: all 0.2s;
  user-select: none;
}
.theme-toggle:hover {
  color: #ffffff;
  background: rgba(64, 158, 255, 0.25);
}

.logout-btn {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 16px 24px;
  color: #90c4f0;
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

/* ===== 移动端适配 ===== */
.mobile-header {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  height: 56px;
  background: #1a3a5c;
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
