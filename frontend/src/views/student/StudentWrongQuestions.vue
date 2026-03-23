<template>
  <div class="page">
    <div class="page-header">
      <h2 class="page-title">错题本</h2>
      <el-button type="primary" @click="openAdd">
        <el-icon><Plus /></el-icon> 添加错题
      </el-button>
    </div>

    <!-- 筛选 -->
    <el-row :gutter="12" style="margin-bottom:16px">
      <el-col :span="6">
        <el-select v-model="filterSubject" placeholder="全部科目" clearable @change="onSubjectChange">
          <el-option v-for="s in subjects" :key="s.id" :label="s.name" :value="s.id" />
        </el-select>
      </el-col>
      <el-col :span="6">
        <el-select v-model="filterMastered" placeholder="全部状态" clearable @change="() => {}">
          <el-option label="未掌握" :value="false" />
          <el-option label="已掌握" :value="true" />
        </el-select>
      </el-col>
      <el-col :span="8">
        <el-input v-model="filterKeyword" placeholder="搜索题目内容…" clearable :prefix-icon="Search" />
      </el-col>
    </el-row>

    <!-- 统计信息 -->
    <div class="stats-bar">
      <span class="stat-item">共 {{ filtered.length }} 道错题</span>
      <span class="stat-item" v-if="filterSubject">科目：{{ getSubjectName(filterSubject) }}</span>
      <span class="stat-divider" v-if="filterSubject">|</span>
      <span class="stat-item">未掌握：{{ unmasteredCount }} 道</span>
      <span class="stat-divider">|</span>
      <span class="stat-item">已掌握：{{ masteredCount }} 道</span>
    </div>

    <div v-if="groupedQuestions.length === 0" style="margin-top:60px">
      <el-empty description="没有错题记录，继续加油！" />
    </div>

    <!-- ===== 按科目分组的错题列表 ===== -->
    <div v-else class="subject-groups">
      <div v-for="group in groupedQuestions" :key="group.subject_id" class="subject-card">
        <!-- 科目标题栏 -->
        <div class="subject-header" @click="toggleGroup(group.subject_id)">
          <div class="subject-info">
            <el-icon class="expand-icon" :class="{ expanded: expandedGroups.includes(group.subject_id) }">
              <ArrowRight />
            </el-icon>
            <span class="subject-name">{{ group.subject_name }}</span>
            <el-tag size="small" type="info">{{ group.questions.length }}道</el-tag>
            <el-tag v-if="group.unmastered > 0" size="small" type="danger" style="margin-left:4px">未掌握 {{ group.unmastered }}</el-tag>
            <el-tag v-if="group.mastered > 0" size="small" type="success" style="margin-left:4px">已掌握 {{ group.mastered }}</el-tag>
          </div>
        </div>

        <!-- 错题列表（展开时） -->
        <div v-if="expandedGroups.includes(group.subject_id)" class="subject-body">
          <div
            v-for="item in group.questions"
            :key="item.id"
            class="question-row"
            :class="{ mastered: item.is_mastered }"
          >
            <div class="q-main">
              <el-tag :type="item.is_mastered ? 'success' : 'danger'" size="small">
                {{ item.is_mastered ? '已掌握' : '未掌握' }}
              </el-tag>
              <span class="q-text">{{ item.question || '（图片题目）' }}</span>
              <el-icon v-if="item.image_url" color="#909399" title="含图片"><Picture /></el-icon>
            </div>
            <div class="q-actions">
              <el-button size="small" type="success" link @click="markMastered(item)" v-if="!item.is_mastered">
                掌握
              </el-button>
              <el-button size="small" link @click="openEdit(item)">编辑</el-button>
              <el-button size="small" type="danger" link @click="remove(item.id)">删除</el-button>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- ===== 添加/编辑错题抽屉 ===== -->
    <el-drawer
      v-model="dialogVisible"
      :title="editingId ? '编辑错题' : '添加错题'"
      direction="rtl"
      size="620px"
      :close-on-click-modal="false"
    >
      <div class="form-wrap">

        <!-- ---- 科目分类 ---- -->
        <div class="form-section">
          <div class="section-title">
            <el-icon color="#409eff"><Collection /></el-icon>
            科目分类
            <span class="section-sub">选择这道题对应的科目和知识点</span>
          </div>

          <el-row :gutter="12">
            <el-col :span="12">
              <el-select v-model="form.subject_id" placeholder="选择科目" clearable @change="onFormSubjectChange" style="width:100%">
                <el-option v-for="s in subjects" :key="s.id" :label="s.name" :value="s.id" />
              </el-select>
            </el-col>
            <el-col :span="12">
              <!-- 智能识别知识点下拉 -->
              <div class="kp-auto-wrap">
                <el-select
                  v-model="form.knowledge_point_id"
                  placeholder="选择知识点"
                  clearable
                  :disabled="!form.subject_id"
                  style="width:100%"
                  :filterable="filteredKnowledgePoints.length > 5"
                  @change="onKpChange"
                >
                  <el-option
                    v-for="kp in filteredKnowledgePoints"
                    :key="kp.id"
                    :label="kp.title"
                    :value="kp.id"
                  />
                </el-select>
                <!-- 自动识别按钮 -->
                <el-button
                  v-if="form.subject_id && filteredKnowledgePoints.length > 1"
                  size="small"
                  :icon="Aim"
                  @click="autoIdentifyKp"
                  :loading="identifying"
                  class="auto-id-btn"
                  title="根据题目内容智能推荐知识点"
                />
              </div>
            </el-col>
          </el-row>

          <!-- 智能识别结果提示 -->
          <div v-if="suggestedKp" class="kp-suggestion">
            <el-icon color="#67c23a"><SuccessFilled /></el-icon>
            <span>推荐知识点：<strong>{{ suggestedKp.title }}</strong></span>
            <el-button size="small" type="primary" link @click="applySuggestion">应用</el-button>
            <el-button size="small" link @click="suggestedKp = null">忽略</el-button>
          </div>
        </div>

        <!-- ---- 题目区 ---- -->
        <div class="form-section">
          <div class="section-title">
            <el-icon color="#409eff"><EditPen /></el-icon>
            题目
            <span class="section-sub">可文字输入、语音录入，或上传图片</span>
          </div>

          <!-- 图片上传 -->
          <div class="img-upload-area" @click="triggerImgUpload" @dragover.prevent @drop.prevent="onImgDrop">
            <input ref="imgInputRef" type="file" accept="image/*" style="display:none" @change="onImgSelected" />
            <template v-if="!form.image_url">
              <el-icon size="32" color="#c0c4cc"><Upload /></el-icon>
              <p class="upload-tip">点击或拖拽上传题目图片（JPG/PNG，最大20MB）</p>
            </template>
            <template v-else>
              <div class="img-preview-inner">
                <el-image :src="imgSrc(form.image_url)" fit="contain" style="max-height:180px" />
                <el-button class="img-remove-btn" type="danger" size="small" circle @click.stop="form.image_url = ''">
                  <el-icon><Close /></el-icon>
                </el-button>
              </div>
            </template>
          </div>
          <div v-if="imgUploading" class="uploading-tip">
            <el-icon class="is-loading"><Loading /></el-icon> 上传中…
          </div>

          <!-- 题目文字 + 语音 -->
          <div class="voice-section">
            <div class="voice-hint">
              <el-icon><Microphone /></el-icon>
              语音录入题目（用 Edge 浏览器可自动转文字）
            </div>
            <VoiceInput v-model="form.question" :show-transcript="true" :rows="3" />
          </div>
        </div>

        <!-- ---- 我的答案 ---- -->
        <div class="form-section">
          <div class="section-title">
            <el-icon color="#f56c6c"><Close /></el-icon>
            我的（错误）答案
          </div>
          <div class="voice-section">
            <div class="voice-hint">
              <el-icon><Microphone /></el-icon>
              语音说出你当时的错误答案
            </div>
            <VoiceInput v-model="form.my_answer" :show-transcript="true" :rows="2" />
          </div>
        </div>

        <!-- ---- 正确答案 ---- -->
        <div class="form-section">
          <div class="section-title">
            <el-icon color="#67c23a"><Check /></el-icon>
            正确答案
          </div>
          <div class="voice-section">
            <div class="voice-hint">
              <el-icon><Microphone /></el-icon>
              语音说出正确答案
            </div>
            <VoiceInput v-model="form.correct_answer" :show-transcript="true" :rows="2" />
          </div>
        </div>

        <!-- ---- 解析 ---- -->
        <div class="form-section">
          <div class="section-title">
            <el-icon color="#e6a23c"><ChatLineRound /></el-icon>
            错误原因 / 解析
            <span class="section-sub">（可选）</span>
          </div>
          <div class="voice-section">
            <div class="voice-hint">
              <el-icon><Microphone /></el-icon>
              语音说出你的错因分析
            </div>
            <VoiceInput v-model="form.analysis" :show-transcript="true" :rows="3" />
          </div>
        </div>

        <!-- 底部按钮 -->
        <div class="drawer-footer">
          <el-button @click="dialogVisible = false">取消</el-button>
          <el-button
            type="primary"
            :loading="saving"
            :disabled="!form.question.trim() && !form.image_url"
            @click="save"
          >
            保存错题
          </el-button>
        </div>
      </div>
    </el-drawer>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useUserStore as _useUserStore } from '@/stores/user'
