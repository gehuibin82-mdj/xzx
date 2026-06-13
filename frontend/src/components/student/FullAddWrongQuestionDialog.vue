<template>
  <el-dialog
    v-model="dialogVisible"
    :title="isEdit ? '编辑错题' : '添加错题'"
    width="960px"
    top="2vh"
    :close-on-click-modal="false"
    :destroy-on-close="true"
    :fullscreen="isMobile"
    append-to-body
    class="add-wq-dialog"
  >
    <div v-loading="loading" :element-loading-text="loadingText" class="dialog-content">

      <!-- ====== 两阶段流水线步骤条 ====== -->
      <div class="pipeline-bar" v-if="!isEdit">
        <div class="pipe-step" :class="{ active: pipelineStep >= 1, done: pipelineStep > 1 }">
          <div class="pipe-dot">1</div>
          <span>上传识别</span>
          <div class="pipe-tag">Qwen-VL</div>
        </div>
        <div class="pipe-line" :class="{ active: pipelineStep > 1 }"></div>
        <div class="pipe-step" :class="{ active: pipelineStep >= 2, done: pipelineStep > 2 }">
          <div class="pipe-dot">2</div>
          <span>深度分析</span>
          <div class="pipe-tag">DeepSeek</div>
        </div>
        <div class="pipe-line" :class="{ active: pipelineStep > 2 }"></div>
        <div class="pipe-step" :class="{ active: pipelineStep >= 3 }">
          <div class="pipe-dot">3</div>
          <span>确认保存</span>
        </div>
      </div>

      <el-form :model="formData" label-position="left" label-width="72px" class="compact-form">

        <!-- ====== 阶段1: 上传识别 ====== -->
        <div class="section-title">
          <el-icon><Upload /></el-icon>
          <span>阶段1 · 上传图片/输入题目</span>
          <span class="section-desc">上传错题图片，AI自动OCR识别题目和答案</span>
        </div>

        <!-- 图片上传区 -->
        <el-form-item label="图片" class="inline-row">
          <el-row :gutter="16" style="width:100%">
            <el-col :span="14">
              <div class="upload-group"
                @click="setPasteTarget('question')"
                @dragover.prevent="onDragOver($event, 'question')"
                @dragleave="onDragLeave($event, 'question')"
                @drop.prevent="onDrop($event, 'question')"
                :class="{ 'drag-active': dragActiveQuestion }">
                <div class="upload-label">题目图 <span class="upload-count">{{ questionImages.length }}/5</span>
                  <span class="upload-hint">点击上传 / 拖拽 / Ctrl+V粘贴</span>
                </div>
                <el-upload v-model:file-list="questionImages" action="" :auto-upload="false"
                  :on-change="handleQuestionImageChange" :on-remove="handleQuestionImageRemove"
                  :limit="5" list-type="picture-card" :class="['mini-upload', questionImages.length >= 5 ? 'hide-upload' : '']"
                  accept="image/*">
                  <el-icon><Plus /></el-icon>
                  <template #file="{ file }">
                    <img :src="file.url" alt="" class="upload-thumb" />
                    <div class="upload-actions">
                      <span @click.stop="previewImage(file.url)"><el-icon><View /></el-icon></span>
                      <span @click.stop="handleQuestionImageRemove(file)"><el-icon><Delete /></el-icon></span>
                    </div>
                  </template>
                </el-upload>
              </div>
            </el-col>
            <el-col :span="10">
              <div class="upload-group"
                @click="setPasteTarget('answer')"
                @dragover.prevent="onDragOver($event, 'answer')"
                @dragleave="onDragLeave($event, 'answer')"
                @drop.prevent="onDrop($event, 'answer')"
                :class="{ 'drag-active': dragActiveAnswer }">
                <div class="upload-label">学生答案图 <span class="upload-count">{{ answerImages.length }}/3</span>
                  <span class="upload-hint">点击上传 / 拖拽 / Ctrl+V粘贴</span>
                </div>
                <el-upload v-model:file-list="answerImages" action="" :auto-upload="false"
                  :on-change="handleAnswerImageChange" :on-remove="handleAnswerImageRemove"
                  :limit="3" list-type="picture-card" :class="['mini-upload', answerImages.length >= 3 ? 'hide-upload' : '']"
                  accept="image/*">
                  <el-icon><Plus /></el-icon>
                  <template #file="{ file }">
                    <img :src="file.url" alt="" class="upload-thumb" />
                    <div class="upload-actions">
                      <span @click.stop="previewImage(file.url)"><el-icon><View /></el-icon></span>
                      <span @click.stop="handleAnswerImageRemove(file)"><el-icon><Delete /></el-icon></span>
                    </div>
                  </template>
                </el-upload>
              </div>
            </el-col>
          </el-row>
        </el-form-item>

        <!-- 一键识别按钮 -->
        <div class="action-row" v-if="!isEdit">
          <el-button type="primary" @click="startRecognize" :loading="loading && pipelineStep === 1"
            :disabled="!hasAnyImage && !formData.question" class="btn-recognize">
            <el-icon v-if="!loading"><MagicStick /></el-icon>
            {{ recognizeBtnText }}
          </el-button>
          <span class="action-tip" v-if="hasAnyImage">Qwen-VL 将识别图片中的题目、答案、科目、知识点</span>
          <span class="action-tip" v-else>输入题目文字后，可跳过识别直接进入深度分析</span>
        </div>

        <!-- 题目文字 -->
        <el-form-item label="题目" class="inline-row">
          <el-row :gutter="12" style="width:100%">
            <el-col :span="16">
              <el-input v-model="formData.question" type="textarea" :rows="4"
                placeholder="手动输入题目或由AI识别自动填入（支持LaTeX：$x^2+2x-3=0$）" />
            </el-col>
            <el-col :span="8">
              <el-input v-model="formData.image_description" type="textarea" :rows="4"
                placeholder="配图描述（可选，由AI识别自动填入）" />
            </el-col>
          </el-row>
        </el-form-item>

        <!-- 答案 -->
        <el-form-item label="答案" class="inline-row">
          <el-row :gutter="12" style="width:100%">
            <el-col :span="12">
              <div class="field-label"><span class="label-dot label-dot-orange"></span> 学生答案 <span class="label-hint">留空=完全不会</span></div>
              <el-input v-model="formData.my_answer" type="textarea" :rows="3" placeholder="学生写的答案，留空表示完全不会做" />
            </el-col>
            <el-col :span="12">
              <div class="field-label"><span class="label-dot label-dot-green"></span> 正确答案 <span class="label-hint">AI自动填写</span></div>
              <el-input v-model="formData.correct_answer" type="textarea" :rows="3" placeholder="正确答案，AI识别后自动填写" />
            </el-col>
          </el-row>
        </el-form-item>

        <!-- 分类 -->
        <el-form-item label="分类" class="inline-row">
          <el-row :gutter="12" style="width:100%">
            <el-col :span="5">
              <el-select v-model="formData.stage" placeholder="学段" style="width:100%" @change="onStageChange">
                <el-option label="小学" value="小学" />
                <el-option label="初中" value="初中" />
                <el-option label="高中" value="高中" />
              </el-select>
            </el-col>
            <el-col :span="7">
              <el-select v-model="formData.subject_id" placeholder="选择科目" style="width:100%" @change="onSubjectChange">
                <el-option v-for="subject in subjects" :key="subject.id" :label="subject.name" :value="subject.id" />
              </el-select>
            </el-col>
            <el-col :span="12">
              <el-select v-model="formData.knowledge_point_ids" multiple filterable allow-create default-first-option
                collapse-tags collapse-tags-tooltip
                placeholder="选择/输入知识点" style="width:100%" :disabled="!formData.subject_id || kpLoading"
                :loading="kpLoading">
                <el-option v-for="kp in knowledgePoints" :key="kp.id" :label="kp.title || kp.name" :value="kp.id" />
              </el-select>
            </el-col>
          </el-row>
        </el-form-item>

        <!-- ====== 阶段2: 深度分析 ====== -->
        <div class="section-title">
          <el-icon><MagicStick /></el-icon>
          <span>阶段2 · AI深度分析</span>
          <span class="section-desc">DeepSeek 分析错因、解题思路、难点、易错点</span>
          <el-button size="small" type="warning" plain @click="startDeepAnalysis"
            :loading="loading && pipelineStep === 2"
            :disabled="!formData.question" class="btn-analyze" v-if="!isEdit">
            <el-icon><MagicStick /></el-icon>
            深度分析
          </el-button>
        </div>

        <div class="analysis-section">
          <el-row :gutter="12">
            <el-col :span="6">
              <el-form-item label="题型" label-width="40px">
                <el-select v-model="formData.question_type" placeholder="题型" style="width:100%">
                  <el-option label="选择题" value="选择题" />
                  <el-option label="填空题" value="填空题" />
                  <el-option label="判断题" value="判断题" />
                  <el-option label="解答题" value="解答题" />
                  <el-option label="计算题" value="计算题" />
                  <el-option label="作图题" value="作图题" />
                  <el-option label="证明题" value="证明题" />
                </el-select>
              </el-form-item>
            </el-col>
            <el-col :span="18">
              <el-form-item label="考点" label-width="40px" class="tag-row">
                <el-tag v-for="tag in formTags" :key="tag" size="small" closable @close="removeTag(tag)">{{ tag }}</el-tag>
                <el-input v-model="newTag" @keyup.enter="addTag" class="tag-input-sm" placeholder="回车添加" />
              </el-form-item>
            </el-col>
          </el-row>

          <el-form-item label="错误原因" label-width="72px">
            <el-input v-model="formData.analysis" type="textarea" :rows="2" placeholder="简述错误原因（AI分析自动填入或手动输入）" />
          </el-form-item>

          <el-row :gutter="12">
            <el-col :span="24">
              <el-form-item label="解题思路" label-width="72px" class="tag-row">
                <el-tag v-for="hint in formHints" :key="hint" size="small" closable @close="removeHint(hint)">{{ hint }}</el-tag>
                <el-input v-model="newHint" @keyup.enter="addHint" class="tag-input-sm" placeholder="回车添加" />
              </el-form-item>
            </el-col>
          </el-row>
          <el-row :gutter="12">
            <el-col :span="12">
              <el-form-item label="难点" label-width="72px" class="tag-row">
                <el-tag v-for="d in formDifficulties" :key="d" size="small" closable @close="removeDifficulty(d)">{{ d }}</el-tag>
                <el-input v-model="newDifficulty" @keyup.enter="addDifficulty" class="tag-input-sm" placeholder="回车添加" />
              </el-form-item>
            </el-col>
            <el-col :span="12">
              <el-form-item label="易错点" label-width="72px" class="tag-row">
                <el-tag v-for="m in formMistakes" :key="m" size="small" closable @close="removeMistake(m)">{{ m }}</el-tag>
                <el-input v-model="newMistake" @keyup.enter="addMistake" class="tag-input-sm" placeholder="回车添加" />
              </el-form-item>
            </el-col>
          </el-row>
        </div>

        <!-- 完整解析 -->
        <el-form-item label="完整解析" label-width="72px">
          <el-input v-model="formData.mistake_analysis" type="textarea" :rows="4" placeholder="包含错题解析（学生为什么做错）和完整题目讲解（解题过程、关键公式、最终答案），AI分析自动填入或手动输入" />
        </el-form-item>

      </el-form>

      <!-- 操作按钮 -->
      <div class="dialog-footer">
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="saveWrongQuestion" :loading="saving">
          {{ isEdit ? '保存修改' : '保存错题' }}
        </el-button>
      </div>
    </div>

    <!-- 图片预览 -->
    <el-dialog v-model="showViewer" title="图片预览" width="auto" append-to-body destroy-on-close>
      <img :src="previewUrl" style="max-width:80vw; max-height:70vh;" />
    </el-dialog>
  </el-dialog>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
