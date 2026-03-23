import axios from 'axios'
import { ElMessage } from 'element-plus'
import router from '@/router'
import { useUserStore } from '@/stores/user'

const api = axios.create({
  // 优先读取 Vite 环境变量，未配置时回退到本地开发地址
  // 生产环境在 .env.production 中设置 VITE_API_BASE_URL=https://your-api-domain.com
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8002',
  timeout: 10000
})

// ===== Token 自动刷新逻辑 =====
// 解析 JWT Token，获取过期时间（不做签名验证，仅读 payload）
function getTokenExpireTime(token) {
  try {
    const payload = JSON.parse(atob(token.split('.')[1]))
    return payload.exp ? payload.exp * 1000 : null // 转为毫秒
  } catch {
    return null
  }
}

// 判断 Token 是否即将过期（不足24小时）
function isTokenExpiringSoon(token) {
  const expTime = getTokenExpireTime(token)
  if (!expTime) return false
  const remainingMs = expTime - Date.now()
  return remainingMs > 0 && remainingMs < 24 * 60 * 60 * 1000 // 不足24小时
}

// 防止并发刷新：同一时间只发起一次刷新请求
let refreshingPromise = null

async function tryRefreshToken() {
  if (refreshingPromise) return refreshingPromise

  refreshingPromise = api.post('/users/refresh-token')
    .then(res => {
      const userStore = useUserStore()
      // 【修复】刷新 token 时，只更新 token，保留当前用户的 userInfo
      // 原因：避免多标签页登录时，后返回的刷新响应覆盖当前用户的身份
      // 例如：先登录 admin，再在另一个标签页登录 student，当 admin token 快过期刷新时，
      // 如果直接用后端返回的 admin userInfo 覆盖，会导致 student 账号被误认为 admin
      userStore.setUser({
        token: res.token || res.access_token,
        user: userStore.userInfo  // 保留当前已登录用户的身份
      })
      console.log('[Token] 自动续期成功，新 Token 已保存')
    })
    .catch(err => {
      console.warn('[Token] 自动续期失败:', err)
    })
    .finally(() => {
      refreshingPromise = null
    })
  
  return refreshingPromise
}

// 请求拦截器：自动带上 token，并在即将过期时触发刷新
api.interceptors.request.use(async config => {
  const token = localStorage.getItem('token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
    
    // 静默自动续期：Token 快过期时在后台刷新（不阻塞当前请求）
    // 排除刷新接口本身，避免死循环
    if (config.url !== '/users/refresh-token' && isTokenExpiringSoon(token)) {
      tryRefreshToken() // 异步刷新，不等待结果
    }
  }
  return config
})

// 响应拦截器：增强错误处理，区分网络错误和业务错误
api.interceptors.response.use(
  response => response.data,
  error => {
    const { response, config, message } = error
    const status = response?.status
    
    // 判断是否为网络错误（无响应）
    if (!response) {
      ElMessage({
        message: '网络连接失败，请检查网络设置',
        type: 'error',
        duration: 5000
      })
      return Promise.reject(error)
    }
    
    // 根据HTTP状态码分类处理
    switch (status) {
      case 401:
        // 登录接口本身的 401 由 LoginView.vue 自行处理，不在这里弹框跳转
        // 其他接口的 401 才是 Token 过期
        if (config?.url === '/users/login') {
          break
        }
        // Token过期或无效，自动跳转到登录页
        ElMessage({
          message: '登录已过期，请重新登录',
          type: 'warning',
          duration: 3000
        })
        
        // 清除token
        localStorage.removeItem('token')
        
        // 使用userStore进行登出操作
        const userStore = useUserStore()
        userStore.logout()
        
        // 跳转到登录页（避免在登录页重复跳转）
        if (router.currentRoute.value.path !== '/login') {
          router.push('/login')
        }
        break
        
      case 403:
        // 权限不足
        ElMessage({
          message: '权限不足，无法执行此操作',
          type: 'warning',
          duration: 3000
        })
        break
        
      case 404:
        // 资源不存在
        ElMessage({
          message: '请求的资源不存在',
          type: 'info',
          duration: 3000
        })
        break
        
      case 422:
        // 请求参数验证失败
        const validationErrors = response.data?.detail || []
        const errorMsg422 = Array.isArray(validationErrors) 
          ? validationErrors.map(e => e.msg).join('；')
          : '请求参数不合法'
        ElMessage({
          message: errorMsg422,
          type: 'warning',
          duration: 4000
        })
        break
        
      case 429:
        // 请求过于频繁
        ElMessage({
          message: '请求过于频繁，请稍后再试',
          type: 'warning',
          duration: 3000
        })
        break
        
      case 500:
        // 服务器错误
        ElMessage({
          message: '服务器错误，请稍后重试',
          type: 'error',
          duration: 5000
        })
        break
        
      default:
        // 其他错误 - 兼容两种响应格式
        // 格式1: { detail: "..." }
        // 格式2: { success: false, error: { message: "..." } }
        const errorMsgDefault = response.data?.detail ||
                        response.data?.error?.message ||
                        response.data?.message ||
                        `请求失败（状态码：${status}）`
        ElMessage({
          message: errorMsgDefault,
          type: 'error',
          duration: 4000
        })
    }
    
    // 记录错误日志
    console.error('API请求失败:', {
      url: config?.url,
      method: config?.method,
      status,
      message: response?.data?.detail || message
    })
    
    return Promise.reject(error)
  }
)