import {
  getWrongQuestions, createWrongQuestion,
  updateWrongQuestion, deleteWrongQuestion,
  uploadImage, getSubjects, getKnowledgePoints
} from '@/api/index'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Plus, Search, Picture, EditPen, Upload, Close, Check,
  Microphone, ChatLineRound, Loading, Collection, ArrowRight,
  Aim, SuccessFilled
} from '@element-plus/icons-vue'
import VoiceInput from '@/components/VoiceInput.vue'

const BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8002'

const _userStore     = _useUserStore()
const questions       = ref([])
const subjects        = ref([])
const knowledgePoints = ref([])
const filterSubject   = ref(null)
const filterMastered  = ref(null)
const filterKeyword   = ref('')
const dialogVisible   = ref(false)
const saving          = ref(false)
const imgUploading    = ref(false)
const imgInputRef     = ref(null)
const editingId       = ref(null)
const expandedGroups  = ref([])  // 展开的科目ID列表
const suggestedKp     = ref(null) // 智能推荐的知识点
const identifying     = ref(false)

const form = ref({
  subject_id: null,
  knowledge_point_id: null,
  question: '',
  image_url: '',
  my_answer: '',
  correct_answer: '',
  analysis: ''
})

// 根据选择的科目筛选知识点
const filteredKnowledgePoints = computed(() => {
  if (!form.value.subject_id) return []
  return knowledgePoints.value.filter(kp => kp.subject_id === form.value.subject_id)
})