import { Plus, Delete, View, Upload, MagicStick } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import {
  createWrongQuestion,
  updateWrongQuestion,
  recognizeQuestionAndAnswer,
  recognizeSingleImageAll,
  recognizeAndAnalyze
} from '@/api/index'

const props = defineProps({
  modelValue: {
    type: Boolean,
    default: false
  },
  item: {
    type: Object,
    default: null
  }
})

const emit = defineEmits(['update:modelValue', 'success'])

const dialogVisible = computed({
  get: () => props.modelValue,
  set: (val) => emit('update:modelValue', val)
})

const windowWidth = ref(window.innerWidth)
const isMobile = computed(() => windowWidth.value < 768)
function onResize() { windowWidth.value = window.innerWidth }
onMounted(() => window.addEventListener('resize', onResize))
onUnmounted(() => window.removeEventListener('resize', onResize))

// ====== 页面状态 ======
const loading = ref(false)
const loadingText = ref('')
const saving = ref(false)
const subjects = ref([])
const knowledgePoints = ref([])
const kpLoading = ref(false)

// 流水线步骤: 0=初始, 1=识别中, 2=分析中, 3=完成
const pipelineStep = ref(0)

// 编辑状态
const isEdit = ref(false)
const editId = ref(null)

// 图片预览
const showViewer = ref(false)
const previewUrl = ref('')

