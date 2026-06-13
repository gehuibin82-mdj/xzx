import axios from 'axios'
import { ElMessage } from 'element-plus'
import router from '@/router'
import { useUserStore } from '@/stores/user'

// 重试配置
const RETRY_CONFIG = {
  maxRetries: 3,
  retryDelay: 1000,
  retryableStatuses: [500, 502, 503, 504]
}

const api = axios.create({
  // 统一走 Vite 代理（/api → 后端），无论本机/手机/平板都能访问
  // 生产环境部署时，nginx 负责把 /api 转发到后端
  baseURL: '/api',
  // AI分析接口可能需要较长时间（AI服务响应慢），从10秒增加到60秒
  timeout: 60000
})

// 请求重试拦截器
api.interceptors.request.use(config => {
  config.retry = config.retry || RETRY_CONFIG.maxRetries
  config.retryDelay = config.retryDelay || RETRY_CONFIG.retryDelay
  config.retryCount = 0
  return config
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
        token: res.token,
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

// 响应拦截器：增强错误处理，区分网络错误和业务错误，添加重试逻辑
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
    
    // 重试逻辑
    if (config && config.retryCount < config.retry && RETRY_CONFIG.retryableStatuses.includes(status)) {
      config.retryCount++
      console.log(`请求重试 ${config.retryCount}/${config.retry}: ${config.url}`)
      return new Promise(resolve => {
        setTimeout(() => {
          resolve(api(config))
        }, config.retryDelay)
      })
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
        ElMessage({
          message: response.data?.detail || response.data?.error?.message || '请求过于频繁，请稍后再试',
          type: 'warning',
          duration: 5000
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
      message: response?.data?.detail || message,
      retryCount: config?.retryCount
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
export const adminResetPassword = (userId, newPassword) => api.post(`/admin/users/${userId}/reset-password`, { new_password: newPassword })
export const registerUser = (data) => api.post('/users/register', data)
export const activateUser = (id) => api.post(`/users/${id}/activate`)
export const disableUser = (id) => api.post(`/users/${id}/disable`)
export const getPendingUsers = () => api.get('/users/pending')
export const getTranslationMode = () => api.get('/users/translation-mode')
export const setTranslationMode = (mode) => api.put('/users/translation-mode', { translation_mode: mode })

// ===== 科目相关 =====
export const getSubjects = (stage) => api.get('/subjects/' + (stage ? `?stage=${stage}` : ''))
export const getSubjectsGrouped = () => api.get('/subjects/grouped')
export const createSubject = (data) => api.post('/subjects/', data)
export const deleteSubject = (id) => api.delete(`/subjects/${id}`)

// ===== 知识点相关 =====
export const getKnowledgePoints = (subjectId, userId, { grade, semester } = {}) => {
  const params = new URLSearchParams()
  if (subjectId) params.append('subject_id', subjectId)
  if (userId) params.append('user_id', userId)
  if (grade) params.append('grade', grade)
  if (semester) params.append('semester', semester)
  return api.get(`/knowledge-points/?${params.toString()}`)
}
export const createKnowledgePoint = (data) => api.post('/knowledge-points/', data)
export const quickCreateKnowledgePoint = (data) => api.post('/knowledge-points/quick-create', data)
export const updateKnowledgePoint = (id, data) => api.put(`/knowledge-points/${id}`, data)
export const deleteKnowledgePoint = (id) => api.delete(`/knowledge-points/${id}`)
export const batchDeleteKnowledgePoints = (ids) => api.post('/knowledge-points/batch-delete', ids)
export const uploadKnowledgeFile = (file) => {
  const formData = new FormData()
  formData.append('file', file)
  return api.post('/knowledge-points/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' }
  })
}
export const reorderKnowledgePoints = (items) => api.post('/knowledge-points/reorder', { items })
export const importKnowledgePoints = (data) => api.post('/knowledge-points/import', data)
export const exportKnowledgePoints = (subjectId, stage) => {
  const params = subjectId ? `subject_id=${subjectId}` : `stage=${stage}`
  return api.get(`/knowledge-points/export?${params}`)
}
export const getKpCountBySubject = () => api.get('/knowledge-points/count-by-subject')

// ===== 学习资料 =====
export const getLearningMaterials = (params = {}) => api.get('/learning-materials/', { params })
export const createLearningMaterial = (data) => api.post('/learning-materials/', data)
export const updateLearningMaterial = (id, data) => api.put(`/learning-materials/${id}`, data)
export const deleteLearningMaterial = (id) => api.delete(`/learning-materials/${id}`)
export const batchDeleteLearningMaterials = (ids) => api.post('/learning-materials/batch-delete', ids)
export const uploadLearningMaterialFile = (file) => {
  const formData = new FormData()
  formData.append('file', file)
  return api.post('/learning-materials/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' }
  })
}
export const getPublicLearningMaterials = (params = {}) => api.get('/learning-materials/public/', { params })
export const previewLearningMaterialText = (filePath) => api.get('/learning-materials/preview-text/', { params: { file_path: filePath } })

// ===== 费曼记录相关 =====
// user_id 由后端从 JWT Token 中自动提取，前端无需传入
export const getFeynmanRecords = () => api.get('/feynman-records/')
export const createFeynmanRecord = (data) => api.post('/feynman-records/', data)
export const updateFeynmanRecord = (id, data) => api.put(`/feynman-records/${id}`, data)
export const deleteFeynmanRecord = (id) => api.delete(`/feynman-records/${id}`)

// ===== 复习计划相关（旧版，基于 review_schedules 表）=====
// user_id 由后端从 JWT Token 中自动提取，前端无需传入
export const getReviewSchedulesToday = () => api.get('/review-schedules/today')
export const getReviewSchedules = () => api.get('/review-schedules/')
export const completeReviewSchedule = (id) => api.post(`/review-schedules/${id}/complete`)

// ===== 错题相关 =====
// user_id 由后端从 JWT Token 中自动提取，前端无需传入
export const getWrongQuestions = (params) => api.get('/wrong-questions/', { params })
export const createWrongQuestion = (data) => api.post('/wrong-questions/', data)
export const updateWrongQuestion = (id, data) => api.put(`/wrong-questions/${id}`, data)
export const deleteWrongQuestion = (id) => api.delete(`/wrong-questions/${id}`)

// 重做答对：标记掌握 + 创建遗忘曲线复习计划
export const redoCorrect = (id) => api.post(`/wrong-questions/${id}/redo-correct`)

// 费曼学习法 - 提交错题重做答案（含AI分析，需要较长超时）
export const submitRedo = (id, data) => api.post(`/wrong-questions/${id}/redo-submit`, data, { timeout: 180000 })

// 学生端：获取错题重做历史（所有历史 或 指定错题历史）
export const getWrongQuestionRedoHistory = (wrongQuestionId = null, params = {}) => {
  if (wrongQuestionId) {
    return api.get(`/wrong-questions/${wrongQuestionId}/redo-history`)
  }
  return api.get('/wrong-questions/redo-history', { params })
}

// 错题复习完成（今日复习页面使用）：自动按遗忘曲线推进
export const completeWrongReview = (id) => api.post(`/wrong-questions/${id}/review-complete`)

// 管理员查看学生错题
export const getStudentWrongQuestions = (userId) => api.get(`/admin/wrong-questions/${userId}`)

// 管理员为学生添加单条错题
export const adminCreateWrongQuestion = (userId, data) => api.post(`/admin/wrong-questions/${userId}/create`, data)

// 管理员删除学生错题
export const adminDeleteWrongQuestion = (wqId) => api.delete(`/admin/wrong-questions/${wqId}`)

// 批量创建错题（最多50条）
export const batchCreateWrongQuestions = (items) => api.post('/wrong-questions/batch', items)

// OCR 识别图片文字（Windows 本地 OCR）
export const recognizeImageOcr = (imagePath) => api.post('/ocr/recognize', { image_path: imagePath })

// ===== AI 辅助 =====
// AI 接口需要更长超时（reasoner模型需要思考，默认10s不够）
const AI_TIMEOUT = 300000  // 300秒（5分钟，确保AI分析有足够时间）
const VISION_TIMEOUT = 300000  // 300秒（5分钟，视觉识别+AI分析一步到位）
// AI解析错题
export const aiAnalyzeWrongQuestion = (data) => api.post('/ai/analyze-wrong-question', data, { timeout: AI_TIMEOUT })
// AI对话
export const aiChat = (data) => api.post('/ai/chat', data, { timeout: AI_TIMEOUT })
// 检查AI配置
export const checkAiConfig = () => api.get('/ai/config-check')
// 获取用户AI设置
export const getUserAiSettings = () => api.get('/ai/user-settings')
// 保存用户AI设置
export const saveUserAiSettings = (data) => api.put('/ai/user-settings', data)
// 测试AI连接
export const testAiConnection = () => api.post('/ai/test-connection', { timeout: AI_TIMEOUT })
// 全自动识别+解析错题图片（上传图片，返回所有字段数据）
export const recognizeAndAnalyze = (file) => {
  const formData = new FormData()
  formData.append('file', file)
  return api.post('/ai/recognize-and-analyze', formData, {
    timeout: VISION_TIMEOUT,
    headers: { 'Content-Type': 'multipart/form-data' }
  })
}
// 识别学生答案图片（用于错题重做）
export const recognizeAnswerImage = (file) => {
  const formData = new FormData()
  formData.append('file', file)
  return api.post('/ai/recognize-answer-image', formData, {
    timeout: VISION_TIMEOUT,
    headers: { 'Content-Type': 'multipart/form-data' }
  })
}
// 同时识别题目图片和学生答案图片（两张图片一起识别）
export const recognizeQuestionAndAnswer = (questionFile, answerFile) => {
  const formData = new FormData()
  formData.append('question_image', questionFile)
  formData.append('answer_image', answerFile)
  return api.post('/ai/recognize-question-and-answer', formData, {
    timeout: VISION_TIMEOUT,
    headers: { 'Content-Type': 'multipart/form-data' }
  })
}
// 从一张图片中智能分离题目和学生答案
export const recognizeSingleImageAll = (file) => {
  const formData = new FormData()
  formData.append('file', file)
  return api.post('/ai/recognize-single-image-all', formData, {
    timeout: VISION_TIMEOUT,
    headers: { 'Content-Type': 'multipart/form-data' }
  })
}
// AI引导式对话
export const guidedChat = (data) => api.post('/ai/guided-chat', data, {
  timeout: AI_TIMEOUT,
})

// AI申辩对话（学生对AI评判结果进行辩论）
export const appealChat = (data) => api.post('/ai/appeal-chat', data, {
  timeout: AI_TIMEOUT,
})

// 获取视觉模型设置
export const getVisionSettings = () => api.get('/ai/vision-settings')
// 保存视觉模型设置
export const saveVisionSettings = (data) => api.put('/ai/vision-settings', data)
// 测试视觉模型连接
export const testVisionConnection = () => api.post('/ai/test-vision-connection', { timeout: AI_TIMEOUT })

// ===== ASR 语音识别设置 =====
export const getAsrSettings = () => api.get('/ai/asr-settings')
export const saveAsrSettings = (data) => api.put('/ai/asr-settings', data)
export const testAsrConnection = () => api.post('/ai/test-asr-connection', { timeout: 30000 })

// ===== 图片上传 =====
export const uploadImage = (formData) => {
  // 如果传入的是File对象，包装成FormData
  if (formData instanceof File) {
    const fd = new FormData()
    fd.append('file', formData)
    return api.post('/upload/image', fd, {
      headers: { 'Content-Type': 'multipart/form-data' }
    })
  }
  // 如果传入的是FormData，直接使用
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

// ===== 课程表 =====
export const getSchedules = () => api.get('/schedule/')
export const createSchedule = (data) => api.post('/schedule/', data)
export const updateSchedule = (id, data) => api.put(`/schedule/${id}`, data)
export const deleteSchedule = (id) => api.delete(`/schedule/${id}`)

// ===== 翻译 API =====
export const translateTexts = (texts, sourceLang = 'en', targetLang = 'zh') => {
  return api.post('/ai/translate', {
    texts,
    source_lang: sourceLang,
    target_lang: targetLang
  }, { timeout: 300000 }) // 增加到5分钟超时
}

// Sprint 14: 学习助手
export const getAssistantSuggestions = () => api.get('/learning-assistant/suggestions')
export const dismissAssistantSuggestion = (data) => api.post('/learning-assistant/suggestions/dismiss', data)

// Sprint 14: 自适应出题
export const getDifficultyLevel = (subjectId) => api.get(`/quiz/difficulty/${subjectId}`)

// ===== 题库练习（学生端，Sprint 5 对接 /quiz/*） =====
/**
 * 开始练习，获取题目列表（题目不含正确答案，防作弊）
 * @param {Object} data - { subject_id, knowledge_point_ids?, question_type?, difficulty?, count?, mode? }
 * mode: "random"随机 / "weak"薄弱优先 / "review"复习优先
 */
export const startQuiz = (data) => api.post('/quiz/start', data)

/**
 * 提交答案，返回批改结果（答错自动写入错题本）
 * @param {Object} data - { quiz_session_id, answers: [{question_id, user_answer, time_spent_seconds}] }
 */
export const submitQuiz = (data) => api.post('/quiz/submit', data)

/** 答题统计 - 薄弱知识点/正确率/连续天数 */
export const getQuizStats = (params) => api.get('/quiz/stats', { params })

/** 练习历史列表（支持分页和时间范围筛选） */
export const getQuizHistory = (params) => api.get('/quiz/history', { params })

// ===== 题库管理（管理端，/questions/*） =====
export const getQuestions = (params) => api.get('/questions/', { params })
export const getQuestionDetail = (id) => api.get(`/questions/${id}`)
export const createQuestion = (data) => api.post('/questions/', data)
export const updateQuestion = (id, data) => api.put(`/questions/${id}`, data)
export const deleteQuestion = (id) => api.delete(`/questions/${id}`)  // 软删除 is_active=false
export const batchImportQuestions = (data) => api.post('/questions/batch-import', data)
export const batchImportQuestionsCSV = (file) => {
  const formData = new FormData()
  formData.append('file', file)
  return api.post('/questions/batch-import-csv', formData, {
    headers: { 'Content-Type': 'multipart/form-data' }
  })
}
export const batchImportQuestionsExcel = (file) => {
  const formData = new FormData()
  formData.append('file', file)
  return api.post('/questions/batch-import-excel', formData, {
    headers: { 'Content-Type': 'multipart/form-data' }
  })
}
export const downloadQuestionTemplate = () => api.get('/questions/import-template', { responseType: 'blob' })

// ===== 用户个人信息 =====
export const getUserInfo = () => api.get('/users/me')
export const changePassword = (oldPassword, newPassword) => api.post('/users/change-password', { old_password: oldPassword, new_password: newPassword })

// ===== 知识推荐（Sprint 6） =====
// 注意：旧接口 /recommendations/ 已废弃，改用 /ai/ 接口
export const getRecommendations = (userId, params = {}) => {
  const query = new URLSearchParams()
  if (params.limit) query.append('limit', params.limit)
  if (params.subject_id) query.append('subject_id', params.subject_id)
  return api.post(`/ai/${userId}/recommend`, {}, { timeout: AI_TIMEOUT })
}

/** 推荐弱势知识点（基于错题记录）- 改用AI分析接口 */
export const getWeakPoints = (userId, limit = 10) => api.post(`/ai/${userId}/weak-points`, {}, { timeout: AI_TIMEOUT })

/** 推荐相似知识点 */
export const getSimilarKnowledgePoints = (userId, kpId, limit = 5) => api.get(`/recommendations/${userId}/similar/${kpId}?limit=${limit}`)

/** 推荐待复习知识点（基于遗忘曲线） */
export const getDueReview = (userId, limit = 10) => api.get(`/recommendations/${userId}/due-review?limit=${limit}`)

// ===== 知识点搜索（Sprint 6） =====
export const searchKnowledgePoints = (params = {}) => {
  const query = new URLSearchParams()
  if (params.keyword) query.append('keyword', params.keyword)
  if (params.subject_id) query.append('subject_id', params.subject_id)
  if (params.page) query.append('page', params.page)
  if (params.page_size) query.append('page_size', params.page_size)
  return api.get(`/knowledge-points/search?${query.toString()}`)
}

// ===== 管理员数据看板（Sprint 6） =====
export const getAdminOverview = () => api.get('/admin/stats/overview')
export const getAdminActivityTrend = (period = 'week') => api.get(`/admin/stats/activity-trend?period=${period}`)
export const getAdminLeaderboard = (type = 'study_time', limit = 10) => api.get(`/admin/stats/leaderboard?type=${type}&limit=${limit}`)
export const getAdminSubjectCoverage = () => api.get('/admin/stats/subject-coverage')

// ===== 管理员学生详情（Sprint 6） =====
export const getAdminStudentDetail = (userId) => api.get(`/admin/stats/student/${userId}`)

// ===== 管理员查看学生费曼学习历史 =====
export const getStudentRedoHistory = (userId, params) => api.get(`/admin/stats/student/${userId}/redo-history`, { params })

// ===== 批量导入错题（Excel） =====
export const importWrongQuestionsExcel = (file) => {
  const formData = new FormData()
  formData.append('file', file)
  return api.post('/wrong-questions/import-excel', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 60000
  })
}
export const importWrongQuestionsExcelAdmin = (userId, file) => {
  const formData = new FormData()
  formData.append('file', file)
  return api.post(`/wrong-questions/import-excel-admin/${userId}`, formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 60000
  })
}
export const getImportTemplateInfo = () => api.get('/wrong-questions/import-template')

