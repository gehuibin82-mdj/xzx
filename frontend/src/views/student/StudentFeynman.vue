<template>
  <div class="page">
    <div class="page-header">
      <h2 class="page-title">费曼笔记</h2>
      <el-button type="primary" @click="newRecord">
        <el-icon><Plus /></el-icon> 新建笔记
      </el-button>
    </div>

    <el-alert class="feynman-tip" :closable="false" type="success" show-icon>
      <template #title>
        <strong>费曼学习法：</strong>
        ① 阅读知识点 → ② 语音/文字复述 → ③ 找薄弱环节 → ④ 自评打分
      </template>
    </el-alert>

    <!-- 加载状态 -->
    <el-skeleton :loading="loading" animated>
      <template #template>
        <el-row :gutter="16">
          <el-col :span="12" v-for="i in 4" :key="i">
            <el-card class="record-card">
              <el-skeleton-item variant="h3" style="width: 70%" />
              <el-skeleton-item variant="text" style="margin-top: 12px" />
              <el-skeleton-item variant="text" style="width: 90%" />
              <el-skeleton-item variant="rect" style="height: 60px; margin-top: 12px" />
            </el-card>
          </el-col>
        </el-row>
      </template>
      
      <template #default>
        <!-- 笔记列表 -->
        <div v-if="records.length === 0" class="empty">
          <el-empty description="还没有费曼笔记，点击右上角开始学习吧！" />
        </div>
        <el-row :gutter="16" v-else>
      <el-col :span="12" v-for="record in records" :key="record.id">
        <el-card class="record-card" shadow="hover">
          <div class="record-header">
            <span class="record-title">{{ record.knowledge_point_title || '未命名知识点' }}</span>
            <el-tag :type="stepTagType(record.step)" size="small">
              {{ record.step >= 4 ? '已完成 ✓' : `第 ${record.step} 步 / 4步` }}
            </el-tag>
          </div>
          <el-progress
            :percentage="(Math.min(record.step, 4) / 4) * 100"
            :color="record.step >= 4 ? '#67c23a' : '#409eff'"
            :stroke-width="6"
            style="margin-bottom:10px"
          />
          <p class="record-content">{{ record.explanation || '（暂无内容）' }}</p>
          <div class="record-weak" v-if="record.weak_points">
            <el-icon color="#e6a23c"><WarnTriangleFilled /></el-icon>
            <span>薄弱点：{{ record.weak_points }}</span>
          </div>
          <!-- 自评分 -->
          <div class="record-score" v-if="record.self_score">
            <span class="score-label">自评：</span>
            <el-rate :model-value="record.self_score / 2" disabled show-score :max="5" score-template="{value}" />
          </div>
          <div class="record-footer">
            <span class="record-date">{{ formatDate(record.created_at) }}</span>
            <div class="record-actions">
              <el-button v-if="record.step < 4" size="small" type="primary" @click="continueRecord(record)">
                继续学习
              </el-button>
              <el-button size="small" @click="editContent(record)">
                <el-icon><Edit /></el-icon> 编辑
              </el-button>
              <el-popconfirm title="确定删除这条笔记吗？" confirm-button-text="删除" cancel-button-text="取消" @confirm="deleteRecord(record.id)">
                <template #reference>
                  <el-button size="small" type="danger"><el-icon><Delete /></el-icon></el-button>
                </template>
              </el-popconfirm>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- ===== 费曼流程全屏抽屉 ===== -->
    <el-drawer
      v-model="drawerVisible"
      :title="drawerTitle"
      direction="rtl"
      size="680px"
      :close-on-click-modal="false"
      :before-close="handleDrawerClose"
    >
      <!-- 步骤进度条 -->
      <div class="step-bar">
        <el-steps :active="currentStep - 1" finish-status="success" align-center>
          <el-step title="阅读" description="理解知识点" />
          <el-step title="复述" description="语音输出" />
          <el-step title="薄弱点" description="找差距" />
          <el-step title="自评" description="打分" />
        </el-steps>
      </div>

      <!-- ---- 第1步：展示原文 + 倒计时 ---- -->
      <div v-if="currentStep === 1" class="step-content">
        <div class="step-label">
          <el-icon color="#409eff"><Reading /></el-icon>
          <span>仔细阅读，理解这个知识点</span>
        </div>

        <el-card class="kp-content-card">
          <div class="kp-title">{{ currentKpTitle }}</div>
          <div class="kp-body">{{ currentKpContent }}</div>
        </el-card>

        <!-- 倒计时 -->
        <div class="countdown-wrap">
          <div class="countdown-label">阅读计时</div>
          <div class="countdown-display" :class="{ warning: countdownSec <= 30 }">
            {{ formatCountdown(countdownSec) }}
          </div>
          <div class="countdown-controls">
            <el-radio-group v-model="countdownMinutes" size="small" @change="resetCountdown" :disabled="countdownRunning">
              <el-radio-button :value="2">2分钟</el-radio-button>
              <el-radio-button :value="3">3分钟</el-radio-button>
              <el-radio-button :value="5">5分钟</el-radio-button>
            </el-radio-group>
            <el-button size="small" :type="countdownRunning ? 'warning' : 'primary'" @click="toggleCountdown" style="margin-left:10px">
              {{ countdownRunning ? '暂停' : (countdownSec < countdownMinutes * 60 ? '继续' : '开始计时') }}
            </el-button>
            <el-button size="small" @click="resetCountdown" :disabled="countdownRunning">重置</el-button>
          </div>
          <div v-if="countdownDone" class="countdown-done">
            <el-icon color="#67c23a"><CircleCheck /></el-icon> 阅读时间到！可以进入下一步了
          </div>
        </div>

        <div class="step-footer">
          <el-button @click="drawerVisible = false">取消</el-button>
          <el-button type="primary" @click="goStep(2)">
            已读完，开始复述 →
          </el-button>
        </div>
      </div>

      <!-- ---- 第2步：隐藏原文 + 语音复述 ---- -->
      <div v-if="currentStep === 2" class="step-content">
        <div class="step-label">
          <el-icon color="#67c23a"><Microphone /></el-icon>
          <span>合上书本，用自己的话复述这个知识点</span>
        </div>

        <el-alert
          title="原文已隐藏，不要偷看！尽力用自己的语言表达。"
          type="warning" show-icon :closable="false"
          style="margin-bottom:16px"
        />

        <div class="voice-section">
          <div class="voice-hint">
            <el-icon><Microphone /></el-icon>
            点击录音，说出你的理解（使用 Edge 浏览器可实时转文字）
          </div>
          <VoiceInput
            v-model="form.explanation"
            :show-transcript="true"
            :rows="6"
            @recorded="onStep2Recorded"
          />
        </div>

        <div class="step-footer">
          <el-button @click="goStep(1)">← 返回阅读</el-button>
          <el-button type="primary" :disabled="!form.explanation.trim()" @click="saveStep(2)">
            保存复述，找薄弱点 →
          </el-button>
        </div>
      </div>

      <!-- ---- 第3步：左右对比 + 薄弱点录音 ---- -->
      <div v-if="currentStep === 3" class="step-content">
        <div class="step-label">
          <el-icon color="#e6a23c"><WarnTriangleFilled /></el-icon>
          <span>对比原文和你的复述，找出薄弱点</span>
        </div>

        <div class="compare-wrap">
          <div class="compare-col">
            <div class="compare-header original">原文</div>
            <div class="compare-body">{{ currentKpContent }}</div>
          </div>
          <div class="compare-col">
            <div class="compare-header mine">我的复述</div>
            <div class="compare-body">{{ form.explanation || '（无内容）' }}</div>
          </div>
        </div>

        <div class="voice-section" style="margin-top:16px">
          <div class="voice-hint">
            <el-icon><Microphone /></el-icon>
            说出或输入你的薄弱点和不清楚的地方
          </div>
          <VoiceInput
            v-model="form.weak_points"
            :show-transcript="true"
            :rows="4"
            @recorded="onStep3Recorded"
          />
        </div>

        <div class="step-footer">
          <el-button @click="goStep(2)">← 修改复述</el-button>
          <el-button type="primary" @click="saveStep(3)">
            保存，进入自评 →
          </el-button>
        </div>
      </div>

      <!-- ---- 第4步：自评打分 ---- -->
      <div v-if="currentStep === 4" class="step-content">
        <div class="step-label">
          <el-icon color="#f56c6c"><Star /></el-icon>
          <span>诚实评估自己这次的掌握程度</span>
        </div>

        <!-- 回顾总结区 -->
        <el-card class="review-card">
          <div class="review-row">
            <span class="review-key">知识点</span>
            <span class="review-val">{{ currentKpTitle }}</span>
          </div>
          <div class="review-row">
            <span class="review-key">我的复述</span>
            <span class="review-val text-preview">{{ form.explanation }}</span>
          </div>
          <div class="review-row" v-if="form.weak_points">
            <span class="review-key">薄弱点</span>
            <span class="review-val" style="color:#e6a23c">{{ form.weak_points }}</span>
          </div>
        </el-card>

        <!-- 打分 -->
        <div class="score-wrap">
          <div class="score-title">自评分数（1-10分）</div>
          <div class="score-btns">
            <button
              v-for="n in 10" :key="n"
              class="score-btn"
              :class="{
                active: form.self_score === n,
                low: n <= 6,
                mid: n >= 7 && n <= 8,
                high: n >= 9
              }"
              @click="form.self_score = n"
            >{{ n }}</button>
          </div>
          <div class="score-hint">
            <span v-if="!form.self_score" style="color:#c0c4cc">请选择分数</span>
            <span v-else-if="form.self_score < 7" style="color:#f56c6c">
              😰 掌握不佳（{{ form.self_score }}分）→ 明天重新学习
            </span>
            <span v-else-if="form.self_score <= 8" style="color:#e6a23c">
              😐 基本掌握（{{ form.self_score }}分）→ 1天后复习
            </span>
            <span v-else-if="form.self_score === 9" style="color:#67c23a">
              😊 掌握较好（9分）→ 3天后复习
            </span>
            <span v-else style="color:#409eff">
              🌟 完全掌握（10分）→ 7天后复习
            </span>
          </div>
        </div>

        <div class="step-footer">
          <el-button @click="goStep(3)">← 修改薄弱点</el-button>
          <el-button
            type="success"
            :disabled="!form.self_score"
            :loading="saving"
            @click="completeLearning"
          >
            完成学习 🎉
          </el-button>
        </div>
      </div>

      <!-- 低分提示弹窗（通过 v-if 控制） -->
      <el-dialog
        v-model="lowScoreDialog"
        title="要加油哦！"
        width="360px"
        append-to-body
        :close-on-click-modal="false"
      >
        <div style="text-align:center; padding:10px 0">
          <div style="font-size:40px; margin-bottom:12px">😰</div>
          <p style="font-size:15px; color:#303133; margin-bottom:6px">
            自评 <b style="color:#f56c6c">{{ form.self_score }} 分</b>，还需要继续努力！
          </p>
          <p style="font-size:13px; color:#909399">已记录，明天会重新安排这个知识点的学习</p>
        </div>
        <template #footer>
          <el-button @click="handleLowScoreAgain">再来一遍</el-button>
          <el-button type="primary" @click="handleLowScoreContinue">知道了，继续</el-button>
        </template>
      </el-dialog>
    </el-drawer>

    <!-- 仅编辑内容对话框（不走流程） -->
    <el-dialog v-model="editDialogVisible" title="编辑笔记内容" width="560px" :close-on-click-modal="false">
      <el-form :model="form" label-width="80px">
        <el-form-item label="知识点">
          <span style="font-weight:bold; color:#409eff">{{ currentKpTitle }}</span>
        </el-form-item>
        <el-form-item label="我的解释">
          <el-input v-model="form.explanation" type="textarea" :rows="5" />
        </el-form-item>
        <el-form-item label="薄弱点">
          <el-input v-model="form.weak_points" type="textarea" :rows="3" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="saveEditContent">保存</el-button>
      </template>
    </el-dialog>

    <!-- 新建笔记：选知识点对话框 -->
    <el-dialog v-model="selectKpDialogVisible" title="选择知识点，开始学习" width="480px">
      <el-form label-width="80px">
        <el-form-item label="知识点">
          <el-select
            v-model="newKpId"
            placeholder="搜索或选择知识点"
            filterable
            style="width:100%"
            @change="onKpSelected"
          >
            <template v-for="stageGroup in allSubjects" :key="stageGroup.stage">
              <el-option-group
                v-for="sub in stageGroup.subjects"
                :key="sub.id"
                :label="`${stageGroup.stageLabel} · ${sub.name}`"
              >
                <el-option v-for="kp in sub.points" :key="kp.id" :label="kp.title" :value="kp.id" />
              </el-option-group>
            </template>
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="selectKpDialogVisible = false">取消</el-button>
        <el-button type="primary" :disabled="!newKpId" @click="startLearning">开始学习 →</el-button>
      </template>
    </el-dialog>
      </template>
    </el-skeleton>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRoute } from 'vue-router'
