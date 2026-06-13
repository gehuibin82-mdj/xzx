<template>
  <!-- 错题详情弹窗 - 费曼学习法 -->
  <el-dialog
    v-model="visible"
    width="720px"
    top="4vh"
    :close-on-click-modal="false"
    :destroy-on-close="true"
    class="wrong-question-dialog"
    append-to-body
    :show-close="false"
  >
    <!-- 自定义标题栏 -->
    <template #header>
      <div class="dialog-header-bar">
        <div class="header-left">
          <span class="question-id-badge">ID: {{ item?.id }}</span>
          <span class="question-status-badge" :class="item?.redo_count > 0 ? 'badge-redone' : 'badge-todo'">
            {{ item?.redo_count > 0 ? '已重做' : '待复习' }}
          </span>
          <span class="subject-tag">{{ item?.subject_name || '未知科目' }}</span>
          <template v-if="examTags.length > 0">
            <span v-for="tag in examTags" :key="tag" class="exam-tag">{{ tag }}</span>
          </template>
        </div>
        <el-button size="small" circle @click="close"><el-icon><Close /></el-icon></el-button>
      </div>
    </template>

    <!-- ===== 步骤进度条 ===== -->
    <div class="step-progress">
      <div
        v-for="(step, idx) in steps"
        :key="step.key"
        class="step-item"
        :class="{ 'step-active': currentStep >= idx, 'step-current': currentStep === idx }"
        @click="canGoToStep(idx) && (currentStep = idx)"
      >
        <div class="step-num">{{ idx + 1 }}</div>
        <div class="step-label">{{ step.label }}</div>
      </div>
    </div>

    <div class="dialog-body" ref="bodyRef">
      <!-- ===== 粘性置顶：题目图片 ===== -->
      <div
        v-if="item?.image_url"
        class="floating-image-container"
        :class="{ 'floating-collapsed': isImageCollapsed, 'floating-minimized': isImageMinimized }"
        @click="isImageCollapsed && (isImageCollapsed = false)"
      >
        <el-image
          :src="imgSrc(item.image_url)"
          fit="contain"
          class="floating-image"
          :preview-src-list="[imgSrc(item.image_url)]"
        />
        <div class="floating-controls">
          <el-button size="small" circle @click.stop="isImageCollapsed = !isImageCollapsed" :title="isImageCollapsed ? '展开' : '折叠'">
            <el-icon><component :is="isImageCollapsed ? ArrowDown : ArrowUp" /></el-icon>
          </el-button>
          <el-button size="small" circle @click.stop="isImageMinimized = !isImageMinimized" :title="isImageMinimized ? '还原' : '最小化'">
            <el-icon><component :is="isImageMinimized ? FullScreen : Aim" /></el-icon>
          </el-button>
        </div>
      </div>

      <!-- ===== 题目文字 ===== -->
      <div class="question-text">
        <TextFormula :content="questionText" />
      </div>

      <!-- ===== 步骤1：学习理解 ===== -->
      <div v-show="currentStep === 0" class="step-content">
        <div class="step-section-title">
          <el-icon><Reading /></el-icon>
          学习理解
          <span class="step-hint">先看懂这道题的解题思路和易错点</span>
          <!-- 历史评判记录入口 -->
          <span v-if="item?.redo_count > 0" class="history-link" @click="toggleHistory">
            <el-icon><Clock /></el-icon>
            历史评判({{ item.redo_count }})
          </span>
        </div>

        <!-- 知识点 -->
        <div v-if="knowledgePoints.length > 0" class="study-block">
          <div class="study-block-title"><el-icon><Collection /></el-icon> 关联知识点</div>
          <div class="kp-list">
            <div v-for="kp in knowledgePoints" :key="kp.id" class="kp-item" @click="goToKnowledgeById(kp.id)">
              <el-icon size="14"><Document /></el-icon>
              {{ kp.title }}
            </div>
          </div>
          <div v-if="examTags.length > 0" class="exam-tag-list">
            <span v-for="tag in examTags" :key="tag" class="tag-pill">{{ tag }}</span>
          </div>
        </div>

        <!-- 提示：缺少正确答案 -->
        <div v-if="!item?.correct_answer && !item?.correct_answer_image_url" class="study-block warning-block">
          <div class="study-block-title"><el-icon><Warning /></el-icon> 提示：缺少正确答案</div>
          <p class="warning-text">这道错题暂未填写正确答案，AI将主要根据你的讲解内容来评估理解程度。</p>
          <el-button type="primary" size="small" plain @click="showSupplementDialog = true">
            <el-icon><EditPen /></el-icon> 补充正确答案
          </el-button>
        </div>

        <!-- 解题思路 -->
        <div v-if="hints.length > 0" class="study-block">
          <div class="study-block-title"><el-icon><MagicStick /></el-icon> 解题思路</div>
          <div v-for="(hint, idx) in hints" :key="'h'+idx" class="hint-item">
            <span class="hint-index">{{ idx + 1 }}.</span>
            <TextFormula :content="hint" />
          </div>
        </div>

        <!-- 解题难点 -->
        <div v-if="difficulties.length > 0" class="study-block">
          <div class="study-block-title"><el-icon><Warning /></el-icon> 解题难点</div>
          <div v-for="(diff, idx) in difficulties" :key="'d'+idx" class="hint-item">
            <span class="diff-bullet">•</span>
            <TextFormula :content="diff" />
          </div>
        </div>

        <!-- 易错点 -->
        <div v-if="mistakes.length > 0" class="study-block">
          <div class="study-block-title"><el-icon><CircleClose /></el-icon> 易错点</div>
          <div v-for="(m, idx) in mistakes" :key="'m'+idx" class="hint-item">
            <span class="mistake-bullet">!</span>
            <TextFormula :content="m" />
          </div>
        </div>

        <!-- 错误原因分析（AI生成） -->
        <div v-if="item?.mistake_analysis" class="study-block mistake-analysis-block">
          <div class="study-block-title"><el-icon><Search /></el-icon> 为什么做错了？</div>
          <div class="analysis-text"><TextFormula :content="item.mistake_analysis" /></div>
        </div>

        <!-- 详细解析（隐藏最终答案，避免学生直接抄答案） -->
        <div v-if="item?.analysis" class="study-block">
          <div class="study-block-title"><el-icon><Document /></el-icon> 详细解析</div>
          <div class="analysis-text"><TextFormula :content="hideFinalAnswer(item.analysis)" /></div>
          <div class="analysis-hint">
            <el-icon><InfoFilled /></el-icon>
            <span>解析中的最终答案将在你重做后揭晓</span>
          </div>
        </div>

        <div v-if="!hints.length && !difficulties.length && !mistakes.length && !item?.mistake_analysis && !item?.analysis" class="study-empty">
          <el-icon size="40" color="#c0c4cc"><Document /></el-icon>
          <p>这道题暂无解题辅助信息</p>
          <p class="sub">你可以直接进入费曼讲解，用自己的话说明白</p>
        </div>

        <!-- AI引导式对话 - 底部悬浮 -->
        <div class="floating-ai-chat">
          <div class="guided-chat-section">
            <div class="guided-chat-header" @click="showGuidedChat = !showGuidedChat">
              <div class="guided-chat-title">
                <el-icon><ChatDotRound /></el-icon>
                <span>AI 引导式学习</span>
                <el-tag size="small" type="success" effect="plain">苏格拉底式提问</el-tag>
              </div>
              <el-icon class="guided-chat-toggle">
                <component :is="showGuidedChat ? ArrowUp : ArrowDown" />
              </el-icon>
            </div>
            <div v-if="showGuidedChat" class="guided-chat-body">
              <AiGuidedChat
                ref="guidedChatRef"
                :wrong-question-id="item?.id"
                :question-text="item?.question || ''"
                :user-answer="item?.my_answer || ''"
                :correct-answer="item?.correct_answer || ''"
                @chat-ended="onChatEnded"
              />
            </div>
          </div>
        </div>
      </div>

      <!-- ===== 步骤2：费曼讲解 ===== -->
      <div v-show="currentStep === 1" class="step-content">
        <div class="step-section-title">
          <el-icon><ChatDotRound /></el-icon>
          费曼讲解
          <span class="step-hint">假装向同学讲解这道题，用自己的话说明白</span>
        </div>
        <div class="feynman-tips">
          <div class="tip-item"><el-icon><InfoFilled /></el-icon> 用简单的语言，把解题思路讲清楚</div>
          <div class="tip-item"><el-icon><InfoFilled /></el-icon> 如果哪里讲不清楚，说明那里还没真正理解</div>
          <div class="tip-item"><el-icon><InfoFilled /></el-icon> 可以结合图片和公式，详细描述推理过程</div>
        </div>
        <el-input
          v-model="redoExplanation"
          type="textarea"
          :autosize="{ minRows: 6, maxRows: 15 }"
          placeholder="假如你要向一个同学讲解这道题，你会怎么讲？&#10;&#10;比如：&#10;1. 这道题考查的是什么知识点？&#10;2. 解题的关键步骤是什么？&#10;3. 容易出错的地方在哪里？&#10;4. 最终的结论是什么？"
          class="feynman-input"
        />

        <!-- 费曼讲解即时反馈 -->
        <div v-if="explanationFeedback" class="explanation-feedback-card">
          <div class="feedback-header">
            <el-icon><ChatDotRound /></el-icon>
            <span>AI 理解度检查</span>
          </div>
          <div class="feedback-body">
            <p>{{ explanationFeedback }}</p>
            <el-button type="primary" text size="small" @click="continueAfterFeedback">
              {{ feedbackSatisfied ? '好的，进入作答' : '我再完善一下讲解' }}
            </el-button>
          </div>
        </div>
      </div>

      <!-- ===== 步骤3：重新作答 ===== -->
      <div v-show="currentStep === 2" class="step-content">
        <div class="step-section-title">
          <el-icon><EditPen /></el-icon>
          重新作答
          <span class="step-hint">在理解的基础上，重新解答这道题</span>
        </div>
        <!-- 图片上传区 -->
        <div class="redo-image-upload">
          <input
            type="file"
            accept="image/*"
            capture="environment"
            ref="cameraInput"
            style="display: none"
            @change="handleCameraChange"
          />
          <el-button type="primary" plain size="small" @click="triggerCamera">
            <el-icon><Camera /></el-icon> 拍照上传答案
          </el-button>
          <el-upload
            :show-file-list="false"
            :before-upload="beforeRedoImageUpload"
            accept="image/*"
            class="album-upload"
          >
            <el-button type="default" plain size="small">
              <el-icon><Picture /></el-icon> 从相册选择
            </el-button>
          </el-upload>
          <div v-if="redoImageUrl" class="redo-image-preview">
            <el-image :src="redoImageUrl" fit="contain" style="max-height: 200px;" />
            <el-button type="danger" size="small" circle class="remove-btn" @click.stop="removeRedoImage">
              <el-icon><Close /></el-icon>
            </el-button>
          </div>
        </div>
        <!-- 文字答案输入 -->
        <el-input
          v-model="redoAnswer"
          type="textarea"
          :autosize="{ minRows: 5, maxRows: 15 }"
          :placeholder="redoImageUrl ? '可补充文字说明（可选）...' : '写下你的完整解答过程...'"
          class="feynman-input"
        />
      </div>

      <!-- ===== 步骤4：AI评判结果 ===== -->
      <div v-show="currentStep === 3" class="step-content">
        <div class="step-section-title">
          <el-icon><Star /></el-icon>
          AI 评判结果
        </div>

        <template v-if="aiResult">
          <div class="ai-result-card" :class="aiResult.is_correct ? 'result-correct' : 'result-improve'">
            <div class="result-icon">{{ aiResult.is_correct ? '✅' : '💡' }}</div>
            <div class="result-text">{{ aiResult.is_correct ? '回答正确，掌握得不错！' : '还有改进空间，继续加油！' }}</div>
          </div>

          <!-- 答案对比 -->
          <div class="ai-section answer-compare-section">
            <div class="ai-section-title">答案对比：</div>
            <div class="answer-compare-grid">
              <div class="compare-col new-answer">
                <div class="compare-header"><el-icon><EditPen /></el-icon><span>我的重做答案</span></div>
                <div class="compare-body">
                  <template v-if="item?.redo_answer">
                    <div v-if="item?.redo_answer_image_url">
                      <el-image :src="imgSrc(item.redo_answer_image_url)" fit="contain" style="max-height: 120px;" />
                    </div>
                    <div v-else class="compare-text"><TextFormula :content="item.redo_answer" /></div>
                  </template>
                  <span v-else class="empty">未填写</span>
                </div>
              </div>
              <div v-if="item?.correct_answer || item?.correct_answer_image_url" class="compare-col correct">
                <div class="compare-header"><el-icon><Check /></el-icon><span>正确答案</span></div>
                <div class="compare-body">
                  <template v-if="item?.correct_answer_image_url">
                    <el-image :src="imgSrc(item.correct_answer_image_url)" fit="contain" style="max-height: 120px;" />
                  </template>
                  <div v-if="item?.correct_answer" class="compare-text"><TextFormula :content="item.correct_answer" /></div>
                </div>
              </div>
            </div>
          </div>

          <!-- 我的讲解 -->
          <div v-if="item?.redo_explanation" class="ai-section">
            <div class="ai-section-title">我的讲解：</div>
            <div class="ai-text explanation-text"><TextFormula :content="item.redo_explanation" /></div>
          </div>

          <!-- 重做时间 -->
          <div v-if="item?.redo_at" class="ai-section redo-time-section">
            <span class="redo-time-label">最近重做：</span>
            <span class="redo-time-value">{{ formatTime(item.redo_at) }}</span>
          </div>

          <!-- 详细分析 -->
          <div class="ai-section">
            <div class="ai-section-title">AI 分析：</div>
            <div class="ai-text"><TextFormula :content="aiResult.analysis" /></div>
          </div>

          <!-- 错误定位（答错时显示） -->
          <div v-if="!aiResult.is_correct && aiResult.weakness_found?.length > 0" class="ai-section error-analysis-section">
            <div class="ai-section-title">错在哪里：</div>
            <div class="error-detail-list">
              <div v-for="(w, idx) in aiResult.weakness_found" :key="idx" class="error-detail-item">
                <span class="error-detail-index">{{ idx + 1 }}.</span>
                <span class="error-detail-text">{{ w }}</span>
              </div>
            </div>
          </div>

          <!-- 费曼讲解质量评估 -->
          <div v-if="aiResult.explanation_quality || aiResult.explanation_feedback" class="ai-section explanation-review">
            <div class="ai-section-title">讲解质量：{{ aiResult.explanation_quality || '--' }}</div>
            <div class="ai-text"><TextFormula :content="aiResult.explanation_feedback" /></div>
          </div>

          <!-- 学习建议 -->
          <div v-if="aiResult.guidance" class="ai-section guidance-section">
            <div class="ai-section-title">学习建议：</div>
            <div class="ai-text"><TextFormula :content="aiResult.guidance" /></div>
          </div>

          <div class="ai-encouragement">{{ aiResult.encouragement }}</div>

          <!-- 历史评判记录入口 -->
          <div v-if="item?.redo_count > 0" class="history-link-in-result" @click="toggleHistory">
            <el-icon><Clock /></el-icon>
            查看历史评判记录({{ item.redo_count }})
          </div>

          <!-- AI申辩对话 -->
          <AiAppealChat
            ref="appealChatRef"
            :wrong-question-id="item?.id"
            :ai-judgment="aiResult || {}"
            @appeal-ended="onAppealEnded"
            @judgment-updated="onJudgmentUpdated"
          />
        </template>

        <template v-else-if="isSubmitting">
          <div class="ai-loading">
            <el-icon class="is-loading" size="28" color="var(--el-color-primary)"><Loading /></el-icon>
            <p>AI 正在评判你的解答...</p>
          </div>
        </template>
      </div>
    </div>

    <!-- ===== 底部操作栏 ===== -->
    <template #footer>
      <div class="dialog-footer">
        <div class="footer-actions">
          <!-- 步骤1 底部 -->
          <template v-if="currentStep === 0">
            <el-button type="primary" @click="currentStep = 1">
              我看懂了，进入讲解 <el-icon><ArrowRight /></el-icon>
            </el-button>
          </template>

          <!-- 步骤2 底部 -->
          <template v-if="currentStep === 1">
            <el-button @click="currentStep = 0"><el-icon><ArrowLeft /></el-icon> 回去看解题思路</el-button>
            <el-button type="primary" @click="currentStep = 2" :disabled="!redoExplanation.trim()">
              讲解完毕，进入作答 <el-icon><ArrowRight /></el-icon>
            </el-button>
          </template>

          <!-- 步骤3 底部 -->
          <template v-if="currentStep === 2">
            <el-button @click="currentStep = 1"><el-icon><ArrowLeft /></el-icon> 回去再讲一遍</el-button>
            <el-button type="primary" @click="submitRedo" :loading="isSubmitting" :disabled="redoImageUploading || (!redoAnswer.trim() && !redoImageUrl)">
              <el-icon><Check /></el-icon> {{ redoImageUploading ? 'AI识别中...' : '提交并让AI评判' }}
            </el-button>
          </template>

          <!-- 步骤4 底部 -->
          <template v-if="currentStep === 3">
            <el-button @click="currentStep = 0"><el-icon><RefreshRight /></el-icon> 从头再来</el-button>
            <el-button v-if="reviewMode" type="primary" @click="close">继续下一题</el-button>
            <el-button v-else type="primary" @click="close">完成学习</el-button>
          </template>

          <el-button @click="close" v-if="currentStep < 3">关闭</el-button>
        </div>
      </div>
    </template>
  </el-dialog>

  <!-- 补充正确答案对话框 -->
  <el-dialog
    v-model="showSupplementDialog"
    title="补充正确答案"
    width="500px"
    :close-on-click-modal="false"
  >
    <el-form label-width="80px">
      <el-form-item label="正确答案">
        <el-input
          v-model="supplementCorrectAnswer"
          type="textarea"
          :rows="4"
          placeholder="请输入这道题的正确答案..."
        />
      </el-form-item>
      <el-form-item label="解析说明">
        <el-input
          v-model="supplementAnalysis"
          type="textarea"
          :rows="3"
          placeholder="（可选）简要说明解题思路..."
        />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="showSupplementDialog = false">取消</el-button>
      <el-button type="primary" @click="saveSupplementAnswer" :loading="isSavingSupplement">
        保存
      </el-button>
    </template>
  </el-dialog>

  <!-- 历史评判记录弹窗 -->
  <el-dialog
    v-model="showHistoryDialog"
    title="历史评判记录"
    width="600px"
    :close-on-click-modal="true"
  >
    <div v-if="redoHistoryLoading" class="history-loading-dialog">
      <el-icon class="is-loading" size="24"><Loading /></el-icon>
      <span>加载中...</span>
    </div>
    <div v-else-if="redoHistoryList.length === 0" class="history-empty-dialog">
      暂无历史评判记录
    </div>
    <div v-else class="history-dialog-list">
      <div v-for="(record, idx) in redoHistoryList" :key="record.id || idx" class="history-dialog-item">
        <div class="history-dialog-header">
          <span class="history-dialog-time">{{ record.created_at }}</span>
          <span class="history-dialog-result" :class="record.is_correct ? 'correct' : 'improve'">
            {{ record.is_correct ? '✅ 正确' : '💡 需改进' }}
          </span>
        </div>
        <div class="history-dialog-content">
          <div v-if="record.ai_analysis" class="history-ai-text">
            <TextFormula :content="record.ai_analysis" />
          </div>
          <div v-if="record.explanation" class="history-explanation">
            <div class="history-explanation-label">你的讲解：</div>
            <div class="history-explanation-text">{{ record.explanation }}</div>
          </div>
        </div>
      </div>
    </div>
  </el-dialog>
