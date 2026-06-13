<template>
  <div class="word-book-page">
    <div class="page-header">
      <h2>📖 我的生词本</h2>
      <span class="word-count">共 {{ filteredWords.length }} 个单词</span>
    </div>

    <!-- 搜索栏 -->
    <div class="search-bar">
      <el-input
        v-model="searchQuery"
        placeholder="搜索单词或释义..."
        clearable
        prefix-icon="Search"
      />
    </div>

    <div class="word-list" v-loading="loading">
      <div v-if="!loading && filteredWords.length === 0" class="empty-state">
        <p v-if="searchQuery">🔍 没有找到匹配的单词</p>
        <template v-else>
          <p>📝 还没有收藏任何单词</p>
          <p class="empty-hint">在英语播放器中点击单词查词，然后点"⭐ 加入生词本"</p>
          <el-button type="primary" @click="$router.push('/student/english-player')">
            去播放器学习
          </el-button>
        </template>
      </div>

      <div class="word-card" v-for="item in filteredWords" :key="item.id">
        <div class="word-main">
          <div class="word-header">
            <span class="word-text">{{ item.word }}</span>
            <span class="word-phonetic" v-if="item.phonetic">{{ item.phonetic }}</span>
          </div>
          <div class="word-translation" v-if="item.translation">{{ item.translation }}</div>
          <div class="word-context" v-if="item.context">
            <span class="context-label">📝 语境：</span>{{ item.context }}
          </div>
        </div>
        <div class="word-actions">
          <el-button size="small" @click="playWord(item.word)">🔊</el-button>
          <el-button size="small" type="danger" @click="handleDelete(item)">
            <el-icon><Delete /></el-icon>
          </el-button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { Delete } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getWordBook, deleteFromWordBook } from '@/api/index.js'

const words = ref([])
const loading = ref(false)
const searchQuery = ref('')

const filteredWords = computed(() => {
  if (!searchQuery.value) return words.value
  const q = searchQuery.value.toLowerCase()
  return words.value.filter(w =>
    w.word.toLowerCase().includes(q) ||
    (w.translation && w.translation.toLowerCase().includes(q))
  )
})

async function fetchWords() {
  loading.value = true
  try {
    const res = await getWordBook()
    // axios 拦截器已返回 response.data，所以 res 本身就是数组
    words.value = Array.isArray(res) ? res : (res?.data || [])
  } catch {
    words.value = []
  } finally {
    loading.value = false
  }
}

async function handleDelete(item) {
  try {
    await ElMessageBox.confirm(`确定从生词本删除 "${item.word}" 吗？`, '确认删除', {
      confirmButtonText: '删除',
      cancelButtonText: '取消',
      type: 'warning'
    })
    await deleteFromWordBook(item.id)
    ElMessage.success('已删除')
    words.value = words.value.filter(w => w.id !== item.id)
  } catch { /* 取消 */ }
}

function playWord(word) {
  if ('speechSynthesis' in window) {
    const utt = new SpeechSynthesisUtterance(word)
    utt.lang = 'en-US'
    utt.rate = 0.9
    speechSynthesis.speak(utt)
  }
}

onMounted(fetchWords)
</script>

<style scoped>
.word-book-page {
  max-width: 800px;
  margin: 0 auto;
  padding: 20px;
}
.page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 20px;
}
.page-header h2 { margin: 0; }
.word-count {
  color: #909399;
  font-size: 14px;
}
.search-bar {
  margin-bottom: 16px;
}
.empty-state {
  text-align: center;
  padding: 60px 20px;
  color: #909399;
}
.empty-hint { font-size: 13px; margin: 8px 0 20px; }
.word-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px;
  margin-bottom: 8px;
  background: white;
  border-radius: 12px;
  box-shadow: 0 1px 4px rgba(0,0,0,0.08);
  transition: all 0.2s;
}
.word-card:hover { box-shadow: 0 2px 8px rgba(0,0,0,0.12); }
.word-text {
  font-size: 20px;
  font-weight: bold;
  color: #303133;
  margin-right: 10px;
}
.word-phonetic {
  font-size: 14px;
  color: #909399;
}
.word-translation {
  font-size: 14px;
  color: #4CAF50;
  margin-top: 4px;
  line-height: 1.5;
}
.word-context {
  font-size: 12px;
  color: #909399;
  margin-top: 6px;
  font-style: italic;
}
.context-label { font-style: normal; }
.word-actions {
  display: flex;
  gap: 4px;
  flex-shrink: 0;
}

html.dark .word-card { background: #1e1e1e; }
html.dark .word-text { color: #e0e0e0; }
html.dark .word-translation { color: #81c784; }
</style>
