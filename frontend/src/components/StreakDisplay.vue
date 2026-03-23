<template>
  <div class="streak-display">
    <el-card class="streak-card" :class="{ 'today-checkedin': streakInfo?.today_checkedin }">
      <div class="streak-header">
        <div class="streak-icon">
          <el-icon :size="40" color="#f56c6c">
            <Calendar />
          </el-icon>
        </div>
        <div class="streak-info">
          <div class="streak-days">
            <span class="current-streak">{{ streakInfo?.current_streak || 0 }}</span>
            <span class="streak-label">天</span>
          </div>
          <div class="streak-subtitle">连续学习</div>
        </div>
      </div>
      
      <div class="streak-details">
        <div class="detail-item">
          <span class="detail-label">最长连续</span>
          <span class="detail-value">{{ streakInfo?.longest_streak || 0 }}天</span>
        </div>
        <div class="detail-item">
          <span class="detail-label">今日状态</span>
          <el-tag :type="streakInfo?.today_checkedin ? 'success' : 'info'" size="small">
            {{ streakInfo?.today_checkedin ? '已打卡' : '未打卡' }}
          </el-tag>
        </div>
      </div>
      
      <div class="streak-actions" v-if="!streakInfo?.today_checkedin">
        <el-button 
          type="primary" 
          size="small" 
          @click="checkinToday"
          :loading="checkingIn"
        >
          今日打卡
        </el-button>
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Calendar } from '@element-plus/icons-vue'
import axios from 'axios'

const streakInfo = ref(null)
const checkingIn = ref(false)

// 获取打卡信息
const loadStreakInfo = async () => {
  try {
    const token = localStorage.getItem('token')
    const response = await axios.get('http://localhost:8002/activities/streak', {
      headers: { Authorization: `Bearer ${token}` }
    })
    streakInfo.value = response.data
  } catch (error) {
    console.error('获取打卡信息失败', error)
  }
}

// 今日打卡
const checkinToday = async () => {
  checkingIn.value = true
  try {
    const token = localStorage.getItem('token')
    await axios.post(
      'http://localhost:8002/activities/record',
      null,
      {
        params: { activity_type: 'manual' },
        headers: { 
          Authorization: `Bearer ${token}`
        }
      }
    )
    ElMessage.success('打卡成功！')
    await loadStreakInfo()
  } catch (error) {
    ElMessage.error('打卡失败')
  } finally {
    checkingIn.value = false
  }
}

// 初始化
onMounted(() => {
  loadStreakInfo()
})

// 暴露方法供父组件调用
defineExpose({
  loadStreakInfo
})
</script>

<style scoped>
.streak-display {
  margin-bottom: 20px;
}

.streak-card {
  border-radius: 12px;
  transition: all 0.3s ease;
}

.streak-card.today-checkedin {
  border: 1px solid #67c23a;
  background: linear-gradient(135deg, #f0f9ff 0%, #e6f7ff 100%);
}

.streak-header {
  display: flex;
  align-items: center;
  gap: 16px;
  margin-bottom: 16px;
}

.streak-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 60px;
  height: 60px;
  background: #fef0f0;
  border-radius: 50%;
}

.streak-info {
  flex: 1;
}

.streak-days {
  display: flex;
  align-items: baseline;
  gap: 4px;
}

.current-streak {
  font-size: 36px;
  font-weight: bold;
  color: #f56c6c;
  line-height: 1;
}

.streak-label {
  font-size: 14px;
  color: #909399;
  margin-left: 4px;
}

.streak-subtitle {
  font-size: 14px;
  color: #909399;
  margin-top: 4px;
}

.streak-details {
  display: flex;
  justify-content: space-between;
  margin: 16px 0;
  padding: 12px;
  background: #f5f7fa;
  border-radius: 8px;
}

.detail-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
}

.detail-label {
  font-size: 12px;
  color: #909399;
}

.detail-value {
  font-size: 16px;
  font-weight: 500;
  color: #303133;
}

.streak-actions {
  text-align: center;
  margin-top: 16px;
}
</style>