</template>

<script setup>
import { ref, computed, watch, nextTick } from 'vue'
import { ElDialog, ElImage, ElIcon, ElInput, ElButton, ElUpload, ElMessage } from 'element-plus'
import TextFormula from '@/components/TextFormula.vue'
import AiGuidedChat from '@/components/AiGuidedChat.vue'
import AiAppealChat from '@/components/student/AiAppealChat.vue'
import { uploadImage, recognizeAnswerImage, updateWrongQuestion, getWrongQuestionRedoHistory } from '@/api/index'
import {
  Search, ArrowDown, ArrowUp, Collection, Document,
  MagicStick, Warning, CircleClose, EditPen, Check, Close,
  RefreshRight, Star, ScaleToOriginal, ChatDotRound, FullScreen,
  Aim, ArrowRight, ArrowLeft, InfoFilled, Reading, Loading, Camera, Picture, Clock
} from '@element-plus/icons-vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  item: { type: Object, default: () => ({}) },
  aiResult: { type: Object, default: null },
  isAnsweringMode: { type: Boolean, default: false },
  reviewMode: { type: Boolean, default: false }
})

const emit = defineEmits(['update:modelValue', 'submitRedo', 'close', 'goToKnowledge'])

function formatTime(t) {
  if (!t) return ''
  const d = new Date(t)
  return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')} ${String(d.getHours()).padStart(2,'0')}:${String(d.getMinutes()).padStart(2,'0')}`
}

