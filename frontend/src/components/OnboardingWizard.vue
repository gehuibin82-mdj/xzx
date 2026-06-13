<template>
  <transition name="wizard-fade">
    <div v-if="visible" class="onboarding-overlay">
      <div class="wizard-card">
        <!-- 步骤指示器 -->
        <div class="wizard-steps">
          <div v-for="s in totalSteps" :key="s" class="step-dot"
               :class="{ active: s === currentStep, done: s < currentStep }">
            <div class="dot">{{ s < currentStep ? '&#10003;' : s }}</div>
          </div>
        </div>

        <!-- 步骤1: 欢迎 -->
        <div v-if="currentStep === 1" class="wizard-step">
          <div class="step-icon">🌟</div>
          <h2>欢迎来到小紫希自习平台！</h2>
          <p class="step-desc">让我们花30秒设置一下，为你定制专属学习体验</p>
          <el-button type="primary" size="large" round @click="nextStep" class="wizard-btn">
            开始设置 →
          </el-button>
        </div>

        <!-- 步骤2: 选择年级 -->
        <div v-if="currentStep === 2" class="wizard-step">
          <div class="step-icon">📖</div>
          <h2>你现在读几年级？</h2>
          <p class="step-desc">帮助我们为你推荐适合的知识点</p>
          <div class="grade-grid">
            <div v-for="g in gradeOptions" :key="g"
                 class="grade-option" :class="{ selected: form.grade === g }"
                 @click="form.grade = g">
              {{ g }}
            </div>
          </div>
          <div class="btn-row">
            <el-button text @click="prevStep">← 返回</el-button>
            <el-button type="primary" :disabled="!form.grade" @click="nextStep" class="wizard-btn">
              下一步 →
            </el-button>
          </div>
        </div>

        <!-- 步骤3: 选择学期 -->
        <div v-if="currentStep === 3" class="wizard-step">
          <div class="step-icon">🗓️</div>
          <h2>现在是哪个学期？</h2>
          <div class="grade-grid grade-grid-2">
            <div v-for="s in semesterOptions" :key="s"
                 class="grade-option" :class="{ selected: form.semester === s }"
                 @click="form.semester = s">
              {{ s }}
            </div>
          </div>
          <div class="btn-row">
            <el-button text @click="prevStep">← 返回</el-button>
            <el-button type="primary" :disabled="!form.semester" @click="nextStep" class="wizard-btn">
              下一步 →
            </el-button>
          </div>
        </div>

        <!-- 步骤4: 学习偏好 -->
        <div v-if="currentStep === 4" class="wizard-step">
          <div class="step-icon">🎯</div>
          <h2>你更喜欢哪种学习方式？</h2>
          <p class="step-desc">我们会根据你的偏好安排每日任务优先级</p>
          <div class="pref-options">
            <div v-for="p in prefOptions" :key="p.value"
                 class="pref-card" :class="{ selected: form.learning_preference === p.value }"
                 @click="form.learning_preference = p.value">
              <div class="pref-icon">{{ p.icon }}</div>
              <div class="pref-title">{{ p.label }}</div>
              <div class="pref-desc">{{ p.desc }}</div>
            </div>
          </div>
          <div class="btn-row">
            <el-button text @click="prevStep">← 返回</el-button>
            <el-button type="primary" @click="handleFinish" :loading="saving" class="wizard-btn">
              完成设置 ✓
            </el-button>
          </div>
        </div>
      </div>
    </div>
  </transition>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { getUserInfo, updateUserPreferences } from '@/api/index'

const emit = defineEmits(['complete'])

const visible = ref(false)
const currentStep = ref(1)
const totalSteps = 4
const saving = ref(false)

const form = reactive({
  grade: '',
  semester: '',
  learning_preference: 'learn_first'
})

const gradeOptions = [
  '小学一年级', '小学二年级', '小学三年级', '小学四年级', '小学五年级', '小学六年级',
  '七年级', '八年级', '九年级',
  '高一', '高二', '高三'
]

const semesterOptions = ['上学期', '下学期']

const prefOptions = [
  { value: 'learn_first', icon: '📖', label: '先学新知识', desc: '优先学习新的知识点，打好基础' },
  { value: 'practice_first', icon: '✏️', label: '先做练习题', desc: '优先通过做题巩固，在做中学' },
  { value: 'review_first', icon: '🔄', label: '先复习巩固', desc: '优先复习之前学过的内容' }
]

function nextStep() {
  if (currentStep.value < totalSteps) currentStep.value++
}

function prevStep() {
  if (currentStep.value > 1) currentStep.value--
}