import { useUserStore } from '@/stores/user'
import {
  getFeynmanRecords,
  createFeynmanRecord,
  updateFeynmanRecord,
  deleteFeynmanRecord,
  getSubjectsGrouped,
  getKnowledgePoints
} from '@/api/index'
import { ElMessage, ElMessageBox } from 'element-plus'
import VoiceInput from '@/components/VoiceInput.vue'

const route     = useRoute()
const userStore = useUserStore()

// ======================== 数据 ========================
const loading          = ref(true)  // ✅ 新增：页面加载状态
const records          = ref([])
const allSubjects      = ref([])
const STAGE_LABELS     = { primary: '小学', middle: '初中', high: '高中' }

// 知识点内容缓存：{ [kpId]: { title, content } }
const kpCache = ref({})

// ======================== 抽屉/对话框 ========================
const drawerVisible         = ref(false)
const editDialogVisible     = ref(false)
const selectKpDialogVisible = ref(false)
const lowScoreDialog        = ref(false)
const saving                = ref(false)

// 当前流程状态
const currentStep    = ref(1)
const currentKpTitle = ref('')
const currentKpContent = ref('')
const isEditMode     = ref(false)   // true=继续已有记录

// 新建时选择的知识点
const newKpId = ref(null)

// 表单数据
const form = ref({
  id: null,
  knowledge_point_id: null,
  step: 1,
  explanation: '',
  weak_points: '',
  self_score: null
})

