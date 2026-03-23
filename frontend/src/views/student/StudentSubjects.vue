<template>
  <div class="page">
    <div class="page-header">
      <h2 class="page-title">我的科目</h2>
    </div>

    <!-- 阶段 Tabs -->
    <el-tabs v-model="activeStage" class="stage-tabs">
      <el-tab-pane
        v-for="(info, key) in STAGES"
        :key="key"
        :label="info.label"
        :name="key"
      >
        <!-- 该阶段的科目卡片 -->
        <el-row :gutter="16">
          <el-col
            :span="8"
            v-for="subject in subjectsByStage[key] || []"
            :key="subject.id"
            style="margin-bottom: 16px"
          >
            <el-card class="subject-card" shadow="hover" @click="openSubject(subject)">
              <div class="subject-icon" :style="{ background: info.gradient }">
                {{ subject.name[0] }}
              </div>
              <div class="subject-name">{{ subject.name }}</div>
              <div class="subject-count">
                <el-icon><Collection /></el-icon>
                <span>{{ subjectKpCount[subject.id] ?? '...' }} 个知识点</span>
              </div>
            </el-card>
          </el-col>

          <el-col :span="24" v-if="!(subjectsByStage[key] || []).length">
            <el-empty description="暂无科目" style="padding: 40px 0" />
          </el-col>
        </el-row>
      </el-tab-pane>
    </el-tabs>

    <!-- 知识点详情抽屉 -->
    <el-drawer
      v-model="drawerVisible"
      :title="`${drawerStageName} · ${currentSubject?.name} — 知识点列表`"
      size="50%"
    >
      <div style="padding: 0 4px">
        <el-input
          v-model="kpSearch"
          placeholder="搜索知识点..."
          clearable
          :prefix-icon="Search"
          style="margin-bottom: 16px"
        />

        <div v-if="filteredKP.length === 0" style="text-align:center; color:#aaa; padding:40px">
          {{ knowledgePoints.length === 0 ? '暂无知识点，请联系管理员添加' : '没有匹配的知识点' }}
        </div>

        <el-collapse v-else accordion>
          <el-collapse-item
            v-for="kp in filteredKP"
            :key="kp.id"
            :name="kp.id"
          >
            <template #title>
              <div class="kp-title-row">
                <span>{{ kp.title }}</span>
                <!-- 学习状态标记 -->
                <div class="kp-status-tags" v-if="kp.is_learned !== undefined">
                  <el-tooltip v-if="kp.is_learned" content="已学习" placement="top">
                    <el-icon class="status-icon learned"><Check /></el-icon>
                  </el-tooltip>
                  <el-tooltip v-if="kp.has_feynman" :content="`费曼笔记 ${kp.feynman_count}`" placement="top">
                    <el-icon class="status-icon feynman"><EditPen /></el-icon>
                  </el-tooltip>
                  <el-tooltip v-if="kp.has_wrong" :content="`错题 ${kp.wrong_count}`" placement="top">
                    <el-icon class="status-icon wrong"><WarnTriangleFilled /></el-icon>
                  </el-tooltip>
                  <el-tag v-if="kp.review_count > 0" size="small" type="success" class="review-count">
                    复习{{ kp.review_count }}次
                  </el-tag>
                </div>
                <div style="display:flex; align-items:center; gap:8px; margin-left:auto; padding-right:12px">
                  <el-rate :model-value="kp.difficulty" disabled size="small" :max="5" />
                  <el-tag v-if="kp.tags" size="small" type="info">{{ kp.tags.split(',')[0] }}</el-tag>
                </div>
              </div>
            </template>

            <div class="kp-body">
              <MarkdownKatex v-if="kp.content" :content="kp.content" class="kp-content" />
              <div class="kp-actions">
                <el-button size="small" type="primary" @click="startFeynman(kp)">
                  <el-icon><EditPen /></el-icon> 开始费曼学习
                </el-button>
              </div>
            </div>
          </el-collapse-item>
        </el-collapse>
      </div>
    </el-drawer>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useUserStore } from '@/stores/user'