// 表单数据
const formData = ref({
  stage: '',
  subject_id: '',
  knowledge_point_ids: [],
  question: '',
  image_description: '',
  my_answer: '',
  correct_answer: '',
  question_type: '',
  analysis: '',
  mistake_analysis: ''
})

// 图片列表
const questionImages = ref([])
const answerImages = ref([])
const originalFiles = ref({})

// 拖拽状态
const dragActiveQuestion = ref(false)
const dragActiveAnswer = ref(false)

// 粘贴目标
const pasteTarget = ref('question')

// 标签数据
const formTags = ref([])
const newTag = ref('')
const formHints = ref([])
const newHint = ref('')
const formDifficulties = ref([])
const newDifficulty = ref('')
const formMistakes = ref([])
const newMistake = ref('')

// ====== 计算属性 ======
const hasAnyImage = computed(() => questionImages.value.length > 0 || answerImages.value.length > 0)
const hasBothImages = computed(() => questionImages.value.length > 0 && answerImages.value.length > 0)

const recognizeBtnText = computed(() => {
  if (loading.value && pipelineStep.value === 1) {
    if (hasBothImages.value) return '智能分离中...'
    if (hasAnyImage.value) return 'OCR识别中...'
    return 'AI分析中...'
  }
  if (hasBothImages.value) return '智能分离'
  if (hasAnyImage.value) return 'OCR 识别'
  if (formData.value.question) return 'AI 分析'
  return '请先上传图片或输入题目'
})

// ====== 生命周期 ======
onMounted(() => {
  loadSubjects()
  if (props.item) {
    loadEditData()
  }
  document.addEventListener('paste', onPaste)
})

onUnmounted(() => {
  document.removeEventListener('paste', onPaste)
})

watch(() => props.item, (newItem) => {
  if (newItem) loadEditData()
}, { deep: true })

// 对话框关闭时重置表单，保证下次打开是空白状态
watch(dialogVisible, (val) => {
  if (!val) {
    resetForm()
  }
})

// ====== 数据加载 ======
async function loadSubjects(stageFilter) {
  try {
    const { getSubjects } = await import('@/api/index')
    const stageMap = { '小学': 'primary', '初中': 'middle', '高中': 'high' }
    const stageParam = stageFilter ? (stageMap[stageFilter] || stageFilter) : undefined
    const res = await getSubjects(stageParam)
    const allSubjects = Array.isArray(res) ? res : (res.data || [])
    subjects.value = allSubjects
  } catch (error) {
    console.error('加载科目失败:', error)
    ElMessage.error('加载科目失败')
  }
}

// 学段变更：重新加载对应学段的科目，清空已选科目和知识点
function onStageChange(stage) {
  formData.value.subject_id = ''
  formData.value.knowledge_point_ids = []
  knowledgePoints.value = []
  if (stage) {
    loadSubjects(stage)
  } else {
    loadSubjects()
  }
}

// 科目变更：加载知识点，并自动设置学段
function onSubjectChange(subjectId) {
  formData.value.knowledge_point_ids = []
  if (subjectId) {
    loadKnowledgePoints(subjectId)
    // 如果还没选学段，根据所选科目自动设置
    const selectedSubject = subjects.value.find(s => s.id === subjectId)
    if (selectedSubject && !formData.value.stage) {
      const stageReverseMap = { 'primary': '小学', 'middle': '初中', 'high': '高中' }
      formData.value.stage = stageReverseMap[selectedSubject.stage] || ''
    }
  } else {
    knowledgePoints.value = []
  }
}

async function loadKnowledgePoints(subjectId) {
  if (!subjectId) return
  kpLoading.value = true
  knowledgePoints.value = []
  try {
    const { getKnowledgePoints } = await import('@/api/index')
    const res = await getKnowledgePoints(subjectId)
    knowledgePoints.value = Array.isArray(res) ? res : (res.data || [])
    if (knowledgePoints.value.length === 0) {
      ElMessage.info('该科目暂无知识点，可手动输入')
    }
  } catch (error) {
    console.error('加载知识点失败:', error)
    ElMessage.error('加载知识点失败')
  } finally {
    kpLoading.value = false
  }
}

