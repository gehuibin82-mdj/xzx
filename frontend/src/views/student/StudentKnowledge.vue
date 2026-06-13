<template>
  <div class="knowledge-page">
    <!-- 学段选择页 -->
    <div v-if="view === 'grades'" class="grades-view">
      <div class="grade-grid">
        <div
          v-for="g in grades"
          :key="g.value"
          class="grade-card"
          :class="{ 'has-data': g.count > 0 }"
          @click="selectGrade(g)"
        >
          <div class="grade-icon" :style="{ background: g.color }">
            {{ g.emoji }}
          </div>
          <span class="grade-label">{{ g.label }}</span>
        </div>
      </div>

      <!-- 推荐资料区 -->
      <div v-if="featuredResources.length" class="featured-section">
        <div class="section-header">
          <h3>{{ featuredTitle }}</h3>
          <span class="more-link" @click="goFeatured">查看更多 ›</span>
        </div>
        <div class="featured-list">
          <div
            v-for="item in featuredResources.slice(0, 3)"
            :key="item.id"
            class="featured-card"
            @click="openUnit(item)"
          >
            <img v-if="item.cover" :src="item.cover" class="featured-cover" />
            <div v-else class="featured-cover placeholder">{{ item.title[0] }}</div>
            <div class="featured-info">
              <h4>{{ item.title }}</h4>
              <p class="featured-subtitle">{{ item.subtitle || item.title }}</p>
              <span class="featured-price">{{ item.price || '免费' }}</span>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 学科/单元列表页 -->
    <div v-else-if="view === 'units'" class="units-view">
      <!-- 紫色头部 -->
      <div class="unit-header" :style="{ background: headerGradient }">
        <h1>{{ currentGradeLabel }} {{ currentSubjectName }}</h1>
      </div>

      <div class="units-body">
        <div class="units-toolbar">
          <span class="update-info">已更新{{ unitCount }}期</span>
          <span class="intro-link" @click="showIntro = true">商品介绍 ›</span>
        </div>

        <el-tabs v-model="activeTab" class="unit-tabs">
          <el-tab-pane label="目录" name="catalog"></el-tab-pane>
          <el-tab-pane label="详情" name="detail"></el-tab-pane>
        </el-tabs>

        <!-- 新上提醒 -->
        <div class="new-alert">
          <span class="alert-icon">🔔</span>
          <span>上新提醒，有新课上架将通知您</span>
          <el-button type="warning" size="small" round @click="toggleNotify">
            {{ notified ? '已开启' : '开启' }}
          </el-button>
        </div>

        <!-- 单元列表 -->
        <div class="unit-list">
          <div
            v-for="(unit, idx) in filteredUnits"
            :key="unit.id"
            class="unit-item"
            @click="openUnit(unit)"
          >
            <div class="unit-main">
              <h3 class="unit-title">{{ unit.title }}</h3>
              <div class="unit-meta">
                <span class="meta-tag">{{ unit.subject_name || currentSubjectName }}</span>
                <span class="meta-date">{{ formatDate(unit.created_at) }}</span>
                <span class="meta-study">{{ unit.study_count || 0 }}次学习</span>
                <span v-if="unit.is_mastered" class="meta-done">已学完</span>
              </div>
            </div>
            <el-tag v-if="unit.is_new" type="success" size="small" class="new-badge">上新到啦</el-tag>
          </div>
        </div>

        <div v-if="!filteredUnits.length && !loading" class="empty-units">
          <el-empty description="该年级学科暂无学习单元" />
        </div>
      </div>
    </div>

    <!-- 单元详情页 -->
    <div v-else-if="view === 'detail'" class="detail-view">
      <div class="detail-header" :style="{ background: headerGradient }">
        <h1>{{ currentUnit?.title }}</h1>
        <p class="detail-meta">{{ formatDate(currentUnit?.created_at) }} | {{ currentUnit?.study_count || 0 }}次学习</p>
        <el-button class="follow-btn" plain round size="small">
          <el-icon><Bell /></el-icon> 关注公众号 ›
        </el-button>
      </div>

      <div class="detail-body">
        <!-- 导航 -->
        <div class="detail-nav">
          <span class="nav-btn" @click="prevUnit">‹ 上一篇</span>
          <span class="nav-btn" @click="backToList">回专栏</span>
          <span class="nav-btn" @click="nextUnit">下一篇 ›</span>
        </div>

        <!-- 文件列表 -->
        <div class="file-section">
          <div class="file-header">
            <h3>资料 ({{ unitFiles.length }})</h3>
            <span class="file-more" @click="showAllFiles = true">查看更多 ›</span>
          </div>
          <div class="file-list">
            <div
              v-for="file in displayFiles"
              :key="file.id || file.name"
              class="file-item"
            >
              <div class="file-icon">
                <span class="word-icon">W</span>
              </div>
              <span class="file-name">{{ file.name }}</span>
              <el-dropdown trigger="click" @command="handleFileAction($event, file)">
                <el-icon class="file-more-btn"><MoreFilled /></el-icon>
                <template #dropdown>
                  <el-dropdown-menu>
                    <el-dropdown-item command="preview">预览</el-dropdown-item>
                    <el-dropdown-item command="download">下载{{ file.size ? ` (${file.size})` : '' }}</el-dropdown-item>
                    <el-dropdown-item command="copylink">复制下载链接</el-dropdown-item>
                  </el-dropdown-menu>
                </template>
              </el-dropdown>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 资料弹窗 -->
    <el-dialog v-model="showFileModal" title="资料" width="420px" :close-on-click-modal="true">
      <div class="modal-file-list">
        <div v-for="f in unitFiles" :key="f.id || f.name" class="modal-file-item">
          <span class="mf-icon">W</span>
          <span class="mf-name">{{ f.name }}</span>
          <el-dropdown trigger="click" @command="handleFileAction($event, f)">
            <el-icon><MoreFilled /></el-icon>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="preview">预览</el-dropdown-item>
                <el-dropdown-item command="download">下载{{ f.size ? ` (${f.size})` : '' }}</el-dropdown-item>
                <el-dropdown-item command="copylink">复制下载链接</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </div>
    </el-dialog>

    <!-- 预览弹窗 -->
    <el-dialog v-model="showPreviewModal" :title="previewTitle" width="800px" :close-on-click-modal="true" top="2vh">
      <div class="preview-content-wrapper">
        <div v-if="previewType === 'image'" class="image-preview-area">
          <img :src="previewUrl" alt="预览图片" class="preview-image" />
        </div>
        <div v-else-if="previewType === 'content'" class="content-preview-area">
          <div class="markdown-body" v-html="renderedContent"></div>
        </div>
        <div v-else class="file-preview-area">
          <iframe :src="previewUrl" class="preview-frame" frameborder="0" allow="fullscreen"></iframe>
        </div>
      </div>
      <template #footer>
        <el-button @click="downloadPreviewFile" type="primary" plain>
          <el-icon><Download /></el-icon> 下载文件
        </el-button>
      </template>
    </el-dialog>

    <!-- 返回按钮 -->
    <div v-if="view !== 'grades'" class="back-bar">
      <el-button text @click="goBack">‹ 返回</el-button>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { getSubjects, getKnowledgePoints, getPublicLearningMaterials, previewLearningMaterialText } from '@/api/index'