// 按科目筛选后的错题
const filtered = computed(() => {
  return questions.value.filter(q => {
    // 按科目筛选（通过知识点关联的科目）
    if (filterSubject.value !== null) {
      const kp = knowledgePoints.value.find(k => k.id === q.knowledge_point_id)
      if (!kp || kp.subject_id !== filterSubject.value) return false
    }
    if (filterMastered.value !== null && q.is_mastered !== filterMastered.value) return false
    if (filterKeyword.value && !q.question?.includes(filterKeyword.value)) return false
    return true
  })
})

// 按科目分组的错题
const groupedQuestions = computed(() => {
  const groups = {}
  filtered.value.forEach(q => {
    // 直接使用后端返回的 subject_name（'未分类' 表示未选择科目）
    const subjectId = q.subject_name === '未分类' || !q.subject_name ? 0 : q.subject_name
    const subjectName = q.subject_name || '未分类'
    if (!groups[subjectId]) {
      groups[subjectId] = {
        subject_id: subjectId,
        subject_name: subjectName,
        questions: [],
        mastered: 0,
        unmastered: 0
      }
    }
    groups[subjectId].questions.push(q)
    if (q.is_mastered) {
      groups[subjectId].mastered++
    } else {
      groups[subjectId].unmastered++
    }
  })
  // 按未掌握数量排序，未掌握的在前
  return Object.values(groups).sort((a, b) => b.unmastered - a.unmastered)
})

// 统计数据
const masteredCount = computed(() => questions.value.filter(q => q.is_mastered).length)
const unmasteredCount = computed(() => questions.value.filter(q => !q.is_mastered).length)