function loadEditData() {
  if (!props.item) return
  isEdit.value = true
  editId.value = props.item.id
  pipelineStep.value = 3 // 编辑模式直接到完成态

  // 从 subject_stage 反推学段
  const stageReverseMap = { 'primary': '小学', 'middle': '初中', 'high': '高中' }
  const stageValue = props.item.stage || stageReverseMap[props.item.subject_stage] || ''

  const parseJSONArr = (v) => { if (Array.isArray(v)) return v; if (typeof v === 'string') { try { const p = JSON.parse(v); return Array.isArray(p) ? p : []; } catch { return []; } } return []; }

  formData.value = {
    stage: stageValue,
    subject_id: props.item.subject_id || '',
    knowledge_point_ids: parseJSONArr(props.item.knowledge_point_ids),
    question: props.item.question || '',
    image_description: props.item.image_description || '',
    my_answer: props.item.my_answer || '',
    correct_answer: props.item.correct_answer || '',
    question_type: props.item.question_type || '',
    analysis: props.item.analysis || '',
    mistake_analysis: props.item.mistake_analysis || ''
  }

  formTags.value = parseJSONArr(props.item.exam_tags)
  formHints.value = parseJSONArr(props.item.solution_hints)
  formDifficulties.value = parseJSONArr(props.item.difficulty_points)
  formMistakes.value = parseJSONArr(props.item.mistake_points)

  questionImages.value = []
  answerImages.value = []
  originalFiles.value = {}

  if (props.item.image_url) {
    const url = props.item.image_url
    questionImages.value.push({ url })
    originalFiles.value[url] = null
  }
  if (props.item.my_answer_image_url) {
    const url = props.item.my_answer_image_url
    answerImages.value.push({ url })
    originalFiles.value[url] = null
  }

  // 编辑模式：根据学段筛选科目后加载知识点
  if (stageValue) {
    loadSubjects(stageValue)
  }
  if (props.item.subject_id) {
    loadKnowledgePoints(props.item.subject_id)
  }
}

// ====== 图片处理 ======
function handleQuestionImageChange(file, fileList) {
  questionImages.value = fileList
  if (file.raw) originalFiles.value[file.url] = file.raw
}
function handleQuestionImageRemove(file) {
  const idx = questionImages.value.findIndex(item => item.url === file.url)
  if (idx > -1) {
    questionImages.value.splice(idx, 1)
    delete originalFiles.value[file.url]
  }
}
function handleAnswerImageChange(file, fileList) {
  answerImages.value = fileList
  if (file.raw) originalFiles.value[file.url] = file.raw
}
function handleAnswerImageRemove(file) {
  const idx = answerImages.value.findIndex(item => item.url === file.url)
  if (idx > -1) {
    answerImages.value.splice(idx, 1)
    delete originalFiles.value[file.url]
  }
}

function previewImage(url) {
  previewUrl.value = url
  showViewer.value = true
}

// === 拖拽上传 ===
function onDragOver(e, type) {
  e.dataTransfer.dropEffect = 'copy'
  if (type === 'question') dragActiveQuestion.value = true
  else dragActiveAnswer.value = true
}
function onDragLeave(e, type) {
  if (type === 'question') dragActiveQuestion.value = false
  else dragActiveAnswer.value = false
}
function onDrop(e, type) {
  if (type === 'question') dragActiveQuestion.value = false
  else dragActiveAnswer.value = false
  const files = e.dataTransfer.files
  if (!files || files.length === 0) return
  for (const file of files) {
    if (!file.type.startsWith('image/')) continue
    addImageFile(file, type)
  }
}

// === 截图粘贴 ===
function onPaste(e) {
  const items = e.clipboardData?.items
  if (!items) return
  for (const item of items) {
    if (item.type.startsWith('image/')) {
      e.preventDefault()
      const file = item.getAsFile()
      if (file) addImageFile(file, pasteTarget.value)
      return
    }
  }
}

function addImageFile(file, type) {
  const maxCount = type === 'question' ? 5 : 3
  const list = type === 'question' ? questionImages : answerImages
  if (list.value.length >= maxCount) {
    ElMessage.warning(type === 'question' ? '题目图最多5张' : '学生答案图最多3张')
    return
  }
  const url = URL.createObjectURL(file)
  list.value.push({ url, name: file.name, status: 'ready' })
  originalFiles.value[url] = file
}

function setPasteTarget(type) {
  pasteTarget.value = type
}