async function handleFinish() {
  saving.value = true
  try {
    await updateUserPreferences({
      grade: form.grade,
      semester: form.semester,
      learning_preference: form.learning_preference
    })
    localStorage.setItem('onboarding_completed', 'true')
    visible.value = false
    emit('complete')
  } catch (err) {
    localStorage.setItem('onboarding_completed', 'true')
    visible.value = false
    emit('complete')
  } finally {
    saving.value = false
  }
}

onMounted(async () => {
  // 先检查后端标记
  try {
    const info = await getUserInfo()
    if (info?.onboarding_completed) {
      localStorage.setItem('onboarding_completed', 'true')
      visible.value = false
      return
    }
    // 回填已有偏好
    if (info?.grade) form.grade = info.grade
    if (info?.semester) form.semester = info.semester
    if (info?.learning_preference) form.learning_preference = info.learning_preference
  } catch (err) {
    // API失败时不弹出引导
  }
  // 检查本地缓存（双保险）
  if (localStorage.getItem('onboarding_completed') === 'true') {
    visible.value = false
    return
  }
  visible.value = true
})
</script>

<style scoped>
.onboarding-overlay {
  position: fixed;
  top: 0; left: 0; right: 0; bottom: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 9999;
  backdrop-filter: blur(4px);
}

.wizard-card {
  background: var(--bg-card, #fff);
  border-radius: 20px;
  padding: 36px 40px;
  max-width: 520px;
  width: 90%;
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.15);
  text-align: center;
}

.wizard-steps {
  display: flex;
  justify-content: center;
  gap: 12px;
  margin-bottom: 28px;
}

.step-dot .dot {
  width: 32px; height: 32px;
  border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  font-size: 13px; font-weight: 600;
  background: var(--progress-bg, #e0e0e0);
  color: var(--text-hint);
  transition: all 0.3s;
}

.step-dot.active .dot {
  background: #2d5a27;
  color: #fff;
  transform: scale(1.15);
  box-shadow: 0 2px 12px rgba(45, 90, 39, 0.4);
}

.step-dot.done .dot {
  background: #4CAF50;
  color: #fff;
}

.wizard-step h2 {
  font-size: 20px;
  color: var(--text-primary);
  margin: 0 0 8px;
}

.step-icon { font-size: 48px; margin-bottom: 16px; }

.step-desc {
  font-size: 14px;
  color: var(--text-secondary);
  margin: 0 0 24px;
}

.wizard-btn {
  padding: 10px 32px !important;
  font-size: 15px !important;
  border-radius: 20px !important;
}

/* 年级选择 */
.grade-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 10px;
  margin-bottom: 24px;
}

.grade-grid-2 {
  grid-template-columns: repeat(2, 1fr);
  max-width: 280px;
  margin-left: auto;
  margin-right: auto;
}

.grade-option {
  padding: 12px 8px;
  border-radius: 10px;
  border: 2px solid var(--border-color, #e0e0e0);
  font-size: 14px;
  color: var(--text-primary);
  cursor: pointer;
  transition: all 0.2s;
  font-weight: 500;
}

.grade-option:hover {
  border-color: #4CAF50;
  background: rgba(76, 175, 80, 0.05);
}

.grade-option.selected {
  border-color: #2d5a27;
  background: rgba(45, 90, 39, 0.08);
  color: #2d5a27;
  font-weight: 600;
}

/* 学习偏好 */
.pref-options {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-bottom: 24px;
}

.pref-card {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 14px 18px;
  border-radius: 12px;
  border: 2px solid var(--border-color, #e0e0e0);
  cursor: pointer;
  transition: all 0.2s;
  text-align: left;
}

.pref-card:hover {
  border-color: #4CAF50;
}

.pref-card.selected {
  border-color: #2d5a27;
  background: rgba(45, 90, 39, 0.06);
}

.pref-icon { font-size: 28px; flex-shrink: 0; }

.pref-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
}

.pref-desc {
  font-size: 12px;
  color: var(--text-hint);
  margin-top: 2px;
}

.btn-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

/* 动画 */
.wizard-fade-enter-active { transition: opacity 0.3s ease; }
.wizard-fade-leave-active { transition: opacity 0.3s ease; }
.wizard-fade-enter-from, .wizard-fade-leave-to { opacity: 0; }

/* 响应式 */
@media (max-width: 480px) {
  .wizard-card { padding: 24px 20px; }
  .grade-grid { grid-template-columns: repeat(3, 1fr); gap: 8px; }
  .grade-option { padding: 10px 4px; font-size: 12px; }
}
</style>