import { ElMessage } from 'element-plus'
import { Bell, MoreFilled, Download } from '@element-plus/icons-vue'

const router = useRouter()
const route = useRoute()

const view = ref('grades')
const loading = ref(false)
const grades = ref([])
const subjects = ref([])
const units = ref([])
const currentGrade = ref('')
const currentSubjectId = ref(null)
const currentUnit = ref(null)
const unitFiles = ref([])
const activeTab = ref('catalog')
const showIntro = ref(false)
const notified = ref(false)
const showAllFiles = ref(false)
const showFileModal = ref(false)
const showPreviewModal = ref(false)
const previewUrl = ref('')
const previewTitle = ref('')
const previewType = ref('')
const previewFileObj = ref(null)
const renderedContent = ref('')

const GRADE_COLORS = [
  '#e8d5f0', '#d5e1f0', '#fce4ec', '#fce4ec',
  '#b3e5fc', '#b3e5fc', '#e0f2f1', '#e0f2f1',
  '#fff9c4', '#fff9c4', '#ffe0b2', '#ffe0b2',
  '#f8bbd9', '#f8bbd9', '#e8f5e9', '#e8f5e9',
  '#f48fb1', '#f48fb1', '#d1c4e9', '#a5d6a7',
]

const GRADE_EMOJIS = ['📚','📖','✏️','📝','🎒','🎓','📐','📊','🔬','🧪','🌍','🗺️','🎯','🏆','⭐','💫','🌟','📋']