// 录音数据（步骤2和3各一个，暂存，暂未上传）
const step2AudioBlob = ref(null)
const step3AudioBlob = ref(null)

const drawerTitle = computed(() => {
  const stepNames = ['', '第1步：阅读知识点', '第2步：语音复述', '第3步：找薄弱点', '第4步：自评打分']
  return stepNames[currentStep.value] || '费曼学习'
})

// ======================== 倒计时 ========================
const countdownMinutes = ref(3)
const countdownSec     = ref(3 * 60)
const countdownRunning = ref(false)
const countdownDone    = ref(false)
let countdownTimer     = null

function toggleCountdown() {
  if (countdownRunning.value) {
    clearInterval(countdownTimer)
    countdownRunning.value = false
  } else {
    countdownRunning.value = true
    countdownDone.value    = false
    countdownTimer = setInterval(() => {
      if (countdownSec.value <= 0) {
        clearInterval(countdownTimer)
        countdownRunning.value = false
        countdownDone.value    = true
        return
      }
      countdownSec.value--
    }, 1000)
  }
}

function resetCountdown() {
  clearInterval(countdownTimer)
  countdownRunning.value = false
  countdownDone.value    = false
  countdownSec.value     = countdownMinutes.value * 60
}

function formatCountdown(sec) {
  const m = String(Math.floor(sec / 60)).padStart(2, '0')
  const s = String(sec % 60).padStart(2, '0')
  return `${m}:${s}`
}