// ====== 阶段1: Qwen-VL 视觉识别 ======
async function startRecognize() {
  // 无图片也无题目文字，无法识别
  if (!hasAnyImage.value && !formData.value.question) {
    ElMessage.warning('请先上传图片或输入题目内容')
    return
  }

  loading.value = true
  pipelineStep.value = 1
  loadingText.value = 'Qwen-VL 正在识别图片内容...'

  try {
    let recognizeData = null

    if (hasBothImages.value) {
      // ===== 双图模式：题目图 + 答案图 =====
      // 多张题目图 + 多张答案图：逐张识别题目图拼接，再识别答案图拼接
      const qTextParts = []
      const aTextParts = []
      let mergedData = {}

      // 逐张识别题目图
      for (let i = 0; i < questionImages.value.length; i++) {
        loadingText.value = `Qwen-VL 识别题目图 ${i + 1}/${questionImages.value.length}...`
        const file = await getImageFile(questionImages.value[i])
        const res = await recognizeSingleImageAll(file)
        const data = res.data || res
        if (data.question_text || data.question) {
          qTextParts.push(data.question_text || data.question || '')
        }
        // 取最后一张的元数据（科目、知识点等）作为主数据
        mergedData = data
      }

      // 逐张识别答案图
      for (let i = 0; i < answerImages.value.length; i++) {
        loadingText.value = `Qwen-VL 识别答案图 ${i + 1}/${answerImages.value.length}...`
        const file = await getImageFile(answerImages.value[i])
        const res = await recognizeAndAnalyze(file)
        const data = res.data || res
        if (data.my_answer || data.user_answer) {
          aTextParts.push(data.my_answer || data.user_answer || '')
        }
      }

      // 合并结果：拼接题目和答案文字
      recognizeData = {
        ...mergedData,
        question_text: qTextParts.filter(Boolean).join('\n\n') || mergedData.question_text,
        my_answer: aTextParts.filter(Boolean).join('\n\n') || mergedData.my_answer
      }

    } else if (hasAnyImage.value) {
      // ===== 单类图模式：只有题目图或只有答案图 =====
      const imgList = questionImages.value.length > 0 ? questionImages.value : answerImages.value
      const imgType = questionImages.value.length > 0 ? 'question' : 'answer'

      if (imgList.length === 1) {
        // 单张图 → 直接用对应API
        const file = await getImageFile(imgList[0])
        if (imgType === 'question') {
          const res = await recognizeSingleImageAll(file)
          recognizeData = res.data || res
        } else {
          const res = await recognizeAndAnalyze(file)
          recognizeData = res.data || res
        }
      } else {
        // 多张图 → 逐张识别，拼接文字
        const textParts = []
        let mergedData = {}

        for (let i = 0; i < imgList.length; i++) {
          loadingText.value = `Qwen-VL 识别${imgType === 'question' ? '题目' : '答案'}图 ${i + 1}/${imgList.length}...`
          const file = await getImageFile(imgList[i])
          let res
          if (imgType === 'question') {
            res = await recognizeSingleImageAll(file)
          } else {
            res = await recognizeAndAnalyze(file)
          }
          const data = res.data || res
          const text = imgType === 'question'
            ? (data.question_text || data.question || '')
            : (data.my_answer || data.user_answer || '')
          if (text) textParts.push(text)
          mergedData = data
        }

        // 合并
        recognizeData = {
          ...mergedData,
          [imgType === 'question' ? 'question_text' : 'my_answer']: textParts.filter(Boolean).join('\n\n')
        }
      }
    }

    // 回填识别结果到表单
    if (recognizeData) {
      fillRecognizeResult(recognizeData)
    }

    // 如果没有图片但有题目文字，直接进入阶段2
    if (!hasAnyImage.value && formData.value.question) {
      await startDeepAnalysisInternal()
    } else if (recognizeData) {
      // 识别成功后自动进入阶段2
      ElMessage.success('识别完成，正在进入深度分析...')
      await startDeepAnalysisInternal()
    }
  } catch (error) {
    console.error('识别失败:', error)
    ElMessage.error('识别失败: ' + (error.message || '请检查网络或手动填写'))
    pipelineStep.value = 0
  } finally {
    loading.value = false
    loadingText.value = ''
  }
}

// 回填识别结果
function fillRecognizeResult(data) {
  // 题目和答案
  if (data.question_text) formData.value.question = data.question_text
  if (data.question) formData.value.question = data.question // recognizeSingleImageAll 用 question
  if (data.image_description) formData.value.image_description = data.image_description

  // 学生答案：仅当AI识别出学生手写答案且没有与正确答案重复时填入
  // 防止AI将正确答案误填为学生答案
  const aiMyAnswer = data.my_answer || data.user_answer || ''
  const aiCorrectAnswer = data.correct_answer || ''
  if (aiMyAnswer && aiMyAnswer.trim()) {
    // 如果学生答案与正确答案完全相同，很可能是AI误识别，不填入学生答案
    if (aiCorrectAnswer && aiMyAnswer.trim() === aiCorrectAnswer.trim()) {
      // 不填入学生答案，只保留正确答案
    } else {
      formData.value.my_answer = aiMyAnswer
    }
  }

  // 正确答案：始终填入（来自AI识别或DeepSeek推断）
  if (data.correct_answer) formData.value.correct_answer = data.correct_answer

  // 科目和知识点（subject_id/knowledge_point_id 为有效正整数时才填入）
  if (data.subject_id && data.subject_id > 0) {
    formData.value.subject_id = data.subject_id
    loadKnowledgePoints(data.subject_id)
  }
  if (data.knowledge_point_id && data.knowledge_point_id > 0) {
    setTimeout(() => { formData.value.knowledge_point_ids = [data.knowledge_point_id] }, 500)
  }
  // 知识点名称匹配
  if (data.knowledge_point_guess && formData.value.knowledge_point_ids.length === 0) {
    matchKnowledgePointByName(data.knowledge_point_guess)
  }

  // 题型和考点
  if (data.question_type) formData.value.question_type = data.question_type
  if (data.exam_tags?.length > 0) formTags.value = data.exam_tags

  // 识别阶段可能已包含分析结果（recognizeAndAnalyze 和 recognizeQuestionAndAnswer 包含 DeepSeek 分析）
  if (data.analysis) formData.value.analysis = data.analysis
  if (data.solution_hints?.length > 0) formHints.value = data.solution_hints
  if (data.difficulty_points?.length > 0) formDifficulties.value = data.difficulty_points
  if (data.mistake_points?.length > 0) formMistakes.value = data.mistake_points
  if (data.mistake_analysis) formData.value.mistake_analysis = data.mistake_analysis

  // 更新图片URL（后端保存后返回的路径）
  if (data.image_url && questionImages.value.length > 0 && !originalFiles.value[questionImages.value[0].url]) {
    // 后端已保存图片，记录URL用于提交
    originalFiles.value['__backend_question_url__'] = data.image_url
  }
  if (data.my_answer_image_url && answerImages.value.length > 0 && !originalFiles.value[answerImages.value[0].url]) {
    originalFiles.value['__backend_answer_url__'] = data.my_answer_image_url
  }
}

