<template>
  <div class="appeal-chat-wrapper">
    <!-- 申辩对话框（内嵌在步骤4的AI评判结果下方） -->
    <div class="appeal-section" :class="{ 'appeal-expanded': showAppeal }">
      <!-- 触发按钮 -->
      <div v-if="!showAppeal" class="appeal-trigger" @click="startAppeal">
        <el-icon class="appeal-icon"><ScaleToOriginal /></el-icon>
        <span>我觉得AI评判有误，我要申辩</span>
      </div>

      <!-- 申辩对话区域 -->
      <div v-else class="appeal-dialog">
        <div class="appeal-header">
          <div class="appeal-title-row">
            <el-icon class="appeal-header-icon"><ChatDotRound /></el-icon>
            <span class="appeal-title">AI 申辩对话</span>
            <el-tag size="small" type="warning" effect="plain">公正评审模式</el-tag>
          </div>
          <el-button size="small" text @click="closeAppeal">
            <el-icon><Close /></el-icon>
          </el-button>
        </div>

        <!-- 对话消息列表 -->
        <div class="appeal-messages" ref="messagesContainer">
          <div v-if="messages.length === 0" class="appeal-empty">
            <div class="empty-hint">
              <el-icon size="32" color="#e6a23c"><InfoFilled /></el-icon>
              <p>如果你认为AI的评判不公平或不准确，可以说出你的理由</p>
              <div class="quick-reasons">
                <span
                  v-for="(reason, idx) in quickReasons"
                  :key="idx"
                  class="reason-chip"
                  @click="sendQuickReason(reason)"
                >{{ reason }}</span>
              </div>
            </div>
          </div>
          <div v-else>
            <div
              v-for="(msg, idx) in messages"
              :key="idx"
              class="appeal-msg"
              :class="msg.role"
            >
              <div class="msg-avatar">
                <el-avatar v-if="msg.role === 'assistant'" :size="28" style="background: #e6a23c; font-size: 12px;">
                  AI
                </el-avatar>
                <el-avatar v-else :size="28" style="background: #409eff; font-size: 12px;">
                  我
                </el-avatar>
              </div>
              <div class="msg-body">
                <div class="msg-text"><MarkdownKatex v-if="msg.role === 'assistant'" :content="msg.content" /><template v-else>{{ msg.content }}</template></div>
                <!-- AI修正评判提示 -->
                <div v-if="msg.judgmentUpdated" class="judgment-update-badge">
                  <el-icon><SuccessFilled /></el-icon>
                  <span>AI已修正评判结论！</span>
                </div>
              </div>
            </div>
          </div>

          <!-- AI正在输入 -->
          <div v-if="aiTyping" class="appeal-msg assistant">
            <div class="msg-avatar">
              <el-avatar :size="28" style="background: #e6a23c; font-size: 12px;">AI</el-avatar>
            </div>
            <div class="msg-body">
              <div class="msg-typing">
                <span></span><span></span><span></span>
              </div>
            </div>
          </div>
        </div>

        <!-- 输入区域 -->
        <div class="appeal-input-area">
          <el-input
            v-model="userInput"
            type="textarea"
            :rows="2"
            placeholder="说出你的理由... 比如：'我的答案其实是对的，因为...'"
            @keydown.enter.ctrl="sendMessage"
            :disabled="aiTyping || appealEnded"
            resize="none"
          />
          <div class="input-actions">
            <el-button
              type="primary"
              size="small"
              @click="sendMessage"
              :disabled="!userInput.trim() || aiTyping || appealEnded"
              :loading="aiTyping"
            >
              发送申辩
            </el-button>
            <el-button
              v-if="!appealEnded && messages.length > 0"
              type="success"
              size="small"
              plain
              @click="endAppeal"
            >
              接受结果
            </el-button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, nextTick } from 'vue'
