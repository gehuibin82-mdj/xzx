﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿<template>
  <div class="profile-page" v-loading="loading">
    <!-- 个人信息大卡片 -->
    <div class="profile-header">
      <div class="avatar-circle" :style="{ backgroundColor: avatarColor }">
        {{ userAvatarText }}
      </div>
      <div class="user-info">
        <h2 class="username">{{ userInfo.username || '用户' }}</h2>
        <p class="user-stage">{{ stageLabel(userInfo.stage) }}</p>
        <p class="register-time">注册时间：{{ formatDate(userInfo.created_at) }}</p>
      </div>
    </div>

    <!-- Tab 切换 -->
    <div class="tab-bar">
      <button
        v-for="tab in tabs"
        :key="tab.key"
        class="tab-btn"
        :class="{ active: activeTab === tab.key }"
        @click="activeTab = tab.key"
      >{{ tab.label }}</button>
    </div>

    <!-- Tab 内容 -->
    <div class="tab-content">
      <!-- Tab 1: 个人信息 -->
      <div v-show="activeTab === 'info'" class="content-area">
        <div class="left-column">
          <div class="stats-grid" v-if="!statsLoading">
            <div class="stat-item">
              <div class="stat-value">{{ feynmanCount }}</div>
              <div class="stat-label">费曼记录</div>
            </div>
          </div>
          <div class="stats-grid" v-else>
            <div class="stat-item" v-for="i in 1" :key="i">
              <el-skeleton-item variant="h1" style="width:60%;height:36px;margin:0 auto 8px" />
              <el-skeleton-item variant="text" style="width:80%;margin:0 auto" />
            </div>
          </div>

          <el-button class="change-password-btn" @click="showPasswordDialog = true">
            修改密码
          </el-button>
        </div>

        <div class="right-column" />
      </div>




      <div v-show="activeTab === 'ai'" class="ai-settings-section">
        <div class="form-card ai-card">
          <h3><el-icon><Setting /></el-icon> AI辅助设置</h3>
          <p class="ai-desc">配置你自己的AI API Key，即可使用错题AI解析、智能学习助手等功能。配置后永久有效。</p>

          <!-- AI Provider 选择 -->
          <el-form label-position="top" class="ai-form">
            <el-form-item label="AI 服务商">
              <el-select v-model="aiForm.provider" placeholder="选择AI服务商" style="width:100%">
                <el-option label="DeepSeek（推荐，性价比高）" value="deepseek" />
                <el-option label="通义千问（阿里云）" value="qwen" />
                <el-option label="腾讯混元" value="hunyuan" />
                <el-option label="OpenAI（需海外网络）" value="openai" />
              </el-select>
            </el-form-item>

            <!-- 模型选择 -->
            <el-form-item label="模型名称" v-if="aiForm.provider">
              <el-select v-model="aiForm.model" placeholder="选择模型" style="width:100%" allow-create filterable>
                <template v-if="aiForm.provider === 'deepseek'">
                  <el-option label="DeepSeek Chat（推荐）" value="deepseek-chat" />
                  <el-option label="DeepSeek Reasoner（深度推理）" value="deepseek-reasoner" />
                </template>
                <template v-if="aiForm.provider === 'qwen'">
                  <el-option label="通义千问 Turbo" value="qwen-turbo" />
                  <el-option label="通义千问 Plus" value="qwen-plus" />
                  <el-option label="通义千问 Max" value="qwen-max" />
                </template>
                <template v-if="aiForm.provider === 'hunyuan'">
                  <el-option label="混元 Pro" value="hunyuan-pro" />
                  <el-option label="混元 Standard" value="hunyuan-standard" />
                  <el-option label="混元 Lite（免费）" value="hunyuan-lite" />
                </template>
                <template v-if="aiForm.provider === 'openai'">
                  <el-option label="GPT-4o-mini" value="gpt-4o-mini" />
                  <el-option label="GPT-4o" value="gpt-4o" />
                </template>
              </el-select>
            </el-form-item>

            <!-- API Key -->
            <el-form-item label="API Key">
              <el-input
                v-model="aiForm.apiKey"
                :type="showApiKey ? 'text' : 'password'"
                :placeholder="aiSavedKeyMasked ? '已配置（留空则保持不变）' : '粘贴你的API Key'"
                clearable
              >
                <template #suffix>
                  <el-icon style="cursor:pointer" @click="showApiKey = !showApiKey">
                    <View v-if="!showApiKey" />
                    <Hide v-else />
                  </el-icon>
                </template>
              </el-input>
            </el-form-item>

            <!-- 获取API Key提示 -->
            <div class="ai-key-hint" v-if="aiForm.provider">
              <el-icon><InfoFilled /></el-icon>
              <span v-if="aiForm.provider === 'deepseek'">获取Key：platform.deepseek.com → API Keys → 创建</span>
              <span v-else-if="aiForm.provider === 'qwen'">获取Key：dashscope.console.aliyun.com → API-KEY</span>
              <span v-else-if="aiForm.provider === 'hunyuan'">获取Key：console.cloud.tencent.com/cam/capi</span>
              <span v-else-if="aiForm.provider === 'openai'">获取Key：platform.openai.com → API Keys</span>
            </div>

            <!-- 操作按钮 -->
            <div class="ai-actions">
              <el-button type="primary" @click="saveAiSettings" :loading="aiSaving">
                <el-icon><Check /></el-icon> 保存设置
              </el-button>
              <el-button @click="testAi" :loading="aiTesting" :disabled="!aiForm.apiKey && !aiSavedKeyMasked">
                <el-icon><Connection /></el-icon> 测试连接
              </el-button>
            </div>

            <!-- 测试结果 -->
            <div v-if="aiTestResult" class="ai-test-result" :class="aiTestResult.success ? 'success' : 'error'">
              <el-icon>
                <CircleCheckFilled v-if="aiTestResult.success" />
                <Warning v-else />
              </el-icon>
              {{ aiTestResult.message }}
            </div>

            <!-- 状态提示 -->
            <div class="ai-status-row" v-if="aiSavedKeyMasked">
              <span class="ai-status-ok">
                <el-icon><CircleCheckFilled /></el-icon>
                已配置：{{ aiSavedKeyMasked }}
              </span>
            </div>
          </el-form>

          <!-- 视觉模型配置（图片识别用） -->
          <el-divider content-position="left">视觉模型（图片识别）</el-divider>
          <el-form label-position="top" class="ai-form">
            <p class="ai-desc" style="margin-bottom:16px;">
              配置通义千问视觉模型API Key，支持数学公式、化学方程式等图片识别。用于错题全自动录入。
            </p>
            <el-form-item label="视觉模型">
              <el-select v-model="visionForm.model" placeholder="选择视觉模型" style="width:100%">
                <el-option label="Qwen3-VL Flash（推荐，免费额度多）" value="qwen3-vl-flash" />
                <el-option label="Qwen3-VL Plus（识别更准）" value="qwen3-vl-plus" />
              </el-select>
            </el-form-item>
            <el-form-item label="百炼平台 API Key">
              <el-input
                v-model="visionForm.apiKey"
                :type="showVisionKey ? 'text' : 'password'"
                :placeholder="visionSavedKeyMasked ? '已配置（留空则保持不变）' : '粘贴百炼平台API Key'"
                clearable
              >
                <template #suffix>
                  <el-icon style="cursor:pointer" @click="showVisionKey = !showVisionKey">
                    <View v-if="!showVisionKey" />
                    <Hide v-else />
                  </el-icon>
                </template>
              </el-input>
            </el-form-item>
            <div class="ai-key-hint">
              <el-icon><InfoFilled /></el-icon>
              <span>获取API Key：登录 <a href="https://bailian.console.aliyun.com/" target="_blank">阿里云百炼平台</a>，创建API Key即可。新用户有100万token免费额度。</span>
            </div>
            <div class="ai-actions">
              <el-button type="primary" @click="handleSaveVision" :loading="visionSaving">
                <el-icon><Check /></el-icon> 保存视觉模型
              </el-button>
              <el-button @click="testVision" :loading="visionTesting" :disabled="!visionForm.apiKey && !visionSavedKeyMasked">
                <el-icon><Connection /></el-icon> 测试连接
              </el-button>
            </div>
            <div v-if="visionTestResult" class="ai-test-result" :class="visionTestResult.success ? 'success' : 'error'">
              <el-icon>
                <CircleCheckFilled v-if="visionTestResult.success" />
                <Warning v-else />
              </el-icon>
              {{ visionTestResult.message }}
            </div>
            <div class="ai-status-row" v-if="visionSavedKeyMasked">
              <span class="ai-status-ok">
                <el-icon><CircleCheckFilled /></el-icon>
                已配置：{{ visionSavedKeyMasked }}
              </span>
            </div>
          </el-form>

          <!-- ASR 语音识别配置 -->
          <el-divider content-position="left">翻译模式（英语播放器）</el-divider>
          <el-form label-position="top" class="ai-form">
            <p class="ai-desc" style="margin-bottom:16px;">
              选择英语播放器的字幕翻译方式。本地翻译使用离线词典逐词翻译，无需网络；云翻译使用AI模型翻译，效果更好但需要网络和AI配置。
            </p>
            <el-form-item label="翻译模式">
              <el-radio-group v-model="translationMode" @change="handleTranslationModeChange">
                <el-radio-button value="cloud">
                  ☁️ 云翻译（AI翻译，效果更好）
                </el-radio-button>
                <el-radio-button value="local">
                  📴 本地翻译（离线词典，无需网络）
                </el-radio-button>
              </el-radio-group>
            </el-form-item>
            <div class="ai-status-row">
              <span :class="translationMode === 'cloud' ? 'ai-status-ok' : 'ai-status-warn'">
                <el-icon><CircleCheckFilled v-if="translationMode === 'cloud'" /><Warning v-else /></el-icon>
                当前模式：{{ translationMode === 'cloud' ? '云翻译（AI模型翻译）' : '本地翻译（离线词典逐词翻译）' }}
              </span>
            </div>
          </el-form>

          <!-- ASR 语音识别配置 -->
          <el-divider content-position="left">语音识别（英语播放器字幕）</el-divider>
          <el-form label-position="top" class="ai-form">
            <p class="ai-desc" style="margin-bottom:16px;">
              配置语音识别API，用于英语播放器自动生成字幕。每个服务商都有免费额度，注册即可使用。
            </p>
            <el-form-item label="语音识别服务商">
              <el-select v-model="asrForm.provider" placeholder="选择服务商" style="width:100%">
                <el-option label="腾讯云（推荐，免费15小时/月）" value="tencent" />
                <el-option label="Groq（海外，免费秒级返回）" value="groq" />
                <el-option label="百度（免费500次/天）" value="baidu" />
                <el-option label="阿里云（免费15小时/月）" value="aliyun" />
                <el-option label="讯飞（免费500次/天）" value="xfyun" />
                <el-option label="本地Whisper（离线，无需API Key）" value="local_whisper" />
              </el-select>
            </el-form-item>

            <!-- 腾讯云：SecretId + SecretKey -->
            <template v-if="asrForm.provider === 'tencent'">
              <el-form-item label="SecretId">
                <el-input v-model="asrForm.apiKey" :type="showAsrKey ? 'text' : 'password'"
                  :placeholder="asrSavedKeyMasked ? '已配置（留空则保持不变）' : '粘贴腾讯云 SecretId'"
                  clearable>
                  <template #suffix>
                    <el-icon style="cursor:pointer" @click="showAsrKey = !showAsrKey">
                      <View v-if="!showAsrKey" /><Hide v-else />
                    </el-icon>
                  </template>
                </el-input>
              </el-form-item>
              <el-form-item label="SecretKey">
                <el-input v-model="asrForm.apiSecret" :type="showAsrSecret ? 'text' : 'password'"
                  :placeholder="asrSavedSecretMasked ? '已配置（留空则保持不变）' : '粘贴腾讯云 SecretKey'"
                  clearable>
                  <template #suffix>
                    <el-icon style="cursor:pointer" @click="showAsrSecret = !showAsrSecret">
                      <View v-if="!showAsrSecret" /><Hide v-else />
                    </el-icon>
                  </template>
                </el-input>
              </el-form-item>
              <div class="ai-key-hint">
                <el-icon><InfoFilled /></el-icon>
                <span>获取密钥：登录 <a href="https://console.cloud.tencent.com/cam/capi" target="_blank">腾讯云 API 密钥管理</a>，创建密钥即可。新用户每月15小时免费额度。</span>
              </div>
            </template>

            <!-- Groq：API Key -->
            <template v-if="asrForm.provider === 'groq'">
              <el-form-item label="Groq API Key">
                <el-input v-model="asrForm.apiKey" :type="showAsrKey ? 'text' : 'password'"
                  :placeholder="asrSavedKeyMasked ? '已配置（留空则保持不变）' : '粘贴Groq API Key'"
                  clearable>
                  <template #suffix>
                    <el-icon style="cursor:pointer" @click="showAsrKey = !showAsrKey">
                      <View v-if="!showAsrKey" /><Hide v-else />
                    </el-icon>
                  </template>
                </el-input>
              </el-form-item>
              <div class="ai-key-hint">
                <el-icon><InfoFilled /></el-icon>
                <span>获取Key：注册 <a href="https://console.groq.com" target="_blank">Groq Console</a>，创建 API Key。免费额度：每分钟30次，每天14400秒音频。</span>
              </div>
            </template>

            <!-- 本地 Whisper：选择模型大小 -->
            <template v-if="asrForm.provider === 'local_whisper'">
              <el-form-item label="模型大小">
                <el-select v-model="asrForm.apiKey" placeholder="选择模型" style="width:100%">
                  <el-option label="tiny（最快，推荐）" value="tiny" />
                  <el-option label="base（平衡）" value="base" />
                  <el-option label="small（较准，较慢）" value="small" />
                </el-select>
              </el-form-item>
              <div class="ai-key-hint">
                <el-icon><InfoFilled /></el-icon>
                <span>本地Whisper完全离线运行，无需网络。首次使用会自动下载模型（约75MB-500MB）。建议选择tiny或base模型。</span>
              </div>
            </template>

            <!-- 百度：API Key + Secret Key -->
            <template v-if="asrForm.provider === 'baidu'">
              <el-form-item label="API Key">
                <el-input v-model="asrForm.apiKey" :type="showAsrKey ? 'text' : 'password'"
                  :placeholder="asrSavedKeyMasked ? '已配置（留空则保持不变）' : '粘贴百度 API Key'"
                  clearable>
                  <template #suffix>
                    <el-icon style="cursor:pointer" @click="showAsrKey = !showAsrKey">
                      <View v-if="!showAsrKey" /><Hide v-else />
                    </el-icon>
                  </template>
                </el-input>
              </el-form-item>
              <el-form-item label="Secret Key">
                <el-input v-model="asrForm.apiSecret" :type="showAsrSecret ? 'text' : 'password'"
                  :placeholder="asrSavedSecretMasked ? '已配置（留空则保持不变）' : '粘贴百度 Secret Key'"
                  clearable>
                  <template #suffix>
                    <el-icon style="cursor:pointer" @click="showAsrSecret = !showAsrSecret">
                      <View v-if="!showAsrSecret" /><Hide v-else />
                    </el-icon>
                  </template>
                </el-input>
              </el-form-item>
              <div class="ai-key-hint">
                <el-icon><InfoFilled /></el-icon>
                <span>获取Key：登录 <a href="https://console.bce.baidu.com/ai/#/ai/speech/overview/index" target="_blank">百度智能云</a>，创建语音识别应用。免费500次/天。</span>
              </div>
            </template>

            <!-- 阿里云：AccessKey ID + AccessKey Secret -->
            <template v-if="asrForm.provider === 'aliyun'">
              <el-form-item label="AccessKey ID">
                <el-input v-model="asrForm.apiKey" :type="showAsrKey ? 'text' : 'password'"
                  :placeholder="asrSavedKeyMasked ? '已配置（留空则保持不变）' : '粘贴阿里云 AccessKey ID'"
                  clearable>
                  <template #suffix>
                    <el-icon style="cursor:pointer" @click="showAsrKey = !showAsrKey">
                      <View v-if="!showAsrKey" /><Hide v-else />
                    </el-icon>
                  </template>
                </el-input>
              </el-form-item>
              <el-form-item label="AccessKey Secret">
                <el-input v-model="asrForm.apiSecret" :type="showAsrSecret ? 'text' : 'password'"
                  :placeholder="asrSavedSecretMasked ? '已配置（留空则保持不变）' : '粘贴阿里云 AccessKey Secret'"
                  clearable>
                  <template #suffix>
                    <el-icon style="cursor:pointer" @click="showAsrSecret = !showAsrSecret">
                      <View v-if="!showAsrSecret" /><Hide v-else />
                    </el-icon>
                  </template>
                </el-input>
              </el-form-item>
              <div class="ai-key-hint">
                <el-icon><InfoFilled /></el-icon>
                <span>获取Key：登录 <a href="https://ram.console.aliyun.com/manage/ak" target="_blank">阿里云 AccessKey 管理</a>。新用户每月15小时免费。</span>
              </div>
            </template>

            <!-- 讯飞：APPID + API Key -->
            <template v-if="asrForm.provider === 'xfyun'">
              <el-form-item label="APPID">
                <el-input v-model="asrForm.apiKey" :type="showAsrKey ? 'text' : 'password'"
                  :placeholder="asrSavedKeyMasked ? '已配置（留空则保持不变）' : '粘贴讯飞 APPID'"
                  clearable>
                  <template #suffix>
                    <el-icon style="cursor:pointer" @click="showAsrKey = !showAsrKey">
                      <View v-if="!showAsrKey" /><Hide v-else />
                    </el-icon>
                  </template>
                </el-input>
              </el-form-item>
              <el-form-item label="API Key">
                <el-input v-model="asrForm.apiSecret" :type="showAsrSecret ? 'text' : 'password'"
                  :placeholder="asrSavedSecretMasked ? '已配置（留空则保持不变）' : '粘贴讯飞 API Key'"
                  clearable>
                  <template #suffix>
                    <el-icon style="cursor:pointer" @click="showAsrSecret = !showAsrSecret">
                      <View v-if="!showAsrSecret" /><Hide v-else />
                    </el-icon>
                  </template>
                </el-input>
              </el-form-item>
              <div class="ai-key-hint">
                <el-icon><InfoFilled /></el-icon>
                <span>获取Key：登录 <a href="https://www.xfyun.cn/services/voicedictation" target="_blank">讯飞开放平台</a>，创建语音听写应用。免费500次/天。</span>
              </div>
            </template>

            <!-- 操作按钮 -->
            <div class="ai-actions" v-if="asrForm.provider">
              <el-button type="primary" @click="handleSaveAsr" :loading="asrSaving">
                <el-icon><Check /></el-icon> 保存语音识别
              </el-button>
              <el-button @click="testAsr" :loading="asrTesting" :disabled="!asrForm.apiKey && !asrSavedKeyMasked">
                <el-icon><Connection /></el-icon> 测试连接
              </el-button>
            </div>
            <div v-if="asrTestResult" class="ai-test-result" :class="asrTestResult.success ? 'success' : 'error'">
              <el-icon>
                <CircleCheckFilled v-if="asrTestResult.success" />
                <Warning v-else />
              </el-icon>
              {{ asrTestResult.message }}
            </div>
            <div class="ai-status-row" v-if="asrSavedKeyMasked">
              <span class="ai-status-ok">
                <el-icon><CircleCheckFilled /></el-icon>
                已配置：{{ asrSavedKeyMasked }}
              </span>
            </div>
          </el-form>


        </div>
      </div>

      <!-- Tab 5: 修改密码 -->
      <div v-show="activeTab === 'password'" class="password-section">
        <div class="form-card">
          <h3>修改密码</h3>
          <el-form :model="passwordForm" label-position="top" class="password-form">
            <el-form-item label="旧密码">
              <el-input
                v-model="passwordForm.oldPassword"
                type="password"
                show-password
                placeholder="请输入旧密码"
              />
            </el-form-item>
            <el-form-item label="新密码">
              <el-input
                v-model="passwordForm.newPassword"
                type="password"
                show-password
                placeholder="请输入新密码（至少6位）"
              />
              <div class="password-strength" v-if="passwordForm.newPassword">
                <span :class="passwordStrengthClass">强度：{{ passwordStrengthText }}</span>
              </div>
            </el-form-item>
            <el-form-item label="确认新密码">
              <el-input
                v-model="passwordForm.confirmPassword"
                type="password"
                show-password
                placeholder="请再次输入新密码"
              />
            </el-form-item>
            <el-button
              type="primary"
              @click="handleChangePassword"
              :loading="changePwdLoading"
              class="submit-btn"
            >确认修改</el-button>
          </el-form>
        </div>
      </div>
    </div>

    <!-- 修改密码弹窗（保留向后兼容） -->
    <el-dialog v-model="showPasswordDialog" title="修改密码" width="420px">
      <el-form :model="passwordForm" label-position="top">
        <el-form-item label="旧密码">
          <el-input v-model="passwordForm.oldPassword" type="password" show-password placeholder="请输入旧密码"/>
        </el-form-item>
        <el-form-item label="新密码">
          <el-input v-model="passwordForm.newPassword" type="password" show-password placeholder="请输入新密码（至少6位）"/>
        </el-form-item>
        <el-form-item label="确认新密码">
          <el-input v-model="passwordForm.confirmPassword" type="password" show-password placeholder="请再次输入新密码"/>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showPasswordDialog = false">取消</el-button>
        <el-button type="primary" @click="handleChangePassword" :loading="changePwdLoading">确认修改</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  getUserInfo, changePassword,
  getFeynmanRecords,
  getUserAiSettings, saveUserAiSettings, testAiConnection,
  getVisionSettings, saveVisionSettings, testVisionConnection,
  getAsrSettings, saveAsrSettings, testAsrConnection,
  getTranslationMode, setTranslationMode
} from '@/api/index.js'
import EChart from '@/components/EChart.vue'
import {
  Timer, EditPen,
  Setting, Connection, CircleCheckFilled,
  View, Hide, Check, Microphone, InfoFilled
} from '@element-plus/icons-vue'