// ===== 用户相关 =====
export const login = (data) => api.post('/users/login', data)
export const getUsers = () => api.get('/users/')
export const createUser = (data) => api.post('/users/', data)
export const deleteUser = (id) => api.delete(`/users/${id}`)
export const enableUser = (id) => api.post(`/users/${id}/enable`)

// ===== 科目相关 =====
export const getSubjects = (stage) => api.get('/subjects/' + (stage ? `?stage=${stage}` : ''))
export const getSubjectsGrouped = () => api.get('/subjects/grouped')
export const createSubject = (data) => api.post('/subjects/', data)
export const deleteSubject = (id) => api.delete(`/subjects/${id}`)

// ===== 知识点相关 =====
export const getKnowledgePoints = (subjectId, userId) => {
  const params = new URLSearchParams()
  if (subjectId) params.append('subject_id', subjectId)
  if (userId) params.append('user_id', userId)
  return api.get(`/knowledge-points/?${params.toString()}`)
}
export const createKnowledgePoint = (data) => api.post('/knowledge-points/', data)
export const updateKnowledgePoint = (id, data) => api.put(`/knowledge-points/${id}`, data)
export const deleteKnowledgePoint = (id) => api.delete(`/knowledge-points/${id}`)
export const reorderKnowledgePoints = (items) => api.post('/knowledge-points/reorder', { items })
export const importKnowledgePoints = (data) => api.post('/knowledge-points/import', data)
export const exportKnowledgePoints = (subjectId, stage) => {
  const params = subjectId ? `subject_id=${subjectId}` : `stage=${stage}`
  return api.get(`/knowledge-points/export?${params}`)
}

// ===== 费曼记录相关 =====
// user_id 由后端从 JWT Token 中自动提取，前端无需传入
export const getFeynmanRecords = () => api.get('/feynman-records/')
export const createFeynmanRecord = (data) => api.post('/feynman-records/', data)
export const updateFeynmanRecord = (id, data) => api.put(`/feynman-records/${id}`, data)
export const deleteFeynmanRecord = (id) => api.delete(`/feynman-records/${id}`)

// ===== 复习计划相关 =====
// user_id 由后端从 JWT Token 中自动提取，前端无需传入
export const getTodayReviews = () => api.get('/review-schedules/today')
export const getReviewSchedules = () => api.get('/review-schedules/')
export const completeReview = (id, quality) => api.post(`/review-schedules/${id}/complete?quality=${quality}`)

// ===== 错题相关 =====
// user_id 由后端从 JWT Token 中自动提取，前端无需传入
export const getWrongQuestions = () => api.get('/wrong-questions/')
export const createWrongQuestion = (data) => api.post('/wrong-questions/', data)
export const updateWrongQuestion = (id, data) => api.put(`/wrong-questions/${id}`, data)
export const deleteWrongQuestion = (id) => api.delete(`/wrong-questions/${id}`)

// 管理员查看学生错题
export const getStudentWrongQuestions = (userId) => api.get(`/admin/wrong-questions/${userId}`)

// ===== 图片上传 =====
export const uploadImage = (file) => {
  const formData = new FormData()
  formData.append('file', file)
  return api.post('/upload/image', formData, {
    headers: { 'Content-Type': 'multipart/form-data' }
  })
}

// ===== 统计相关 =====
// 学生传自己的 id；管理员可传任意用户 id
export const getStudyStats = (userId) => api.get(`/study-stats/${userId}`)

// ===== 数据备份相关 =====
export const createBackup = (data) => api.post('/backup/create', data)
export const listBackups = () => api.get('/backup/list')
export const downloadBackup = (filename) => {
  return api.get(`/backup/download/${filename}`, {
    responseType: 'blob'
  })
}
export const importBackup = (file, mode = 'merge') => {
  const formData = new FormData()
  formData.append('file', file)
  return api.post(`/backup/import?mode=${mode}`, formData, {
    headers: { 'Content-Type': 'multipart/form-data' }
  })
}
export const deleteBackup = (filename) => api.delete(`/backup/${filename}`)
export const backupSqlite = () => api.post('/backup/sqlite')

export default api
