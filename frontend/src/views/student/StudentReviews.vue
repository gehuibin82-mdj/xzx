<template>
  <div class="page">
    <!-- 页头 -->
    <div class="page-header">
      <h2 class="page-title">今日复习</h2>
      <div class="header-right">
        <el-tag v-if="pendingCount > 0" type="warning" size="large">
          还剩 {{ pendingCount }} 个待复习
        </el-tag>
        <el-tag v-else type="success" size="large">
          今日已全部完成 🎉
        </el-tag>
      </div>
    </div>

    <!-- 加载状态 -->
    <el-skeleton :loading="loading" animated>
      <template #template>
        <el-card class="ebbinghaus-card">
          <el-skeleton-item variant="text" style="width: 40%" />
        </el-card>
        <div class="review-list">
          <el-card v-for="i in 3" :key="i" class="review-card">
            <el-skeleton-item variant="h3" style="width: 60%" />
            <el-skeleton-item variant="text" style="margin-top: 16px" />
            <el-skeleton-item variant="text" style="width: 80%" />
            <el-skeleton-item variant="rect" style="height: 100px; margin-top: 16px" />
          </el-card>
        </div>
      </template>
      
      <template #default>
        <!-- 艾宾浩斯说明 -->
        <el-card class="ebbinghaus-card">
          <div class="intervals">
            <el-icon color="#909399"><InfoFilled /></el-icon>
            <span style="color:#909399; margin: 0 8px">遗忘曲线复习间隔：</span>
            <el-tag v-for="d in [1,3,7,15,30]" :key="d" type="info" size="small" style="margin: 0 3px">
              第{{ d }}天
            </el-tag>
          </div>
        </el-card>

        <!-- 全部完成空状态 -->
        <div v-if="reviews.length === 0" class="empty-wrap">
          <el-empty description="今天没有复习任务，继续保持！" :image-size="120" />
        </div>

        <!-- 复习卡片列表 -->
    <div v-else class="review-list">
      <div
        v-for="item in reviews"
        :key="item.id"
        class="review-card"
        :class="{ 'is-done': item.completed }"
      >
        <!-- 卡片头部 -->
        <div class="card-header">
          <div class="card-title-wrap">
            <el-icon color="#409eff"><Collection /></el-icon>
            <span class="card-title">{{ item.knowledge_point_title }}</span>
          </div>
          <div class="card-meta">
            <el-tag type="info" size="small">第 {{ item.review_count + 1 }} 次复习</el-tag>
            <el-tag v-if="item.completed" type="success" size="small" style="margin-left:6px">
              已完成
            </el-tag>
          </div>
        </div>

        <!-- 未完成 -->
        <template v-if="!item.completed">

          <!-- ① 回忆区（未展开答案）-->
          <div v-if="!item.revealed" class="recall-zone">
            <div class="recall-icon">🧠</div>
            <p class="recall-hint">先在脑海中回忆这个知识点</p>
            <p class="recall-sub">可以用语音说出来，再对比答案效果更好</p>

            <!-- 语音回忆区域 -->
            <div class="voice-recall-wrap">
              <VoiceInput
                v-model="item.recallText"
                :show-transcript="true"
                size="default"
                placeholder="点击麦克风，用语音说出你的回忆..."
                :rows="3"
                @recorded="(d) => { item.recallAudioUrl = d.url; item.recallBlob = d.blob }"
              />
            </div>

            <el-button
              type="primary"
              round
              size="large"
              class="reveal-btn"
              @click="reveal(item)"
            >
              <el-icon><View /></el-icon>
              &nbsp;查看知识点内容
            </el-button>
          </div>

          <!-- ② 对比区（已展开答案）-->
          <div v-else class="content-zone">

            <!-- 有录音时：左右对比布局 -->
            <div v-if="item.recallAudioUrl || item.recallText" class="compare-wrap">
              <!-- 左：我的回忆 -->
              <div class="compare-col recall-col">
                <div class="compare-label">
                  <el-icon color="#e6a23c"><Microphone /></el-icon>
                  <span>我的回忆</span>
                </div>
                <!-- 回忆文字 -->
                <div v-if="item.recallText" class="recall-text-box">
                  {{ item.recallText }}
                </div>
                <div v-else class="recall-text-box muted">（未识别到文字）</div>
                <!-- 播放录音 -->
                <div v-if="item.recallAudioUrl" class="audio-playback">
                  <span class="audio-label">回放录音：</span>
                  <audio :src="item.recallAudioUrl" controls class="audio-player" />
                </div>
              </div>

              <!-- 右：标准答案 -->
              <div class="compare-col answer-col">
                <div class="compare-label">
                  <el-icon color="#409eff"><Collection /></el-icon>
                  <span>标准知识点</span>
                </div>
                <div class="content-box">
                  <p class="content-text">{{ item.knowledge_point_content }}</p>
                </div>
              </div>
            </div>

            <!-- 无录音时：原来的单列展示 -->
            <div v-else class="content-box">
              <p class="content-text">{{ item.knowledge_point_content }}</p>
            </div>

            <!-- 掌握程度选择 -->
            <div class="mastery-zone">
              <p class="mastery-label">对比回忆，你的掌握情况：</p>
              <div class="mastery-btns">
                <button class="mastery-btn forgot" @click="complete(item, 1)">
                  <span class="mastery-emoji">😰</span>
                  <span class="mastery-text">完全忘了</span>
                  <span class="mastery-desc">明天再复习</span>
                </button>
                <button class="mastery-btn fuzzy" @click="complete(item, 3)">
                  <span class="mastery-emoji">😐</span>
                  <span class="mastery-text">有点模糊</span>
                  <span class="mastery-desc">3天后复习</span>
                </button>
                <button class="mastery-btn good" @click="complete(item, 5)">
                  <span class="mastery-emoji">😊</span>
                  <span class="mastery-text">记住了！</span>
                  <span class="mastery-desc">按计划延长</span>
                </button>
              </div>
            </div>
          </div>
        </template>

        <!-- 已完成状态 -->
        <div v-else class="done-zone">
          <el-icon color="#67c23a" size="20"><CircleCheck /></el-icon>
          <span class="done-text">{{ item.doneMsg }}</span>
        </div>
      </div>
    </div>
      </template>
    </el-skeleton>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useUserStore } from '@/stores/user'