const route = useRoute()

const AVATAR_COLORS = ['#FF6B6B', '#4ECDC4', '#45B7D1', '#96CEB4', '#FFEAA7', '#DDA0DD', '#98D8C8', '#F7DC6F']

const tabs = [
  { key: 'info', label: '个人信息' },
  { key: 'ai', label: 'AI设置' },
  { key: 'password', label: '修改密码' }
]
const activeTab = ref('info')

// 状态
const loading = ref(true)
const statsLoading = ref(true)
const userInfo = ref({})
const feynmanCount = ref(0)
const showPasswordDialog = ref(false)
const changePwdLoading = ref(false)
const passwordForm = ref({ oldPassword: '', newPassword: '', confirmPassword: '' })

// ========== AI设置变量 ==========
const aiForm = ref({ provider: 'deepseek', model: 'deepseek-chat', apiKey: '' })
const aiSavedKeyMasked = ref('')
const aiSaving = ref(false)
const aiTesting = ref(false)
const aiTestResult = ref(null)
const showApiKey = ref(false)

// 视觉模型设置相关
const visionForm = ref({ model: 'qwen3-vl-flash', apiKey: '' })
const visionSavedKeyMasked = ref('')
const visionSaving = ref(false)
const visionTesting = ref(false)
const visionTestResult = ref(null)
const showVisionKey = ref(false)