import { ElMessage } from 'element-plus'
import {
  ScaleToOriginal, ChatDotRound, Close, InfoFilled, SuccessFilled
} from '@element-plus/icons-vue'
import MarkdownKatex from '@/components/MarkdownKatex.vue'
import { appealChat } from '@/api/index'

const props = defineProps({
  wrongQuestionId: { type: Number, required: true },
  aiJudgment: { type: Object, default: () => ({}) },
})

const emit = defineEmits(['appeal-ended', 'judgment-updated'])

// 状态
const showAppeal = ref(false)
const messages = ref([])
const userInput = ref('')
const aiTyping = ref(false)
const appealEnded = ref(false)
const messagesContainer = ref(null)

// 快捷申辩理由
const quickReasons = [
  '我的答案和正确答案意思一样，只是表述不同',
  '这道题的正确答案本身有问题',
  '我理解了这道题，只是表述不完整',
  'AI没有考虑到我的解题思路',
]

// 开始申辩
function startAppeal() {
  showAppeal.value = true
  appealEnded.value = false
  messages.value = []
  nextTick(() => scrollToBottom())
}

// 关闭申弹面板
function closeAppeal() {
  if (messages.value.length > 0 && !appealEnded.value) {
    // 有进行中的对话，确认关闭
    emit('appeal-ended', { canceled: true, messages: messages.value })
  }
  showAppeal.value = false
}

// 发送快捷理由
async function sendQuickReason(reason) {
  userInput.value = reason
  await sendMessage()
}

// 发送申辩消息
async function sendMessage() {
  const text = userInput.value.trim()
  if (!text) return

  // 添加用户消息
  messages.value.push({
    role: 'user',
    content: text,
  })
  userInput.value = ''

  await nextTick()
  scrollToBottom()

  // 调用后端申辩API
  aiTyping.value = true
  try {
    const res = await appealChat({
      message: text,
      wrong_question_id: props.wrongQuestionId,
      ai_judgment: props.aiJudgment,
      context: messages.value.slice(0, -1).map(m => ({
        role: m.role,
        content: m.content,
      })),
    })

    const hasUpdate = !!res.judgment_updated

    // 添加AI回复
    messages.value.push({
      role: 'assistant',
      content: res.reply,
      judgmentUpdated: hasUpdate,
    })

    // 如果AI修正了评判结果
    if (hasUpdate) {
      ElMessage.success('AI经审慎考虑后，修正了评判结论！')
      emit('judgment-updated', res.judgment_updated)
    }

    await nextTick()
    scrollToBottom()
  } catch (error) {
    console.error('申辩对话失败:', error)
    ElMessage.error('申辩失败: ' + (error.response?.data?.detail || error.message))
  } finally {
    aiTyping.value = false
  }
}

// 结束申辩（学生接受当前结果）
function endAppeal() {
  appealEnded.value = true
  ElMessage.info('申辩已结束，感谢你的反馈！')
  emit('appeal-ended', {
    canceled: false,
    messages: messages.value,
  })
}

// 滚动到底部
function scrollToBottom() {
  if (messagesContainer.value) {
    messagesContainer.value.scrollTop = messagesContainer.value.scrollHeight
  }
}

defineExpose({ startAppeal, closeAppeal })
</script>

<style scoped>
.appeal-section {
  margin-top: 16px;
  border-radius: 10px;
  overflow: hidden;
}

.appeal-trigger {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px 16px;
  background: var(--el-color-warning-light-9);
  border: 1px dashed var(--el-color-warning-light-5);
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.25s ease;
  color: var(--el-color-warning-dark-2);
  font-size: 14px;
}

.appeal-trigger:hover {
  background: var(--el-color-warning-light-8);
  border-color: var(--el-color-warning);
  transform: translateY(-1px);
}

.appeal-icon {
  font-size: 18px;
  animation: scalePulse 2s infinite;
}

@keyframes scalePulse {
  0%, 100% { transform: scale(1); }
  50% { transform: scale(1.15); }
}

