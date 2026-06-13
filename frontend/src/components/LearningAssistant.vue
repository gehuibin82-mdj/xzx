<template>
  <!-- 浮动按钮 -->
  <div class="assistant-fab" @click="drawerVisible = true" title="学习助手">
    <div class="fab-icon">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <path d="M12 2a7 7 0 0 1 7 7c0 2.38-1.19 4.47-3 5.74V17a2 2 0 0 1-2 2h-4a2 2 0 0 1-2-2v-2.26C6.19 13.47 5 11.38 5 9a7 7 0 0 1 7-7z"/>
        <line x1="9" y1="21" x2="15" y2="21"/>
      </svg>
    </div>
    <div class="fab-pulse"></div>
    <span v-if="suggestionCount > 0" class="fab-badge">{{ suggestionCount }}</span>
  </div>

  <!-- 抽屉面板 -->
  <el-drawer
    v-model="drawerVisible"
    title="学习助手"
    direction="rtl"
    size="380px"
    :with-header="true"
  >
    <div class="assistant-content">
      <div v-if="loading" class="assistant-loading">
        <el-skeleton :rows="4" animated />
      </div>

      <div v-else-if="suggestions.length === 0" class="assistant-empty">
        <div class="empty-icon">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
            <path d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"/>
          </svg>
        </div>
        <p>暂时没有新的建议</p>
        <span>继续保持学习节奏吧！</span>
      </div>

      <div v-else class="suggestion-list">
        <div
          v-for="(item, index) in suggestions"
          :key="index"
          class="suggestion-card"
          :class="'type-' + item.type"
        >
          <div class="suggestion-header">
            <div class="suggestion-icon" :class="'icon-' + item.type">
              <!-- book icon -->
              <svg v-if="item.icon === 'book'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"/><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"/>
              </svg>
              <!-- warning icon -->
              <svg v-else-if="item.icon === 'warning'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>
              </svg>
              <!-- trophy icon -->
              <svg v-else-if="item.icon === 'trophy'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M6 9H4.5a2.5 2.5 0 0 1 0-5H6"/><path d="M18 9h1.5a2.5 2.5 0 0 0 0-5H18"/><path d="M4 22h16"/><path d="M10 14.66V17c0 .55-.47.98-.97 1.21C7.85 18.75 7 20.24 7 22"/><path d="M14 14.66V17c0 .55.47.98.97 1.21C16.15 18.75 17 20.24 17 22"/><path d="M18 2H6v7a6 6 0 0 0 12 0V2Z"/>
              </svg>
              <!-- calendar icon -->
              <svg v-else-if="item.icon === 'calendar'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <rect x="3" y="4" width="18" height="18" rx="2" ry="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/>
              </svg>
              <!-- coffee icon -->
              <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M18 8h1a4 4 0 0 1 0 8h-1"/><path d="M2 8h16v9a4 4 0 0 1-4 4H6a4 4 0 0 1-4-4V8z"/><line x1="6" y1="1" x2="6" y2="4"/><line x1="10" y1="1" x2="10" y2="4"/><line x1="14" y1="1" x2="14" y2="4"/>
              </svg>
            </div>
            <div class="suggestion-title">{{ item.title }}</div>
          </div>
          <div class="suggestion-desc">{{ item.description }}</div>
          <div class="suggestion-actions">
            <button
              v-if="item.route"
              class="action-btn primary"
              @click="handleAction(item)"
            >
              {{ item.action }}
            </button>
            <button
              class="action-btn secondary"
              @click="handleDismiss(item)"
            >
              知道了
            </button>
          </div>
        </div>
      </div>
    </div>
  </el-drawer>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { getAssistantSuggestions, dismissAssistantSuggestion } from '@/api/index'

const router = useRouter()
const drawerVisible = ref(false)
const loading = ref(false)
const suggestions = ref([])
const suggestionCount = ref(0)

async function fetchSuggestions() {
  try {
    loading.value = true
    const res = await getAssistantSuggestions()
    suggestions.value = res?.suggestions || []
    suggestionCount.value = suggestions.value.length
  } catch {
    suggestions.value = []
    suggestionCount.value = 0
  } finally {
    loading.value = false
  }
}

function handleAction(item) {
  if (item.route) {
    router.push(item.route)
  }
  drawerVisible.value = false
}

async function handleDismiss(item) {
  try {
    await dismissAssistantSuggestion({
      suggestion_type: item.type,
      target_id: item.target_id || 0
    })
    suggestions.value = suggestions.value.filter(
      s => !(s.type === item.type && s.target_id === item.target_id)
    )
    suggestionCount.value = suggestions.value.length
  } catch {}
}