// ASR 语音识别设置相关
const asrForm = ref({ provider: '', apiKey: '', apiSecret: '' })
const asrSavedKeyMasked = ref('')
const asrSavedSecretMasked = ref('')
const asrSaving = ref(false)
const asrTesting = ref(false)
const asrTestResult = ref(null)
const showAsrKey = ref(false)
const showAsrSecret = ref(false)

// 翻译模式设置相关
const translationMode = ref('cloud')

async function loadTranslationMode() {
  try {
    const res = await getTranslationMode()
    translationMode.value = res.translation_mode || 'cloud'
  } catch {}
}

async function handleTranslationModeChange(mode) {
  try {
    await setTranslationMode(mode)
    ElMessage.success(mode === 'cloud' ? '已切换为云翻译模式' : '已切换为本地翻译模式')
  } catch (err) {
    ElMessage.error('翻译模式切换失败')
    translationMode.value = mode === 'cloud' ? 'local' : 'cloud'
  }
}


const avatarColor = computed(() => {
  const u = userInfo.value.username || 'U'
  return AVATAR_COLORS[u.charCodeAt(0) % 8]
})
const userAvatarText = computed(() => (userInfo.value.username || '用').charAt(0).toUpperCase())
const stageLabel = (stage) => {
  const map = { primary: '小学', middle: '初中', high: '高中' }
  return map[stage] || stage || '未知学段'
}
const formatDate = (d) => {
  if (!d) return '-'
  return new Date(d).toLocaleDateString('zh-CN')
}