onUnmounted(() => { clearInterval(countdownTimer) })

// ======================== 初始化 ========================
onMounted(async () => {
  try {
    loading.value = true
    await Promise.all([
      loadRecords(),
      loadSubjects()
    ])
    if (route.query.kpId) {
      newKpId.value = parseInt(route.query.kpId)
      await startLearning()
    }
  } catch (error) {
    console.error('初始化数据失败:', error)
    ElMessage.error('数据加载失败，请刷新页面重试')
  } finally {
    loading.value = false  // ✅ 确保loading状态关闭
  }
})

async function loadRecords() {
  records.value = await getFeynmanRecords() || []
}

async function loadSubjects() {
  allSubjects.value = []
  const grouped = await getSubjectsGrouped() || {}
  // P2 优化：所有科目的知识点并行请求，避免串行 N+1
  const stageEntries = Object.entries(grouped)
  const stageResults = await Promise.all(
    stageEntries.map(async ([stageKey, subs]) => {
      const subResults = await Promise.all(
        (subs || []).map(async (sub) => {
          const points = await getKnowledgePoints(sub.id) || []
          return { sub, points }
        })
      )
      return { stageKey, subResults }
    })
  )
  for (const { stageKey, subResults } of stageResults) {
    const stageGroup = { stage: stageKey, stageLabel: STAGE_LABELS[stageKey] || stageKey, subjects: [] }
    for (const { sub, points } of subResults) {
      if (points.length > 0) {
        stageGroup.subjects.push({ ...sub, points })
        // 缓存知识点内容
        points.forEach(p => { kpCache.value[p.id] = { title: p.title, content: p.content } })
      }
    }
    if (stageGroup.subjects.length > 0) allSubjects.value.push(stageGroup)
  }
}