const GRADE_LABELS = [
  '一年级上册','一年级下册','二年级上册','二年级下册',
  '三年级上册','三年级下册','四年级上册','四年级下册',
  '五年级上册','五年级下册','六年级上册','六年级下册',
  '七年级上册','七年级下册','八年级上册','八年级下册',
  '九年级上册','九年级下册','小升初专项','中考专项',
]

function buildGrades(counts) {
  return GRADE_LABELS.map((label, i) => ({
    label,
    value: label,
    emoji: GRADE_EMOJIS[i] || '📖',
    color: GRADE_COLORS[i] || '#e0e0e0',
    count: counts[label] || 0,
  }))
}

const currentGradeLabel = computed(() => currentGrade.value || '')
const currentSubjectName = computed(() => {
  const s = subjects.value.find(s => s.id === currentSubjectId.value)
  return s?.name || ''
})
const unitCount = computed(() => units.value.length)

const headerGradient = computed(() => {
  const gradients = [
    'linear-gradient(135deg, #a78bfa, #7c3aed)',
    'linear-gradient(135deg, #60a5fa, #3b82f6)',
    'linear-gradient(135deg, #34d399, #059669)',
    'linear-gradient(135deg, #f472b6, #db2777)',
    'linear-gradient(135deg, #fbbf24, #d97706)',
  ]
  const hash = (currentGradeLabel.value || '').length + (currentSubjectId.value || 0)
  return gradients[hash % gradients.length]
})

const featuredTitle = computed(() => {
  const s = subjects.value.find(s => s.id === currentSubjectId.value)
  if (!currentSubjectId.value) return '热门资料'
  return `${s?.name || ''}练字字帖`
})

const featuredResources = computed(() => {
  if (view.value !== 'grades') return []
  const all = units.value.filter(u => u.title.includes('练') || u.title.includes('字帖'))
  return all.length ? all : units.value.slice(0, 5).filter(u => u.cover)
})

const filteredUnits = computed(() => units.value)

const displayFiles = computed(() => showAllFiles.value ? unitFiles.value : unitFiles.value.slice(0, 5))

async function loadGrades() {
  loading.value = true
  try {
    const [kpRes, matRes] = await Promise.allSettled([
      getKnowledgePoints(),
      getPublicLearningMaterials(),
    ])
    const counts = {}
    if (kpRes.status === 'fulfilled') {
      const list = Array.isArray(kpRes.value) ? kpRes.value : (kpRes.value.data || [])
      list.forEach(kp => {
        const key = kp.grade || ''
        counts[key] = (counts[key] || 0) + 1
      })
    }
    if (matRes.status === 'fulfilled') {
      const mats = Array.isArray(matRes.value) ? matRes.value : []
      mats.forEach(m => {
        const key = m.grade || ''
        counts[key] = (counts[key] || 0) + 1
      })
    }
    grades.value = buildGrades(counts)
  } catch (e) {
    console.error('加载失败:', e)
    grades.value = buildGrades({})
  } finally {
    loading.value = false
  }
}

async function selectGrade(g) {
  if (g.count === 0) {
    // 没有数据也允许进入，显示空状态
  }
  currentGrade.value = g.value
  view.value = 'units'
  await loadSubjectsAndUnits()
}