// 密码强度
const passwordStrengthText = computed(() => {
  const p = passwordForm.value.newPassword
  if (!p) return ''
  if (p.length < 6) return '弱'
  if (p.length < 10 && /[a-zA-Z]/.test(p) && /[0-9]/.test(p)) return '中'
  if (p.length >= 10 && /[a-zA-Z]/.test(p) && /[0-9]/.test(p)) return '强'
  return p.length >= 8 ? '中' : '弱'
})
const passwordStrengthClass = computed(() => ({
  'strength-weak': passwordStrengthText.value === '弱',
  'strength-medium': passwordStrengthText.value === '中',
  'strength-strong': passwordStrengthText.value === '强'
}))

// ========== Profile 数据加载 ==========
const loadAll = async () => {
  loading.value = true
  statsLoading.value = true

  try {
    const res = await getUserInfo()
    userInfo.value = res.data || res || {}
  } catch {
    userInfo.value = { username: '小同学', stage: 'middle', created_at: new Date().toISOString() }
  }

  loading.value = false

  await Promise.all([
    (async () => {
      try {
        const res = await getFeynmanRecords()
        const list = Array.isArray(res) ? res : (res.data || [])
        feynmanCount.value = list.length
      } catch { feynmanCount.value = 0 }
    })()
  ])

  statsLoading.value = false
}