// ======================== 新建流程 ========================
function newRecord() {
  newKpId.value = null
  selectKpDialogVisible.value = true
}

function onKpSelected(kpId) {
  // 检查是否已有记录
  const existing = records.value.find(r => r.knowledge_point_id === kpId)
  if (existing && existing.step < 4) {
    ElMessage.info('该知识点已有未完成笔记，将继续上次进度')
    selectKpDialogVisible.value = false
    setTimeout(() => continueRecord(existing), 100)
    newKpId.value = null
  }
}

async function startLearning() {
  if (!newKpId.value) return
  selectKpDialogVisible.value = false

  const kp = kpCache.value[newKpId.value]
  currentKpTitle.value   = kp?.title || ''
  currentKpContent.value = kp?.content || ''

  form.value = {
    id: null,
    knowledge_point_id: newKpId.value,
    step: 1,
    explanation: '',
    weak_points: '',
    self_score: null
  }
  step2AudioBlob.value = null
  step3AudioBlob.value = null
  currentStep.value    = 1
  isEditMode.value     = false
  resetCountdown()
  drawerVisible.value  = true
}

// ======================== 继续/编辑 ========================
function continueRecord(r) {
  const kp = kpCache.value[r.knowledge_point_id] || {}
  currentKpTitle.value   = r.knowledge_point_title || kp.title || ''
  currentKpContent.value = kp.content || ''

  form.value = {
    id: r.id,
    knowledge_point_id: r.knowledge_point_id,
    step: r.step,
    explanation: r.explanation || '',   // 修复：保留已有的复述内容，不再清空
    weak_points: r.weak_points || '',
    self_score: r.self_score || null
  }
  step2AudioBlob.value = null
  step3AudioBlob.value = null
  currentStep.value    = r.step
  isEditMode.value     = true
  resetCountdown()
  drawerVisible.value  = true
}

function editContent(r) {
  const kp = kpCache.value[r.knowledge_point_id] || {}
  currentKpTitle.value = r.knowledge_point_title || kp.title || ''
  form.value = {
    id: r.id,
    knowledge_point_id: r.knowledge_point_id,
    step: r.step,
    explanation: r.explanation || '',
    weak_points: r.weak_points || '',
    self_score: r.self_score || null
  }
  editDialogVisible.value = true
}

// ======================== 步骤跳转 ========================
function goStep(n) {
  currentStep.value = n
  if (n === 1) resetCountdown()
}

// ======================== 保存逻辑 ========================

// 步骤2/3 保存并推进
async function saveStep(stepNum) {
  saving.value = true
  try {
    const nextStep = stepNum + 1
    if (isEditMode.value && form.value.id) {
      await updateFeynmanRecord(form.value.id, {
        step: nextStep,
        explanation: form.value.explanation,
        weak_points: form.value.weak_points
      })
    } else {
      const res = await createFeynmanRecord({
        knowledge_point_id: form.value.knowledge_point_id,
        // user_id 已由后端从 JWT Token 自动提取，无需前端传入
        step: nextStep,
        explanation: form.value.explanation,
        weak_points: form.value.weak_points
      })
      form.value.id = res.id
      isEditMode.value = true
    }
    form.value.step = nextStep
    currentStep.value = nextStep
    await loadRecords()
    ElMessage.success(`第${stepNum}步已保存`)
  } finally {
    saving.value = false
  }
}