import { getTodayReviews, completeReview } from '@/api/index'
import { ElMessage } from 'element-plus'
import VoiceInput from '@/components/VoiceInput.vue'

const userStore = useUserStore()
const loading = ref(true)  // ✅ 新增：页面加载状态
const reviews = ref([])

const pendingCount = computed(() => reviews.value.filter(r => !r.completed).length)

onMounted(async () => {
  try {
    loading.value = true
    // user_id 由后端从 JWT Token 自动提取，无需前端传入
    const data = await getTodayReviews() || []
    reviews.value = data.map(item => ({
      ...item,
      revealed: false,        // 是否已展开答案
      completed: false,       // 是否已完成本次复习
      doneMsg: '',            // 完成后提示语
      recallText: '',         // 语音识别的回忆文字
      recallAudioUrl: null,   // 录音播放 URL
      recallBlob: null        // 录音 Blob（备用）
    }))
  } catch (error) {
    console.error('加载复习数据失败:', error)
    ElMessage.error('数据加载失败，请刷新页面重试')
  } finally {
    loading.value = false  // ✅ 确保loading状态关闭
  }
})

// 展开知识点内容
function reveal(item) {
  item.revealed = true
}

// 完成复习，三档掌握程度
async function complete(item, quality) {
  const res = await completeReview(item.id, quality)
  item.completed = true

  // 优先使用后端返回的下次复习时间
  const nextReview = res?.next_review || ''
  const msgs = {
    1: `已记录！${nextReview ? nextReview + '重新复习' : '明天继续加油'} 💪`,
    3: `继续巩固！${nextReview ? nextReview + '再来一次' : '3天后再来'} 📖`,
    5: nextReview === '已完成'
        ? '恭喜！这个知识点已长期记忆 🌟'
        : `棒极了！${nextReview ? nextReview + '见' : '下次见'} 🎉`
  }
  item.doneMsg = msgs[quality]
  ElMessage({
    message: msgs[quality],
    type: quality === 1 ? 'warning' : quality === 3 ? 'info' : 'success',
    duration: 2500
  })
}
</script>

<style scoped>
.page {
  padding: 24px;
  max-width: 900px;
  margin: 0 auto;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}

.page-title {
  font-size: 22px;
  color: #2d5a27;
}

.ebbinghaus-card {
  margin-bottom: 20px;
}

.ebbinghaus-card :deep(.el-card__body) {
  padding: 12px 20px;
}

.intervals {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
}

.empty-wrap {
  margin-top: 80px;
}

/* 复习卡片 */
.review-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.review-card {
  background: white;
  border-radius: 12px;
  padding: 20px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.06);
  transition: all 0.3s;
  border: 2px solid transparent;
}