// ===== AI设置 =====
async function fetchAiSettings() {
  try {
    const res = await getUserAiSettings()
    const data = res.data
    aiSavedKeyMasked.value = data.ai_api_key_masked || ''
    if (data.ai_provider) aiForm.value.provider = data.ai_provider
    if (data.ai_model) aiForm.value.model = data.ai_model
    // apiKey不回填到表单（安全考虑），只显示脱敏
  } catch { /* 静默 */ }
}

async function fetchVisionSettings() {
  try {
    const res = await getVisionSettings()
    const data = res.data
    visionSavedKeyMasked.value = data.vision_api_key_masked || ''
    if (data.vision_model) visionForm.value.model = data.vision_model
  } catch { /* 静默 */ }
}

async function handleSaveVision() {
  visionSaving.value = true
  try {
    await saveVisionSettings({
      vision_model: visionForm.value.model,
      vision_api_key: visionForm.value.apiKey || ''
    })
    ElMessage.success('视觉模型设置已保存')
    visionForm.value.apiKey = ''
    visionTestResult.value = null
    await fetchVisionSettings()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '保存失败')
  } finally {
    visionSaving.value = false
  }
}

async function testVision() {
  visionTesting.value = true
  visionTestResult.value = null
  try {
    if (visionForm.value.apiKey && !visionForm.value.apiKey.includes('****')) {
      await saveVisionSettings({
        vision_model: visionForm.value.model,
        vision_api_key: visionForm.value.apiKey
      })
      visionForm.value.apiKey = ''
    }
    const res = await testVisionConnection()
    visionTestResult.value = { success: true, message: res.data.message }
    await fetchVisionSettings()
  } catch (e) {
    visionTestResult.value = { success: false, message: e.response?.data?.detail || '连接失败' }
  } finally {
    visionTesting.value = false
  }
}

// ===== ASR 语音识别设置 =====
async function fetchAsrSettings() {
  try {
    const res = await getAsrSettings()
    const data = res.data
    asrSavedKeyMasked.value = data.asr_api_key_masked || ''
    asrSavedSecretMasked.value = data.asr_api_secret_masked || ''
    if (data.asr_provider) asrForm.value.provider = data.asr_provider
  } catch { /* 静默 */ }
}

async function handleSaveAsr() {
  asrSaving.value = true
  try {
    await saveAsrSettings({
      asr_provider: asrForm.value.provider,
      asr_api_key: asrForm.value.apiKey || '',
      asr_api_secret: asrForm.value.apiSecret || ''
    })
    ElMessage.success('语音识别设置已保存')
    asrForm.value.apiKey = ''
    asrForm.value.apiSecret = ''
    asrTestResult.value = null
    await fetchAsrSettings()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '保存失败')
  } finally {
    asrSaving.value = false
  }
}