// 第4步：完成学习
async function completeLearning() {
  if (!form.value.self_score) return ElMessage.warning('请先打分')

  // 低分弹弹窗
  if (form.value.self_score < 7) {
    lowScoreDialog.value = true
    return
  }
  await doFinish()
}

async function doFinish() {
  saving.value = true
  try {
    await updateFeynmanRecord(form.value.id, {
      step: 4,
      explanation: form.value.explanation,
      weak_points: form.value.weak_points,
      self_score: form.value.self_score
    })
    drawerVisible.value  = false
    lowScoreDialog.value = false
    await loadRecords()

    const scoreMsg = form.value.self_score >= 9
      ? '掌握很好！已加入复习计划 🎉'
      : form.value.self_score >= 7
        ? '基本掌握，明天继续复习 📖'
        : '已记录，明天重新学习 💪'
    ElMessage({ message: scoreMsg, type: form.value.self_score >= 7 ? 'success' : 'warning', duration: 3000 })
  } finally {
    saving.value = false
  }
}

function handleLowScoreAgain() {
  lowScoreDialog.value = false
  // 重置表单，从第1步重新开始
  form.value.explanation = ''
  form.value.weak_points = ''
  form.value.self_score  = null
  currentStep.value = 1
  resetCountdown()
}

async function handleLowScoreContinue() {
  await doFinish()
}

// 仅编辑
async function saveEditContent() {
  saving.value = true
  try {
    await updateFeynmanRecord(form.value.id, {
      step: form.value.step,
      explanation: form.value.explanation,
      weak_points: form.value.weak_points
    })
    ElMessage.success('保存成功')
    editDialogVisible.value = false
    await loadRecords()
  } finally {
    saving.value = false
  }
}

// ======================== 删除 ========================
async function deleteRecord(id) {
  await deleteFeynmanRecord(id)
  await loadRecords()
  ElMessage.success('已删除')
}

// ======================== 录音回调 ========================
function onStep2Recorded(data) { step2AudioBlob.value = data?.blob || null }
function onStep3Recorded(data) { step3AudioBlob.value = data?.blob || null }

// ======================== 抽屉关闭确认 ========================
function handleDrawerClose(done) {
  if (currentStep.value >= 2 && form.value.explanation.trim()) {
    ElMessageBox.confirm('当前学习进度会保留，确定离开？', '提示', {
      confirmButtonText: '离开', cancelButtonText: '继续学习', type: 'warning'
    }).then(() => {
      clearInterval(countdownTimer)
      done()
    }).catch(() => {})
  } else {
    clearInterval(countdownTimer)
    done()
  }
}

// ======================== 工具函数 ========================
function stepTagType(step) {
  if (step >= 4) return 'success'
  if (step === 3) return 'warning'
  if (step === 2) return ''
  return 'info'
}

function formatDate(str) {
  if (!str) return ''
  return new Date(str).toLocaleDateString('zh-CN')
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
.feynman-tip { margin-bottom: 20px; }
.empty { margin-top: 60px; }

/* 笔记卡片 */
.record-card { margin-bottom: 16px; }
.record-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}
.record-title {
  font-size: 15px;
  font-weight: bold;
  color: #303133;
  flex: 1;
  margin-right: 8px;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}