.review-card:not(.is-done):hover {
  border-color: #409eff;
  box-shadow: 0 4px 20px rgba(64, 158, 255, 0.15);
}

.review-card.is-done {
  opacity: 0.65;
  background: #f9fafb;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}

.card-title-wrap {
  display: flex;
  align-items: center;
  gap: 8px;
}

.card-title {
  font-size: 16px;
  font-weight: bold;
  color: #303133;
}

.card-meta {
  display: flex;
  align-items: center;
}

/* 回忆区 */
.recall-zone {
  text-align: center;
  padding: 24px 16px;
  background: linear-gradient(135deg, #f0f7ff, #e8f5e9);
  border-radius: 10px;
}

.recall-icon {
  font-size: 48px;
  margin-bottom: 12px;
}

.recall-hint {
  font-size: 16px;
  font-weight: bold;
  color: #303133;
  margin-bottom: 6px;
}

.recall-sub {
  font-size: 13px;
  color: #909399;
  margin-bottom: 16px;
}

/* 语音回忆区域 */
.voice-recall-wrap {
  max-width: 500px;
  margin: 0 auto 20px;
  text-align: left;
}

.reveal-btn {
  font-size: 15px;
  padding: 10px 28px;
}

/* 内容展开区 */
.content-zone {
  animation: fadeIn 0.3s ease;
}

@keyframes fadeIn {
  from { opacity: 0; transform: translateY(8px); }
  to   { opacity: 1; transform: translateY(0); }
}

/* 左右对比布局 */
.compare-wrap {
  display: flex;
  gap: 16px;
  margin-bottom: 20px;
  align-items: flex-start;
}

.compare-col {
  flex: 1;
  min-width: 0;
}

.compare-label {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  font-weight: bold;
  color: #606266;
  margin-bottom: 8px;
  padding-bottom: 6px;
  border-bottom: 1px solid #ebeef5;
}

.recall-col {
  background: #fffbf0;
  border: 1px solid #faecd8;
  border-radius: 10px;
  padding: 14px;
}

.answer-col {
  background: #f0f7ff;
  border: 1px solid #d0e8ff;
  border-radius: 10px;
  padding: 14px;
}

.recall-text-box {
  font-size: 14px;
  color: #303133;
  line-height: 1.8;
  white-space: pre-wrap;
  word-break: break-all;
  min-height: 48px;
  margin-bottom: 10px;
}

.recall-text-box.muted {
  color: #c0c4cc;
  font-style: italic;
}

.audio-playback {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.audio-label {
  font-size: 12px;
  color: #909399;
  white-space: nowrap;
}

.audio-player {
  height: 32px;
  flex: 1;
  min-width: 160px;
}

.content-box {
  background: #f8fafc;
  border-left: 4px solid #409eff;
  border-radius: 0 8px 8px 0;
  padding: 16px;
  margin-bottom: 20px;
}

.content-text {
  color: #303133;
  font-size: 15px;
  line-height: 1.8;
  white-space: pre-wrap;
}

/* 掌握程度 */
.mastery-zone {
  margin-top: 4px;
}

.mastery-label {
  font-size: 14px;
  color: #606266;
  margin-bottom: 12px;
  text-align: center;
}

.mastery-btns {
  display: flex;
  gap: 12px;
}

.mastery-btn {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 14px 8px;
  border: 2px solid transparent;
  border-radius: 10px;
  cursor: pointer;
  transition: all 0.2s;
  background: #f5f7fa;
  gap: 4px;
}

.mastery-btn:hover {
  transform: translateY(-3px);
  box-shadow: 0 6px 16px rgba(0,0,0,0.12);
}

.mastery-btn.forgot:hover  { border-color: #f56c6c; background: #fff0f0; }
.mastery-btn.fuzzy:hover   { border-color: #e6a23c; background: #fffbf0; }
.mastery-btn.good:hover    { border-color: #67c23a; background: #f0fff0; }

.mastery-emoji { font-size: 28px; }
.mastery-text  { font-size: 14px; font-weight: bold; color: #303133; }
.mastery-desc  { font-size: 11px; color: #909399; }

/* 已完成状态 */
.done-zone {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px 16px;
  background: #f0fff0;
  border-radius: 8px;
}

.done-text {
  color: #67c23a;
  font-size: 14px;
}

/* 响应式：小屏竖排 */
@media (max-width: 640px) {
  .compare-wrap {
    flex-direction: column;
  }
}
</style>
