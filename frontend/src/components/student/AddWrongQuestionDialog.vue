<template>
  <el-dialog
    v-model="visible"
    title="添加错题"
    width="720px"
    top="4vh"
    :close-on-click-modal="false"
    :destroy-on-close="true"
    :fullscreen="isMobile"
    append-to-body
  >
    <el-form ref="formRef" :model="form" :rules="rules" label-width="90px">
      <el-form-item label="科目" prop="subject_id">
        <el-select v-model="form.subject_id" placeholder="请选择科目" style="width: 100%" @change="handleSubjectChange">
          <el-option v-for="sub in subjects" :key="sub.id" :label="sub.name" :value="sub.id" />
        </el-select>
      </el-form-item>

      <el-form-item label="知识点" prop="knowledge_point_id">
        <el-select v-model="form.knowledge_point_id" placeholder="请先选择科目" style="width: 100%" :disabled="!form.subject_id" clearable>
          <el-option v-for="kp in knowledgePoints" :key="kp.id" :label="kp.title || kp.name" :value="kp.id" />
        </el-select>
      </el-form-item>

      <el-form-item label="题目" prop="question">
        <el-input v-model="form.question" type="textarea" :rows="3" placeholder="请输入题目内容（文字或图片URL）" />
      </el-form-item>

      <el-form-item label="题目图片">
        <div class="image-upload-row">
          <el-input v-model="form.image_url" placeholder="图片URL" style="flex: 1" />
          <el-button @click="triggerUpload" style="margin-left: 8px">上传图片</el-button>
          <input ref="fileInputRef" type="file" accept="image/*" style="display: none" @change="handleFileChange" />
        </div>
        <div v-if="form.image_url" class="image-preview">
          <img :src="form.image_url" alt="题目图片" />
        </div>
      </el-form-item>

      <el-form-item label="我的答案" prop="my_answer">
        <el-input v-model="form.my_answer" type="textarea" :rows="2" placeholder="请输入你的答案" />
      </el-form-item>

      <el-form-item label="正确答案" prop="correct_answer">
        <el-input v-model="form.correct_answer" type="textarea" :rows="2" placeholder="请输入正确答案" />
      </el-form-item>

      <el-form-item label="解析">
        <el-input v-model="form.analysis" type="textarea" :rows="2" placeholder="请输入题目解析" />
      </el-form-item>

      <el-form-item label="错误原因">
        <el-input v-model="form.mistake_type" type="textarea" :rows="2" placeholder="请输入错误原因" />
      </el-form-item>
    </el-form>

    <template #footer>
      <el-button @click="visible = false">取消</el-button>
      <el-button type="primary" :loading="saving" @click="submitForm">添加错题</el-button>
    </template>
  </el-dialog>
</template>

<script setup>
import { ref, computed, watch, onMounted, onUnmounted } from 'vue'
import { ElMessage } from 'element-plus'
import { createWrongQuestion, getSubjects, getKnowledgePoints, uploadImage } from '@/api/index'

const windowWidth = ref(window.innerWidth)
const isMobile = computed(() => windowWidth.value < 768)

function onResize() { windowWidth.value = window.innerWidth }

onMounted(() => window.addEventListener('resize', onResize))
onUnmounted(() => window.removeEventListener('resize', onResize))

const props = defineProps({
  modelValue: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['update:modelValue', 'success'])

const visible = computed({
  get: () => props.modelValue,
  set: (val) => emit('update:modelValue', val)
})

const subjects = ref([])
const knowledgePoints = ref([])
const saving = ref(false)
const formRef = ref(null)
const fileInputRef = ref(null)

const form = ref({
  subject_id: null,
  knowledge_point_id: null,
  question: '',
  image_url: '',
  my_answer: '',
  correct_answer: '',
  analysis: '',
  mistake_type: ''
})

const rules = {
  subject_id: [{ required: true, message: '请选择科目', trigger: 'change' }],
  question: [{ required: true, message: '请输入题目', trigger: 'blur' }],
  my_answer: [{ required: true, message: '请输入你的答案', trigger: 'blur' }],
  correct_answer: [{ required: true, message: '请输入正确答案', trigger: 'blur' }]
}

watch(visible, async (val) => {
  if (val) {
    resetForm()
    await loadSubjects()
  }
})

function resetForm() {
  form.value = {
    subject_id: null,
    knowledge_point_id: null,
    question: '',
    image_url: '',
    my_answer: '',
    correct_answer: '',
    analysis: '',
    mistake_type: ''
  }
  knowledgePoints.value = []
}

async function loadSubjects() {
  try {
    const res = await getSubjects()
    subjects.value = Array.isArray(res.data) ? res.data : []
  } catch (e) {
    console.error('加载科目失败:', e)
  }
}

async function handleSubjectChange(subjectId) {
  form.value.knowledge_point_id = null
  if (subjectId) {
    await loadKnowledgePoints(subjectId)
  }
}

async function loadKnowledgePoints(subjectId) {
  try {
    const res = await getKnowledgePoints(subjectId)
    knowledgePoints.value = Array.isArray(res.data) ? res.data : []
  } catch (e) {
    console.error('加载知识点失败:', e)
  }
}

function triggerUpload() {
  fileInputRef.value?.click()
}

async function handleFileChange(e) {
  const file = e.target.files[0]
  if (!file) return

  try {
    const formData = new FormData()
    formData.append('file', file)
    const res = await uploadImage(formData)
    if (res?.data?.url) {
      form.value.image_url = res.data.url
      ElMessage.success('图片上传成功')
    }
  } catch (error) {
    ElMessage.error('图片上传失败')
  }
  e.target.value = ''
}

async function submitForm() {
  if (!formRef.value) return

  try {
    await formRef.value.validate()
  } catch {
    return
  }

  saving.value = true
  try {
    const data = {
      subject_id: form.value.subject_id,
      knowledge_point_id: form.value.knowledge_point_id || null,
      question: form.value.question,
      image_url: form.value.image_url || '',
      my_answer: form.value.my_answer,
      correct_answer: form.value.correct_answer,
      analysis: form.value.analysis || '',
      mistake_type: form.value.mistake_type || ''
    }

    await createWrongQuestion(data)
    ElMessage.success('添加成功')
    emit('success')
    visible.value = false
  } catch (error) {
    console.error('添加失败:', error)
    ElMessage.error('添加失败: ' + (error.response?.data?.detail || error.message))
  } finally {
    saving.value = false
  }
}
</script>

<style scoped>
.image-upload-row {
  display: flex;
  align-items: center;
}

.image-preview {
  margin-top: 8px;
  max-width: 200px;
}

.image-preview img {
  max-width: 100%;
  border-radius: 4px;
}

@media (max-width: 768px) {
  :deep(.el-dialog__footer) { display: flex; justify-content: center; flex-wrap: wrap; gap: 8px; }
  .form-row { flex-direction: column; gap: 12px; }
  .form-row .el-form-item { margin-bottom: 0; }
}
</style>