async function loadSubjectsAndUnits() {
  loading.value = true
  try {
    const [subRes, kpRes, matRes] = await Promise.allSettled([
      getSubjects(),
      getKnowledgePoints(),
      getPublicLearningMaterials(currentGrade.value ? { grade: currentGrade.value } : undefined),
    ])
    if (subRes.status === 'fulfilled') {
      subjects.value = Array.isArray(subRes.value) ? subRes.value : (subRes.value.data || [])
    }
    const merged = []
    if (kpRes.status === 'fulfilled') {
      const list = Array.isArray(kpRes.value) ? kpRes.value : (kpRes.value.data || [])
      list
        .filter(kp => !currentGrade.value || kp.grade === currentGrade.value)
        .forEach(kp => {
          merged.push({
            ...kp,
            _source: 'kp',
            subject_name: subjects.value.find(s => s.id === kp.subject_id)?.name || '',
            is_new: isNewKp(kp),
            is_mastered: kp.mastered || false,
            study_count: kp.study_count || 0,
          })
        })
    }
    if (matRes.status === 'fulfilled') {
      const mats = Array.isArray(matRes.value) ? matRes.value : []
      mats.forEach(m => {
        merged.push({
          id: m.id,
          title: m.title,
          content: m.description || '',
          grade: m.grade || '',
          subject_id: m.subject_id,
          file_url: m.file_url || '',
          file_name: m.file_name || '',
          file_type: m.file_type || '',
          file_size: m.file_size || 0,
          cover_url: m.cover_url || '',
          created_at: m.created_at,
          tags: m.tags || '',
          difficulty: 3,
          _source: 'material',
          subject_name: subjects.value.find(s => s.id === m.subject_id)?.name || '',
          is_new: isNewDate(m.created_at),
          is_mastered: false,
          study_count: 0,
        })
      })
    }
    units.value = merged.sort((a, b) => {
      if (a.created_at && b.created_at) {
        return new Date(b.created_at) - new Date(a.created_at)
      }
      return 0
    })

    if (subjects.value.length && !currentSubjectId.value) {
      currentSubjectId.value = subjects.value[0].id
    }
  } catch (e) {
    console.error('加载失败:', e)
  } finally {
    loading.value = false
  }
}

function isNewKp(kp) {
  if (!kp.created_at) return false
  const days = (Date.now() - new Date(kp.created_at).getTime()) / 86400000
  return days < 7
}

function isNewDate(dateStr) {
  if (!dateStr) return false
  const days = (Date.now() - new Date(dateStr).getTime()) / 86400000
  return days < 7
}

function openUnit(unit) {
  currentUnit.value = unit
  unitFiles.value = parseFiles(unit)
  view.value = 'detail'
  showAllFiles.value = false
}

function parseFiles(unit) {
  if (unit.files && Array.isArray(unit.files)) return unit.files
  const files = []
  if (unit._source === 'material' && unit.file_url) {
    files.push({
      id: unit.id,
      name: unit.file_name || '下载文件',
      url: unit.file_url,
      size: formatByteSize(unit.file_size),
      type: unit.file_type || 'file'
    })
  } else if (unit.content) {
    files.push({ id: 1, name: '知识点内容.md', size: '', type: 'content' })
  }
  return files
}

function formatByteSize(bytes) {
  if (!bytes) return ''
  const k = 1024
  const sizes = ['B', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i]
}

function goBack() {
  if (view.value === 'detail') {
    view.value = 'units'
  } else if (view.value === 'units') {
    view.value = 'grades'
    currentGrade.value = ''
    currentSubjectId.value = null
  }
}

function backToList() { view.value = 'units' }

function prevUnit() {
  const idx = units.value.findIndex(u => u.id === currentUnit.value?.id)
  if (idx > 0) openUnit(units.value[idx - 1])
}
function nextUnit() {
  const idx = units.value.findIndex(u => u.id === currentUnit.value?.id)
  if (idx < units.value.length - 1) openUnit(units.value[idx + 1])
}