.record-content {
  color: #606266;
  font-size: 13px;
  line-height: 1.6;
  max-height: 60px;
  overflow: hidden;
  margin-bottom: 8px;
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
}
.record-weak {
  display: flex;
  align-items: center;
  gap: 4px;
  color: #e6a23c;
  font-size: 12px;
  margin-bottom: 6px;
}
.record-score {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 8px;
  font-size: 12px;
}
.score-label { color: #909399; }
.record-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  border-top: 1px solid #f0f0f0;
  padding-top: 10px;
}
.record-date { font-size: 12px; color: #c0c4cc; }
.record-actions { display: flex; gap: 6px; }

/* ===== 抽屉内容 ===== */
.step-bar {
  padding: 16px 24px 8px;
  border-bottom: 1px solid #f0f0f0;
  background: #fafbfc;
}

.step-content {
  padding: 24px;
  height: calc(100vh - 160px);
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.step-label {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 15px;
  font-weight: bold;
  color: #303133;
}

/* 第1步：知识点内容 */
.kp-content-card {
  border-left: 4px solid #409eff;
  border-radius: 4px 8px 8px 4px;
}
.kp-title {
  font-size: 16px;
  font-weight: bold;
  color: #303133;
  margin-bottom: 10px;
}
.kp-body {
  font-size: 14px;
  color: #606266;
  line-height: 1.9;
  white-space: pre-wrap;
}

/* 倒计时 */
.countdown-wrap {
  background: linear-gradient(135deg, #f0f7ff, #f0fff0);
  border-radius: 12px;
  padding: 20px;
  text-align: center;
}
.countdown-label {
  font-size: 13px;
  color: #909399;
  margin-bottom: 8px;
}
.countdown-display {
  font-size: 52px;
  font-weight: bold;
  font-variant-numeric: tabular-nums;
  color: #409eff;
  letter-spacing: 2px;
  margin-bottom: 14px;
  transition: color 0.3s;
}
.countdown-display.warning {
  color: #f56c6c;
  animation: pulse 1s infinite;
}
@keyframes pulse {
  0%, 100% { transform: scale(1); }
  50%       { transform: scale(1.04); }
}
.countdown-controls {
  display: flex;
  align-items: center;
  justify-content: center;
  flex-wrap: wrap;
  gap: 8px;
}
.countdown-done {
  margin-top: 12px;
  color: #67c23a;
  font-size: 14px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
}

/* 第2/3步：语音区 */
.voice-section {
  background: #fafafa;
  border: 1px solid #e4e7ed;
  border-radius: 10px;
  padding: 16px;
}
.voice-hint {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  color: #909399;
  margin-bottom: 12px;
}

/* 第3步：对比区 */
.compare-wrap {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}
.compare-col {
  border: 1px solid #e4e7ed;
  border-radius: 10px;
  overflow: hidden;
}
.compare-header {
  font-size: 13px;
  font-weight: bold;
  padding: 8px 12px;
  text-align: center;
}
.compare-header.original { background: #ecf5ff; color: #409eff; }
.compare-header.mine     { background: #f0f9eb; color: #67c23a; }
.compare-body {
  padding: 12px;
  font-size: 13px;
  color: #606266;
  line-height: 1.8;
  white-space: pre-wrap;
  min-height: 100px;
  max-height: 220px;
  overflow-y: auto;
}

/* 第4步：回顾卡片 */
.review-card {
  background: #f8fafc;
}
.review-row {
  display: flex;
  gap: 12px;
  padding: 8px 0;
  border-bottom: 1px solid #f0f0f0;
}
.review-row:last-child { border-bottom: none; }
.review-key {
  flex-shrink: 0;
  width: 72px;
  font-size: 13px;
  color: #909399;
}
.review-val {
  font-size: 13px;
  color: #303133;
  line-height: 1.7;
}
.text-preview {
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

/* 打分区 */
.score-wrap {
  text-align: center;
  padding: 10px 0;
}
.score-title {
  font-size: 14px;
  color: #606266;
  margin-bottom: 16px;
}
.score-btns {
  display: flex;
  gap: 8px;
  justify-content: center;
  flex-wrap: wrap;
  margin-bottom: 14px;
}
.score-btn {
  width: 44px;
  height: 44px;
  border-radius: 10px;
  border: 2px solid #e4e7ed;
  background: #f5f7fa;
  font-size: 16px;
  font-weight: bold;
  cursor: pointer;
  transition: all 0.15s;
  color: #606266;
}
.score-btn:hover { transform: translateY(-3px); box-shadow: 0 4px 12px rgba(0,0,0,0.12); }
.score-btn.active.low  { border-color: #f56c6c; background: #fef0f0; color: #f56c6c; }
.score-btn.active.mid  { border-color: #e6a23c; background: #fdf6ec; color: #e6a23c; }
.score-btn.active.high { border-color: #67c23a; background: #f0f9eb; color: #67c23a; }
.score-btn.low:hover   { border-color: #f56c6c; }
.score-btn.mid:hover   { border-color: #e6a23c; }
.score-btn.high:hover  { border-color: #67c23a; }
.score-hint {
  font-size: 14px;
  min-height: 22px;
}

/* 底部操作栏 */
.step-footer {
  margin-top: auto;
  padding-top: 16px;
  border-top: 1px solid #f0f0f0;
  display: flex;
  justify-content: space-between;
  gap: 10px;
}
</style>