import { Search, Check, EditPen, WarnTriangleFilled } from '@element-plus/icons-vue'
import { getSubjectsGrouped, getKnowledgePoints } from '@/api/index'
import MarkdownKatex from '@/components/MarkdownKatex.vue'

const router = useRouter()
const userStore = useUserStore()

const STAGES = {
  primary: { label: '小学', gradient: 'linear-gradient(135deg, #43cea2, #185a9d)' },
  middle:  { label: '初中', gradient: 'linear-gradient(135deg, #f7971e, #ffd200)' },
  high:    { label: '高中', gradient: 'linear-gradient(135deg, #e44d26, #f16529)' }
}

const activeStage      = ref('primary')
const subjectsByStage  = ref({ primary: [], middle: [], high: [] })
const subjectKpCount   = ref({})   // subject_id => count
const drawerVisible    = ref(false)
const currentSubject   = ref(null)
const drawerStageName  = ref('')
const knowledgePoints  = ref([])
const kpSearch         = ref('')

const filteredKP = computed(() => {
  if (!kpSearch.value) return knowledgePoints.value
  const q = kpSearch.value.toLowerCase()
  return knowledgePoints.value.filter(k =>
    k.title.toLowerCase().includes(q) ||
    (k.content || '').toLowerCase().includes(q)
  )
})

onMounted(async () => {
  const grouped = await getSubjectsGrouped() || {}
  subjectsByStage.value = grouped
  // 异步加载各科目知识点数
  for (const stageKey of ['primary', 'middle', 'high']) {
    for (const sub of (grouped[stageKey] || [])) {
      getKnowledgePoints(sub.id).then(pts => {
        subjectKpCount.value[sub.id] = (pts || []).length
      }).catch(() => {})
    }
  }
})

async function openSubject(subject) {
  currentSubject.value = subject
  drawerStageName.value = STAGES[activeStage.value]?.label || ''
  kpSearch.value = ''
  drawerVisible.value = true
  // 传入user_id获取带学习状态的知识点列表
  knowledgePoints.value = await getKnowledgePoints(subject.id, userStore.userInfo?.id) || []
}

function startFeynman(kp) {
  drawerVisible.value = false
  router.push({ path: '/student/feynman', query: { kpId: kp.id, kpTitle: kp.title } })
}
</script>

<style scoped>
.page { padding: 24px; }
.page-header { margin-bottom: 4px; }
.page-title { font-size: 22px; color: #2d5a27; }

.stage-tabs :deep(.el-tabs__header) { margin-bottom: 16px; }

.subject-card {
  cursor: pointer;
  text-align: center;
  transition: transform 0.2s;
}
.subject-card:hover { transform: translateY(-4px); }
.subject-card :deep(.el-card__body) { padding: 24px 16px; }
.subject-icon {
  width: 56px; height: 56px; border-radius: 50%;
  color: white; font-size: 24px; font-weight: bold;
  display: flex; align-items: center; justify-content: center;
  margin: 0 auto 12px;
}
.subject-name { font-size: 18px; font-weight: bold; color: #303133; margin-bottom: 8px; }
.subject-count { display: flex; align-items: center; justify-content: center; gap: 4px; color: #67c23a; font-size: 13px; }

/* 抽屉内 */
.kp-title-row { display: flex; align-items: center; width: 100%; font-weight: 500; }
.kp-status-tags { display: flex; align-items: center; gap: 8px; margin-right: 12px; }
.status-icon { font-size: 16px; }
.status-icon.learned { color: #67c23a; }
.status-icon.feynman { color: #409eff; }
.status-icon.wrong { color: #f56c6c; }
.review-count { font-weight: normal; }
.kp-body { padding: 4px 12px 12px; }
.kp-content { margin-bottom: 12px; }
.kp-actions {}
</style>
