<template>
  <div class="page">
    <div class="page-header">
      <h2 class="page-title">科目管理</h2>
      <el-button type="primary" @click="openAdd">
        <el-icon><Plus /></el-icon> 添加科目
      </el-button>
    </div>

    <!-- 按学段分组展示 -->
    <div v-for="stage in STAGES" :key="stage.key" class="stage-section">
      <div class="stage-header">
        <span class="stage-tag" :class="stage.key">{{ stage.label }}</span>
        <span class="stage-count">共 {{ subjectsByStage[stage.key].length }} 个科目</span>
      </div>

      <el-table
        :data="subjectsByStage[stage.key]"
        stripe
        border
        class="stage-table"
        empty-text="暂无科目"
      >
        <el-table-column type="index" label="#" width="50" />
        <el-table-column prop="name" label="科目名称" width="150">
          <template #default="{ row }">
            <el-tag :type="stage.tagType" size="small" style="margin-right:6px">{{ stage.label }}</el-tag>
            <strong>{{ row.name }}</strong>
          </template>
        </el-table-column>
        <el-table-column prop="description" label="描述" show-overflow-tooltip />
        <el-table-column label="知识点数" width="120" align="center">
          <template #default="{ row }">
            <el-tag type="success" size="small" v-if="kpCountMap[row.id] !== undefined">
              {{ kpCountMap[row.id] }} 个
            </el-tag>
            <span v-else style="color:#ccc">加载中...</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="120" align="center">
          <template #default="{ row }">
            <el-popconfirm
              :title="`确定删除「${row.name}」吗？`"
              @confirm="remove(row.id)"
            >
              <template #reference>
                <el-button size="small" type="danger">删除</el-button>
              </template>
            </el-popconfirm>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <!-- 添加科目弹窗 -->
    <el-dialog v-model="dialogVisible" title="添加科目" :width="isMobile ? '95%' : '460px'" :fullscreen="isMobile">
      <el-form :model="form" label-width="80px">
        <el-form-item label="学段" required>
          <el-radio-group v-model="form.stage">
            <el-radio-button value="primary">小学</el-radio-button>
            <el-radio-button value="middle">初中</el-radio-button>
            <el-radio-button value="high">高中</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="科目名称" required>
          <el-input v-model="form.name" placeholder="如：数学、英语、物理..." />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="form.description" placeholder="（可选）" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="save">添加</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { getSubjects, createSubject, deleteSubject, getKnowledgePoints } from '@/api/index'
import { ElMessage } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'

// 学段配置
const STAGES = [
  { key: 'primary', label: '小学', tagType: 'warning' },
  { key: 'middle',  label: '初中', tagType: 'primary' },
  { key: 'high',    label: '高中', tagType: 'danger'  }
]

const subjects    = ref([])
const kpCountMap  = ref({})
const dialogVisible = ref(false)
const form = ref({ name: '', description: '', stage: 'middle' })

// 响应式检测
const isMobile = ref(window.innerWidth < 768)
function checkMobile() { isMobile.value = window.innerWidth < 768 }

// 按学段分组
const subjectsByStage = computed(() => {
  const grouped = { primary: [], middle: [], high: [] }
  for (const s of subjects.value) {
    const key = s.stage in grouped ? s.stage : 'middle'
    grouped[key].push(s)
  }
  return grouped
})

onMounted(async () => {
  window.addEventListener('resize', checkMobile)
  await loadSubjects()
})

onUnmounted(() => {
  window.removeEventListener('resize', checkMobile)
})

async function loadSubjects() {
  subjects.value = await getSubjects() || []
  // 批量获取各科目知识点数
  try {
    const countMap = await getKpCountBySubject() || {}
    kpCountMap.value = countMap
  } catch {}
}

function openAdd() {
  form.value = { name: '', description: '', stage: 'middle' }
  dialogVisible.value = true
}

async function save() {
  if (!form.value.name) return ElMessage.warning('请输入科目名称')
  if (!form.value.stage) return ElMessage.warning('请选择学段')
  await createSubject(form.value)
  ElMessage.success('科目添加成功！')
  dialogVisible.value = false
  await loadSubjects()
}

async function remove(id) {
  await deleteSubject(id)
  ElMessage.success('已删除')
  await loadSubjects()
}
</script>

<style scoped>
.page {
  padding: 24px;
}
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 24px;
}
.page-title {
  font-size: 22px;
  color: #1a3a5c;
  margin: 0;
}

/* 学段分组 */
.stage-section {
  margin-bottom: 28px;
}
.stage-header {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 10px;
}
.stage-tag {
  display: inline-block;
  padding: 3px 14px;
  border-radius: 4px;
  font-size: 14px;
  font-weight: 700;
  letter-spacing: 2px;
}
.stage-tag.primary {
  background: #fff7e6;
  color: #d48806;
  border: 1px solid #ffd591;
}
.stage-tag.middle {
  background: #e6f4ff;
  color: #096dd9;
  border: 1px solid #91caff;
}
.stage-tag.high {
  background: #fff1f0;
  color: #cf1322;
  border: 1px solid #ffa39e;
}
.stage-count {
  font-size: 13px;
  color: #909399;
}
.stage-table {
  width: 100%;
}

/* ===== 移动端响应式适配 ===== */
@media (max-width: 768px) {
  .page { padding: 12px !important; }
  .page-header { flex-direction: column; gap: 8px; align-items: flex-start; }
  .stage-table { font-size: 13px; }
  .stage-table :deep(th), .stage-table :deep(td) { padding-left: 6px !important; padding-right: 6px !important; }
}
@media (max-width: 480px) {
  .stage-card { padding: 10px !important; }
}
</style>