/* ===== 申辩对话框 ===== */
.appeal-dialog {
  border: 1px solid var(--el-color-warning-light-5);
  border-radius: 10px;
  overflow: hidden;
  background: #fff;
  animation: slideUp 0.3s ease;
}

@keyframes slideUp {
  from { opacity: 0; transform: translateY(10px); }
  to { opacity: 1; transform: translateY(0); }
}

.appeal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 14px;
  background: linear-gradient(135deg, #fdf6ec 0%, #faecd8 100%);
  border-bottom: 1px solid var(--el-color-warning-light-5);
}

.appeal-title-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.appeal-header-icon {
  color: var(--el-color-warning);
  font-size: 16px;
}

.appeal-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--el-color-warning-dark-2);
}

/* ===== 消息区域 ===== */
.appeal-messages {
  max-height: 300px;
  min-height: 120px;
  overflow-y: auto;
  padding: 14px;
  background: #fafafa;
}

.appeal-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 100%;
  min-height: 100px;
}

.empty-hint {
  text-align: center;
  color: var(--el-color-text-secondary);
}

.empty-hint p {
  margin: 8px 0 12px;
  font-size: 13px;
  line-height: 1.5;
  max-width: 280px;
}

.quick-reasons {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  justify-content: center;
}

.reason-chip {
  padding: 4px 10px;
  font-size: 12px;
  background: var(--el-color-primary-light-9);
  color: var(--el-color-primary);
  border-radius: 12px;
  cursor: pointer;
  transition: all 0.2s;
  border: 1px solid transparent;
}

.reason-chip:hover {
  background: var(--el-color-primary-light-7);
  border-color: var(--el-color-primary-light-5);
  transform: translateY(-1px);
}

/* ===== 消息项 ===== */
.appeal-msg {
  display: flex;
  gap: 8px;
  margin-bottom: 14px;
  animation: msgIn 0.25s ease;
}

@keyframes msgIn {
  from { opacity: 0; transform: translateY(6px); }
  to { opacity: 1; transform: translateY(0); }
}

.msg-body {
  flex: 1;
  max-width: 85%;
}

.msg-text {
  padding: 8px 12px;
  border-radius: 10px;
  font-size: 13px;
  line-height: 1.65;
  word-break: break-word;
}

.appeal-msg.user .msg-text {
  background: #409eff;
  color: #fff;
  border-bottom-right-radius: 3px;
}

.appeal-msg.assistant .msg-text {
  background: #fff;
  color: #303133;
  border: 1px solid #e4e7ed;
  border-bottom-left-radius: 3px;
}

/* 评判修正徽章 */
.judgment-update-badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  margin-top: 6px;
  padding: 4px 10px;
  background: var(--el-color-success-light-9);
  color: var(--el-color-success);
  border-radius: 10px;
  font-size: 12px;
  font-weight: 500;
  animation: badgeIn 0.4s ease;
}

@keyframes badgeIn {
  from { opacity: 0; transform: scale(0.8); }
  to { opacity: 1; transform: scale(1); }
}

/* ===== 打字动画 ===== */
.msg-typing {
  display: flex;
  gap: 4px;
  padding: 10px 14px;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 10px;
  width: fit-content;
  border-bottom-left-radius: 3px;
}

.msg-typing span {
  width: 7px;
  height: 7px;
  background: #e6a23c;
  border-radius: 50%;
  animation: bounce 1.2s infinite;
}

.msg-typing span:nth-child(2) { animation-delay: 0.15s; }
.msg-typing span:nth-child(3) { animation-delay: 0.3s; }

@keyframes bounce {
  0%, 100% { opacity: 0.3; transform: translateY(0); }
  50% { opacity: 1; transform: translateY(-4px); }
}

/* ===== 输入区域 ===== */
.appeal-input-area {
  padding: 10px 14px;
  background: #fff;
  border-top: 1px solid var(--el-border-color-lighter);
}

.input-actions {
  display: flex;
  gap: 8px;
  margin-top: 8px;
  justify-content: flex-end;
}
</style>
