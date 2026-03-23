<template>
  <div class="login-container">
    <div class="login-card">
      <div class="logo">
        <el-icon size="48" color="#67c23a"><Reading /></el-icon>
        <h1>小自习室</h1>
        <p>专注学习，每天进步一点点</p>
      </div>
      <el-form :model="form" :rules="rules" ref="formRef" class="login-form">
        <el-form-item prop="username">
          <el-input
            v-model="form.username"
            placeholder="请输入用户名"
            size="large"
            prefix-icon="User"
            @keyup.enter="handleLogin"
          />
        </el-form-item>
        <el-form-item prop="password">
          <el-input
            v-model="form.password"
            type="password"
            placeholder="请输入密码"
            size="large"
            prefix-icon="Lock"
            show-password
            @keyup.enter="handleLogin"
          />
        </el-form-item>
        <el-button
          type="primary"
          size="large"
          class="login-btn"
          :loading="loading"
          @click="handleLogin"
        >
          登 录
        </el-button>
      </el-form>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useUserStore } from '@/stores/user'
import { login } from '@/api/index'

const router = useRouter()
const userStore = useUserStore()
const formRef = ref()
const loading = ref(false)

const form = reactive({ username: '', password: '' })
const rules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }]
}

async function handleLogin() {
  await formRef.value.validate()
  loading.value = true
  try {
    const res = await login(form)
    userStore.setUser(res)
    ElMessage.success('登录成功！')
    if (res.user.role === 'admin') {
      router.push('/admin/dashboard')
    } else {
      router.push('/student/dashboard')
    }
  } catch (err) {
    // 登录接口失败时，显示后端返回的具体错误信息（如"用户名或密码错误"）
    // 而不是全局拦截器里固定的"登录已过期"
    const detail = err?.response?.data?.detail ||
                   err?.response?.data?.error?.message ||
                   err?.response?.data?.message
    if (detail) {
      ElMessage.error(detail)
    }
    // 若无具体信息，全局拦截器已处理，不重复弹框
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-container {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #e8f5e9 0%, #f0f4f0 50%, #e3f2fd 100%);
}

.login-card {
  background: white;
  border-radius: 16px;
  padding: 48px 40px;
  width: 400px;
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.08);
}

.logo {
  text-align: center;
  margin-bottom: 32px;
}

.logo h1 {
  font-size: 28px;
  color: #2d5a27;
  margin: 12px 0 6px;
}

.logo p {
  color: #8a9e85;
  font-size: 14px;
}

.login-form {
  margin-top: 8px;
}

.login-btn {
  width: 100%;
  margin-top: 8px;
  background-color: #67c23a;
  border-color: #67c23a;
  font-size: 16px;
  letter-spacing: 4px;
}
</style>