// ===== 家长端 API（Sprint 7） =====
/** 获取绑定的孩子列表 */
export const getParentChildren = () => api.get('/parent/children')
/** 亲子绑定（家长输入孩子的邀请码） */
export const bindChildByInviteCode = (inviteCode) => api.post('/parent/bind', { invite_code: inviteCode })
/** 解绑孩子 */
export const unbindChild = (bindingId) => api.delete(`/parent/bindings/${bindingId}`)
/** 获取孩子的邀请码 */
export const getChildInviteCodes = () => api.get('/parent/bind/invite-code')
/** 设置学习提醒 */
export const updateStudyReminders = (data) => api.put('/parent/reminders', data)
/** 获取学习提醒设置 */
export const getStudyReminders = () => api.get('/parent/reminders')

// ===== 教师端 API —— 班级管理（Sprint 7） =====
/** 创建班级 */
export const createClass = (data) => api.post('/teacher/classes', data)
/** 获取我创建的班级列表 */
export const getTeacherClasses = () => api.get('/teacher/classes')
/** 班级详情 */
export const getClassDetail = (classId) => api.get(`/teacher/classes/${classId}`)
/** 编辑班级 */
export const updateClass = (classId, data) => api.put(`/teacher/classes/${classId}`, data)
/** 删除班级 */
export const deleteClass = (classId) => api.delete(`/teacher/classes/${classId}`)
/** 班级成员列表 */
export const getClassMembers = (classId) => api.get(`/teacher/classes/${classId}/members`)
/** 生成/刷新班级邀请码 */
export const generateClassInviteCode = (classId) => api.post(`/teacher/classes/${classId}/invite`)
/** 学生加入班级 */
export const joinClassByInviteCode = (inviteCode) => api.post('/teacher/classes/join', { invite_code: inviteCode })
/** 移除班级成员 */
export const removeClassMember = (classId, userId) => api.delete(`/teacher/classes/${classId}/members/${userId}`)