// ====== 阶段2: DeepSeek 深度分析 ======
async function startDeepAnalysis() {
  if (!formData.value.question) {
    ElMessage.warning('请先输入或识别题目内容')
    return
  }
  loading.value = true
  pipelineStep.value = 2
  try {
    await startDeepAnalysisInternal()
  } finally {
    loading.value = false
    loadingText.value = ''
  }
}

async function startDeepAnalysisInternal() {
  if (!formData.value.question) return

  pipelineStep.value = 2
  loadingText.value = 'DeepSeek 正在深度分析错因和解题思路...'

  try {
    const { aiAnalyzeWrongQuestion } = await import('@/api/index')
    const res = await aiAnalyzeWrongQuestion({
      question_text: formData.value.question,
      image_url: '',
      subject: getSubjectName(),
      user_answer: formData.value.my_answer,
      correct_answer: formData.value.correct_answer
    })

    const data = res.data || res || {}

    // 回填分析结果（用户主动点"深度分析"，始终用最新AI结果覆盖）
    if (data.analysis) formData.value.analysis = data.analysis
    if (data.solution_hints?.length > 0) formHints.value = data.solution_hints
    if (data.difficulty_points?.length > 0) formDifficulties.value = data.difficulty_points
    if (data.mistake_points?.length > 0) formMistakes.value = data.mistake_points
    if (data.mistake_analysis) formData.value.mistake_analysis = data.mistake_analysis

    // 自动填写正确答案（DeepSeek 分析中推断出的正确答案）
    if (data.correct_answer) {
      formData.value.correct_answer = data.correct_answer
    }

    // 自动填写科目（subject_id 为有效正整数时才填入）
    if (data.subject_id && data.subject_id > 0) {
      formData.value.subject_id = data.subject_id
      loadKnowledgePoints(data.subject_id)
    }
    // 自动填写知识点（knowledge_point_id 为有效正整数时才填入）
    if (data.knowledge_point_id && data.knowledge_point_id > 0) {
      // 等待知识点列表加载完成后再设置
      await new Promise(r => setTimeout(r, 600))
      if (formData.value.knowledge_point_ids.length === 0) {
        formData.value.knowledge_point_ids = [data.knowledge_point_id]
      }
    }
    // 知识点名称匹配（如果ID未匹配上，尝试通过名称查找）
    if (data.knowledge_point_guess && formData.value.knowledge_point_ids.length === 0) {
      matchKnowledgePointByName(data.knowledge_point_guess)
    }
    // 考点标签
    if (data.exam_tags?.length > 0) formTags.value = data.exam_tags

    pipelineStep.value = 3
    ElMessage.success('深度分析完成，请检查并修改')
  } catch (error) {
    console.error('深度分析失败:', error)
    ElMessage.warning('深度分析失败，可手动填写或稍后重试')
    pipelineStep.value = 3 // 仍允许保存
  }
}

function getSubjectName() {
  const sub = subjects.value.find(s => s.id === formData.value.subject_id)
  return sub ? sub.name : ''
}

// 通过名称模糊匹配知识点
async function matchKnowledgePointByName(name) {
  if (!name || !formData.value.subject_id) return
  // 确保知识点已加载
  if (knowledgePoints.value.length === 0 || kpLoading.value) {
    await loadKnowledgePoints(formData.value.subject_id)
  }
  // 额外等待确保列表渲染
  await new Promise(r => setTimeout(r, 300))
  const kp = knowledgePoints.value.find(k => {
    const kpName = k.title || k.name || ''
    return kpName.includes(name) || name.includes(kpName)
  })
  if (kp && formData.value.knowledge_point_ids.length === 0) {
    formData.value.knowledge_point_ids = [kp.id]
  }
}

// ====== 图片工具 ======
async function getImageFile(imgItem) {
  // 优先用原始File对象
  const file = imgItem.file || originalFiles.value[imgItem.url]
  if (file) return file
  // 从URL转为File
  const response = await fetch(imgItem.url)
  const blob = await response.blob()
  const filename = imgItem.url.split('/').pop() || 'image.jpg'
  return new File([blob], filename, { type: blob.type || 'image/jpeg' })
}

// ====== 标签操作 ======
function addTagItem(list, inputRef) {
  const val = inputRef.value.trim()
  if (val && !list.value.includes(val)) {
    list.value.push(val)
    inputRef.value = ''
  }
}
function removeTagItem(list, item) {
  const idx = list.value.indexOf(item)
  if (idx > -1) list.value.splice(idx, 1)
}

function addTag() { addTagItem(formTags, newTag) }
function removeTag(tag) { removeTagItem(formTags, tag) }
function addHint() { addTagItem(formHints, newHint) }
function removeHint(hint) { removeTagItem(formHints, hint) }
function addDifficulty() { addTagItem(formDifficulties, newDifficulty) }
function removeDifficulty(d) { removeTagItem(formDifficulties, d) }
function addMistake() { addTagItem(formMistakes, newMistake) }
function removeMistake(m) { removeTagItem(formMistakes, m) }

// ====== 重置表单 ======
function resetForm() {
  formData.value = {
    stage: '',
    subject_id: '',
    knowledge_point_ids: [],
    question: '',
    image_description: '',
    my_answer: '',
    correct_answer: '',
    question_type: '',
    analysis: '',
    mistake_analysis: ''
  }
  questionImages.value = []
  answerImages.value = []
  originalFiles.value = {}
  formTags.value = []
  newTag.value = ''
  formHints.value = []
  newHint.value = ''
  formDifficulties.value = []
  newDifficulty.value = ''
  formMistakes.value = []
  newMistake.value = ''
  pipelineStep.value = 0
  isEdit.value = false
  editId.value = null
  loading.value = false
  loadingText.value = ''
  knowledgePoints.value = []
}