// 切换科目分组展开/收起
function toggleGroup(subjectId) {
  const idx = expandedGroups.value.indexOf(subjectId)
  if (idx >= 0) {
    expandedGroups.value.splice(idx, 1)
  } else {
    expandedGroups.value.push(subjectId)
  }
}

onMounted(async () => {
  await loadData()
  await loadSubjects()
  await loadKnowledgePoints()
  // 默认展开有未掌握错题的科目
  setTimeout(() => {
    groupedQuestions.value.forEach(g => {
      if (g.unmastered > 0 && !expandedGroups.value.includes(g.subject_id)) {
        expandedGroups.value.push(g.subject_id)
      }
    })
  }, 100)
})

async function loadData() {
  questions.value = await getWrongQuestions() || []
}

async function loadSubjects() {
  subjects.value = await getSubjects() || []
}

async function loadKnowledgePoints() {
  knowledgePoints.value = await getKnowledgePoints() || []
}

function getSubjectName(subjectId) {
  const sub = subjects.value.find(s => s.id === subjectId)
  return sub ? sub.name : ''
}

function onSubjectChange() {}

function onFormSubjectChange() {
  form.value.knowledge_point_id = null
  suggestedKp.value = null
  // 如果该科目下只有一个知识点，自动选中
  if (form.value.subject_id && filteredKnowledgePoints.value.length === 1) {
    form.value.knowledge_point_id = filteredKnowledgePoints.value[0].id
    ElMessage({ message: `已自动匹配知识点：${filteredKnowledgePoints.value[0].title}`, type: 'info', duration: 2000 })
  }
}

function onKpChange() {
  suggestedKp.value = null
}

// 根据题目内容智能识别知识点
async function autoIdentifyKp() {
  if (!form.value.subject_id || filteredKnowledgePoints.value.length <= 1) return
  const questionText = (form.value.question || '').trim()
  const imgUrl = form.value.image_url
  if (!questionText && !imgUrl) {
    return ElMessage.warning('请先输入题目内容或上传题目图片，再进行智能识别')
  }
  identifying.value = true
  suggestedKp.value = null
  try {
    // 简单关键词匹配：根据题目文本中的关键字匹配知识点标题
    const kps = filteredKnowledgePoints.value
    const lowerQ = questionText.toLowerCase()

    // 定义关键词→知识点ID映射（数学常见场景）
    const keywordMap = [
      // 加减法
      { keywords: ['加', '减', '相加', '相减', '一共', '还剩', '+', '-', '几'], titles: ['加减法', '认识整数', '整数', '加法', '减法'] },
      // 乘法
      { keywords: ['乘', '乘法', '乘以', '相乘', '×'], titles: ['乘法', '认识乘法', '乘法口诀'] },
      // 除法
      { keywords: ['除', '除法', '除以', '相除', '÷'], titles: ['除法', '认识除法'] },
      // 分数
      { keywords: ['分数', '二分之一', '分子', '分母', '½'], titles: ['分数', '认识分数'] },
      // 小数
      { keywords: ['小数', '零点', '0.'], titles: ['小数', '认识小数'] },
      // 应用题
      { keywords: ['应用题', '应用', '商店', '买了', '花了', '多少元'], titles: ['应用题', '实际问题'] },
      // 比较大小
      { keywords: ['比较', '大于', '小于', '等于', '更大', '更小'], titles: ['比较大小', '认识整数'] },
      // 图形
      { keywords: ['图形', '正方形', '长方形', '圆形', '三角形', '面积'], titles: ['图形', '认识图形'] },
    ]

    let bestKp = null
    let bestScore = 0

    for (const kp of kps) {
      const titleLower = (kp.title || '').toLowerCase()
      let score = 0
      // 标题完全包含在题目中
      if (lowerQ.includes(titleLower)) score += 10
      // 关键词匹配
      for (const km of keywordMap) {
        const titlesMatch = km.titles.some(t => titleLower.includes(t.toLowerCase()))
        if (titlesMatch) {
          const keywordFound = km.keywords.some(k => lowerQ.includes(k))
          if (keywordFound) score += 5
        }
      }
      // 直接匹配标题中的字
      for (const char of titleLower) {
        if (char !== ' ' && char.length > 1 && lowerQ.includes(char)) score += 0.5
      }
      if (score > bestScore) {
        bestScore = score
        bestKp = kp
      }
    }

    if (bestKp && bestScore >= 3) {
      suggestedKp.value = bestKp
      ElMessage({ message: '已找到匹配的知识点，请确认是否应用', type: 'success', duration: 3000 })
    } else {
      ElMessage({ message: '未能自动识别，请手动选择知识点', type: 'warning', duration: 2000 })
    }
  } finally {
    identifying.value = false
  }
}