const visible = computed({
  get: () => props.modelValue,
  set: (val) => emit('update:modelValue', val)
})

// ===== 费曼学习法步骤 =====
const steps = [
  { key: 'learn', label: '学习理解' },
  { key: 'explain', label: '费曼讲解' },
  { key: 'redo', label: '重新作答' },
  { key: 'result', label: 'AI评判' }
]
const currentStep = ref(0)

// 浮动图片状态
const isImageCollapsed = ref(false)
const isImageMinimized = ref(false)
const bodyRef = ref(null)

// AI引导对话状态
const showGuidedChat = ref(false)
const guidedChatRef = ref(null)

// AI申辩对话状态
const appealChatRef = ref(null)

// 历史评判记录
const showHistoryDialog = ref(false)
const redoHistoryList = ref([])
const redoHistoryLoading = ref(false)

async function loadRedoHistory() {
  if (!props.item?.id) return
  redoHistoryLoading.value = true
  redoHistoryList.value = []
  try {
    const res = await getWrongQuestionRedoHistory(props.item.id)
    redoHistoryList.value = res.history || []
  } catch (e) {
    console.error('加载历史评判失败:', e)
  } finally {
    redoHistoryLoading.value = false
  }
}

function toggleHistory() {
  showHistoryDialog.value = true
  if (redoHistoryList.value.length === 0) {
    loadRedoHistory()
  }
}