// ===== 教师端 API —— 学习任务（Sprint 7） =====
/** 创建学习任务（自动为班级学生生成完成记录） */
export const createTask = (data) => api.post('/teacher/tasks', data)
/** 教师任务列表（可按 class_id 筛选） */
export const getTeacherTasks = (classId) => api.get('/teacher/tasks' + (classId ? `?class_id=${classId}` : ''))
/** 任务详情 */
export const getTaskDetail = (taskId) => api.get(`/teacher/tasks/${taskId}`)
/** 任务完成进度（每个学生的完成状态） */
export const getTaskProgress = (taskId) => api.get(`/teacher/tasks/${taskId}/progress`)
/** 修改任务 */
export const updateTask = (taskId, data) => api.put(`/teacher/tasks/${taskId}`, data)
/** 删除任务 */
export const deleteTask = (taskId) => api.delete(`/teacher/tasks/${taskId}`)

// ===== 教师端 API —— 班级概况（Sprint 7） =====
/** 班级概况统计（成员数、今日活跃、平均学习时长、排行榜） */
export const getClassStats = (classId) => api.get(`/teacher/classes/${classId}/stats`)

// ===== 作业系统（原模拟考试系统） =====

// 管理员/教师：创建作业
export const createHomework = (data) => api.post('/homeworks/', data)