function applySuggestion() {
  if (suggestedKp.value) {
    form.value.knowledge_point_id = suggestedKp.value.id
    suggestedKp.value = null
    ElMessage.success('已应用推荐知识点')
  }
}

function imgSrc(url) {
  if (!url) return ''
  if (url.startsWith('http')) return url
  return BASE_URL + url
}

// ===== 图片上传 =====
function triggerImgUpload() {
  imgInputRef.value?.click()
}

async function onImgSelected(e) {
  const file = e.target.files?.[0]
  if (!file) return
  await doUpload(file)
  e.target.value = ''
}

async function onImgDrop(e) {
  const file = e.dataTransfer.files?.[0]
  if (!file) return
  if (!file.type.startsWith('image/')) return ElMessage.error('只支持图片文件')
  await doUpload(file)
}

async function doUpload(file) {
  if (file.size > 20 * 1024 * 1024) return ElMessage.error('图片不能超过 20MB')
  imgUploading.value = true
  try {
    const res = await uploadImage(file)
    form.value.image_url = res.url
    ElMessage.success('图片上传成功')
  } catch (e) {
    ElMessage.error('上传失败，请重试')
  } finally {
    imgUploading.value = false
  }
}

// ===== 表单操作 =====
function openAdd() {
  editingId.value = null
  suggestedKp.value = null
  form.value = {
    subject_id: null,
    knowledge_point_id: null,
    question: '',
    image_url: '',
    my_answer: '',
    correct_answer: '',
    analysis: ''
  }
  dialogVisible.value = true
}

function openEdit(item) {
  editingId.value = item.id
  let subjectId = null
  let kpId = null
  if (item.knowledge_point_id) {
    const kp = knowledgePoints.value.find(k => k.id === item.knowledge_point_id)
    if (kp) {
      subjectId = kp.subject_id
      kpId = item.knowledge_point_id
    }
  }
  form.value = {
    subject_id: subjectId,
    knowledge_point_id: kpId,
    question: item.question || '',
    image_url: item.image_url || '',
    my_answer: item.my_answer || '',
    correct_answer: item.correct_answer || '',
    analysis: item.analysis || ''
  }
  dialogVisible.value = true
}

async function save() {
  if (!form.value.question.trim() && !form.value.image_url) {
    return ElMessage.warning('请输入题目内容或上传题目图片')
  }
  saving.value = true
  try {
    const payload = {
      knowledge_point_id: form.value.knowledge_point_id || null,
      question: form.value.question,
      image_url: form.value.image_url,
      my_answer: form.value.my_answer,
      correct_answer: form.value.correct_answer,
      analysis: form.value.analysis
    }
    if (editingId.value) {
      await updateWrongQuestion(editingId.value, payload)
      ElMessage.success('错题已更新')
    } else {
      await createWrongQuestion(payload)
      ElMessage.success('已添加到错题本')
    }
    dialogVisible.value = false
    editingId.value = null
    await loadData()
  } finally {
    saving.value = false
  }
}

async function markMastered(item) {
  await updateWrongQuestion(item.id, { is_mastered: true })
  item.is_mastered = true
  ElMessage.success('太棒了！已标记为掌握 🎉')
}

async function remove(id) {
  await ElMessageBox.confirm('确定删除这道错题吗？', '提示', { type: 'warning' })
  await deleteWrongQuestion(id)
  ElMessage.success('已删除')
  await loadData()
}
</script>