// 本地状态
const redoAnswer = ref('')
const redoExplanation = ref('')
const isSubmitting = ref(false)
const redoImageUrl = ref('')
const redoImageUploading = ref(false)
const cameraInput = ref(null)

// 费曼讲解即时反馈
const explanationFeedback = ref('')
const feedbackSatisfied = ref(false)
const isFeedbackLoading = ref(false)

// 补充正确答案相关
const showSupplementDialog = ref(false)
const supplementCorrectAnswer = ref('')
const supplementAnalysis = ref('')
const isSavingSupplement = ref(false)

// 防抖计时器
let feedbackTimer = null

// 监听讲解内容变化，自动请求AI反馈
watch(redoExplanation, (val) => {
  if (feedbackTimer) clearTimeout(feedbackTimer)
  if (!val || val.trim().length < 20) {
    explanationFeedback.value = ''
    return
  }
  feedbackTimer = setTimeout(() => {
    requestExplanationFeedback(val)
  }, 2000)
})

async function requestExplanationFeedback(text) {
  if (!text || text.trim().length < 20 || !props.item?.id) return
  isFeedbackLoading.value = true
  try {
    const { guidedChat } = await import('@/api/index')
    const res = await guidedChat({
      message: `学生写了一段讲解，请评估ta是否理解了这道题的核心思路。如果理解有偏差或不完整，用1-2句话指出哪里需要补充。如果理解到位，简单肯定即可。\n\n学生的讲解：\n${text}`,
      wrong_question_id: props.item.id,
      context: []
    })
    explanationFeedback.value = res.reply || ''
  } catch {
    explanationFeedback.value = ''
  } finally {
    isFeedbackLoading.value = false
  }
}

function continueAfterFeedback() {
  if (feedbackSatisfied.value) {
    currentStep.value = 2
  } else {
    feedbackSatisfied.value = true
    explanationFeedback.value = ''
    redoExplanation.value = ''
  }
}

// 步骤导航：已完成的步骤可回退，未完成的不能跳过
const canGoToStep = (idx) => {
  // 已重做过的可以直接看结果
  if (props.item?.redo_count > 0) return true
  // 未重做过：只能到当前步骤或之前的步骤
  return idx <= currentStep.value
}

// 计算属性
const questionText = computed(() => {
  const question = props.item?.question
  if (!question) return '（图片题目）'
  
  // 检查是否是JSON格式的字符串
  try {
    if (question.trim().startsWith('{') && question.trim().endsWith('}')) {
      const parsed = JSON.parse(question)
      if (parsed.question_text) {
        return parsed.question_text
      }
    }
  } catch (e) {
    // 不是有效的JSON，保持原样
  }
  
  return question
})

const knowledgePoints = computed(() => props.item?.knowledge_point_titles || [])

const examTags = computed(() => {
  const raw = props.item?.exam_tags
  if (!raw) return []
  if (Array.isArray(raw)) return raw.filter(t => t && t.trim())
  if (typeof raw === 'string' && raw.startsWith('[')) {
    try {
      const parsed = JSON.parse(raw)
      if (Array.isArray(parsed)) return parsed.filter(t => t && t.trim())
    } catch {}
    return []
  }
  if (typeof raw === 'string') return raw.split(',').filter(t => t.trim())
  return []
})

const hints = computed(() => {
  const raw = props.item?.solution_hints
  if (!raw) return []
  if (Array.isArray(raw)) return raw.filter(t => t && t.trim())
  if (typeof raw === 'string' && raw.startsWith('[')) {
    try {
      const parsed = JSON.parse(raw)
      if (Array.isArray(parsed)) return parsed.filter(t => t && t.trim())
    } catch {}
    return []
  }
  return []
})
const difficulties = computed(() => {
  const raw = props.item?.difficulty_points
  if (!raw) return []
  if (Array.isArray(raw)) return raw.filter(t => t && t.trim())
  if (typeof raw === 'string' && raw.startsWith('[')) {
    try {
      const parsed = JSON.parse(raw)
      if (Array.isArray(parsed)) return parsed.filter(t => t && t.trim())
    } catch {}
    return []
  }
  return []
})
const mistakes = computed(() => {
  const raw = props.item?.mistake_points
  if (!raw) return []
  if (Array.isArray(raw)) return raw.filter(t => t && t.trim())
  if (typeof raw === 'string' && raw.startsWith('[')) {
    try {
      const parsed = JSON.parse(raw)
      if (Array.isArray(parsed)) return parsed.filter(t => t && t.trim())
    } catch {}
    return []
  }
  return []
})

const imgSrc = (url) => url?.startsWith('http') ? url : url?.startsWith('/uploads') ? url : `/api${url}`

// 隐藏解析中的最终答案（学习阶段不展示，等重做后对比揭晓）
function hideFinalAnswer(text) {
  if (!text) return ''
  // 匹配常见的答案格式：答案：xxx、答案为xxx、答案是xxx、最终答案xxx、结果xxx等
  // 用模糊的提示替换
  return text
    .replace(/答案[是为：:]\s*[^\n。，；]+/g, '答案：**（重做后揭晓）**')
    .replace(/最终答案[是为：:]?\s*[^\n。，；]+/g, '最终答案：**（重做后揭晓）**')
    .replace(/结果[是为：:]\s*[^\n。，；]+/g, '结果：**（重做后揭晓）**')
    .replace(/所以[是为：:]?\s*[^\n。，；]+$/gm, '所以...（重做后揭晓）')
    .replace(/故[是为：:]?\s*[^\n。，；]+$/gm, '故...（重做后揭晓）')
}

const goToKnowledgeById = (kpId) => emit('goToKnowledge', kpId)