// 获取作业列表（教师/管理员看到所有，学生只看已发布）
export const getHomeworks = (params = {}) => {
  const query = new URLSearchParams()
  if (params.page) query.append('page', params.page)
  if (params.page_size) query.append('page_size', params.page_size)
  if (params.subject_id) query.append('subject_id', params.subject_id)
  return api.get(`/homeworks/?${query.toString()}`)
}

// 获取作业详情
export const getHomeworkDetail = (homeworkId) => api.get(`/homeworks/${homeworkId}`)

// 编辑作业
export const updateHomework = (homeworkId, data) => api.put(`/homeworks/${homeworkId}`, data)

// 发布作业
export const publishHomework = (homeworkId) => api.post(`/homeworks/${homeworkId}/publish`)

// 取消发布作业
export const unpublishHomework = (homeworkId) => api.post(`/homeworks/${homeworkId}/unpublish`)

// 删除作业
export const deleteHomework = (homeworkId) => api.delete(`/homeworks/${homeworkId}`)

// 学生：开始做作业（返回题目列表）
export const startHomework = (homeworkId) => api.post(`/homeworks/${homeworkId}/start`)

// 学生：提交作业
export const submitHomework = (homeworkId, data) => api.post(`/homeworks/${homeworkId}/submit`, data)