// ====== 保存错题 ======
async function saveWrongQuestion() {
  if (!formData.value.question) {
    ElMessage.error('请输入题目内容')
    return
  }
  if (!formData.value.subject_id) {
    ElMessage.error('请选择科目')
    return
  }

  saving.value = true
  try {
    // 检查是否有需要上传的新文件
    const hasNewQuestionImages = questionImages.value.some(img => img.file || originalFiles.value[img.url])
    const hasNewAnswerImages = answerImages.value.some(img => img.file || originalFiles.value[img.url])
    const hasFiles = hasNewQuestionImages || hasNewAnswerImages

    // 构建数据对象（兼容 JSON 和 FormData 两种提交方式）
    const payload = {
      subject_id: formData.value.subject_id || null,
      knowledge_point_id: formData.value.knowledge_point_ids?.length > 0 ? formData.value.knowledge_point_ids[0] : null,
      knowledge_point_ids: JSON.stringify(formData.value.knowledge_point_ids || []),
      question: formData.value.question || '',
      image_description: formData.value.image_description || '',
      my_answer: formData.value.my_answer || '',
      correct_answer: formData.value.correct_answer || '',
      analysis: formData.value.analysis || '',
      mistake_analysis: formData.value.mistake_analysis || '',
      exam_tags: JSON.stringify(formTags.value || []),
      solution_hints: JSON.stringify(formHints.value || []),
      difficulty_points: JSON.stringify(formDifficulties.value || []),
      mistake_points: JSON.stringify(formMistakes.value || []),
      image_url: hasFiles ? '' : (isEdit.value ? null : ''),
      my_answer_image_url: hasFiles ? '' : (isEdit.value ? null : ''),
    }

    if (hasFiles) {
      // 有文件：使用 FormData 提交
      const f = new FormData()
      // 追加所有字段
      for (const [key, value] of Object.entries(payload)) {
        if (value !== null && value !== undefined) {
          f.append(key, String(value))
        }
      }
      // 题目图片
      for (const img of questionImages.value) {
        const file = img.file || originalFiles.value[img.url]
        if (file) f.append('image', file)
      }
      // 答案图片
      for (const img of answerImages.value) {
        const file = img.file || originalFiles.value[img.url]
        if (file) f.append('my_answer_image', file)
      }

      if (isEdit.value) {
        await updateWrongQuestion(editId.value, f)
        ElMessage.success('修改成功')
      } else {
        await createWrongQuestion(f)
        ElMessage.success('添加成功')
      }
    } else {
      // 无文件：使用 JSON 提交（当前后端支持 JSON body）
      if (isEdit.value) {
        await updateWrongQuestion(editId.value, payload)
        ElMessage.success('修改成功')
      } else {
        await createWrongQuestion(payload)
        ElMessage.success('添加成功')
      }
    }

    resetForm()
    emit('success')
  } catch (error) {
    console.error('保存失败:', error)
    // 打印 FastAPI 422 验证错误详情
    if (error.response?.status === 422) {
      const detail = error.response.data
      console.error('422 验证错误详情:', JSON.stringify(detail, null, 2))
      const fieldErrors = detail?.error?.details?.errors || detail?.detail || []
      const msgs = fieldErrors.map(e => `${e.field || e.loc?.join('.')}: ${e.message || e.msg}`).join('; ')
      ElMessage.error('验证失败: ' + (msgs || JSON.stringify(detail)))
    } else {
      ElMessage.error('保存失败，请重试')
    }
  } finally {
    saving.value = false
  }
}
</script>

<style scoped>
/* 对话框整体 */
.add-wq-dialog :deep(.el-dialog__body) { padding: 16px 20px; }
.dialog-content { max-height: 72vh; overflow-y: auto; }

