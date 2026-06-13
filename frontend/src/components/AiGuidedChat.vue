<template>
  <div class="ai-guided-chat">
    <!-- 对话消息列表 -->
    <div class="chat-messages" ref="messagesContainer">
      <div v-if="messages.length === 0" class="chat-empty">
        <el-empty description="AI 将引导你理解这道题目" :image-size="80" />
      </div>
      <div v-else>
        <div
          v-for="(msg, idx) in messages"
          :key="idx"
          class="message-item"
          :class="msg.role"
        >
          <div class="message-avatar">
            <el-avatar v-if="msg.role === 'assistant'" :size="32" style="background: #409eff">
              AI
            </el-avatar>
            <el-avatar v-else :size="32" style="background: #67c23a">
              我
            </el-avatar>
          </div>
          <div class="message-content">
            <div class="message-text"><MarkdownKatex v-if="msg.role === 'assistant'" :content="msg.content" /><template v-else>{{ msg.content }}</template></div>
          </div>
        </div>
      </div>
      <!-- AI正在输入 -->
      <div v-if="aiTyping" class="message-item assistant">
        <div class="message-avatar">
          <el-avatar :size="32" style="background: #409eff">AI</el-avatar>
        </div>
        <div class="message-content">
          <div class="message-typing">
            <span></span><span></span><span></span>
          </div>
        </div>
      </div>
    </div>

    <!-- 输入区域 -->
    <div class="chat-input-area">
      <el-input
        v-model="userInput"
        type="textarea"
        :rows="2"
        placeholder="输入你的想法..."
        @keydown.enter.ctrl="sendMessage"
        :disabled="aiTyping || chatEnded"
      />
      <div class="input-actions">
        <el-button
          type="primary"
          @click="sendMessage"
          :disabled="!userInput.trim() || aiTyping || chatEnded"
          :loading="aiTyping"
        >
          发送
        </el-button>
        <el-button
          v-if="!chatEnded"
          type="success"
          plain
          @click="endChat"
          :disabled="messages.length < 2"
        >
          我理解了，保存错题
        </el-button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, nextTick, watch } from 'vue'
import { ElMessage } from 'element-plus'
import MarkdownKatex from '@/components/MarkdownKatex.vue'
import { guidedChat } from '@/api/index'

const props = defineProps({
  wrongQuestionId: {
    type: Number,
    default: null
  },
  questionText: {
    type: String,
    default: ''
  },
  userAnswer: {
    type: String,
    default: ''
  },
  correctAnswer: {
    type: String,
    default: ''
  }
})

const emit = defineEmits(['chat-ended', 'save-question'])

const messages = ref([])
const userInput = ref('')
const aiTyping = ref(false)
const chatEnded = ref(false)
const messagesContainer = ref(null)

// 发送消息
async function sendMessage() {
  const text = userInput.value.trim()
  if (!text) return

  // 添加用户消息
  messages.value.push({
    role: 'user',
    content: text
  })
  userInput.value = ''

  // 滚动到底部
  await nextTick()
  scrollToBottom()

  // 调用AI
  aiTyping.value = true
  try {
    const res = await guidedChat({
      message: text,
      wrong_question_id: props.wrongQuestionId,
      context: messages.value.slice(0, -1) // 不包含刚添加的用户消息
    })

    // 添加AI回复
    messages.value.push({
      role: 'assistant',
      content: res.reply
    })

    // 检查是否应该结束对话
    if (res.should_save) {
      chatEnded.value = true
      ElMessage.success('AI认为你已经理解了这道题！')
    }

    // 滚动到底部
    await nextTick()
    scrollToBottom()
  } catch (error) {
    ElMessage.error('AI回复失败: ' + (error.response?.data?.detail || error.message))
  } finally {
    aiTyping.value = false
  }
}

// 结束对话
function endChat() {
  chatEnded.value = true
  emit('chat-ended', messages.value)
  ElMessage.success('对话已结束，可以保存错题了')
}

// 滚动到底部
function scrollToBottom() {
  if (messagesContainer.value) {
    messagesContainer.value.scrollTop = messagesContainer.value.scrollHeight
  }
}

// 开始对话（AI发起第一个问题）
async function startChat() {
  if (!props.questionText) return

  aiTyping.value = true
  try {
    // 学生先说"我准备好理解这道题了"
    const res = await guidedChat({
      message: '老师，我准备好理解这道题了，请引导我思考。',
      wrong_question_id: props.wrongQuestionId,
      context: []
    })

    // 添加AI的第一条引导消息
    messages.value.push({
      role: 'assistant',
      content: res.reply
    })

    await nextTick()
    scrollToBottom()
  } catch (error) {
    ElMessage.error('启动对话失败，请重试')
  } finally {
    aiTyping.value = false
  }
}

// 暴露给父组件的方法
defineExpose({
  startChat,
  endChat
})
</script>

<style scoped>
.ai-guided-chat {
  display: flex;
  flex-direction: column;
  height: 400px;
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  overflow: hidden;
}

.chat-messages {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
  background: #f5f7fa;
}

.chat-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 100%;
}

.message-item {
  display: flex;
  gap: 12px;
  margin-bottom: 16px;
  animation: fadeIn 0.3s ease;
}

@keyframes fadeIn {
  from {
    opacity: 0;
    transform: translateY(10px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.message-avatar {
  flex-shrink: 0;
}

.message-content {
  flex: 1;
}

.message-text {
  padding: 10px 14px;
  border-radius: 8px;
  line-height: 1.6;
  word-break: break-word;
}

.message-item.user .message-text {
  background: #e1f3d8;
  color: #67c23a;
}

.message-item.assistant .message-text {
  background: #fff;
  color: #303133;
  border: 1px solid #e4e7ed;
}

.message-typing {
  display: flex;
  gap: 4px;
  padding: 10px 14px;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  width: fit-content;
}

.message-typing span {
  width: 8px;
  height: 8px;
  background: #409eff;
  border-radius: 50%;
  animation: typing 1.4s infinite;
}

.message-typing span:nth-child(2) {
  animation-delay: 0.2s;
}

.message-typing span:nth-child(3) {
  animation-delay: 0.4s;
}

@keyframes typing {
  0%, 100% {
    opacity: 0.3;
  }
  50% {
    opacity: 1;
  }
}

.chat-input-area {
  padding: 16px;
  background: #fff;
  border-top: 1px solid #e4e7ed;
}

.input-actions {
  display: flex;
  gap: 8px;
  margin-top: 8px;
  justify-content: flex-end;
}
</style>