<style scoped>
.page { padding: 24px; }
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}
.page-title { font-size: 22px; color: #2d5a27; }

/* 统计栏 */
.stats-bar {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
  padding: 10px 16px;
  background: #f5f7fa;
  border-radius: 8px;
  font-size: 13px;
  color: #606266;
}
.stat-item { }
.stat-divider { color: #dcdfe6; }

/* ===== 按科目分组的错题列表 ===== */
.subject-groups {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.subject-card {
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  overflow: hidden;
  background: #fff;
}

.subject-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 16px;
  background: #f5f7fa;
  cursor: pointer;
  user-select: none;
}
.subject-header:hover {
  background: #ecf5ff;
}

.subject-info {
  display: flex;
  align-items: center;
  gap: 8px;
}

.expand-icon {
  transition: transform 0.2s;
  color: #909399;
}
.expand-icon.expanded {
  transform: rotate(90deg);
}

.subject-name {
  font-weight: 600;
  font-size: 15px;
  color: #303133;
}

.subject-body {
  border-top: 1px solid #ebeef5;
}

/* 每道错题行 */
.question-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 16px;
  border-bottom: 1px solid #f0f0f0;
  gap: 12px;
}
.question-row:last-child {
  border-bottom: none;
}
.question-row.mastered {
  background: #fafafa;
}

.q-main {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: 1;
  min-width: 0;
}

.q-text {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 14px;
  color: #606266;
}

.q-actions {
  display: flex;
  gap: 4px;
  flex-shrink: 0;
}

/* 旧样式保留 */
.wq-title {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: 1;
  min-width: 0;
}
.wq-title-text {
  flex: 1;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
  font-size: 14px;
}
.wq-body { padding: 8px 16px 4px; }
.wq-section { margin-bottom: 12px; }
.wq-section p { margin-top: 4px; color: #606266; line-height: 1.6; white-space: pre-wrap; }
.wrong-answer { color: #f56c6c !important; }
.correct-answer { color: #67c23a !important; }
.wq-actions { display: flex; gap: 8px; margin-top: 12px; padding-top: 10px; border-top: 1px solid #f0f0f0; }

.img-preview-wrap {
  margin-top: 8px;
  max-width: 480px;
  border-radius: 8px;
  overflow: hidden;
  border: 1px solid #e4e7ed;
}
.wq-img { width: 100%; max-height: 320px; display: block; }

/* ===== 抽屉 ===== */
.form-wrap {
  padding: 0 4px 80px;
  height: 100%;
  overflow-y: auto;
}

.form-section {
  margin-bottom: 24px;
  padding: 16px;
  background: #fafafa;
  border-radius: 10px;
  border: 1px solid #f0f0f0;
}

.section-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  font-weight: bold;
  color: #303133;
  margin-bottom: 12px;
}
.section-sub {
  font-weight: normal;
  font-size: 12px;
  color: #909399;
}

/* 图片上传区 */
.img-upload-area {
  border: 2px dashed #dcdfe6;
  border-radius: 10px;
  padding: 20px;
  text-align: center;
  cursor: pointer;
  transition: border-color 0.2s;
  margin-bottom: 12px;
  min-height: 80px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  position: relative;
}
.img-upload-area:hover { border-color: #409eff; }
.upload-tip { font-size: 13px; color: #909399; }

.img-preview-inner {
  position: relative;
  display: inline-block;
}
.img-remove-btn {
  position: absolute;
  top: -8px;
  right: -8px;
}

.uploading-tip {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  color: #909399;
  margin-bottom: 8px;
}

/* 语音区 */
.voice-section {
  background: white;
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  padding: 12px;
}
.voice-hint {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: #909399;
  margin-bottom: 10px;
}

/* 智能识别 */
.kp-auto-wrap {
  display: flex;
  gap: 6px;
  align-items: center;
}
.kp-auto-wrap .el-select {
  flex: 1;
}
.auto-id-btn {
  flex-shrink: 0;
  padding: 4px 8px !important;
  font-size: 13px;
}
.kp-suggestion {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 8px;
  padding: 8px 12px;
  background: #f0f9eb;
  border: 1px solid #e1f3d8;
  border-radius: 6px;
  font-size: 13px;
  color: #606266;
}
.kp-suggestion strong {
  color: #67c23a;
}

/* 底部按钮 */
.drawer-footer {
  position: sticky;
  bottom: 0;
  background: white;
  padding: 16px 0 8px;
  border-top: 1px solid #f0f0f0;
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}
</style>