async function testAsr() {
  asrTesting.value = true
  asrTestResult.value = null
  try {
    if (asrForm.value.apiKey && !asrForm.value.apiKey.includes('****')) {
      await saveAsrSettings({
        asr_provider: asrForm.value.provider,
        asr_api_key: asrForm.value.apiKey,
        asr_api_secret: asrForm.value.apiSecret || ''
      })
      asrForm.value.apiKey = ''
      asrForm.value.apiSecret = ''
    }
    const res = await testAsrConnection()
    asrTestResult.value = { success: true, message: res.data.message }
    await fetchAsrSettings()
  } catch (e) {
    asrTestResult.value = { success: false, message: e.response?.data?.detail || '连接失败' }
  } finally {
    asrTesting.value = false
  }
}

async function saveAiSettings() {
  aiSaving.value = true
  try {
    await saveUserAiSettings({
      ai_provider: aiForm.value.provider,
      ai_model: aiForm.value.model,
      ai_api_key: aiForm.value.apiKey || ''
    })
    ElMessage.success('AI设置已保存')
    // 清空输入的key，重新拉取脱敏显示
    aiForm.value.apiKey = ''
    aiTestResult.value = null
    await fetchAiSettings()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '保存失败')
  } finally {
    aiSaving.value = false
  }
}

async function testAi() {
  aiTesting.value = true
  aiTestResult.value = null
  try {
    // 如果用户输入了新key，先临时保存
    if (aiForm.value.apiKey && !aiForm.value.apiKey.includes('****')) {
      await saveUserAiSettings({
        ai_provider: aiForm.value.provider,
        ai_model: aiForm.value.model,
        ai_api_key: aiForm.value.apiKey
      })
      aiForm.value.apiKey = ''
    }
    const res = await testAiConnection()
    aiTestResult.value = { success: true, message: res.data.message }
    await fetchAiSettings()
  } catch (e) {
    aiTestResult.value = { success: false, message: e.response?.data?.detail || '连接失败' }
  } finally {
    aiTesting.value = false
  }
}

// 监听Tab切换到AI时加载设置
watch(() => activeTab.value, (val) => {
  if (val === 'ai') {
    if (!aiSavedKeyMasked.value) fetchAiSettings()
    if (!visionSavedKeyMasked.value) fetchVisionSettings()
    if (!asrSavedKeyMasked.value) fetchAsrSettings()
  }
})

const handleChangePassword = async () => {
  const { oldPassword, newPassword, confirmPassword } = passwordForm.value
  if (!oldPassword || !newPassword || !confirmPassword) {
    ElMessage.warning('请填写所有密码字段')
    return
  }
  if (newPassword !== confirmPassword) {
    ElMessage.error('两次输入的新密码不一致')
    return
  }
  if (newPassword.length < 6) {
    ElMessage.warning('新密码长度至少为6位')
    return
  }
  changePwdLoading.value = true
  try {
    await changePassword(oldPassword, newPassword)
    ElMessage.success('密码修改成功')
    showPasswordDialog.value = false
    passwordForm.value = { oldPassword: '', newPassword: '', confirmPassword: '' }
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || '密码修改失败')
  } finally {
    changePwdLoading.value = false
  }
}

onMounted(() => {
  const tab = route.query.tab
  if (tab && tabs.some(t => t.key === tab)) {
    activeTab.value = tab
  }

  loadAll()
  loadTranslationMode()
})
</script>

<style scoped>
.profile-page {
  padding: 32px;
  background: linear-gradient(135deg, #f5f7fa 0%, #e4e7ed 100%);
  min-height: calc(100vh - 120px);
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
}

/* 个人信息大卡片 */
.profile-header {
  background: linear-gradient(135deg, #67c23a 0%, #409eff 100%);
  border-radius: 20px;
  padding: 40px 48px;
  display: flex;
  align-items: center;
  gap: 32px;
  margin-bottom: 32px;
  color: white;
  box-shadow: 0 8px 32px rgba(103, 194, 58, 0.3);
  animation: fadeInUp 0.8s ease-out;
  backdrop-filter: blur(10px);
}

.avatar-circle {
  width: 100px;
  height: 100px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 36px;
  font-weight: 700;
  flex-shrink: 0;
  box-shadow: 0 6px 20px rgba(0, 0, 0, 0.2);
  transition: all 0.3s ease;
  position: relative;
  overflow: hidden;
}

.avatar-circle::before {
  content: '';
  position: absolute;
  top: 0;
  left: -100%;
  width: 100%;
  height: 100%;
  background: linear-gradient(90deg, transparent, rgba(255, 255, 255, 0.2), transparent);
  transition: left 0.6s ease;
}

.avatar-circle:hover::before {
  left: 100%;
}

.avatar-circle:hover {
  transform: scale(1.05);
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.3);
}

.user-info {
  flex: 1;
  animation: slideInRight 0.8s ease-out 0.2s both;
}

.username {
  font-size: 28px;
  font-weight: 700;
  margin: 0 0 12px 0;
  text-shadow: 0 2px 4px rgba(0, 0, 0, 0.2);
}

.user-stage {
  font-size: 18px;
  opacity: 0.9;
  margin: 0 0 8px 0;
  font-weight: 500;
}

.register-time {
  font-size: 14px;
  opacity: 0.7;
  margin: 0;
}

/* Tab 栏 */
.tab-bar {
  display: flex;
  gap: 0;
  background: rgba(255, 255, 255, 0.9);
  border-radius: 16px;
  padding: 8px;
  margin-bottom: 32px;
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.1);
  backdrop-filter: blur(10px);
  animation: fadeInUp 0.8s ease-out 0.4s both;
}

.tab-btn {
  flex: 1;
  padding: 12px 24px;
  border: none;
  border-radius: 12px;
  background: transparent;
  color: #606266;
  font-size: 16px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.3s ease;
  position: relative;
  overflow: hidden;
}