// 保存补充的正确答案
async function saveSupplementAnswer() {
  if (!supplementCorrectAnswer.value.trim()) {
    ElMessage.warning('请输入正确答案')
    return
  }
  if (!props.item?.id) return
  
  isSavingSupplement.value = true
  try {
    await updateWrongQuestion(props.item.id, {
      correct_answer: supplementCorrectAnswer.value.trim(),
      analysis: supplementAnalysis.value.trim() || props.item?.analysis || ''
    })
    ElMessage.success('已补充正确答案')
    showSupplementDialog.value = false
    
    // 通知父组件刷新数据
    emit('submitRedo', { type: 'supplement', wrong_question_id: props.item.id })
  } catch (e) {
    ElMessage.error('保存失败: ' + (e.message || '未知错误'))
  } finally {
    isSavingSupplement.value = false
  }
}

// AI引导对话结束回调
function onChatEnded(messages) {
  console.log('AI引导对话结束，消息数:', messages.length)
  ElMessage.success('AI引导学习完成！你可以进入下一步进行费曼讲解')
}

// AI申辩对话结束回调
function onAppealEnded({ canceled, messages }) {
  if (canceled) {
    console.log('学生取消了申辩')
  } else {
    console.log('申辩结束，共', messages.length, '条消息')
  }
}

// AI修正评判结果回调
function onJudgmentUpdated(updatedJudgment) {
  // 通过 emit 通知父组件，更新 aiResult
  emit('submitRedo', { type: 'appeal-updated', judgment: updatedJudgment, wrong_question_id: props.item?.id })
}

// 监听showGuidedChat变化，展开时自动启动对话
watch(showGuidedChat, (val) => {
  if (val) {
    nextTick(() => {
      guidedChatRef.value?.startChat()
    })
  }
})

const submitRedo = async () => {
  if ((!redoAnswer.value.trim() && !redoImageUrl.value) || !props.item?.id) return
  isSubmitting.value = true
  const payload = {
    wrong_question_id: props.item.id,
    redo_answer: redoAnswer.value.trim(),
    redo_answer_image_url: redoImageUrl.value,
    redo_explanation: redoExplanation.value.trim()
  }
  emit('submitRedo', payload)
  // 跳到结果步骤（AI结果由父组件异步传入）
  currentStep.value = 3
}

// 图片上传（相册选择）
const beforeRedoImageUpload = async (file) => {
  const isImage = file.type.startsWith('image/')
  if (!isImage) {
    ElMessage.error('只能上传图片文件')
    return false
  }
  const isLt5M = file.size / 1024 / 1024 < 5
  if (!isLt5M) {
    ElMessage.error('图片大小不能超过 5MB')
    return false
  }
  redoImageUploading.value = true
  try {
    // 1. 上传图片
    const res = await uploadImage(file)
    redoImageUrl.value = res?.url || res?.data?.url || ''

    // 2. 使用 AI 视觉识别图片内容
    if (redoImageUrl.value) {
      ElMessage.info('AI 正在识别图片内容...')
      try {
        const aiRes = await recognizeAnswerImage(file)
        const text = aiRes?.answer_text || ''
        if (text) {
          redoAnswer.value = text
          ElMessage.success('AI 识别成功')
        } else {
          ElMessage.warning('未识别到内容，请手动输入')
        }
      } catch (aiErr) {
        console.error('AI识别失败:', aiErr)
        ElMessage.warning('AI识别失败，请手动输入答案')
      }
    }
  } catch (e) {
    ElMessage.error('上传失败: ' + (e.message || '未知错误'))
  } finally {
    redoImageUploading.value = false
  }
  return false // 阻止 el-upload 默认上传
}

const removeRedoImage = () => {
  redoImageUrl.value = ''
}

// 触发摄像头拍照
const triggerCamera = () => {
  cameraInput.value?.click()
}

// 处理摄像头拍照结果
const handleCameraChange = async (e) => {
  const file = e.target.files?.[0]
  if (!file) return
  if (!file.type.startsWith('image/')) {
    ElMessage.error('只能上传图片文件')
    return
  }
  if (file.size > 5 * 1024 * 1024) {
    ElMessage.error('图片大小不能超过 5MB')
    return
  }
  redoImageUploading.value = true
  try {
    // 1. 上传图片
    const res = await uploadImage(file)
    redoImageUrl.value = res?.url || res?.data?.url || ''

    // 2. 使用 AI 视觉识别图片内容
    if (redoImageUrl.value) {
      ElMessage.info('AI 正在识别图片内容...')
      try {
        const aiRes = await recognizeAnswerImage(file)
        const text = aiRes?.answer_text || ''
        if (text) {
          redoAnswer.value = text
          ElMessage.success('AI 识别成功')
        } else {
          ElMessage.warning('未识别到内容，请手动输入')
        }
      } catch (aiErr) {
        console.error('AI识别失败:', aiErr)
        ElMessage.warning('AI识别失败，请手动输入答案')
      }
    } else {
      ElMessage.error('图片上传失败')
    }
  } catch (err) {
    ElMessage.error('上传失败: ' + (err.message || '未知错误'))
  } finally {
    redoImageUploading.value = false
    // 重置 input，允许重复拍同一张照片
    e.target.value = ''
  }
}

// 监听 aiResult 变化，收到结果后关闭 loading
watch(() => props.aiResult, (val) => {
  if (val) {
    isSubmitting.value = false
  }
})

const close = () => {
  visible.value = false
  emit('close')
}

watch(() => props.modelValue, (val) => {
  if (val && props.item) {
    // 始终从第1步学习理解开始
    currentStep.value = 0
    redoAnswer.value = ''
    redoExplanation.value = ''
    redoImageUrl.value = ''
    isSubmitting.value = false
    redoImageUploading.value = false
    isImageCollapsed.value = false
    isImageMinimized.value = false
    showGuidedChat.value = false
    explanationFeedback.value = ''
    feedbackSatisfied.value = false
  }
})
</script>

<style scoped>
/* ===== Dialog 整体 ===== */
.wrong-question-dialog { --dialog-padding: 0; }

::deep(.el-dialog__body) {
  padding: 0 20px 12px;
  max-height: 68vh;
  overflow-y: auto;
}

::deep(.el-dialog__header) {
  padding: 12px 20px;
  margin-right: 0;
}

::deep(.el-dialog__footer) {
  padding: 10px 20px 14px;
  border-top: 1px solid var(--el-border-color-lighter);
}

::deep(.el-dialog) {
  border-radius: 14px;
  overflow: hidden;
}

/* ===== 自定义标题栏 ===== */
.dialog-header-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.header-left {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
  align-items: center;
}

.question-status-badge {
  display: inline-block;
  padding: 2px 10px;
  border-radius: 12px;
  font-size: 12px;
  font-weight: 500;
}

.question-id-badge {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 4px;
  font-size: 12px;
  font-weight: 600;
  background: var(--el-color-info-light-9);
  color: var(--el-color-info);
  font-family: monospace;
  margin-right: 6px;
}

.badge-redone {
  background-color: var(--el-color-success-light-9);
  color: var(--el-color-success);
  border: 1px solid var(--el-color-success-light-7);
}