// 查看作业结果
export const getHomeworkResult = (homeworkId) => api.get(`/homeworks/${homeworkId}/result`)

// 我的作业记录
export const getMyHomeworkRecords = (params = {}) => {
  const query = new URLSearchParams()
  if (params.page) query.append('page', params.page)
  if (params.page_size) query.append('page_size', params.page_size)
  if (params.homework_id) {
    query.append('homework_id', params.homework_id)
  }
  return api.get(`/my-homework-records?${query.toString()}`)
}

// 作业排行榜
export const getHomeworkRanking = (homeworkId) => api.get(`/homeworks/${homeworkId}/ranking`)

// 作业完成情况（教师端查看哪些学生完成了）
export const getHomeworkSubmissions = (homeworkId) => api.get(`/homeworks/${homeworkId}/submissions`)

// === Sprint 12: 每日任务 ===

// 获取今日任务列表
export const getDailyTasks = () => api.get('/daily-tasks/today')

// 标记任务完成
export const completeDailyTask = (taskId) => api.post(`/daily-tasks/${taskId}/complete`)

// 获取今日进度
export const getDailyTasksProgress = () => api.get('/daily-tasks/progress')

// === Sprint 12: 学习偏好 ===

// 获取学习偏好
export const getUserPreferences = () => api.get('/users/preferences')