.tab-btn:hover {
  color: #67c23a;
  background: rgba(103, 194, 58, 0.1);
  transform: translateY(-2px);
}

.tab-btn.active {
  background: linear-gradient(135deg, #67c23a, #409eff);
  color: #fff;
  box-shadow: 0 4px 16px rgba(103, 194, 58, 0.4);
  transform: translateY(-2px);
}

.tab-btn.active::before {
  content: '';
  position: absolute;
  top: 0;
  left: -100%;
  width: 100%;
  height: 100%;
  background: linear-gradient(90deg, transparent, rgba(255, 255, 255, 0.2), transparent);
  transition: left 0.6s ease;
}

.tab-btn.active:hover::before {
  left: 100%;
}

/* Tab 内容 */
.tab-content {
  min-height: 400px;
  animation: fadeInUp 0.8s ease-out 0.6s both;
}

/* 个人信息区 */
.content-area {
  display: flex;
  gap: 32px;
  align-items: flex-start;
  flex-wrap: wrap;
}

.left-column {
  width: 40%;
  display: flex;
  flex-direction: column;
  gap: 20px;
  flex-shrink: 0;
}

.right-column {
  flex: 1;
  min-width: 300px;
}

.stats-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 20px;
}

.stat-item {
  background: rgba(255, 255, 255, 0.9);
  border-radius: 16px;
  padding: 24px 20px;
  text-align: center;
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.1);
  transition: all 0.3s ease;
  backdrop-filter: blur(10px);
  border: 1px solid rgba(255, 255, 255, 0.5);
  position: relative;
  overflow: hidden;
}

.stat-item::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 4px;
  background: linear-gradient(90deg, #67c23a, #409eff);
  transform: scaleX(0);
  transition: transform 0.3s ease;
}

.stat-item:hover {
  transform: translateY(-6px);
  box-shadow: 0 8px 24px rgba(103, 194, 58, 0.3);
  background: rgba(255, 255, 255, 0.95);
}

.stat-item:hover::before {
  transform: scaleX(1);
}

