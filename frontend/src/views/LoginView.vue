<template>
  <div class="login-container">
    <div class="login-card">
      <div class="logo">
        <el-icon size="56" color="#67c23a"><Reading /></el-icon>
        <h1>小自习室</h1>
        <p>专注学习，每天进步一点点</p>
      </div>

      <!-- 登录表单 -->
      <el-form v-if="!showRegister" :model="form" :rules="rules" ref="formRef" class="login-form">
        <el-form-item prop="username" class="form-item">
          <el-input
            v-model="form.username"
            placeholder="请输入用户名"
            size="large"
            prefix-icon="User"
            @keyup.enter="handleLogin"
            :class="{ 'is-focus': focusUsername }"
            @focus="focusUsername = true"
            @blur="focusUsername = false"
          />
        </el-form-item>
        <el-form-item prop="password" class="form-item">
          <el-input
            v-model="form.password"
            type="password"
            placeholder="请输入密码"
            size="large"
            prefix-icon="Lock"
            show-password
            @keyup.enter="handleLogin"
            :class="{ 'is-focus': focusPassword }"
            @focus="focusPassword = true"
            @blur="focusPassword = false"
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
        <div class="switch-link">
          还没有账号？<a @click="showRegister = true">立即注册</a>
        </div>
      </el-form>

      <!-- 注册表单 -->
      <el-form v-else :model="regForm" :rules="regRules" ref="regFormRef" class="login-form">
        <el-form-item prop="username" class="form-item">
          <el-input
            v-model="regForm.username"
            placeholder="请输入用户名（至少3个字符）"
            size="large"
            prefix-icon="User"
          />
        </el-form-item>
        <el-form-item prop="email" class="form-item">
          <el-input
            v-model="regForm.email"
            placeholder="请输入邮箱（用于账号激活通知）"
            size="large"
            prefix-icon="Message"
          />
        </el-form-item>
        <el-form-item prop="real_name" class="form-item">
          <el-input
            v-model="regForm.real_name"
            placeholder="请输入真实姓名（可选）"
            size="large"
            prefix-icon="UserFilled"
          />
        </el-form-item>
        <el-form-item prop="password" class="form-item">
          <el-input
            v-model="regForm.password"
            type="password"
            placeholder="请输入密码（8位以上，含大小写字母、数字、特殊字符）"
            size="large"
            prefix-icon="Lock"
            show-password
          />
        </el-form-item>
        <el-form-item prop="confirmPassword" class="form-item">
          <el-input
            v-model="regForm.confirmPassword"
            type="password"
            placeholder="请再次输入密码"
            size="large"
            prefix-icon="Lock"
            show-password
            @keyup.enter="handleRegister"
          />
        </el-form-item>
        <el-button
          type="primary"
          size="large"
          class="login-btn"
          :loading="regLoading"
          @click="handleRegister"
        >
          注 册
        </el-button>
        <div class="switch-link">
          已有账号？<a @click="showRegister = false">返回登录</a>
        </div>
      </el-form>

      <!-- 注册成功提示 -->
      <el-dialog v-model="regSuccessVisible" title="注册成功" width="400px" :close-on-click-modal="false" :show-close="false" center>
        <div style="text-align:center;padding:20px 0;">
          <el-icon size="64" color="#67c23a"><CircleCheckFilled /></el-icon>
          <h3 style="margin:16px 0 8px;color:#2d5a27;">注册成功！</h3>
          <p style="color:#8a9e85;font-size:14px;line-height:1.6;">
            您的账号已提交注册，需要管理员审核激活后才能登录使用。<br>
            请等待管理员激活通知。
          </p>
        </div>
        <template #footer>
          <el-button type="primary" @click="regSuccessVisible = false; showRegister = false" size="large">
            知道了，返回登录
          </el-button>
        </template>
      </el-dialog>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useUserStore } from '@/stores/user'
import { login, registerUser } from '@/api/index'
import { CircleCheckFilled } from '@element-plus/icons-vue'

const router = useRouter()
const userStore = useUserStore()
const formRef = ref()
const regFormRef = ref()
const loading = ref(false)
const regLoading = ref(false)
const focusUsername = ref(false)
const focusPassword = ref(false)
const showRegister = ref(false)
const regSuccessVisible = ref(false)

const form = reactive({ username: '', password: '' })
const rules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }]
}

const regForm = reactive({ username: '', email: '', real_name: '', password: '', confirmPassword: '' })
const validateConfirmPassword = (rule, value, callback) => {
  if (value !== regForm.password) {
    callback(new Error('两次输入的密码不一致'))
  } else {
    callback()
  }
}
const regRules = {
  username: [
    { required: true, message: '请输入用户名', trigger: 'blur' },
    { min: 3, message: '用户名至少3个字符', trigger: 'blur' }
  ],
  email: [
    { type: 'email', message: '请输入有效的邮箱地址', trigger: 'blur' }
  ],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 8, message: '密码至少8位', trigger: 'blur' }
  ],
  confirmPassword: [
    { required: true, message: '请再次输入密码', trigger: 'blur' },
    { validator: validateConfirmPassword, trigger: 'blur' }
  ]
}