// 更新学习偏好
export const updateUserPreferences = (data) => api.put('/users/preferences', data)

// ===== 学习报告 API（Sprint 13）=====
// 获取AI学习报告（日报/周报/月报/自定义）
export const getStudyReport = (period = 'day', extraParams = null) => {
  const params = { period }
  if (extraParams) {
    // 支持传入 { date: '...' } 或 { start_date: '...', end_date: '...' }
    Object.keys(extraParams).forEach(key => {
      if (extraParams[key] !== undefined && extraParams[key] !== null) {
        params[key] = extraParams[key]
      }
    })
  }
  return api.get('/wrong-questions/report', { params })
}

// AI分析学习报告
export const analyzeStudyReport = (data) => {
  return api.post('/ai/analyze-report', data, { timeout: AI_TIMEOUT }) // 180秒超时
}

// 获取完整AI分析数据（包含problems/solutions/recommendations/study_plan等）
export const getAiAnalysisFull = (data) => {
  return api.post('/ai/analyze-custom-report', data, { timeout: AI_TIMEOUT }) // 180秒超时
}

// ===== AI智能推荐（新版，Sprint 14）=====
// AI分析薄弱点
export const aiAnalyzeWeakPoints = (userId) => {
  return api.post(`/ai/${userId}/weak-points`, {}, { timeout: AI_TIMEOUT })
}