function toggleNotify() { notified.value = !notified.value }
function goFeatured() {
  if (featuredResources.value[0]) openUnit(featuredResources.value[0])
}

function formatDate(d) {
  if (!d) return ''
  try { return new Date(d).toLocaleDateString('zh-CN', { month: '2-digit', day: '2-digit' }) }
  catch { return d }
}

const IMAGE_EXTS = ['jpg', 'jpeg', 'png', 'gif']
const OFFICE_EXTS = ['doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx']

function getFileExt(url) {
  if (!url) return ''
  const parts = url.split('.')
  return parts[parts.length - 1].toLowerCase().split('?')[0]
}

function isImageFile(url) { return IMAGE_EXTS.includes(getFileExt(url)) }
function isOfficeFile(url) { return OFFICE_EXTS.includes(getFileExt(url)) }

function getDownloadName(file) {
  if (file.name && !/^\d+$/.test(file.name.replace(/\.[^.]+$/, ''))) return file.name
  const title = currentUnit.value?.title || '学习资料'
  const ext = file.url ? '.' + getFileExt(file.url) : ''
  return title + ext
}

async function openPreview(file) {
  previewFileObj.value = file
  if (file.type === 'content' && currentUnit.value) {
    previewType.value = 'content'
    previewTitle.value = currentUnit.value.title
    renderedContent.value = (currentUnit.value.content || '').replace(/\n/g, '<br>')
  } else if (isImageFile(file.url)) {
    previewType.value = 'image'
    previewUrl.value = file.url
    previewTitle.value = file.name || '图片预览'
  } else if (isOfficeFile(file.url)) {
    previewType.value = 'content'
    previewTitle.value = file.name || '文件预览'
    try {
      const res = await previewLearningMaterialText(file.url)
      renderedContent.value = res.html || ''
    } catch (e) {
      renderedContent.value = `<p style="color:#f56c6c">文件解析失败:</p><p>${e?.response?.data?.detail || e.message}</p>`
    }
  } else {
    previewType.value = 'file'
    previewUrl.value = file.url
    previewTitle.value = file.name || '文件预览'
  }

  showPreviewModal.value = true
}

function downloadPreviewFile() {
  if (!previewFileObj.value) return
  doDownload(previewFileObj.value)
}

function doDownload(file) {
  if (!file.url) { ElMessage.warning('无下载链接'); return }
  const a = document.createElement('a')
  a.href = file.url
  a.download = getDownloadName(file)
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  ElMessage.success(`正在下载: ${getDownloadName(file)}`)
}

async function handleFileAction(cmd, file) {
  switch (cmd) {
    case 'preview':
      openPreview(file)
      break
    case 'download':
      doDownload(file)
      break
    case 'copylink':
      try {
        await navigator.clipboard.writeText(file.url || window.location.origin)
        ElMessage.success('链接已复制')
      } catch { ElMessage.error('复制失败') }
      break
  }
}

onMounted(async () => {
  if (route.query.grade) {
    currentGrade.value = route.query.grade
    view.value = 'units'
    await loadSubjectsAndUnits()
    if (route.query.subject_id) currentSubjectId.value = Number(route.query.subject_id)
    if (route.query.kp_id) {
      const kp = units.value.find(u => u.id === Number(route.query.kp_id))
      if (kp) openUnit(kp)
    }
  } else {
    await loadGrades()
  }
})
</script>

<style scoped>
.knowledge-page {
  min-height: 100%;
  padding-bottom: 40px;
}

/* ====== 学段选择 ====== */
.grades-view { padding: 20px; max-width: 800px; margin: 0 auto; }

.grade-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
}

@media (max-width: 600px) {
  .grade-grid { grid-template-columns: repeat(3, 1fr); gap: 12px; }
}
@media (max-width: 400px) {
  .grade-grid { grid-template-columns: repeat(2, 1fr); gap: 10px; }
}

