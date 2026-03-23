<template>
  <el-container class="layout">
    <el-aside width="220px" class="sidebar">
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
        <el-menu-item index="/admin/backup">
          <el-icon><Folder /></el-icon>
          <span>数据备份</span>
        </el-menu-item>
      </el-menu>
      <div class="logout-btn" @click="handleLogout">
        <el-icon><SwitchButton /></el-icon>
        <span>退出登录</span>
      </div>
    </el-aside>
    <el-main class="main-content">
      <router-view />
    </el-main>
  </el-container>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useUserStore } from '@/stores/user'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()
const activeMenu = computed(() => route.path)

function handleLogout() {
  userStore.logout()
  router.push('/login')
}
</script>

<style scoped>
.layout { height: 100vh; }
.sidebar { background-color: #1a3a5c; display: flex; flex-direction: column; box-shadow: 2px 0 8px rgba(0,0,0,0.2); }
.sidebar-header { display: flex; align-items: center; gap: 10px; padding: 20px 20px 16px; color: white; font-size: 18px; font-weight: bold; border-bottom: 1px solid rgba(255,255,255,0.1); }
.user-info { display: flex; align-items: center; gap: 12px; padding: 16px 20px; border-bottom: 1px solid rgba(255,255,255,0.1); }
.username { color: white; font-weight: bold; font-size: 14px; }
.role-tag { color: #90c4f0; font-size: 12px; margin-top: 2px; }
.sidebar-menu { flex: 1; border-right: none; padding-top: 8px; }
.sidebar-menu :deep(.el-menu-item) { height: 50px; margin: 2px 8px; border-radius: 8px; }
.sidebar-menu :deep(.el-menu-item.is-active) { background-color: rgba(64, 158, 255, 0.3) !important; }
.logout-btn { display: flex; align-items: center; gap: 8px; padding: 16px 24px; color: #90c4f0; cursor: pointer; font-size: 14px; border-top: 1px solid rgba(255,255,255,0.1); }
.logout-btn:hover { color: white; }
.main-content { background-color: #f0f4f0; overflow-y: auto; }
</style>