// AI智能推荐练习
export const aiRecommendExercises = (userId) => {
  return api.post(`/ai/${userId}/recommend`, {}, { timeout: AI_TIMEOUT })
}

// AI创建学习计划
export const aiCreateLearningPlan = (userId) => {
  return api.post(`/ai/${userId}/learning-plan`, {}, { timeout: AI_TIMEOUT })
}

// ===== 英语单词查询（ECDICT 离线词库）=====
export const queryWord = (word) => api.get(`/word/${encodeURIComponent(word)}`)

// ===== 生词本 =====
export const addToWordBook = (data) => api.post('/word-book', data)
export const getWordBook = () => api.get('/word-book')
export const deleteFromWordBook = (id) => api.delete(`/word-book/${id}`)
export const checkInWordBook = (word) => api.get(`/word-book/check/${encodeURIComponent(word)}`)

// ===== 艾宾浩斯遗忘曲线复习系统 =====
// 生成今日复习队列（幂等）
export const generateTodayReview = () => api.post('/review/generate-today')
// 获取今日复习概览
export const getReviewOverview = () => api.get('/review/today/overview')
// 获取今日复习列表
export const getTodayReviews = () => api.get('/review/today')
// 完成复习
export const completeReview = (wrongQuestionId, quality = 3) => api.post('/review/complete', { wrong_question_id: wrongQuestionId, quality })
// 复习失败（回退）
export const failReview = (wrongQuestionId) => api.post('/review/fail', { wrong_question_id: wrongQuestionId })
// 获取复习设置
export const getReviewSettings = () => api.get('/review/settings')
// 更新复习设置（每科每日上限）
export const updateReviewSettings = (dailyLimit) => api.post('/review/settings', { daily_limit: dailyLimit })
// 重新生成今日复习队列（清除未完成的，按新设置重新推荐）
export const regenerateTodayReview = () => api.post('/review/regenerate-today')
// 初始化历史错题复习日期
export const initHistoryReviews = () => api.post('/review/init-history')

// ===== 字幕缓存查询 =====
export const checkSubtitleCache = (fileHash, fileSize) =>
  api.get(`/asr/cache/${fileHash}`, { params: { file_size: fileSize } })

// ===== ASR 字幕生成 =====
export const uploadVideoChunk = (formData) => api.post('/asr/upload', formData, {
  headers: { 'Content-Type': 'multipart/form-data' },
  timeout: 300000  // 5分钟（大文件上传到服务器可能较慢）
})
export const generateSubtitle = (data) => api.post('/asr/generate', data, { timeout: 120000 }) // 2分钟超时（后端异步处理，需要等待任务启动）
export const getAsrStatus = (jobId) => api.get(`/asr/status/${jobId}`)
export const cancelAsr = (jobId) => api.delete(`/asr/cancel/${jobId}`)

export default api