async function handleLogin() {
  await formRef.value.validate()
  loading.value = true
  try {
    const res = await login(form)
    userStore.setUser(res)
    ElMessage.success('登录成功！')
    const roleRoutes = {
      admin: '/admin/dashboard',
      teacher: '/teacher/classes',
      student: '/student/dashboard',
    }
    router.push(roleRoutes[res.user.role] || '/student/dashboard')
  } catch (err) {
    const detail = err?.response?.data?.detail ||
                   err?.response?.data?.error?.message ||
                   err?.response?.data?.message
    if (detail) {
      ElMessage.error(detail)
    }
  } finally {
    loading.value = false
  }
}

async function handleRegister() {
  await regFormRef.value.validate()
  regLoading.value = true
  try {
    await registerUser({
      username: regForm.username,
      password: regForm.password,
      email: regForm.email,
      real_name: regForm.real_name
    })
    regSuccessVisible.value = true
    regForm.username = ''
    regForm.email = ''
    regForm.real_name = ''
    regForm.password = ''
    regForm.confirmPassword = ''
  } catch (err) {
    const detail = err?.response?.data?.detail ||
                   err?.response?.data?.error?.message ||
                   err?.response?.data?.message
    if (detail) {
      ElMessage.error(detail)
    }
  } finally {
    regLoading.value = false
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
  position: relative;
  overflow: hidden;
}

.login-container::before {
  content: '';
  position: absolute;
  top: -50%;
  left: -50%;
  width: 200%;
  height: 200%;
  background: radial-gradient(circle, rgba(103, 194, 58, 0.1) 0%, transparent 70%);
  animation: pulse 8s ease-in-out infinite;
}

@keyframes pulse {
  0% { transform: scale(1); opacity: 0.5; }
  50% { transform: scale(1.1); opacity: 0.8; }
  100% { transform: scale(1); opacity: 0.5; }
}

.login-card {
  background: rgba(255, 255, 255, 0.95);
  border-radius: 20px;
  padding: 48px 40px;
  width: 420px;
  box-shadow: 0 12px 40px rgba(0, 0, 0, 0.12);
  backdrop-filter: blur(10px);
  border: 1px solid rgba(255, 255, 255, 0.2);
  transition: all 0.3s ease;
  position: relative;
  z-index: 1;
}

.login-card:hover {
  transform: translateY(-4px);
  box-shadow: 0 16px 48px rgba(0, 0, 0, 0.16);
}

.logo {
  text-align: center;
  margin-bottom: 36px;
  animation: fadeInDown 0.8s ease-out;
}

@keyframes fadeInDown {
  from { opacity: 0; transform: translateY(-20px); }
  to { opacity: 1; transform: translateY(0); }
}

.logo h1 {
  font-size: 32px;
  color: #2d5a27;
  margin: 16px 0 8px;
  font-weight: 700;
  letter-spacing: -0.5px;
}

.logo p {
  color: #8a9e85;
  font-size: 14px;
  margin: 0;
  opacity: 0.9;
}

.login-form {
  margin-top: 16px;
  animation: fadeInUp 0.8s ease-out 0.2s both;
}

@keyframes fadeInUp {
  from { opacity: 0; transform: translateY(20px); }
  to { opacity: 1; transform: translateY(0); }
}

.form-item {
  margin-bottom: 20px;
}

.form-item .el-input {
  border-radius: 12px;
  border: 1px solid #e4e7ed;
  transition: all 0.3s ease;
}

.form-item .el-input.is-focus {
  border-color: #67c23a;
  box-shadow: 0 0 0 3px rgba(103, 194, 58, 0.1);
}

.form-item .el-input__wrapper {
  border-radius: 12px;
}

.login-btn {
  width: 100%;
  margin-top: 16px;
  background: linear-gradient(135deg, #67c23a 0%, #85ce61 100%);
  border-color: #67c23a;
  font-size: 16px;
  letter-spacing: 4px;
  height: 48px;
  border-radius: 12px;
  font-weight: 600;
  transition: all 0.3s ease;
  position: relative;
  overflow: hidden;
}

.login-btn:hover {
  background: linear-gradient(135deg, #85ce61 0%, #67c23a 100%);
  transform: translateY(-2px);
  box-shadow: 0 8px 20px rgba(103, 194, 58, 0.4);
}

.login-btn:active {
  transform: translateY(0);
}

.login-btn::before {
  content: '';
  position: absolute;
  top: 0;
  left: -100%;
  width: 100%;
  height: 100%;
  background: linear-gradient(90deg, transparent, rgba(255, 255, 255, 0.2), transparent);
  transition: left 0.6s ease;
}

.login-btn:hover::before {
  left: 100%;
}

.switch-link {
  text-align: center;
  margin-top: 16px;
  font-size: 14px;
  color: #8a9e85;
}

.switch-link a {
  color: #67c23a;
  cursor: pointer;
  text-decoration: none;
  font-weight: 600;
}

.switch-link a:hover {
  color: #85ce61;
  text-decoration: underline;
}

@media (max-width: 480px) {
  .login-card {
    width: calc(100% - 32px);
    max-width: 420px;
    padding: 36px 24px;
  }
  .logo h1 { font-size: 28px; }
  .form-item { margin-bottom: 16px; }
  .login-btn { height: 44px; font-size: 15px; }
}

@media (max-width: 360px) {
  .login-card { padding: 28px 20px; }
  .logo h1 { font-size: 24px; }
  .logo p { font-size: 12px; }
}
</style>