.badge-todo {
  background-color: var(--el-color-warning-light-9);
  color: var(--el-color-warning);
  border: 1px solid var(--el-color-warning-light-7);
}

.subject-tag {
  background-color: var(--el-color-primary-light-9);
  color: var(--el-color-primary);
  padding: 2px 10px;
  border-radius: 12px;
  font-size: 13px;
  font-weight: 500;
}

.exam-tag {
  background-color: var(--el-color-info-light-9);
  color: var(--el-color-info);
  padding: 2px 10px;
  border-radius: 12px;
  font-size: 12px;
}

/* ===== 步骤进度条 ===== */
.step-progress {
  display: flex;
  justify-content: space-between;
  padding: 14px 20px;
  background: var(--el-fill-color-lighter);
  border-radius: 10px;
  margin-bottom: 14px;
  gap: 4px;
}

.step-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  cursor: pointer;
  opacity: 0.4;
  transition: all 0.3s;
  flex: 1;
}

.step-item.step-active {
  opacity: 1;
}

.step-item.step-current .step-num {
  background: var(--el-color-primary);
  color: #fff;
  transform: scale(1.1);
  box-shadow: 0 2px 8px rgba(64, 158, 255, 0.4);
}

.step-item.step-active:not(.step-current) {
  cursor: pointer;
}

.step-item.step-active:not(.step-current):hover {
  opacity: 0.8;
}

.step-num {
  width: 30px;
  height: 30px;
  border-radius: 50%;
  background: var(--el-border-color-light);
  color: var(--el-text-color-secondary);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 13px;
  font-weight: 600;
  transition: all 0.3s;
}

.step-label {
  font-size: 11px;
  color: var(--el-text-color-secondary);
  white-space: nowrap;
}

.step-current .step-label {
  color: var(--el-color-primary);
  font-weight: 600;
}

/* ===== 题目文字 ===== */
.question-text {
  font-size: 15px;
  line-height: 1.7;
  margin-bottom: 14px;
  color: var(--el-text-color-primary);
  padding: 12px 14px;
  background: var(--el-fill-color-lighter);
  border-radius: 8px;
}

.question-text :deep(.markdown-content) { display: block; }

/* ===== 浮动图片 ===== */
.floating-image-container {
  position: sticky;
  top: 0;
  z-index: 5;
  margin-bottom: 12px;
  background: var(--el-fill-color-lighter);
  border-radius: 10px;
  border: 1px solid var(--el-border-color-lighter);
  transition: all 0.3s ease;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.06);
}

.floating-image-container.floating-collapsed {
  max-height: 40px;
  overflow: hidden;
  cursor: pointer;
}

.floating-image-container.floating-minimized {
  position: absolute;
  right: 12px;
  top: 60px;
  width: 48px;
  height: 48px;
  padding: 2px;
  cursor: pointer;
  z-index: 5;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.15);
}

.floating-image { width: 100%; max-height: 260px; display: block; margin: 0 auto; }

:deep(.el-image) { width: 100%; display: block; max-height: 260px; }
:deep(.el-image img) { width: 100%; height: auto; object-fit: contain; max-height: 260px; }
.floating-collapsed :deep(.el-image img) { max-height: 0; }
.floating-minimized :deep(.el-image) { width: 44px; height: 44px; }
.floating-minimized :deep(.el-image img) { width: 44px; height: 44px; object-fit: cover; }

.step-content :deep(img) {
  max-width: 100%;
  height: auto;
  max-height: 280px;
  display: block;
  margin: 12px auto;
}

.floating-controls {
  position: absolute;
  top: 6px;
  right: 6px;
  display: flex;
  gap: 4px;
  opacity: 0;
  transition: opacity 0.2s;
}

.floating-image-container:hover .floating-controls { opacity: 1; }
.floating-minimized .floating-controls { position: static; opacity: 1; display: flex; justify-content: center; padding-top: 2px; }
.floating-controls .el-button { background: rgba(255, 255, 255, 0.9); backdrop-filter: blur(4px); border: none; box-shadow: 0 1px 4px rgba(0, 0, 0, 0.12); }

/* ===== 步骤内容 ===== */
.step-content {
  animation: fadeIn 0.25s ease;
  padding-bottom: 120px; /* 为底部悬浮AI聊天留出空间 */
}

@keyframes fadeIn {
  from { opacity: 0; transform: translateY(6px); }
  to { opacity: 1; transform: translateY(0); }
}

.study-layout {
  display: block;
}

.study-left {
  position: static;
  align-self: auto;
  perspective: none;
  z-index: auto;
}

.study-right {
  display: block;
  gap: 14px;
}

/* ===== 底部悬浮AI聊天 ===== */
.floating-ai-chat {
  position: fixed;
  bottom: 20px;
  left: 50%;
  transform: translateX(-50%);
  width: calc(100% - 80px);
  max-width: 420px;
  z-index: 100;
  pointer-events: none;
}

.floating-ai-chat .guided-chat-section {
  pointer-events: all;
  margin: 0;
  border-radius: 16px;
  box-shadow: 0 8px 32px rgba(103, 194, 58, 0.25), 0 4px 16px rgba(0, 0, 0, 0.1);
  backdrop-filter: blur(8px);
  background: rgba(255, 255, 255, 0.95);
  border: 2px solid var(--el-color-success);
}

.floating-ai-chat .guided-chat-header {
  border-radius: 14px 14px 0 0;
  background: linear-gradient(135deg, var(--el-color-success-light-7) 0%, var(--el-color-success-light-8) 100%);
  cursor: pointer;
  transition: all 0.3s ease;
}

.floating-ai-chat .guided-chat-header:hover {
  background: linear-gradient(135deg, var(--el-color-success-light-6) 0%, var(--el-color-success-light-7) 100%);
  transform: translateY(-2px);
}

.floating-ai-chat .guided-chat-body {
  background: rgba(255, 255, 255, 0.9);
  border-radius: 0 0 14px 14px;
  max-height: 400px;
  overflow-y: auto;
}

/* ===== 移动端适配 ===== */
@media (max-width: 768px) {
  .floating-ai-chat {
    width: calc(100% - 20px);
    bottom: 10px;
  }

  .floating-ai-chat .guided-chat-body {
    max-height: 300px;
  }
}

.step-section-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 16px;
  font-weight: 600;
  color: var(--el-text-color-primary);
  margin-bottom: 14px;
}

.step-hint {
  font-size: 12px;
  font-weight: 400;
  color: var(--el-text-color-placeholder);
  margin-left: 4px;
}

/* ===== 学习理解 - 知识块 ===== */
.study-block {
  margin-bottom: 14px;
  padding: 12px 14px;
  background: var(--el-fill-color-lighter);
  border-radius: 8px;
  border-left: 3px solid var(--el-color-primary);
  word-break: break-word;
  overflow-wrap: break-word;
  min-width: 0;
}

.study-block.correct-block {
  border-left-color: var(--el-color-success);
  background: var(--el-color-success-light-9);
}

.study-block-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  font-weight: 600;
  color: var(--el-text-color-primary);
  margin-bottom: 8px;
}

