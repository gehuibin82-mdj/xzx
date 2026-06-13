<template>
  <div class="not-found">
    <div class="content">
      <h1>404</h1>
      <p>页面不存在</p>
      <el-button type="primary" @click="goHome">返回首页</el-button>
    </div>
  </div>
</template>

<script setup>
import { useRouter } from 'vue-router'
import { useUserStore } from '@/stores/user'

const router = useRouter()
const userStore = useUserStore()

function goHome() {
  const role = userStore.userInfo?.role
  if (role === 'admin') router.push('/admin/dashboard')
  else if (role === 'teacher') router.push('/teacher/classes')
  else if (role === 'parent') router.push('/parent/overview')
  else router.push('/student/dashboard')
}
</script>

<style scoped>
.not-found {
  display: flex;
  justify-content: center;
  align-items: center;
  min-height: 80vh;
}
.content {
  text-align: center;
}
.content h1 {
  font-size: 72px;
  color: var(--el-color-primary, #409eff);
  margin-bottom: 12px;
}
.content p {
  font-size: 18px;
  color: #666;
  margin-bottom: 24px;
}
</style>