.grade-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 16px 8px 12px;
  border-radius: 16px;
  cursor: pointer;
  transition: all 0.25s ease;
  border: 2px solid transparent;
  background: #fafafa;
}
.grade-card:hover {
  transform: translateY(-3px);
  box-shadow: 0 6px 20px rgba(0,0,0,0.1);
  border-color: rgba(124,58,237,0.3);
}
.grade-card.has-data { background: #fff; }

.grade-icon {
  width: 52px;
  height: 52px;
  border-radius: 14px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 26px;
  margin-bottom: 8px;
  box-shadow: 0 2px 8px rgba(0,0,0,0.08);
}

.grade-label {
  font-size: 13px;
  color: #555;
  text-align: center;
  font-weight: 500;
  line-height: 1.3;
}

/* 推荐资料区 */
.featured-section { margin-top: 32px; }
.section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 14px;
}
.section-header h3 { font-size: 18px; font-weight: 700; margin: 0; color: #333; }
.more-link { font-size: 14px; color: #999; cursor: pointer; }
.more-link:hover { color: #666; }

.featured-list { display: flex; gap: 16px; overflow-x: auto; padding-bottom: 8px; }
.featured-card {
  flex-shrink: 0;
  width: 180px;
  border-radius: 12px;
  overflow: hidden;
  cursor: pointer;
  transition: transform 0.25s;
  background: #fff;
  box-shadow: 0 2px 12px rgba(0,0,0,0.06);
}
.featured-card:hover { transform: translateY(-3px); }

.featured-cover {
  width: 100%; height: 110px;
  object-fit: cover;
  background: linear-gradient(135deg, #89c4f4, #64b5f6);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 36px;
  color: white;
  font-weight: bold;
}
.featured-cover.placeholder { background: linear-gradient(135deg, #a78bfa, #7c3aed); }

.featured-info { padding: 10px 12px; }
.featured-info h4 { margin: 0 0 4px; font-size: 14px; font-weight: 600; color: #333; }
.featured-subtitle { margin: 0 0 6px; font-size: 12px; color: #999; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.featured-price { font-size: 15px; font-weight: 700; color: #ff5722; }

/* ====== 单元列表页 ====== */
.units-view { max-width: 720px; margin: 0 auto; }

.unit-header {
  padding: 36px 24px 28px;
  border-radius: 0 0 20px 20px;
  color: #fff;
  text-align: center;
}
.unit-header h1 { margin: 0; font-size: 26px; font-weight: 700; letter-spacing: 2px; }

.units-body { padding: 0 16px; }

.units-toolbar {
  display: flex; justify-content: space-between;
  align-items: center; padding: 14px 0 8px;
  font-size: 13px; color: #999;
}
.intro-link { cursor: pointer; color: #999; }
.intro-link:hover { color: #666; }

.unit-tabs { margin-bottom: 0; }
.unit-tabs :deep(.el-tabs__header) { margin-bottom: 8px; }

.new-alert {
  display: flex; align-items: center; gap: 8px;
  padding: 10px 16px; background: #fffbe6;
  border-radius: 10px; font-size: 13px; color: #ad6800; margin-bottom: 14px;
}
.alert-icon { font-size: 16px; }

.unit-list { display: flex; flex-direction: column; gap: 0; }

.unit-item {
  display: flex; align-items: center; justify-content: space-between;
  padding: 16px 18px;
  border-bottom: 1px solid #f0f0f0;
  cursor: pointer; transition: background 0.2s;
}
.unit-item:hover { background: #fafafa; }
.unit-item:last-child { border-bottom: none; }

.unit-main { flex: 1; min-width: 0; }
.unit-title {
  margin: 0 0 6px; font-size: 15px; font-weight: 500; color: #333;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.unit-meta { display: flex; gap: 10px; flex-wrap: wrap; font-size: 12px; color: #aaa; }
.meta-tag { background: #f5f5f5; padding: 1px 8px; border-radius: 4px; }
.meta-done { color: #67c23a; font-weight: 500; }
.new-badge { flex-shrink: 0; margin-left: 10px; }

.empty-units { padding: 60px 0; }

/* ====== 单元详情 ====== */
.detail-view { max-width: 720px; margin: 0 auto; }

.detail-header {
  padding: 42px 24px 28px;
  border-radius: 0 0 20px 20px;
  color: #fff;
  position: relative;
}
.detail-header h1 { margin: 0 0 8px; font-size: 22px; font-weight: 700; letter-spacing: 1px; }
.detail-meta { font-size: 13px; opacity: 0.85; margin: 0 0 12px; }
.follow-btn {
  position: absolute; top: 20px; right: 20px;
  color: #fff; border-color: rgba(255,255,255,0.5);
}
.follow-btn:hover { background: rgba(255,255,255,0.15); border-color: #fff; }

.detail-body { padding: 0 16px; }

.detail-nav {
  display: flex; justify-content: center; gap: 32px;
  padding: 16px 0; border-bottom: 1px solid #eee; font-size: 14px; color: #888;
}
.nav-btn { cursor: pointer; }
.nav-btn:hover { color: #555; }

.resource-entry {
  display: flex; align-items: center; gap: 10px;
  padding: 14px 0; font-size: 14px; color: #666;
  border-bottom: 1px solid #f5f5f5;
}
.entry-icon { font-size: 18px; }

.file-section { padding: 16px 0; }
.file-header {
  display: flex; justify-content: space-between; align-items: center;
  margin-bottom: 12px;
}
.file-header h3 { margin: 0; font-size: 16px; font-weight: 600; }
.file-more { font-size: 13px; color: #999; cursor: pointer; }

.file-list { display: flex; flex-direction: column; }
.file-item {
  display: flex; align-items: center; gap: 12px;
  padding: 12px 16px; border-radius: 8px;
  transition: background 0.2s; cursor: default;
}
.file-item:hover { background: #fafafa; }

.file-icon {
  width: 34px; height: 34px; border-radius: 8px;
  background: #e3f2fd; display: flex; align-items: center; justify-content: center;
  flex-shrink: 0;
}
.word-icon {
  width: 22px; height: 22px; border-radius: 5px;
  background: #1976d2; color: #fff;
  display: inline-flex; align-items: center; justify-content: center;
  font-size: 13px; font-weight: 700;
}
.file-name { flex: 1; font-size: 14px; color: #444; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.file-more-btn { color: #bbb; cursor: pointer; font-size: 16px; }
.file-more-btn:hover { color: #666; }

.modal-file-list { display: flex; flex-direction: column; gap: 0; }
.modal-file-item {
  display: flex; align-items: center; gap: 12px;
  padding: 12px 0; border-bottom: 1px solid #f0f0f0;
}
.mf-icon {
  width: 30px; height: 30px; border-radius: 6px;
  background: #e3f2fd; display: flex; align-items: center; justify-content: center;
  flex-shrink: 0;
}
.mf-icon .word-icon { width: 18px; height: 18px; font-size: 11px; }
.mf-name { flex: 1; font-size: 14px; color: #333; }

/* 返回按钮 */
.back-bar {
  position: sticky; bottom: 0; left: 0; right: 0;
  padding: 10px 20px; background: #fff;
  border-top: 1px solid #f0f0f0; z-index: 10;
}

@media (max-width: 768px) {
  .unit-header { padding: 28px 18px 22px; }
  .unit-header h1 { font-size: 22px; }
  .detail-header { padding: 32px 18px 22px; }
  .detail-header h1 { font-size: 20px; }
  .grade-icon { width: 46px; height: 46px; font-size: 22px; }
  .grade-label { font-size: 12px; }
  .featured-card { width: 150px; }
  .featured-cover { height: 90px; }
}

/* ====== 预览弹窗 ====== */
.preview-content-wrapper { min-height: 400px; }
.preview-frame {
  width: 100%;
  height: 78vh;
  border: none;
  border-radius: 6px;
}
.image-preview-area {
  display: flex;
  justify-content: center;
  align-items: center;
  min-height: 400px;
}
.preview-image {
  max-width: 100%;
  max-height: 65vh;
  object-fit: contain;
  border-radius: 6px;
}
.content-preview-area {
  padding: 16px;
  line-height: 1.8;
  color: #333;
}
</style>