.kp-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-bottom: 8px;
}

.kp-item {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 5px 10px;
  background-color: var(--el-color-primary-light-9);
  border-radius: 6px;
  cursor: pointer;
  transition: all 0.2s;
  font-size: 13px;
  color: var(--el-color-primary);
}

.kp-item:hover {
  background-color: var(--el-color-primary-light-7);
  transform: translateX(2px);
}

.exam-tag-list { display: flex; flex-wrap: wrap; gap: 6px; }

.tag-pill {
  background-color: var(--el-color-info-light-8);
  color: var(--el-color-info);
  padding: 3px 10px;
  border-radius: 12px;
  font-size: 12px;
}

.hint-item {
  padding: 4px 0;
  font-size: 14px;
  line-height: 1.6;
  display: flex;
  gap: 8px;
}

.hint-index { font-weight: 600; color: var(--el-color-primary); flex-shrink: 0; }
.diff-bullet { color: var(--el-color-warning); flex-shrink: 0; }
.mistake-bullet { color: var(--el-color-error); font-weight: 700; flex-shrink: 0; }

.analysis-text {
  font-size: 14px;
  line-height: 1.6;
  color: var(--el-text-color-regular);
  word-break: break-word;
  overflow-wrap: break-word;
  white-space: normal;
}

.analysis-text :deep(.markdown-content) { 
  display: block; 
  max-width: 100%;
  overflow-wrap: break-word;
  word-break: break-word;
}

.analysis-text :deep(.katex-display) {
  overflow-x: auto;
  max-width: 100%;
  padding: 8px 0;
}

.analysis-text :deep(.katex) {
  font-size: 0.95em;
}

.analysis-hint {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 10px;
  padding: 8px 12px;
  background: var(--el-color-info-light-9);
  border-radius: 6px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.study-empty {
  text-align: center;
  padding: 30px 0;
  color: var(--el-text-color-placeholder);
}

.study-empty p { margin: 8px 0 0; font-size: 14px; }
.study-empty .sub { font-size: 12px; }

/* ===== 费曼讲解 ===== */
.feynman-tips {
  margin-bottom: 14px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.tip-item {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  color: var(--el-text-color-secondary);
  padding: 4px 0;
}

.feynman-input :deep(.el-textarea__inner) {
  font-size: 14px;
  line-height: 1.7;
}

/* ===== 费曼讲解即时反馈 ===== */
.explanation-feedback-card {
  margin-top: 14px;
  border: 1px solid var(--el-color-warning-light-5);
  border-radius: 10px;
  overflow: hidden;
  animation: fadeIn 0.3s ease;
}
.feedback-header {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 10px 14px;
  background: var(--el-color-warning-light-9);
  font-size: 13px;
  font-weight: 600;
  color: var(--el-color-warning-dark-2);
}
.feedback-body {
  padding: 12px 14px;
  background: #fff;
}
.feedback-body p {
  font-size: 14px;
  line-height: 1.6;
  color: var(--el-text-color-regular);
  margin: 0 0 10px;
}

/* ===== 图片上传区 ===== */
.redo-image-upload {
  margin-bottom: 12px;
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  align-items: center;
}

.album-upload {
  display: inline-block;
}

.redo-image-preview {
  position: relative;
  display: inline-block;
  margin-top: 8px;
  padding: 8px;
  border: 1px dashed var(--el-border-color);
  border-radius: 6px;
  background: var(--el-fill-color-light);
}

.redo-image-preview .remove-btn {
  position: absolute;
  top: 4px;
  right: 4px;
}

/* ===== AI结果 ===== */
.ai-result-card {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 16px;
  border-radius: 10px;
  margin-bottom: 16px;
}

.result-correct {
  background: var(--el-color-success-light-9);
  border: 1px solid var(--el-color-success-light-5);
}

.result-improve {
  background: var(--el-color-warning-light-9);
  border: 1px solid var(--el-color-warning-light-5);
}

.result-icon { font-size: 28px; }
.result-text { font-size: 15px; font-weight: 500; }

.ai-section { margin-bottom: 14px; }
.ai-section-title { font-weight: 600; color: var(--el-text-color-primary); margin-bottom: 6px; font-size: 14px; }
.ai-text { font-size: 14px; line-height: 1.7; color: var(--el-text-color-regular); margin: 0; }

/* 答案对比区域 */
.answer-compare-section .answer-compare-grid { display: flex; gap: 10px; }
.answer-compare-section .compare-col { flex: 1; border: 1px solid var(--el-border-color); border-radius: 8px; overflow: hidden; }
.answer-compare-section .compare-header { display: flex; align-items: center; gap: 6px; padding: 6px 10px; font-weight: 600; font-size: 12px; border-bottom: 1px solid var(--el-border-color); }
.answer-compare-section .compare-body { padding: 10px; font-size: 13px; line-height: 1.5; }
.answer-compare-section .compare-text { max-height: 120px; overflow-y: auto; }

/* 错误定位 */
.error-analysis-section {
  padding: 12px 14px;
  background: var(--el-color-error-light-9);
  border-radius: 8px;
  border-left: 3px solid var(--el-color-error);
}
.error-detail-list { display: flex; flex-direction: column; gap: 6px; }
.error-detail-item { display: flex; gap: 8px; align-items: flex-start; }
.error-detail-index { color: var(--el-color-error); font-weight: 700; flex-shrink: 0; }
.error-detail-text { font-size: 14px; line-height: 1.6; color: var(--el-text-color-regular); }

/* 学习建议 */
.guidance-section {
  padding: 12px 14px;
  background: var(--el-color-primary-light-9);
  border-radius: 8px;
  border-left: 3px solid var(--el-color-primary);
}

.ai-weakness-list { display: flex; flex-wrap: wrap; gap: 6px; }

.weakness-tag {
  display: inline-block;
  background-color: var(--el-color-error-light-8);
  color: var(--el-color-error);
  padding: 4px 10px;
  border-radius: 12px;
  font-size: 12px;
}

.ai-encouragement {
  margin-top: 12px;
  padding: 10px;
  background-color: var(--el-color-primary-light-9);
  border-radius: 8px;
  font-size: 14px;
  color: var(--el-color-primary);
  font-weight: 500;
}

/* ===== 历史评判记录 ===== */
.history-link {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 10px;
  margin-left: 12px;
  background-color: var(--el-color-primary-light-9);
  border: 1px solid var(--el-color-primary-light-6);
  border-radius: 16px;
  color: var(--el-color-primary);
  font-size: 12px;
  cursor: pointer;
  transition: all 0.2s;
}

.history-link:hover {
  background-color: var(--el-color-primary-light-8);
  border-color: var(--el-color-primary);
}

.history-link .el-icon {
  font-size: 12px;
}

.history-link-in-result {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 8px 16px;
  margin-top: 12px;
  background-color: var(--el-color-info-light-9);
  border: 1px solid var(--el-color-info-light-6);
  border-radius: 20px;
  color: var(--el-color-info-dark-2);
  font-size: 13px;
  cursor: pointer;
  transition: all 0.2s;
}
.history-link-in-result:hover {
  background-color: var(--el-color-info-light-8);
  border-color: var(--el-color-info);
  color: var(--el-color-info-dark-2);
}

.history-loading-dialog,
.history-empty-dialog {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 40px;
  color: var(--el-color-info);
  font-size: 14px;
}

.history-dialog-list {
  max-height: 500px;
  overflow-y: auto;
}

.history-dialog-item {
  padding: 12px 0;
  border-bottom: 1px solid var(--el-border-color-lighter);
}

.history-dialog-item:last-child {
  border-bottom: none;
}

.history-dialog-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}

.history-dialog-time {
  font-size: 12px;
  color: var(--el-color-info);
}

.history-dialog-result {
  font-size: 12px;
  padding: 2px 8px;
  border-radius: 4px;
}

.history-dialog-result.correct {
  background-color: var(--el-color-success-light-9);
  color: var(--el-color-success);
}

.history-dialog-result.improve {
  background-color: var(--el-color-warning-light-9);
  color: var(--el-color-warning);
}

.history-dialog-content {
  padding-left: 4px;
}

.history-ai-text {
  font-size: 13px;
  color: var(--el-text-color-regular);
  line-height: 1.6;
  margin-bottom: 8px;
}

.history-explanation {
  font-size: 12px;
  color: var(--el-color-info);
}

.history-explanation-label {
  margin-bottom: 4px;
}

.history-explanation-text {
  padding: 8px;
  background-color: var(--el-fill-color-light);
  border-radius: 6px;
  color: var(--el-text-color-regular);
}

.explanation-review {
  margin-top: 12px;
  padding: 10px 14px;
  border-left: 3px solid var(--el-color-warning);
  background-color: var(--el-color-warning-light-9);
  border-radius: 0 8px 8px 0;
}

.explanation-review .ai-section-title {
  font-weight: 600;
  color: var(--el-color-warning-dark-2);
}

.explanation-text {
  background: var(--el-color-warning-light-9);
  padding: 10px 14px;
  border-radius: 8px;
  border-left: 3px solid var(--el-color-warning);
}

.redo-time-section {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  color: var(--el-text-color-secondary);
  padding: 4px 0;
}
.redo-time-label { color: var(--el-text-color-placeholder); }
.redo-time-value { color: var(--el-text-color-regular); }

/* ===== AI引导式对话 ===== */
.guided-chat-section {
  position: relative;
  margin-top: 16px;
  border: 2px solid var(--el-color-success);
  border-radius: 12px;
  overflow: hidden;
  background: linear-gradient(135deg, var(--el-color-success-light-9) 0%, rgba(240, 249, 245, 0.6) 100%);
  box-shadow: 0 4px 16px rgba(103, 194, 58, 0.08), inset 0 1px 0 rgba(255, 255, 255, 0.8);
  transition: all 0.3s ease;
}

.guided-chat-section:hover {
  box-shadow: 0 6px 20px rgba(103, 194, 58, 0.15), inset 0 1px 0 rgba(255, 255, 255, 0.8);
  border-color: var(--el-color-success-dark-2);
}

.guided-chat-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 16px;
  background: linear-gradient(90deg, var(--el-color-success-light-7) 0%, var(--el-color-success-light-8) 100%);
  cursor: pointer;
  transition: all 0.2s;
  border-bottom: 1px solid rgba(103, 194, 58, 0.1);
}