onMounted(() => {
  fetchSuggestions()
  // 每5分钟刷新一次建议
  setInterval(fetchSuggestions, 5 * 60 * 1000)
})
</script>

<style scoped>
/* 浮动按钮 */
.assistant-fab {
  position: fixed;
  bottom: 32px;
  right: 32px;
  width: 56px;
  height: 56px;
  border-radius: 50%;
  background: linear-gradient(135deg, #1a6b3a, #2d8f56);
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  box-shadow: 0 4px 16px rgba(26, 107, 58, 0.4);
  z-index: 999;
  transition: transform 0.2s, box-shadow 0.2s;
}
.assistant-fab:hover {
  transform: scale(1.1);
  box-shadow: 0 6px 24px rgba(26, 107, 58, 0.5);
}
.fab-icon {
  width: 26px;
  height: 26px;
  position: relative;
  z-index: 1;
}
.fab-icon svg {
  width: 100%;
  height: 100%;
}
.fab-pulse {
  position: absolute;
  top: 0; left: 0;
  width: 100%; height: 100%;
  border-radius: 50%;
  background: rgba(26, 107, 58, 0.3);
  animation: fabPulse 2s ease-in-out infinite;
}
.fab-badge {
  position: absolute;
  top: -4px; right: -4px;
  min-width: 20px; height: 20px;
  border-radius: 10px;
  background: #dc2626;
  color: #fff;
  font-size: 11px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 0 5px;
  z-index: 2;
}
@keyframes fabPulse {
  0%, 100% { transform: scale(1); opacity: 0.3; }
  50% { transform: scale(1.5); opacity: 0; }
}

/* 抽屉内容 */
.assistant-content {
  padding: 0 4px;
}
.assistant-loading {
  padding: 20px 0;
}
.assistant-empty {
  text-align: center;
  padding: 48px 20px;
  color: var(--text-hint);
}
.assistant-empty .empty-icon {
  margin-bottom: 16px;
}
.assistant-empty .empty-icon svg {
  width: 48px;
  height: 48px;
  color: #d1d5db;
}
.assistant-empty p {
  font-size: 16px;
  font-weight: 600;
  color: var(--text-secondary);
  margin: 0 0 4px;
}
.assistant-empty span {
  font-size: 13px;
}

/* 建议列表 */
.suggestion-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.suggestion-card {
  border-radius: 12px;
  padding: 16px;
  border: 1px solid var(--border-color, #e5e7eb);
  background: var(--bg-card);
  transition: all 0.2s;
}
.suggestion-card:hover {
  box-shadow: 0 2px 8px rgba(0,0,0,0.06);
}
.suggestion-card.type-review { border-left: 3px solid #3b82f6; }
.suggestion-card.type-weak { border-left: 3px solid #f59e0b; }
.suggestion-card.type-achievement { border-left: 3px solid #8b5cf6; }
.suggestion-card.type-checkin { border-left: 3px solid #10b981; }
.suggestion-card.type-rest { border-left: 3px solid #ec4899; }

.suggestion-header {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 8px;
}
.suggestion-icon {
  width: 36px;
  height: 36px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.suggestion-icon svg {
  width: 18px;
  height: 18px;
}
.icon-review { background: #eff6ff; color: #3b82f6; }
.icon-weak { background: #fef3c7; color: #f59e0b; }
.icon-achievement { background: #f3e8ff; color: #8b5cf6; }
.icon-calendar { background: #ecfdf5; color: #10b981; }
.icon-coffee { background: #fce7f3; color: #ec4899; }

.suggestion-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
}
.suggestion-desc {
  font-size: 13px;
  color: var(--text-secondary);
  line-height: 1.6;
  margin-bottom: 12px;
}
.suggestion-actions {
  display: flex;
  gap: 8px;
  justify-content: flex-end;
}
.action-btn {
  padding: 6px 16px;
  border-radius: 8px;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  border: none;
  transition: all 0.15s;
}
.action-btn.primary {
  background: #1a6b3a;
  color: #fff;
}
.action-btn.primary:hover {
  background: #155734;
}
.action-btn.secondary {
  background: var(--bg-page, #f3f4f6);
  color: var(--text-secondary);
}
.action-btn.secondary:hover {
  background: var(--border-color, #e5e7eb);
}

/* 暗色模式 */
html.dark .suggestion-card {
  background: var(--bg-card);
  border-color: var(--border-color);
}
html.dark .action-btn.secondary {
  background: var(--bg-page);
}

/* 响应式 */
@media (max-width: 480px) {
  .assistant-fab {
    bottom: 20px;
    right: 20px;
    width: 50px;
    height: 50px;
  }
}
</style>
