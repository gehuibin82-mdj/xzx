<template>
  <div class="page">
    <div class="page-header">
      <h2 class="page-title">📝 题库管理</h2>
      <div class="header-actions">
        <el-button type="success" @click="openImportDialog">
          <el-icon><Upload /></el-icon> 批量导入
        </el-button>
        <el-button type="primary" @click="openAddDialog">
          <el-icon><Plus /></el-icon> 添加题目
        </el-button>
      </div>
    </div>

    <!-- 筛选栏 -->
    <div class="filter-bar">
      <el-select v-model="filter.stage" placeholder="全部学段" clearable style="width:120px" @change="onStageFilterChange">
        <el-option label="小学" value="primary" />
        <el-option label="初中" value="middle" />
        <el-option label="高中" value="high" />
      </el-select>
      <el-select v-model="filter.subjectId" placeholder="全部科目" clearable style="width:140px" @change="onSubjectFilterChange">
        <el-option v-for="s in filteredSubjects" :key="s.id" :label="s.name" :value="s.id" />
      </el-select>
      <el-select
        v-model="filter.knowledgePointId"
        placeholder="全部知识点"
        clearable
        style="width:180px"
        :disabled="!filter.subjectId"
      >
        <el-option v-for="kp in knowledgePoints" :key="kp.id" :label="kp.title" :value="kp.id" />
      </el-select>
      <el-select v-model="filter.questionType" placeholder="全部题型" clearable style="width:120px">
        <el-option label="单选" value="single_choice" />
        <el-option label="多选" value="multi_choice" />
        <el-option label="判断" value="true_false" />
        <el-option label="填空" value="fill_blank" />
        <el-option label="计算" value="calculation" />
      </el-select>
      <el-select v-model="filter.difficulty" placeholder="全部难度" clearable style="width:120px">
        <el-option v-for="n in 5" :key="n" :label="`${n}星`" :value="n" />
      </el-select>
      <el-input
        v-model="filter.keyword"
        placeholder="搜索题目内容..."
        clearable
        style="width:200px"
        :prefix-icon="Search"
        @keyup.enter="loadQuestions"
      />
      <el-button type="primary" @click="loadQuestions">筛选</el-button>
      <el-button @click="resetFilter">重置</el-button>
    </div>

    <!-- 题目列表 -->
    <el-table :data="questions" stripe border v-loading="tableLoading" class="question-table">
      <el-table-column prop="id" label="ID" width="60" />
      <el-table-column label="学段" width="80">
        <template #default="{ row }">
          <el-tag size="small" :type="stageTagType(row)">{{ getStageLabel(row) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="科目" width="80">
        <template #default="{ row }">
          {{ row.subject_name || getSubjectName(row.subject_id) }}
        </template>
      </el-table-column>
      <el-table-column label="知识点" width="130" show-overflow-tooltip>
        <template #default="{ row }">
          {{ row.knowledge_point_title || '-' }}
        </template>
      </el-table-column>
      <el-table-column label="题型" width="80" align="center">
        <template #default="{ row }">
          <el-tag :type="typeTagMap[row.question_type] || 'info'" size="small">
            {{ typeLabelMap[row.question_type] || row.question_type }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="难度" width="100" align="center">
        <template #default="{ row }">
          <span v-for="n in 5" :key="n" class="star" :class="{ filled: n <= row.difficulty }">★</span>
        </template>
      </el-table-column>
      <el-table-column label="题目" min-width="200" show-overflow-tooltip>
        <template #default="{ row }">
          <MarkdownKatex :content="row.question_text" inline />
        </template>
      </el-table-column>
      <el-table-column label="状态" width="80" align="center">
        <template #default="{ row }">
          <el-tag :type="row.is_active ? 'success' : 'danger'" size="small">
            {{ row.is_active ? '启用' : '禁用' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="220" fixed="right">
        <template #default="{ row }">
          <el-button size="small" type="primary" @click="openEditDialog(row)">编辑</el-button>
          <el-popconfirm
            :title="row.is_active ? '确定禁用该题目吗？' : '确定启用该题目吗？'"
            @confirm="toggleActive(row)"
          >
            <template #reference>
              <el-button size="small" :type="row.is_active ? 'warning' : 'success'">
                {{ row.is_active ? '禁用' : '启用' }}
              </el-button>
            </template>
          </el-popconfirm>
          <el-popconfirm title="确定删除该题目吗？删除后将无法恢复。" @confirm="handleDelete(row)">
            <template #reference>
              <el-button size="small" type="danger">删除</el-button>
            </template>
          </el-popconfirm>
        </template>
      </el-table-column>
    </el-table>

    <!-- 分页 -->
    <div class="pagination-wrap">
      <el-pagination
        v-model:current-page="filter.page"
        v-model:page-size="filter.pageSize"
        :total="total"
        :page-sizes="[20, 50, 100]"
        layout="total, sizes, prev, pager, next, jumper"
        @current-change="loadQuestions"
        @size-change="loadQuestions"
      />
    </div>

    <!-- 新增/编辑弹窗 -->
    <el-dialog
      v-model="editDialogVisible"
      :title="isEditing ? '编辑题目' : '添加题目'"
      :width="isMobile ? '98%' : '680px'"
      :fullscreen="isMobile"
      destroy-on-close
      :close-on-click-modal="false"
    >
      <el-form :model="form" label-width="90px" :rules="formRules" ref="formRef">
        <!-- 学段 → 科目 二级联动 -->
        <el-form-item label="学段" prop="stage">
          <el-select v-model="form.stage" placeholder="请选择学段" style="width:100%" @change="onFormStageChange" :disabled="isEditing">
            <el-option label="小学" value="primary" />
            <el-option label="初中" value="middle" />
            <el-option label="高中" value="high" />
          </el-select>
        </el-form-item>
        <el-form-item label="科目" prop="subjectId">
          <el-select v-model="form.subjectId" placeholder="请先选择学段" style="width:100%" @change="onFormSubjectChange" :disabled="isEditing">
            <el-option v-for="s in formSubjects" :key="s.id" :label="s.name" :value="s.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="知识点">
          <el-select
            v-model="form.knowledgePointId"
            placeholder="可选，关联知识点"
            clearable
            style="width:100%"
            :disabled="!form.subjectId"
            filterable
          >
            <el-option v-for="kp in formKnowledgePoints" :key="kp.id" :label="kp.title" :value="kp.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="题型" prop="questionType">
          <el-select v-model="form.questionType" placeholder="请选择题型" style="width:100%" @change="onTypeChange">
            <el-option label="单选题" value="single_choice" />
            <el-option label="多选题" value="multi_choice" />
            <el-option label="判断题" value="true_false" />
            <el-option label="填空题" value="fill_blank" />
            <el-option label="计算题" value="calculation" />
          </el-select>
        </el-form-item>
        <el-form-item label="难度" prop="difficulty">
          <el-rate v-model="form.difficulty" :max="5" show-text :texts="['入门','简单','中等','困难','挑战']" />
        </el-form-item>
        <el-form-item label="题目内容" prop="questionText">
          <el-input ref="questionTextInput" v-model="form.questionText" type="textarea" :rows="3" placeholder="支持 LaTeX 数学公式，如 $x^2+2x+1=0$、$\frac{a}{b}$" />
          <MathSymbolPanel @insert="(d) => insertToField('questionText', d)" />
        </el-form-item>

        <!-- 题目图片 -->
        <el-form-item label="题目图片">
          <div class="question-img-upload">
            <input ref="qImgInput" type="file" accept="image/*" style="display:none" @change="onQuestionImageSelected" />
            <template v-if="!form.imageUrl">
              <el-button :icon="Upload" @click="$refs.qImgInput.click()">上传图片</el-button>
              <span class="img-tip">支持 JPG/PNG/GIF，几何题、图表题建议上传配图</span>
            </template>
            <template v-else>
              <div class="img-preview-row">
                <el-image :src="imgSrc(form.imageUrl)" fit="contain" style="max-height:200px;max-width:400px;border-radius:8px" />
                <el-button type="danger" size="small" circle @click="form.imageUrl = ''"><el-icon><Delete /></el-icon></el-button>
              </div>
            </template>
          </div>
        </el-form-item>

        <!-- 选项区：单选/多选 -->
        <template v-if="form.questionType === 'single_choice' || form.questionType === 'multi_choice'">
          <el-form-item label="选项" required>
            <div class="options-editor">
              <div v-for="(opt, idx) in form.options" :key="idx" class="option-row">
                <el-tag class="option-key">{{ opt.option_key }}</el-tag>
                <el-input ref="optionTextInput" v-model="opt.option_text" placeholder="选项内容（支持 $LaTeX$ 公式）" style="flex:1" />
                <el-switch
                  v-model="opt.is_correct"
                  active-text="正确"
                  inactive-text=""
                  style="margin-left:8px"
                />
                <el-button
                  v-if="form.questionType === 'multi_choice' || form.options.length > 2"
                  :icon="Delete"
                  circle
                  size="small"
                  type="danger"
                  plain
                  style="margin-left:8px"
                  @click="form.options.splice(idx, 1); reindexOptions()"
                />
              </div>
              <el-button
                v-if="form.options.length < 6"
                type="primary"
                plain
                size="small"
                @click="addOption"
                style="margin-top:8px"
              >+ 添加选项</el-button>
              <div class="option-hint" v-if="form.questionType === 'single_choice'">
                单选题必须且只能标记一个正确选项
              </div>
              <div class="option-hint" v-else>
                多选题至少标记两个正确选项
              </div>
            </div>
          </el-form-item>
        </template>

        <!-- 选项区：判断题（自动生成） -->
        <template v-if="form.questionType === 'true_false'">
          <el-form-item label="正确选项">
            <el-radio-group v-model="form.trueFalseAnswer">
              <el-radio value="A">A：正确</el-radio>
              <el-radio value="B">B：错误</el-radio>
            </el-radio-group>
          </el-form-item>
        </template>

        <!-- 选项区：填空题/计算题（答案输入） -->
        <template v-if="form.questionType === 'fill_blank' || form.questionType === 'calculation'">
          <el-form-item :label="form.questionType === 'calculation' ? '计算答案' : '正确答案'">
            <el-input v-model="form.fillBlankAnswer" :placeholder="form.questionType === 'calculation' ? '请输入计算结果（如：42或x=3）' : '请输入正确答案（如：42）'" />
          </el-form-item>
        </template>

        <el-form-item label="解析">
          <el-input ref="explanationInput" v-model="form.explanation" type="textarea" :rows="2" placeholder="题目解析（可选，支持 $LaTeX$ 公式）" />
          <MathSymbolPanel @insert="(d) => insertToField('explanation', d)" />
        </el-form-item>
        <el-form-item label="标签">
          <el-input v-model="form.tags" placeholder="标签，逗号分隔（可选）" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editDialogVisible = false">关闭</el-button>
        <el-button type="primary" @click="handleSave" :loading="saving">
          {{ isEditing ? '保存修改' : '添加并继续' }}
        </el-button>
        <el-button v-if="!isEditing" type="success" @click="handleSave(true)" :loading="saving">
          添加并关闭
        </el-button>
      </template>
    </el-dialog>

    <!-- 批量导入弹窗 -->
    <el-dialog
      v-model="importDialogVisible"
      title="批量导入题目"
      :width="isMobile ? '96%' : '620px'"
      :fullscreen="isMobile"
      destroy-on-close
    >
      <div class="import-content">
        <!-- 顶部操作 -->
        <div class="import-top-actions">
          <el-button type="primary" plain size="small" @click="handleDownloadTemplate">
            <el-icon><Download /></el-icon> 下载 Excel 模板
          </el-button>
        </div>

        <!-- 格式选项卡 -->
        <el-tabs v-model="importTab" style="margin-bottom:8px">
          <el-tab-pane label="Excel 格式（推荐）" name="excel" />
          <el-tab-pane label="JSON 格式" name="json" />
          <el-tab-pane label="CSV 格式" name="csv" />
        </el-tabs>

        <!-- Excel 说明 -->
        <el-alert v-if="importTab === 'excel'" type="success" :closable="false" show-icon style="margin-bottom:12px">
          <template #default>
            推荐使用 Excel 导入！<strong>先下载模板</strong>，按格式填写后上传。<br>
            支持学段+科目名称匹配（无需填ID），自动识别题型和正确答案。
          </template>
        </el-alert>

        <!-- JSON 说明 -->
        <el-alert v-if="importTab === 'json'" type="info" :closable="false" show-icon style="margin-bottom:12px">
          <template #default>
            上传 JSON 数组文件，每条记录字段：<br>
            <code>subject_id</code>（必填）、<code>question_type</code>（必填）、<code>question_text</code>（必填）、<code>difficulty</code>（1-5）、<code>options</code>（数组）<br>
            可选：<code>knowledge_point_id</code>、<code>explanation</code>、<code>tags</code>
          </template>
        </el-alert>

        <!-- CSV 说明 -->
        <el-alert v-if="importTab === 'csv'" type="info" :closable="false" show-icon style="margin-bottom:12px">
          <template #default>
            上传 CSV 文件，列顺序（首行为表头）：<br>
            <code>subject_id, knowledge_point_id, question_type, question_text, difficulty, explanation, tags, option_A, option_B, option_C, option_D, correct_answer</code>
          </template>
        </el-alert>

        <el-upload
          ref="uploadRef"
          :auto-upload="false"
          :accept="acceptTypes"
          :limit="1"
          :on-change="onFileChange"
          :on-exceed="() => ElMessage.warning('只能上传一个文件')"
          drag
        >
          <el-icon class="el-icon--upload"><Upload /></el-icon>
          <div class="el-upload__text">将文件拖到此处，或 <em>点击选择</em></div>
          <template #tip>
            <div class="el-upload__tip">{{ acceptTip }}</div>
          </template>
        </el-upload>

        <!-- 导入结果 -->
        <div v-if="importResult" class="import-result">
          <el-result
            :icon="importResult.error_count === 0 ? 'success' : 'warning'"
            :title="importResult.message"
            :sub-title="`成功 ${importResult.success_count} 条，失败 ${importResult.error_count} 条`"
          />
          <div v-if="importResult.errors && importResult.errors.length > 0" class="import-errors">
            <el-collapse>
              <el-collapse-item title="查看失败详情">
                <div v-for="(err, idx) in importResult.errors" :key="idx" class="error-item">
                  第 {{ err.index || err.row }} 条：{{ err.error }}
                </div>
              </el-collapse-item>
            </el-collapse>
          </div>
        </div>
      </div>
      <template #footer>
        <el-button @click="importDialogVisible = false">{{ importResult ? '关闭' : '取消' }}</el-button>
        <el-button
          v-if="!importResult"
          type="primary"
          @click="handleImport"
          :loading="importing"
          :disabled="!importFile"
        >开始导入</el-button>
        <el-button
          v-else
          type="primary"
          @click="importResult = null; importFile = null"
        >继续导入</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted, onUnmounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Plus, Upload, Delete, Search, Download } from '@element-plus/icons-vue'
import MathSymbolPanel from '@/components/MathSymbolPanel.vue'
import MarkdownKatex from '@/components/MarkdownKatex.vue'
import {
  getSubjects, getSubjectsGrouped, getKnowledgePoints,
  getQuestions, createQuestion, updateQuestion,
  deleteQuestion, batchImportQuestions, batchImportQuestionsCSV,
  batchImportQuestionsExcel, downloadQuestionTemplate,
  uploadImage
} from '@/api/index.js'

// ========== 常量 ==========
const typeLabelMap = {
  single_choice: '单选', multi_choice: '多选',
  true_false: '判断', fill_blank: '填空', calculation: '计算',
}
const typeTagMap = {
  single_choice: '', multi_choice: 'success',
  true_false: 'warning', fill_blank: 'danger', calculation: '',
}

// 响应式检测
const isMobile = ref(window.innerWidth < 768)
function checkMobile() { isMobile.value = window.innerWidth < 768 }
onMounted(() => {
  window.addEventListener('resize', checkMobile)
})
onUnmounted(() => {
  window.removeEventListener('resize', checkMobile)
})

const stageLabels = { primary: '小学', middle: '初中', high: '高中' }

// ========== 列表状态 ==========
const subjectsGrouped = ref({ primary: [], middle: [], high: [] })
const allSubjects = ref([])
const knowledgePoints = ref([])
const questions = ref([])
const total = ref(0)
const tableLoading = ref(false)

const filter = reactive({
  stage: null,
  subjectId: null,
  knowledgePointId: null,
  questionType: null,
  difficulty: null,
  keyword: '',
  page: 1,
  pageSize: 20,
})

/** 筛选栏：按学段过滤科目列表 */
const filteredSubjects = computed(() => {
  if (!filter.stage) return allSubjects.value
  return allSubjects.value.filter(s => s.stage === filter.stage)
})

/** 获取行数据的学段 */
function getStageLabel(row) {
  if (row.subject_name) {
    // 从 allSubjects 中找 stage
    const s = allSubjects.value.find(s => s.name === row.subject_name)
    if (s) return stageLabels[s.stage] || ''
  }
  if (row.subject_id) {
    const s = allSubjects.value.find(s => s.id === row.subject_id)
    if (s) return stageLabels[s.stage] || ''
  }
  return ''
}

function stageTagType(row) {
  const label = getStageLabel(row)
  if (label === '小学') return ''
  if (label === '初中') return 'success'
  if (label === '高中') return 'warning'
  return 'info'
}

// ========== 编辑弹窗状态 ==========
const editDialogVisible = ref(false)
const isEditing = ref(false)
const editingId = ref(null)
const saving = ref(false)
const formRef = ref(null)

const defaultForm = () => ({
  stage: '',
  subjectId: null,
  knowledgePointId: null,
  questionType: 'single_choice',
  difficulty: 3,
  questionText: '',
  explanation: '',
  tags: '',
  imageUrl: '',
  options: [
    { option_key: 'A', option_text: '', is_correct: false },
    { option_key: 'B', option_text: '', is_correct: false },
    { option_key: 'C', option_text: '', is_correct: false },
    { option_key: 'D', option_text: '', is_correct: false },
  ],
  trueFalseAnswer: 'A',
  fillBlankAnswer: '',
})

const form = ref(defaultForm())
const formKnowledgePoints = ref([])

/** 表单中按学段过滤的科目列表 */
const formSubjects = computed(() => {
  if (!form.value.stage) return []
  return subjectsGrouped.value[form.value.stage] || []
})

const formRules = {
  stage: [{ required: true, message: '请选择学段', trigger: 'change' }],
  subjectId: [{ required: true, message: '请选择科目', trigger: 'change' }],
  questionType: [{ required: true, message: '请选择题型', trigger: 'change' }],
  difficulty: [{ required: true, message: '请选择难度', trigger: 'change' }],
  questionText: [{ required: true, message: '请输入题目内容', trigger: 'blur' }],
}

// ========== 批量导入状态 ==========
const importDialogVisible = ref(false)
const importTab = ref('excel')  // excel | json | csv
const importFile = ref(null)
const importFileContent = ref([])
const importing = ref(false)
const importResult = ref(null)
const uploadRef = ref(null)

const acceptTypes = computed(() => {
  if (importTab.value === 'excel') return '.xlsx,.xls'
  if (importTab.value === 'json') return '.json'
  return '.csv'
})
const acceptTip = computed(() => {
  if (importTab.value === 'excel') return '仅支持 .xlsx 文件（推荐）'
  if (importTab.value === 'json') return '仅支持 .json 文件'
  return '仅支持 .csv 文件'
})

// ========== 方法 ==========

const BASE_URL = import.meta.env.VITE_API_BASE_URL || ''

/** 图片 URL 补全 */
function imgSrc(url) {
  if (!url) return ''
  if (url.startsWith('http')) return url
  if (url.startsWith('/uploads')) return url  // nginx 直接服务
  return BASE_URL + url
}

/** 题目图片上传 */
async function onQuestionImageSelected(e) {
  const file = e.target.files[0]
  if (!file) return
  try {
    const res = await uploadImage(file)
    form.value.imageUrl = res.url
    ElMessage.success('图片上传成功')
  } catch (err) {
    ElMessage.error('图片上传失败：' + (err.message || err))
  }
  e.target.value = ''
}

/** 向指定字段插入数学符号（LaTeX） */
function insertToField(field, { latex }) {
  const wrapped = `$${latex}$`
  if (field === 'questionText' || field === 'explanation') {
    form.value[field] = (form.value[field] || '') + wrapped
  }
}

/** 获取科目名 */
function getSubjectName(id) {
  const s = allSubjects.value.find(s => s.id === id)
  return s ? s.name : '-'
}

/** 加载科目列表（分组 + 扁平） */
async function loadSubjects() {
  try {
    const res = await getSubjectsGrouped()
    subjectsGrouped.value = res || { primary: [], middle: [], high: [] }
    // 构建扁平列表
    allSubjects.value = [
      ...(res.primary || []),
      ...(res.middle || []),
      ...(res.high || []),
    ]
  } catch (e) {
    console.error('获取科目失败:', e)
  }
}

/** 筛选栏：学段变更 → 清空科目 */
function onStageFilterChange() {
  filter.subjectId = null
  filter.knowledgePointId = null
  knowledgePoints.value = []
  filter.page = 1
  loadQuestions()
}

/** 筛选栏：科目变更 → 加载知识点 */
async function onSubjectFilterChange() {
  filter.knowledgePointId = null
  knowledgePoints.value = []
  if (!filter.subjectId) return
  try {
    const res = await getKnowledgePoints(filter.subjectId)
    knowledgePoints.value = Array.isArray(res) ? res : (res.data || [])
  } catch (e) {
    console.error('获取知识点失败:', e)
  }
  filter.page = 1
  loadQuestions()
}

/** 加载题目列表 */
async function loadQuestions() {
  tableLoading.value = true
  try {
    const params = {
      page: filter.page,
      page_size: filter.pageSize,
    }
    if (filter.subjectId) params.subject_id = filter.subjectId
    if (filter.knowledgePointId) params.knowledge_point_id = filter.knowledgePointId
    if (filter.questionType) params.question_type = filter.questionType
    if (filter.difficulty) params.difficulty = filter.difficulty
    if (filter.keyword) params.keyword = filter.keyword

    const res = await getQuestions(params)
    questions.value = res.items || []
    total.value = res.total || 0
  } catch (e) {
    const msg = e.response?.data?.detail || '获取题目列表失败'
    ElMessage.error(msg)
  } finally {
    tableLoading.value = false
  }
}

/** 重置筛选 */
function resetFilter() {
  filter.stage = null
  filter.subjectId = null
  filter.knowledgePointId = null
  filter.questionType = null
  filter.difficulty = null
  filter.keyword = ''
  filter.page = 1
  knowledgePoints.value = []
  loadQuestions()
}

/** 表单：学段变更 → 清空科目和知识点 */
function onFormStageChange() {
  form.value.subjectId = null
  form.value.knowledgePointId = null
  formKnowledgePoints.value = []
}

/** 表单：科目变更 */
async function onFormSubjectChange() {
  form.value.knowledgePointId = null
  formKnowledgePoints.value = []
  if (!form.value.subjectId) return
  try {
    const res = await getKnowledgePoints(form.value.subjectId)
    formKnowledgePoints.value = Array.isArray(res) ? res : (res.data || [])
  } catch (e) {
    console.error('获取知识点失败:', e)
  }
}

/** 表单：题型变更 → 重置选项 */
function onTypeChange() {
  const type = form.value.questionType
  if (type === 'single_choice' || type === 'multi_choice') {
    form.value.options = [
      { option_key: 'A', option_text: '', is_correct: false },
      { option_key: 'B', option_text: '', is_correct: false },
      { option_key: 'C', option_text: '', is_correct: false },
      { option_key: 'D', option_text: '', is_correct: false },
    ]
  }
  if (type === 'true_false') {
    form.value.trueFalseAnswer = 'A'
  }
  if (type === 'fill_blank' || type === 'calculation') {
    form.value.fillBlankAnswer = ''
  }
}

/** 重新编排选项 key */
function reindexOptions() {
  const keys = 'ABCDEF'
  form.value.options.forEach((opt, idx) => {
    opt.option_key = keys[idx]
  })
}

/** 添加选项 */
function addOption() {
  const keys = 'ABCDEF'
  const nextKey = keys[form.value.options.length] || String.fromCharCode(65 + form.value.options.length)
  form.value.options.push({ option_key: nextKey, option_text: '', is_correct: false })
}

/** 打开新增弹窗 */
function openAddDialog() {
  isEditing.value = false
  editingId.value = null
  form.value = defaultForm()
  formKnowledgePoints.value = []
  editDialogVisible.value = true
}

/** 打开编辑弹窗 */
async function openEditDialog(row) {
  isEditing.value = true
  editingId.value = row.id
  try {
    // 从列表数据填充基本信息
    // 编辑时需要反推 stage
    let stage = ''
    const sub = allSubjects.value.find(s => s.id === row.subject_id)
    if (sub) stage = sub.stage

    form.value = {
      stage: stage,
      subjectId: row.subject_id,
      knowledgePointId: row.knowledge_point_id || null,
      questionType: row.question_type,
      difficulty: row.difficulty || 3,
      questionText: row.question_text,
      explanation: row.explanation || '',
      tags: row.tags || '',
      imageUrl: row.image_url || '',
      options: (row.options || []).map(o => ({
        option_key: o.option_key,
        option_text: o.option_text,
        is_correct: !!o.is_correct,
      })),
      trueFalseAnswer: '',
      fillBlankAnswer: '',
    }
    // 加载表单知识点列表
    if (row.subject_id) {
      try {
        const res = await getKnowledgePoints(row.subject_id)
        formKnowledgePoints.value = Array.isArray(res) ? res : (res.data || [])
      } catch (e) { /* ignore */ }
    }
    // 判断题：找出正确选项
    if (row.question_type === 'true_false') {
      const correct = row.options?.find(o => o.is_correct)
      form.value.trueFalseAnswer = correct ? correct.option_key : 'A'
    }
    // 填空题：从选项中取答案
    if (row.question_type === 'fill_blank' || row.question_type === 'calculation') {
      const correct = row.options?.find(o => o.is_correct)
      form.value.fillBlankAnswer = correct ? correct.option_text : ''
    }
    editDialogVisible.value = true
  } catch (e) {
    ElMessage.error('加载题目详情失败')
  }
}

/**
 * 保存题目
 * @param {boolean} closeAfter - 新增模式下是否关闭弹窗（默认false=连续添加）
 */
async function handleSave(closeAfter = false) {
  if (!formRef.value) return
  try {
    await formRef.value.validate()
  } catch {
    return
  }

  // 选项验证
  const type = form.value.questionType
  if (type === 'single_choice' || type === 'multi_choice') {
    const filled = form.value.options.filter(o => o.option_text.trim())
    if (filled.length < 2) {
      ElMessage.warning('至少需要填写2个选项')
      return
    }
    const correct = filled.filter(o => o.is_correct)
    if (type === 'single_choice' && correct.length !== 1) {
      ElMessage.warning('单选题必须且只能标记一个正确选项')
      return
    }
    if (type === 'multi_choice' && correct.length < 2) {
      ElMessage.warning('多选题至少需要标记两个正确选项')
      return
    }
  }
  if ((type === 'fill_blank' || type === 'calculation') && !form.value.fillBlankAnswer.trim()) {
    ElMessage.warning('请输入正确答案')
    return
  }

  saving.value = true
  try {
    const payload = {
      subject_id: form.value.subjectId,
      knowledge_point_id: form.value.knowledgePointId || null,
      question_type: form.value.questionType,
      question_text: form.value.questionText,
      difficulty: form.value.difficulty,
      explanation: form.value.explanation,
      image_url: form.value.imageUrl || '',
      tags: form.value.tags,
    }

    // 选项
    if (type === 'single_choice' || type === 'multi_choice') {
      payload.options = form.value.options.filter(o => o.option_text.trim()).map(o => ({
        option_key: o.option_key,
        option_text: o.option_text,
        is_correct: o.is_correct,
      }))
    } else if (type === 'true_false') {
      payload.options = [
        { option_key: 'A', option_text: '正确', is_correct: form.value.trueFalseAnswer === 'A' },
        { option_key: 'B', option_text: '错误', is_correct: form.value.trueFalseAnswer === 'B' },
      ]
    } else if (type === 'fill_blank' || type === 'calculation') {
      payload.options = [
        { option_key: 'A', option_text: form.value.fillBlankAnswer, is_correct: true },
      ]
    }

    if (isEditing.value) {
      await updateQuestion(editingId.value, payload)
      ElMessage.success('题目更新成功')
      editDialogVisible.value = false
    } else {
      await createQuestion(payload)
      ElMessage.success('题目添加成功！继续添加下一题')
      // 重置表单但保留学段和科目（连续添加）
      const keepStage = form.value.stage
      const keepSubjectId = form.value.subjectId
      const keepKP = formKnowledgePoints.value
      form.value = defaultForm()
      form.value.stage = keepStage
      form.value.subjectId = keepSubjectId
      formKnowledgePoints.value = keepKP

      if (closeAfter) {
        editDialogVisible.value = false
      } else {
        // 聚焦到题目内容输入框
        setTimeout(() => {
          const input = document.querySelector('.el-dialog__body textarea')
          if (input) input.focus()
        }, 200)
      }
    }
    loadQuestions()
  } catch (e) {
    const msg = e.response?.data?.detail || (e.response?.data?.message) || '保存失败'
    ElMessage.error(msg)
  } finally {
    saving.value = false
  }
}

/** 切换启用/禁用 */
async function toggleActive(row) {
  try {
    await updateQuestion(row.id, { is_active: !row.is_active })
    ElMessage.success(row.is_active ? '题目已禁用' : '题目已启用')
    loadQuestions()
  } catch (e) {
    ElMessage.error('操作失败')
  }
}

/** 删除题目 */
async function handleDelete(row) {
  try {
    await deleteQuestion(row.id)
    ElMessage.success('题目已删除')
    loadQuestions()
  } catch (e) {
    ElMessage.error('删除失败')
  }
}

// ========== 批量导入 ==========

function openImportDialog() {
  importResult.value = null
  importFile.value = null
  importFileContent.value = []
  importTab.value = 'excel'
  importDialogVisible.value = true
}

function onFileChange(file) {
  importFile.value = file.raw
  if (importTab.value === 'json') {
    const reader = new FileReader()
    reader.onload = (e) => {
      try {
        const data = JSON.parse(e.target.result)
        importFileContent.value = Array.isArray(data) ? data : [data]
        ElMessage.success(`已读取 ${importFileContent.value.length} 条记录`)
      } catch {
        ElMessage.error('JSON 文件格式错误，请检查文件内容')
        importFile.value = null
      }
    }
    reader.readAsText(file.raw)
  } else {
    ElMessage.success(`已选择文件：${file.name}`)
  }
}

async function handleImport() {
  if (!importFile.value) {
    ElMessage.warning('请先选择文件')
    return
  }
  importing.value = true
  try {
    let res
    if (importTab.value === 'excel') {
      res = await batchImportQuestionsExcel(importFile.value)
    } else if (importTab.value === 'csv') {
      res = await batchImportQuestionsCSV(importFile.value)
    } else {
      if (!importFileContent.value.length) {
        ElMessage.warning('JSON 文件内容为空或格式错误')
        return
      }
      res = await batchImportQuestions(importFileContent.value)
    }
    importResult.value = res
    if (res.error_count === 0) {
      ElMessage.success('全部导入成功！')
      loadQuestions()
    } else {
      ElMessage.warning(`部分导入失败，请查看详情`)
      loadQuestions()
    }
  } catch (e) {
    const msg = e.response?.data?.detail || '导入失败'
    ElMessage.error(msg)
  } finally {
    importing.value = false
  }
}

/** 下载 Excel 模板 */
async function handleDownloadTemplate() {
  try {
    const res = await downloadQuestionTemplate()
    // res 是一个 Blob（因 responseType: 'blob'）
    const url = window.URL.createObjectURL(new Blob([res]))
    const link = document.createElement('a')
    link.href = url
    link.setAttribute('download', '题目导入模板.xlsx')
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    window.URL.revokeObjectURL(url)
    ElMessage.success('模板下载成功')
  } catch (e) {
    ElMessage.error('模板下载失败：' + (e.message || e))
  }
}

// ========== 生命周期 ==========
onMounted(() => {
  loadSubjects()
  loadQuestions()
})
</script>

<style scoped>
.page { padding: 24px; }
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}
.page-title {
  font-size: 22px;
  color: #2d5a27;
}
.header-actions {
  display: flex;
  gap: 8px;
}

/* 筛选栏 */
.filter-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 16px;
  padding: 16px 20px;
  background: var(--bg-card);
  border-radius: 12px;
  box-shadow: var(--shadow-card);
  align-items: center;
  width: 240px;
  min-width: 240px;
  max-width: 100%;
  box-sizing: border-box;
}

@media (min-width: 769px) {
  .filter-bar {
    width: auto;
    max-width: 100%;
  }
}

/* 表格 */
.question-table {
  width: 100%;
}

.star {
  font-size: 14px;
  color: #ddd;
  margin-right: 1px;
}
.star.filled {
  color: #FFB800;
}

/* 分页 */
.pagination-wrap {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}

/* 选项编辑器 */
.options-editor {
  width: 100%;
}

.option-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
}

.question-img-upload {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.question-img-upload .img-tip {
  font-size: 12px;
  color: #909399;
}

.img-preview-row {
  display: flex;
  align-items: flex-start;
  gap: 8px;
}

.option-key {
  width: 28px;
  height: 28px;
  border-radius: 6px;
  background: #f0f0f0;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
  font-size: 13px;
  color: #333;
  flex-shrink: 0;
}

.option-hint {
  font-size: 12px;
  color: var(--text-hint);
  margin-top: 4px;
}

/* 批量导入 */
.import-content {
  padding: 4px;
}

.import-top-actions {
  display: flex;
  justify-content: flex-end;
  margin-bottom: 8px;
}

.import-result {
  margin-top: 16px;
}

.error-item {
  padding: 6px 0;
  color: #f56c6c;
  font-size: 13px;
  border-bottom: 1px dashed #f0f0f0;
}

/* 响应式 */
@media (max-width: 768px) {
  .page { padding: 12px; }
  .filter-bar { flex-direction: column; align-items: stretch; }
  .filter-bar .el-select,
  .filter-bar .el-input { width: 100% !important; }
  .filter-bar > * { margin-bottom: 6px !important; }
  .page-header { flex-direction: column; gap: 12px; align-items: flex-start; }
  .header-actions { width: 100%; display: flex; gap: 8px; }
  .header-actions .el-button { flex: 1; }
  /* 表格操作列适配 */
  .question-table :deep(th), .question-table :deep(td) { padding-left: 6px !important; padding-right: 6px !important; font-size: 12px; }
}
@media (max-width: 480px) {
  .option-row { flex-wrap: wrap; gap: 4px !important; }
}
</style>