.guided-chat-header:hover {
  background: linear-gradient(90deg, var(--el-color-success-light-6) 0%, var(--el-color-success-light-7) 100%);
}

.guided-chat-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 14px;
  font-weight: 700;
  color: var(--el-color-success-dark-2);
}

.guided-chat-title :deep(.el-tag) {
  font-size: 12px;
  padding: 2px 8px;
  background: rgba(103, 194, 58, 0.15) 
}

.guided-chat-toggle {
  color: var(--el-color-success-dark-2);
  font-weight: 600;
  transition: transform 0.3s ease;
}

.guided-chat-body {
  padding: 14px 16px;
  background: rgba(255, 255, 255, 0.5);
}


/* ===== 错误原因分析块 - 用警告色突出 ===== */
.mistake-analysis-block {
  border-left: 3px solid var(--el-color-warning);
  background-color: var(--el-color-warning-light-9);
  border-radius: 0 8px 8px 0;
}

/* ===== 警告提示块 ===== */
.warning-block {
  border-left: 3px solid var(--el-color-warning);
  background-color: var(--el-color-warning-light-9);
  border-radius: 0 8px 8px 0;
}

.warning-text {
  font-size: 13px;
  color: var(--el-text-color-secondary);
  margin: 0 0 10px;
}

.ai-loading {
  text-align: center;
  padding: 40px 0;
  color: var(--el-text-color-secondary);
  font-size: 14px;
}

.ai-loading p { margin-top: 12px; }

/* ===== 答案对比 ===== */
.answer-compare-grid { display: flex; gap: 10px; flex-wrap: wrap; }

.compare-col {
  flex: 1;
  min-width: 160px;
  border: 1px solid var(--el-border-color);
  border-radius: 8px;
  overflow: hidden;
}

.compare-header {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 10px;
  font-weight: 600;
  font-size: 13px;
  border-bottom: 1px solid var(--el-border-color);
}

.new-answer .compare-header { background-color: var(--el-color-primary-light-9); color: var(--el-color-primary); }
.old-wrong .compare-header { background-color: var(--el-color-error-light-9); color: var(--el-color-error); }
.correct .compare-header { background-color: var(--el-color-success-light-9); color: var(--el-color-success); }

.compare-body { padding: 10px; font-size: 13px; line-height: 1.5; }
.compare-body :deep(.markdown-content) { display: inline; }
.empty { color: var(--el-text-color-placeholder); font-style: italic; }

/* ===== Footer ===== */
.dialog-footer { display: flex; flex-direction: column; gap: 8px; }

.footer-actions {
  display: flex;
  gap: 10px;
  align-items: center;
  justify-content: flex-end;
}

/* ===== 小屏适配 ===== */
@media (max-width: 768px) {
  ::deep(.el-dialog) { width: 96% !important; margin: 0 auto; max-height: 94vh; }
  ::deep(.el-dialog__body) { max-height: 58vh; padding: 0 12px 10px; }
  ::deep(.el-dialog__footer) { padding: 8px 12px 12px; }

  .floating-image { width: 100%; }
  .floating-minimized { width: 40px !important; height: 40px !important; right: 8px !important; top: 52px !important; }

  .question-text { font-size: 14px; padding: 10px 12px; }
  .step-progress { padding: 10px 12px; gap: 2px; }
  .step-num { width: 26px; height: 26px; font-size: 12px; }
  .step-label { font-size: 10px; }

  .answer-compare-grid { flex-direction: column; }
  .compare-col { min-width: 100%; }

  .footer-actions { flex-direction: column; align-items: stretch; }
  .footer-actions .el-button { width: 100%; }
}

@media (max-width: 480px) {
  ::deep(.el-dialog) { width: 100% !important; max-height: 100vh; margin: 0; border-radius: 0; }
  ::deep(.el-dialog__body) { max-height: 52vh; }
  .floating-image { width: 100%; }
}
</style>