.stat-value {
  font-size: 40px;
  font-weight: 700;
  background: linear-gradient(135deg, #67c23a, #409eff);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
  margin-bottom: 12px;
  line-height: 1.2;
  transition: all 0.3s ease;
}

.stat-item:hover .stat-value {
  transform: scale(1.1);
}

.stat-label {
  font-size: 14px;
  color: #606266;
  line-height: 1.4;
  font-weight: 500;
  transition: all 0.3s ease;
}

.stat-item:hover .stat-label {
  color: #303133;
}

.change-password-btn {
  width: 100%;
  border-color: #67c23a;
  color: #67c23a;
  font-weight: 600;
  font-size: 16px;
  padding: 12px;
  border-radius: 12px;
  transition: all 0.3s ease;
  position: relative;
  overflow: hidden;
  background: rgba(103, 194, 58, 0.1);
}

.change-password-btn:hover {
  background: linear-gradient(135deg, #67c23a, #409eff);
  color: white;
  transform: translateY(-2px);
  box-shadow: 0 6px 20px rgba(103, 194, 58, 0.4);
  border-color: transparent;
}

.change-password-btn::before {
  content: '';
  position: absolute;
  top: 0;
  left: -100%;
  width: 100%;
  height: 100%;
  background: linear-gradient(90deg, transparent, rgba(255, 255, 255, 0.2), transparent);
  transition: left 0.6s ease;
}

.change-password-btn:hover::before {
  left: 100%;
}

/* 修改密码 */
.password-section, .ai-settings-section {
  padding: 0;
  display: flex;
  justify-content: center;
}

.form-card {
  background: rgba(255, 255, 255, 0.9);
  border-radius: 20px;
  padding: 40px;
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.1);
  max-width: 520px;
  width: 100%;
  backdrop-filter: blur(10px);
  border: 1px solid rgba(255, 255, 255, 0.5);
  transition: all 0.3s ease;
  position: relative;
  overflow: hidden;
}

.form-card::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 4px;
  background: linear-gradient(90deg, #67c23a, #409eff);
}

.form-card:hover {
  transform: translateY(-4px);
  box-shadow: 0 12px 40px rgba(103, 194, 58, 0.2);
}

.form-card h3 {
  margin: 0 0 28px;
  font-size: 20px;
  color: #303133;
  font-weight: 600;
  display: flex;
  align-items: center;
  gap: 12px;
}

.password-form {
  margin-top: 16px;
}

.submit-btn {
  margin-top: 24px;
  width: 100%;
  font-size: 16px;
  font-weight: 600;
  padding: 14px;
  border-radius: 12px;
  background: linear-gradient(135deg, #67c23a, #409eff);
  border: none;
  color: white;
  transition: all 0.3s ease;
  position: relative;
  overflow: hidden;
}

.submit-btn:hover {
  transform: translateY(-2px);
  box-shadow: 0 6px 20px rgba(103, 194, 58, 0.4);
  background: linear-gradient(135deg, #409eff, #67c23a);
}

.submit-btn::before {
  content: '';
  position: absolute;
  top: 0;
  left: -100%;
  width: 100%;
  height: 100%;
  background: linear-gradient(90deg, transparent, rgba(255, 255, 255, 0.2), transparent);
  transition: left 0.6s ease;
}

.submit-btn:hover::before {
  left: 100%;
}

.password-strength {
  margin-top: 12px;
  font-size: 14px;
  font-weight: 500;
  display: flex;
  align-items: center;
  gap: 8px;
}

.strength-weak {
  color: #f56c6c;
}

.strength-medium {
  color: #E6A23C;
}

.strength-strong {
  color: #67C23A;
}

/* 响应式 */
@media (max-width: 768px) {
  .profile-page {
    padding: 24px 16px;
  }
  
  .profile-header {
    padding: 32px 24px;
    flex-wrap: wrap;
    text-align: center;
    justify-content: center;
  }
  
  .avatar-circle {
    width: 80px;
    height: 80px;
    font-size: 32px;
  }
  
  .content-area {
    flex-direction: column;
  }
  
  .left-column {
    width: 100%;
  }
  
  .stats-grid {
    grid-template-columns: 1fr 1fr;
    gap: 16px;
  }
  
  .form-card {
    padding: 32px 24px;
  }
  
  .tab-btn {
    padding: 10px 16px;
    font-size: 14px;
  }
}

@media (max-width: 480px) {
  .profile-header {
    padding: 24px 16px;
  }
  
  .avatar-circle {
    width: 64px;
    height: 64px;
    font-size: 28px;
  }
  
  .username {
    font-size: 24px;
  }
  
  .stats-grid {
    grid-template-columns: 1fr;
  }
  
  .tab-bar {
    padding: 4px;
  }
  
  .tab-btn {
    padding: 8px 12px;
    font-size: 13px;
  }
}

/* 暗色模式 */
html.dark .profile-page {
  background: linear-gradient(135deg, #121212 0%, #1e1e1e 100%);
}

html.dark .profile-header {
  background: linear-gradient(135deg, #529b2e 0%, #3a8ee6 100%);
}

html.dark .tab-bar {
  background: rgba(30, 30, 30, 0.9);
}

html.dark .tab-btn {
  color: #b0b0b0;
}

html.dark .tab-btn:hover {
  color: #67c23a;
  background: rgba(103, 194, 58, 0.1);
}

html.dark .stat-item {
  background: rgba(30, 30, 30, 0.9);
  border-color: rgba(45, 45, 45, 0.5);
}

html.dark .stat-label {
  color: #b0b0b0;
}

html.dark .form-card {
  background: rgba(30, 30, 30, 0.9);
  border-color: rgba(45, 45, 45, 0.5);
}

html.dark .form-card h3 {
  color: #ffffff;
}

/* ========== AI设置 ========== */
.ai-card {
  max-width: 600px;
  width: 100%;
}

.ai-card h3 {
  display: flex;
  align-items: center;
  gap: 12px;
  margin: 0 0 12px;
  font-size: 18px;
}

.ai-desc {
  font-size: 14px;
  color: #606266;
  margin: 0 0 28px;
  line-height: 1.6;
  padding: 16px;
  background: rgba(103, 194, 58, 0.1);
  border-radius: 12px;
  border-left: 4px solid #67c23a;
}

.ai-form {
  margin-top: 0;
}

.ai-form .el-form-item {
  margin-bottom: 20px;
}

.ai-form .el-form-item__label {
  font-size: 14px;
  font-weight: 500;
  color: #303133;
}

.ai-form .el-input__wrapper {
  border-radius: 12px;
  transition: all 0.3s ease;
}

.ai-form .el-input__wrapper:hover {
  box-shadow: 0 0 0 3px rgba(103, 194, 58, 0.1);
}

.ai-form .el-select__wrapper {
  border-radius: 12px;
  transition: all 0.3s ease;
}

.ai-form .el-select__wrapper:hover {
  box-shadow: 0 0 0 3px rgba(103, 194, 58, 0.1);
}

.ai-key-hint {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 16px;
  border-radius: 12px;
  background: rgba(64, 158, 255, 0.1);
  color: #409eff;
  font-size: 13px;
  margin-bottom: 20px;
  line-height: 1.5;
  border-left: 4px solid #409eff;
}

.ai-key-hint a {
  color: #409eff;
  text-decoration: none;
  font-weight: 500;
  transition: all 0.3s ease;
}

.ai-key-hint a:hover {
  text-decoration: underline;
  color: #667eea;
}

.ai-actions {
  display: flex;
  gap: 16px;
  margin-top: 16px;
  flex-wrap: wrap;
}

.ai-actions .el-button {
  flex: 1;
  min-width: 120px;
  font-size: 14px;
  font-weight: 500;
  padding: 12px;
  border-radius: 10px;
  transition: all 0.3s ease;
  position: relative;
  overflow: hidden;
}

.ai-actions .el-button--primary {
  background: linear-gradient(135deg, #67c23a, #409eff);
  border: none;
}

.ai-actions .el-button--primary:hover {
  transform: translateY(-2px);
  box-shadow: 0 6px 20px rgba(103, 194, 58, 0.4);
  background: linear-gradient(135deg, #409eff, #67c23a);
}

.ai-actions .el-button::before {
  content: '';
  position: absolute;
  top: 0;
  left: -100%;
  width: 100%;
  height: 100%;
  background: linear-gradient(90deg, transparent, rgba(255, 255, 255, 0.2), transparent);
  transition: left 0.6s ease;
}

.ai-actions .el-button:hover::before {
  left: 100%;
}

.ai-test-result {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 16px;
  border-radius: 12px;
  margin-top: 20px;
  font-size: 14px;
  line-height: 1.5;
  border-left: 4px solid;
}

.ai-test-result.success {
  background: rgba(103, 194, 58, 0.1);
  color: #67c23a;
  border-left-color: #67c23a;
}

.ai-test-result.error {
  background: rgba(245, 108, 108, 0.1);
  color: #f56c6c;
  border-left-color: #f56c6c;
}

.ai-status-row {
  margin-top: 16px;
  font-size: 14px;
}

.ai-status-ok {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  color: #67c23a;
  font-weight: 500;
  padding: 12px 16px;
  background: rgba(103, 194, 58, 0.1);
  border-radius: 10px;
  border-left: 4px solid #67c23a;
}

/* ===== 动画关键帧 ===== */
@keyframes fadeInUp {
  from {
    opacity: 0;
    transform: translateY(30px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@keyframes slideInRight {
  from {
    opacity: 0;
    transform: translateX(30px);
  }
  to {
    opacity: 1;
    transform: translateX(0);
  }
}
</style>