/* ====== 流水线步骤条 ====== */
.pipeline-bar {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0;
  margin-bottom: 20px;
  padding: 12px 24px;
  background: linear-gradient(135deg, #f0f5ff 0%, #f8f0ff 100%);
  border-radius: 12px;
}
.pipe-step {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  color: #c0c4cc;
  transition: all 0.3s;
}
.pipe-step.active { color: #409eff; }
.pipe-step.done { color: #67c23a; }
.pipe-dot {
  width: 24px; height: 24px;
  border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  font-size: 12px; font-weight: 600;
  background: #e4e7ed; color: #fff;
  transition: all 0.3s;
}
.pipe-step.active .pipe-dot { background: #409eff; }
.pipe-step.done .pipe-dot { background: #67c23a; }
.pipe-tag {
  font-size: 10px;
  padding: 1px 6px;
  border-radius: 4px;
  background: #ecf5ff;
  color: #409eff;
  font-weight: 500;
}
.pipe-step.active .pipe-tag { background: #409eff; color: #fff; }
.pipe-step.done .pipe-tag { background: #67c23a; color: #fff; }
.pipe-line {
  width: 60px; height: 2px;
  background: #e4e7ed;
  margin: 0 8px;
  transition: all 0.3s;
}
.pipe-line.active { background: #67c23a; }

/* ====== 区域标题 ====== */
.section-title {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 16px 0 12px;
  padding-bottom: 8px;
  border-bottom: 1px solid #ebeef5;
  font-size: 14px;
  font-weight: 600;
  color: #303133;
}
.section-title .el-icon { color: #409eff; font-size: 18px; }
.section-desc {
  font-size: 12px;
  font-weight: normal;
  color: #909399;
  margin-left: 4px;
}
.btn-analyze {
  margin-left: auto;
}

/* ====== 识别操作行 ====== */
.action-row {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 14px;
  padding: 10px 14px;
  background: #fafcff;
  border: 1px dashed #d9ecff;
  border-radius: 8px;
}
.btn-recognize {
  min-width: 140px;
}
.action-tip {
  font-size: 12px;
  color: #909399;
}

/* 紧凑表单 */
.compact-form :deep(.el-form-item) { margin-bottom: 12px; }
.compact-form :deep(.el-form-item__label) { font-size: 13px; padding-right: 4px; }
.compact-form :deep(.el-form-item__content) { font-size: 13px; }
.compact-form :deep(.el-textarea__inner) { font-size: 13px; }
.compact-form :deep(.el-input__inner) { font-size: 13px; }

/* 答案字段标签 */
.field-label {
  font-size: 12px;
  color: #606266;
  margin-bottom: 4px;
  display: flex;
  align-items: center;
  gap: 4px;
}
.label-dot {
  display: inline-block;
  width: 8px;
  height: 8px;
  border-radius: 50%;
}
.label-dot-orange { background: #e6a23c; }
.label-dot-green { background: #67c23a; }
.label-hint {
  font-size: 11px;
  color: #c0c4cc;
  font-weight: normal;
}

/* 分析整合区 */
.analysis-section {
  background: #f8f9fb;
  border-radius: 8px;
  padding: 12px 14px 4px;
  margin-bottom: 12px;
}
.analysis-section :deep(.el-form-item) { margin-bottom: 10px; }
.analysis-section :deep(.el-form-item__label) { font-size: 12px; }

/* 标签行 */
.tag-row :deep(.el-form-item__content) {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px;
}
.tag-input-sm { width: 100px; }
.tag-input-sm :deep(.el-input__inner) { font-size: 12px; height: 26px; }
.tag-input-sm :deep(.el-input__wrapper) { padding: 0 6px; }

/* 上传分组 */
.upload-group {
  min-height: 80px;
  border: 2px dashed transparent;
  border-radius: 8px;
  padding: 4px 8px;
  transition: all 0.2s;
  position: relative;
}
.upload-group.drag-active {
  border-color: #409eff;
  background: #ecf5ff;
}
.upload-label { font-size: 12px; color: #606266; margin-bottom: 4px; display: flex; align-items: center; gap: 6px; }
.upload-count { color: #909399; font-size: 11px; }
.upload-hint { color: #c0c4cc; font-size: 11px; font-weight: normal; }

/* 迷你上传 */
.mini-upload :deep(.el-upload--picture-card) { width: 72px; height: 72px; }
.mini-upload :deep(.el-upload-list__item) { width: 72px; height: 72px; }
.upload-thumb { width: 100%; height: 100%; object-fit: cover; }
.upload-actions {
  position: absolute; inset: 0;
  display: flex; align-items: center; justify-content: center; gap: 8px;
  background: rgba(0,0,0,0.5); opacity: 0; transition: opacity 0.2s;
}
.upload-actions:hover { opacity: 1; }
.upload-actions span { color: #fff; cursor: pointer; font-size: 16px; }
.hide-upload :deep(.el-upload--picture-card) { display: none; }

/* 底部按钮 */
.dialog-footer {
  margin-top: 16px;
  text-align: right;
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}

@media (max-width: 768px) {
  .add-wq-dialog { --el-dialog-padding-primary: 12px; }
  .dialog-content { padding: 0; }

  /* 流水线步骤条 */
  .pipeline-bar {
    padding: 10px 8px;
    overflow-x: visible;
    justify-content: space-around;
    gap: 0;
  }
  .pipe-step {
    flex-direction: column;
    align-items: center;
    gap: 3px;
    font-size: 12px;
    min-width: 56px;
    max-width: 80px;
    padding: 4px 2px;
    white-space: nowrap;
  }
  .pipe-step span { white-space: nowrap; font-size: 11px; }
  .pipe-tag { display: none; }
  .pipe-dot { width: 24px; height: 24px; font-size: 11px; flex-shrink: 0; }
  .pipe-line {
    width: 16px !important;
    height: 2px;
    margin: 0 2px;
    align-self: center;
    margin-bottom: 14px;
  }

  /* 区域标题 */
  .section-title { flex-wrap: wrap; gap: 4px; font-size: 13px; margin: 12px 0 8px; }
  .section-desc { width: 100%; order: 3; margin-left: 0; }

  /* 图片上传区域 — 核心修复 */
  .upload-label {
    flex-wrap: wrap;
    gap: 2px 8px;
    line-height: 1.5;
    font-size: 13px;
  }
  .upload-count { font-size: 12px; }
  .upload-hint {
    width: 100%;
    order: 3;
    font-size: 11px;
    color: #b0b3b8;
    margin-top: 2px;
  }

  /* 上传组件加大 */
  .mini-upload :deep(.el-upload--picture-card) { width: 80px; height: 80px; }
  .mini-upload :deep(.el-upload-list__item) { width: 80px; height: 80px; }
  .upload-group { min-height: auto; padding: 6px; }

  /* el-row/el-col 强制单列 */
  .add-wq-dialog :deep(.el-row) { flex-wrap: wrap !important; margin-left: 0 !important; margin-right: 0 !important; }
  .add-wq-dialog :deep(.el-col[class*="el-col-"]) {
    max-width: 100% !important;
    flex: 0 0 100% !important;
    padding-left: 0 !important;
    padding-right: 0 !important;
    margin-bottom: 14px;
  }

  /* 操作按钮行 */
  .action-row { flex-direction: column; align-items: stretch; gap: 8px; padding: 10px; }
  .btn-recognize { width: 100%; min-width: auto; }
  .action-tip { text-align: center; }

  /* 表单项 */
  .compact-form :deep(.el-form-item) { margin-bottom: 14px; }
  .compact-form :deep(.el-form-item__label) { font-size: 13px; width: 60px !important; }
  .compact-form :deep(.el-textarea__inner),
  .compact-form :deep(.el-input__inner) { font-size: 14px; }

  /* 字段标签 */
  .field-label { font-size: 13px; margin-bottom: 4px; }
  .label-hint { display: none; }

  /* 分析区 */
  .analysis-section { padding: 10px; }

  /* 底部按钮 */
  .wq-footer { padding: 12px; justify-content: center; flex-wrap: wrap; gap: 8px; }
  .dialog-footer { justify-content: center; flex-wrap: wrap; }
}
</style>
