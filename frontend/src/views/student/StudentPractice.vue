﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿<template>
  <div class="practice-page">
    <!-- ========== Start 模式：选题配置 ========== -->
    <div v-if="mode === 'start'" class="start-mode">
      <div class="start-container">
        <!-- 左侧筛选区 -->
        <div class="filter-card">
          <h3>🎯 练习设置</h3>

          <!-- 科目选择 -->
          <div class="filter-item">
            <label>科目</label>
            <el-select v-model="config.subjectId" placeholder="请选择科目" style="width:100%" @change="onSubjectChange">
              <el-option
                v-for="subject in subjects"
                :key="subject.id"
                :label="getSubjectLabel(subject)"
                :value="subject.id"
              />
            </el-select>
          </div>

          <!-- 知识点多选 -->
          <div class="filter-item" v-if="knowledgePoints.length > 0">
            <div class="filter-label-row">
              <label>知识点 <span class="hint-text">（可多选，不选则不限）</span></label>
              <div class="kp-quick-actions">
                <span class="kp-action-btn" @click="selectAllKnowledgePoints">全选</span>
                <span class="kp-action-sep">|</span>
                <span class="kp-action-btn" @click="config.knowledgePointIds = []">清空</span>
              </div>
            </div>
            <el-select
              v-model="config.knowledgePointIds"
              multiple
              collapse-tags
              collapse-tags-tooltip
              placeholder="全部知识点（不限）"
              style="width:100%"
              filterable
            >
              <el-option
                v-for="kp in knowledgePoints"
                :key="kp.id"
                :label="kp.title"
                :value="kp.id"
              />
            </el-select>
            <div v-if="config.knowledgePointIds.length > 0" class="kp-selected-tip">
              已选 {{ config.knowledgePointIds.length }} 个知识点
            </div>
          </div>

          <!-- 题型选择 -->
          <div class="filter-item">
            <label>题型</label>
            <div class="type-chips">
              <el-check-tag
                v-for="t in questionTypes"
                :key="t.value"
                :checked="config.questionType === t.value"
                @change="config.questionType = config.questionType === t.value ? null : t.value"
              >{{ t.label }}</el-check-tag>
            </div>
          </div>

          <!-- 难度选择 -->
          <div class="filter-item">
            <div class="filter-label-row">
              <label>难度</label>
              <div class="adaptive-switch">
                <span class="adaptive-label">智能难度</span>
                <el-switch v-model="config.adaptive" @change="onAdaptiveChange" />
              </div>
            </div>
            <!-- 智能难度：显示当前等级信息 -->
            <div v-if="config.adaptive" class="adaptive-info">
              <div class="adaptive-level-display">
                <span class="adaptive-level-text">当前等级</span>
                <span class="adaptive-stars">
                  <span v-for="n in 5" :key="n" class="star-btn adaptive-star" :class="{ active: n <= adaptiveInfo.difficulty_level }">★</span>
                </span>
                <span class="adaptive-level-name">{{ difficultyLabels[adaptiveInfo.difficulty_level] || '中等' }}</span>
              </div>
              <div class="adaptive-stats">
                <span v-if="adaptiveInfo.consecutive_correct > 0" class="stat-correct">已连对 {{ adaptiveInfo.consecutive_correct }} 题</span>
                <span v-if="adaptiveInfo.consecutive_wrong > 0" class="stat-wrong">已连错 {{ adaptiveInfo.consecutive_wrong }} 题</span>
                <span v-if="adaptiveInfo.is_new" class="stat-new">首次练习该科目</span>
              </div>
              <div class="adaptive-desc">系统根据答题表现自动调整难度</div>
            </div>
            <!-- 手动难度选择器（非自适应模式） -->
            <div v-else class="difficulty-stars">
              <span
                v-for="n in 5"
                :key="n"
                class="star-btn"
                :class="{ active: config.difficulty === n }"
                @click="config.difficulty = config.difficulty === n ? null : n"
              >★</span>
              <span v-if="config.difficulty" class="difficulty-label">{{ difficultyLabels[config.difficulty] }}</span>
            </div>
          </div>

          <!-- 题量选择 -->
          <div class="filter-item">
            <label>题量</label>
            <el-radio-group v-model="config.count" class="count-group">
              <el-radio-button :value="10">10题</el-radio-button>
              <el-radio-button :value="20">20题</el-radio-button>
              <el-radio-button :value="30">30题</el-radio-button>
              <el-radio-button :value="50">50题</el-radio-button>
            </el-radio-group>
          </div>

          <!-- 练习模式 -->
          <div class="filter-item">
            <label>模式</label>
            <el-radio-group v-model="config.mode" class="mode-group">
              <el-radio-button value="random">随机</el-radio-button>
              <el-radio-button value="weak">薄弱优先</el-radio-button>
              <el-radio-button value="review">复习优先</el-radio-button>
              <el-radio-button value="wrong">📚 错题重练</el-radio-button>
            </el-radio-group>
            <div class="mode-hint">
              <span v-if="config.mode === 'random'">随机抽题</span>
              <span v-else-if="config.mode === 'weak'">优先出错误率高的题</span>
              <span v-else-if="config.mode === 'review'">优先出待复习的题</span>
              <span v-else-if="config.mode === 'wrong'">优先出你在本学科中的错题</span>
            </div>
          </div>

          <!-- 讲解模式 -->
          <div class="filter-item">
            <label>练习方式</label>
            <el-radio-group v-model="config.practiceMode" class="mode-group">
              <el-radio-button value="normal">普通练习</el-radio-button>
              <el-radio-button value="thinking">📖 讲解练习</el-radio-button>
            </el-radio-group>
            <div class="mode-hint">
              <span v-if="config.practiceMode === 'normal'">连续答题，最后统一看结果</span>
              <span v-else>每题答完讲思路，即时看解析</span>
            </div>
          </div>

          <!-- 开始按钮 -->
          <el-button
            type="primary"
            size="large"
            class="start-btn"
            @click="handleStartQuiz"
            :loading="loading"
            :disabled="!config.subjectId"
            style="width:100%;margin-top:20px"
          >
            {{ config.subjectId ? '开始练习' : '请先选择科目' }}
          </el-button>
        </div>

        <!-- 右侧欢迎卡 -->
        <div class="welcome-card">
          <div class="welcome-icon">📝</div>
          <h2>题库练习</h2>
          <p class="subtitle">按需配置，精准训练薄弱知识点</p>
          <div class="tips">
            <div class="tip-item">📚 支持5种题型：单选 / 多选 / 判断 / 填空 / 计算</div>
            <div class="tip-item">🎯 按科目、知识点、难度精准筛选</div>
            <div class="tip-item">🔥 薄弱优先模式，集中攻克难点</div>
            <div class="tip-item">📊 答错自动入错题本，无需手动记录</div>
            <div class="tip-item">💡 查看解析，定位薄弱知识点</div>
          </div>
        </div>
      </div>
    </div>

    <!-- ========== Quiz 模式：答题中 ========== -->
    <div v-else-if="mode === 'quiz'" class="quiz-mode">
      <!-- 答对积分飘字 -->
      <div v-if="showCorrectFloat" class="correct-float">+10积分</div>

      <!-- 顶部进度栏 -->
      <div class="progress-header">
        <div class="progress-top">
          <span class="progress-text">
            第 <strong>{{ currentIndex + 1 }}</strong> 题 / 共 {{ quizQuestions.length }} 题
          </span>
          <!-- 连击徽章 -->
          <span v-if="comboCount >= 3" class="combo-badge" :class="comboSize">
            🔥 连对{{ comboCount }}题！
          </span>
          <span class="timer-text">⏱ {{ timerDisplay }}</span>
        </div>
        <el-progress
          :percentage="Math.round(((currentIndex + 1) / quizQuestions.length) * 100)"
          :show-text="false"
          :stroke-width="8"
          color="#2d5a27"
          style="width:100%;margin-top:8px"
        />
      </div>

      <!-- 题目卡片 -->
      <div class="question-card" v-if="currentQuestion">
        <!-- 题型标签 + 难度 -->
        <div class="question-meta">
          <el-tag size="small" :type="questionTypeTag">{{ questionTypeLabel }}</el-tag>
          <span class="difficulty-inline" v-if="currentQuestion.difficulty">
            <span v-for="n in 5" :key="n" class="star-small" :class="{ filled: n <= currentQuestion.difficulty }">★</span>
          </span>
        </div>

        <!-- 题目文本（支持 Markdown + KaTeX 数学公式渲染） -->
        <h3 class="question-title">
          <span class="q-num">{{ currentIndex + 1 }}.</span>
          <MarkdownKatex :content="currentQuestion.question_text || ''" />
        </h3>

        <!-- 题目图片 -->
        <div v-if="currentQuestion.image_url" class="question-image-wrap">
          <el-image
            :src="questionImgSrc(currentQuestion.image_url)"
            fit="contain"
            :preview-src-list="[questionImgSrc(currentQuestion.image_url)]"
            class="question-image"
          />
        </div>

        <!-- 单选题 -->
        <div v-if="currentQuestion.question_type === 'single_choice'" class="options-group">
          <div
            v-for="opt in currentQuestion.options"
            :key="opt.option_key"
            class="option-item"
            :class="{
              selected: userAnswers[currentQuestion.id] === opt.option_key,
              shake: shakeOptionId === currentQuestion.id + '-' + opt.option_key
            }"
            @click="handleOptionClick(currentQuestion.id, opt.option_key)"
          >
            <span class="option-key">{{ opt.option_key }}</span>
            <MarkdownKatex class="option-text" :content="opt.option_text || ''" />
          </div>
        </div>

        <!-- 多选题 -->
        <div v-else-if="currentQuestion.question_type === 'multi_choice'" class="options-group">
          <div
            v-for="opt in currentQuestion.options"
            :key="opt.option_key"
            class="option-item multi"
            :class="{ selected: (userAnswers[currentQuestion.id] || '').includes(opt.option_key) }"
            @click="handleMultiToggle(currentQuestion.id, opt.option_key)"
          >
            <span class="option-key multi-key">☑</span>
            <MarkdownKatex class="option-text" :content="opt.option_text || ''" />
          </div>
          <div class="multi-hint">提示：可多选，提交后按字母顺序判分</div>
        </div>

        <!-- 判断题 -->
        <div v-else-if="currentQuestion.question_type === 'true_false'" class="tf-group">
          <div
            class="tf-btn"
            :class="{ selected: userAnswers[currentQuestion.id] === 'A' }"
            @click="handleOptionClick(currentQuestion.id, 'A')"
          >
            <span class="tf-icon">⭕</span>
            <span class="tf-label">{{ (currentQuestion.options && currentQuestion.options[0] && currentQuestion.options[0].option_text) || '正确' }}</span>
          </div>
          <div
            class="tf-btn"
            :class="{ selected: userAnswers[currentQuestion.id] === 'B' }"
            @click="handleOptionClick(currentQuestion.id, 'B')"
          >
            <span class="tf-icon">❌</span>
            <span class="tf-label">{{ (currentQuestion.options && currentQuestion.options[1] && currentQuestion.options[1].option_text) || '错误' }}</span>
          </div>
        </div>

        <!-- 填空题/计算题 -->
        <div v-else-if="currentQuestion.question_type === 'fill_blank' || currentQuestion.question_type === 'calculation'" class="fill-blank-group">
          <el-input
            ref="fillBlankInput"
            v-model="userAnswers[currentQuestion.id]"
            :placeholder="currentQuestion.question_type === 'calculation' ? '请输入计算结果（支持 LaTeX 如 \\frac{1}{2}）' : '请输入你的答案（支持 LaTeX 如 \\frac{1}{2}）'"
            size="large"
            clearable
            @keyup.enter="handleNextOrSubmit"
          />
          <MathSymbolPanel @insert="insertToFillBlank" />
          <div class="fill-hint">提示：直接输入答案，或使用上方符号面板插入数学公式</div>
        </div>
      </div>

      <!-- 底部导航 -->
      <div class="quiz-nav">
        <el-button @click="prevQuestion" :disabled="currentIndex === 0">← 上一题</el-button>
        <el-button @click="showAnswerSheet = true">📋 答题卡</el-button>
        <el-button
          v-if="currentIndex < quizQuestions.length - 1"
          type="primary"
          @click="nextQuestion"
        >{{ thinkingMode && userAnswers[currentQuestion?.id] && !thinkingSubmitted ? '📝 讲思路' : '下一题 →' }}</el-button>
        <el-button
          v-else
          type="danger"
          @click="handleSubmit"
          :loading="submitting"
        >提交全部答案</el-button>
      </div>

      <!-- 讲解模式：思路输入面板 -->
      <transition name="slide-up">
        <div v-if="thinkingMode && showThinkingPanel && currentQuestion" class="thinking-panel">
          <!-- 未提交状态：输入思路 -->
          <div v-if="!thinkingSubmitted" class="thinking-input">
            <h4 class="thinking-title">✏️ 讲讲你的思路</h4>
            <p class="thinking-hint">为什么选这个答案？用到了什么知识点？</p>
            <el-input
              v-model="currentThinking"
              type="textarea"
              :autosize="{ minRows: 3, maxRows: 6 }"
              placeholder="请输入你的解题思路（至少10个字）..."
              maxlength="500"
              show-word-limit
            />
            <div class="thinking-footer">
              <span class="thinking-char-count" :class="{ 'enough': currentThinking.trim().length >= 10 }">
                {{ currentThinking.trim().length }} / 10 字
              </span>
              <el-button type="primary" @click="handleSubmitThinking" :disabled="currentThinking.trim().length < 10">
                提交思路，查看解析
              </el-button>
            </div>
          </div>
          <!-- 已提交状态：显示判题结果+解析 -->
          <div v-else class="thinking-result">
            <!-- 讲解模式也显示题目图片 -->
            <div v-if="currentQuestion.image_url" class="question-image-wrap" style="margin-bottom:16px">
              <el-image
                :src="questionImgSrc(currentQuestion.image_url)"
                fit="contain"
                :preview-src-list="[questionImgSrc(currentQuestion.image_url)]"
                class="question-image"
              />
            </div>
            <div class="judge-badge" :class="currentJudged?.is_correct ? 'correct' : 'wrong'">
              {{ currentJudged?.is_correct ? '✅ 回答正确' : '❌ 回答错误' }}
            </div>
            <div v-if="!currentJudged?.is_correct" class="correct-answer-show">
              <strong>正确答案：</strong><MarkdownKatex :content="currentJudged?.correct_answer || ''" />
            </div>
            <div v-if="currentQuestion.explanation" class="explanation-show">
              <strong>💡 解析：</strong><MarkdownKatex :content="currentQuestion.explanation" />
            </div>
            <div class="my-thinking-show">
              <strong>📝 我的思路：</strong>{{ currentThinking }}
            </div>
            <el-button 
              type="primary" 
              @click="handleThinkingNext"
              class="thinking-next-btn"
            >
              {{ currentIndex < quizQuestions.length - 1 ? '下一题 →' : '查看总结' }}
            </el-button>
          </div>
        </div>
      </transition>

      <!-- 答题卡弹窗 -->
      <el-dialog v-model="showAnswerSheet" title="答题卡" width="420px" :close-on-click-modal="true">
        <div class="answer-sheet-grid">
          <div
            v-for="(q, idx) in quizQuestions"
            :key="q.id"
            class="sheet-cell"
            :class="{
              current: idx === currentIndex,
              answered: userAnswers[q.id]
            }"
            @click="currentIndex = idx; showAnswerSheet = false"
          >{{ idx + 1 }}</div>
        </div>
        <div class="sheet-legend">
          <span class="legend-item"><i class="dot answered-dot"></i>已答</span>
          <span class="legend-item"><i class="dot current-dot"></i>当前</span>
          <span class="legend-item"><i class="dot unanswered-dot"></i>未答</span>
        </div>
        <div class="sheet-info">已答 {{ answeredCount }} / {{ quizQuestions.length }} 题</div>
      </el-dialog>
    </div>

    <!-- ========== Result 模式：结果页 ========== -->
    <div v-else-if="mode === 'result'" class="result-mode">
      <div class="result-card">
        <!-- 满分庆祝动画 -->
        <div v-if="resultData.accuracy === 100" class="celebration-overlay">
          <div class="confetti-container">
            <div class="confetti-piece" v-for="n in 30" :key="n" :style="confettiStyle(n)"></div>
          </div>
          <div class="celebration-text">🎉 太棒了！满分！</div>
        </div>

        <!-- 得分区 -->
        <div class="score-section">
          <div class="score-circle-wrap">
            <el-progress
              type="circle"
              :percentage="resultData.accuracy"
              :color="scoreColor"
              :stroke-width="12"
              :width="180"
            >
              <template #default>
                <div class="score-inner">
                  <span class="score-num">{{ resultData.correct_count }}</span>
                  <span class="score-sep">/</span>
                  <span class="score-total-num">{{ resultData.total }}</span>
                </div>
              </template>
            </el-progress>
          </div>
          <div class="score-info">
            <div class="accuracy-text">正确率 <strong>{{ resultData.accuracy }}%</strong></div>
            <div class="time-text">用时 ⏱ {{ timerDisplay }}</div>
            <div class="score-comment">{{ scoreComment }}</div>
          </div>
        </div>

        <!-- Sprint 14: 难度调整提示 -->
        <div v-if="difficultyAdjustMsg" class="difficulty-adjust-notice">
          <el-alert :title="difficultyAdjustMsg" type="success" :closable="false" show-icon>
            <template #icon>
              <span style="font-size:18px">🎯</span>
            </template>
          </el-alert>
        </div>

        <!-- Sprint 14: 连续答错提示 -->
        <div v-if="showDifficultyHint" class="difficulty-hint-notice">
          <el-alert type="warning" :closable="true" @close="showDifficultyHint = false">
            <template #title>
              <span>连续答错多题，要不要看看相关知识点？</span>
            </template>
            <div style="margin-top:8px">
              <el-button type="warning" size="small" @click="goToKnowledgeReview">查看薄弱知识点</el-button>
            </div>
          </el-alert>
        </div>

        <!-- 薄弱知识点TOP5 -->
        <div v-if="weakKnowledgePoints.length > 0" class="weak-section">
          <h3>📌 薄弱知识点 TOP{{ weakKnowledgePoints.length }}</h3>
          <div class="weak-list">
            <div v-for="(item, idx) in weakKnowledgePoints" :key="idx" class="weak-item">
              <span class="weak-rank" :class="'rank-' + (idx + 1)">{{ idx + 1 }}</span>
              <span class="weak-name" @click="goFeynmanFromResult(item)" style="cursor:pointer">{{ item.title || knowledgePointMap[item.id] || '未关联知识点' }}</span>
              <div class="weak-right">
                <el-tag size="small" type="danger">错{{ item.count }}题</el-tag>
                <el-progress
                  :percentage="Math.min(100, Math.round(item.count / (resultData.total || 1) * 100))"
                  :stroke-width="6"
                  :show-text="false"
                  color="#f56c6c"
                  style="width:60px;margin-left:8px"
                />
              </div>
            </div>
          </div>
        </div>

        <!-- 错题回顾 -->
        <div v-if="wrongItems.length > 0" class="wrong-questions">
          <h3>❌ 错题回顾（{{ wrongItems.length }} 题）</h3>
          <div v-for="(item, index) in wrongItems" :key="item.question_id" class="wrong-item">
            <div class="wrong-header">
              <span class="wrong-badge">错题 {{ index + 1 }}</span>
              <el-tag v-if="item.question_type" size="small" type="info">{{ typeLabelMap[item.question_type] || item.question_type }}</el-tag>
            </div>
            <p class="wrong-question-text"><MarkdownKatex :content="item.question_text || ''" /></p>
            <div v-if="item.image_url" class="question-image-wrap" style="margin:8px 0">
              <el-image
                :src="questionImgSrc(item.image_url)"
                fit="contain"
                :preview-src-list="[questionImgSrc(item.image_url)]"
                class="question-image"
              />
            </div>
            <div class="answer-row">
              <span class="your-answer">你的答案：{{ item.user_answer || '未作答' }}</span>
              <span class="correct-answer">正确答案：<MarkdownKatex :content="item.correct_answer || ''" inline /></span>
            </div>
            <p v-if="item.explanation" class="explanation">💡 解析：<MarkdownKatex :content="item.explanation" /></p>
            <p v-if="item.thinking" class="explanation thinking-review">
              💬 我的思路：{{ item.thinking }}
            </p>
          </div>
        </div>

        <!-- 全对 -->
        <div v-else class="perfect-score">
          <el-result icon="success" title="全部答对！" sub-title="太棒了，继续保持！" />
        </div>

        <!-- 操作按钮 -->
        <div class="result-actions">
          <el-button type="primary" size="large" class="restart-btn" @click="resetQuiz">重新练习</el-button>
          <el-button size="large" @click="mode = 'stats'; loadStatsData()">练习统计</el-button>
        </div>
      </div>
    </div>

    <!-- ========== Stats 模式：练习统计 ========== -->
    <div v-else-if="mode === 'stats'" class="stats-mode">
      <!-- 筛选栏 -->
      <div class="filter-bar">
        <el-select v-model="statsFilter.subjectId" placeholder="全部科目" clearable style="width:140px" @change="loadStatsData">
          <el-option v-for="s in subjects" :key="s.id" :label="getSubjectLabel(s)" :value="s.id" />
        </el-select>
        <el-radio-group v-model="statsFilter.timeRange" @change="loadStatsData">
          <el-radio-button value="week">本周</el-radio-button>
          <el-radio-button value="month">本月</el-radio-button>
          <el-radio-button value="all">全部</el-radio-button>
        </el-radio-group>
        <div style="flex:1" />
        <el-button @click="resetQuiz">返回练习</el-button>
      </div>

      <!-- 总览卡片区 -->
      <div class="stats-cards">
        <div class="stat-card">
          <div class="stat-icon" style="background:#e8f5e9">
            <span style="font-size:24px">📝</span>
          </div>
          <div class="stat-info">
            <div class="stat-value">{{ statsOverview.totalQuestions }}</div>
            <div class="stat-label">总做题数</div>
          </div>
        </div>
        <div class="stat-card">
          <div class="stat-icon" style="background:#e3f2fd">
            <span style="font-size:24px">✅</span>
          </div>
          <div class="stat-info">
            <div class="stat-value">{{ statsOverview.accuracy }}%</div>
            <div class="stat-label">正确率</div>
          </div>
        </div>
        <div class="stat-card">
          <div class="stat-icon" style="background:#fff8e1">
            <span style="font-size:24px">⏱</span>
          </div>
          <div class="stat-info">
            <div class="stat-value">{{ statsOverview.avgTime }}</div>
            <div class="stat-label">平均用时/题</div>
          </div>
        </div>
        <div class="stat-card">
          <div class="stat-icon" style="background:#fce4ec">
            <span style="font-size:24px">🔥</span>
          </div>
          <div class="stat-info">
            <div class="stat-value">{{ statsOverview.streakDays }}</div>
            <div class="stat-label">连续练习天数</div>
          </div>
        </div>
      </div>

      <!-- 空态 -->
      <div v-if="statsIsEmpty" class="empty-state">
        <el-empty description="还没有练习记录，去题库练习吧！">
          <el-button type="primary" @click="resetQuiz">去练习</el-button>
        </el-empty>
      </div>

      <template v-else>
        <!-- 薄弱知识点分析 -->
        <div class="stats-section" v-if="statsWeakPoints.length > 0">
          <h3 class="stats-section-title">📌 薄弱知识点 TOP{{ statsWeakPoints.length }}</h3>
          <div class="weak-list">
            <div
              v-for="(item, idx) in statsWeakPoints"
              :key="item.knowledge_point_id || idx"
              class="weak-item"
              @click="goFeynmanFromStats(item.knowledge_point_id)"
            >
              <span class="weak-rank">{{ idx + 1 }}</span>
              <div class="weak-info">
                <div class="weak-name">{{ item.title || '未关联知识点' }}</div>
                <div class="weak-meta">
                  <el-tag size="small" type="info">{{ item.subject_name || '-' }}</el-tag>
                  <span>做题 {{ item.total }} 道</span>
                </div>
              </div>
              <div class="weak-accuracy">
                <el-progress
                  :percentage="item.accuracy"
                  :stroke-width="8"
                  :color="accuracyColor(item.accuracy)"
                  :show-text="false"
                  style="width:80px"
                />
                <span class="accuracy-num" :style="{ color: accuracyColor(item.accuracy) }">{{ item.accuracy }}%</span>
              </div>
            </div>
          </div>
        </div>

        <!-- 练习历史列表 -->
        <div class="stats-section">
          <h3 class="stats-section-title">📊 练习历史</h3>
          <div class="stats-history-list">
            <div
              v-for="(record, idx) in statsHistoryList"
              :key="idx"
              class="stats-history-item"
            >
              <div class="stats-history-main" @click="toggleStatsDetail(idx)">
                <div class="stats-history-left">
                  <div class="stats-history-date">{{ record.date }}</div>
                  <div class="stats-history-meta">
                    <el-tag size="small" type="info">{{ record.subject_name || '综合练习' }}</el-tag>
                    <span>{{ record.total }} 题</span>
                    <span>用时 {{ record.time_spent }}</span>
                  </div>
                </div>
                <div class="stats-history-right">
                  <div class="stats-history-accuracy" :style="{ color: accuracyColor(record.accuracy) }">
                    {{ record.accuracy }}%
                  </div>
                  <el-icon class="stats-expand-icon" :class="{ expanded: statsExpandedIndex === idx }">
                    <ArrowDown />
                  </el-icon>
                </div>
              </div>
              <!-- 展开详情 -->
              <div v-if="statsExpandedIndex === idx && record.details" class="stats-history-detail">
                <div
                  v-for="(detail, dIdx) in record.details"
                  :key="dIdx"
                  class="stats-detail-item"
                  :class="{ correct: detail.is_correct, wrong: !detail.is_correct }"
                >
                  <span class="stats-detail-icon">{{ detail.is_correct ? '✅' : '❌' }}</span>
                  <span class="stats-detail-text"><MarkdownKatex :content="detail.question_text || `第${dIdx + 1}题`" /></span>
                  <span class="stats-detail-answer" v-if="!detail.is_correct">
                    你：<MarkdownKatex :content="detail.user_answer || '未答'" inline /> → 正确：<MarkdownKatex :content="detail.correct_answer || ''" inline />
                  </span>
                </div>
              </div>
            </div>
          </div>
          <!-- 分页 -->
          <div class="pagination-wrap" v-if="statsHistoryTotal > statsHistoryPageSize">
            <el-pagination
              v-model:current-page="statsHistoryPage"
              :page-size="statsHistoryPageSize"
              :total="statsHistoryTotal"
              layout="prev, pager, next"
              @current-change="onStatsHistoryPageChange"
            />
          </div>
        </div>
      </template>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, reactive } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getSubjects, getKnowledgePoints, startQuiz, submitQuiz, getDifficultyLevel, getQuizStats, getQuizHistory } from '@/api/index.js'
import { ArrowDown } from '@element-plus/icons-vue'
import MarkdownKatex from '@/components/MarkdownKatex.vue'
import MathSymbolPanel from '@/components/MathSymbolPanel.vue'

const route = useRoute()
const router = useRouter()

// ========== 题型配置 ==========
const questionTypes = [
  { value: 'single_choice', label: '单选' },
  { value: 'multi_choice', label: '多选' },
  { value: 'true_false', label: '判断' },
  { value: 'fill_blank', label: '填空' },
  { value: 'calculation', label: '计算' },
]

const typeLabelMap = {
  single_choice: '单选题',
  multi_choice: '多选题',
  true_false: '判断题',
  fill_blank: '填空题',
  calculation: '计算题',
}

const difficultyLabels = {
  1: '入门',
  2: '简单',
  3: '中等',
  4: '困难',
  5: '挑战',
}

// ========== 状态 ==========
const mode = ref('start') // start | quiz | result | stats
const loading = ref(false)
const submitting = ref(false)
const showAnswerSheet = ref(false)

// 科目 & 知识点
const subjects = ref([])
const knowledgePoints = ref([])

// 练习配置
const config = reactive({
  subjectId: null,
  knowledgePointIds: [],
  questionType: null,
  difficulty: null,
  count: 10,
  mode: 'random',  // random | weak | review
  practiceMode: 'normal',  // 'normal' | 'thinking'
  adaptive: false,  // Sprint 14: 自适应难度
})

// Sprint 14: 自适应难度状态
const adaptiveInfo = ref({
  difficulty_level: 3,
  consecutive_correct: 0,
  consecutive_wrong: 0,
  is_new: true,
})

// 答题状态
const quizQuestions = ref([])
const currentIndex = ref(0)
const userAnswers = ref({})
const quizSessionId = ref('')
const questionStartTime = ref(null)

// 讲解模式状态
const showThinkingPanel = ref(false)
const currentThinking = ref('')
const thinkingSubmitted = ref(false)
const currentJudged = ref(null)
const userThinkingMap = ref({})

// 计时器
const elapsedSeconds = ref(0)
let timerInterval = null

// 结果数据
const resultData = ref({
  total: 0,
  correct_count: 0,
  accuracy: 0,
  results: [],
})

// ========== 统计模式状态（原 QuizStats 功能） ==========
const statsFilter = reactive({
  subjectId: null,
  timeRange: 'all',
})
const statsOverview = reactive({
  totalQuestions: 0,
  accuracy: 0,
  avgTime: '0s',
  streakDays: 0,
})
const statsWeakPoints = ref([])
const statsHistoryList = ref([])
const statsHistoryTotal = ref(0)
const statsHistoryPage = ref(1)
const statsHistoryPageSize = 10
const statsExpandedIndex = ref(null)

const statsIsEmpty = computed(() => {
  return statsOverview.totalQuestions === 0 && statsHistoryList.value.length === 0
})

function accuracyColor(acc) {
  if (acc >= 80) return '#67C23A'
  if (acc >= 60) return '#E6A23C'
  return '#f56c6c'
}

function formatTimeStat(seconds) {
  if (!seconds || seconds <= 0) return '0s'
  if (seconds < 60) return `${Math.round(seconds)}s`
  const min = Math.floor(seconds / 60)
  const sec = Math.round(seconds % 60)
  return `${min}:${String(sec).padStart(2, '0')}`
}

function goFeynmanFromStats(kpId) {
  if (!kpId) return
  router.push(`/student/feynman?kp_id=${kpId}`)
}

function toggleStatsDetail(idx) {
  statsExpandedIndex.value = statsExpandedIndex.value === idx ? null : idx
}

function onStatsHistoryPageChange() {
  statsExpandedIndex.value = null
  loadStatsHistory()
}

async function loadStatsData() {
  try {
    const params = {}
    if (statsFilter.subjectId) params.subject_id = statsFilter.subjectId
    const res = await getQuizStats(params)
    const data = res.data || res
    statsOverview.totalQuestions = data.total_questions || 0
    statsOverview.accuracy = data.accuracy != null ? Number(data.accuracy) : 0
    statsOverview.avgTime = data.avg_time_seconds != null ? formatTimeStat(data.avg_time_seconds) : '0s'
    statsOverview.streakDays = data.streak_days || 0
    statsWeakPoints.value = (data.weak_knowledge_points || []).map(item => ({
      knowledge_point_id: item.knowledge_point_id,
      title: item.knowledge_point_title || '未关联知识点',
      subject_name: item.subject_name || '-',
      total: item.total_count || 0,
      accuracy: item.accuracy != null ? Number(item.accuracy) : 0,
    }))
  } catch {
    // 后端不可用时保持空数据
  }
  loadStatsHistory()
}

async function loadStatsHistory() {
  try {
    const params = {
      page: statsHistoryPage.value,
      page_size: statsHistoryPageSize,
      period: statsFilter.timeRange,
    }
    if (statsFilter.subjectId) params.subject_id = statsFilter.subjectId
    const res = await getQuizHistory(params)
    const data = res.data || res
    const sessions = data.sessions || []
    if (sessions.length > 0) {
      statsHistoryList.value = sessions.map(s => ({
        date: s.created_at || '',
        subject_name: s.subject_name || '综合练习',
        total: s.total_questions || 0,
        accuracy: s.accuracy != null ? Number(s.accuracy) : 0,
        time_spent: formatTimeStat(s.avg_time || 0),
        details: s.details || [],
      }))
      statsHistoryTotal.value = data.total || statsHistoryList.value.length
    }
  } catch {
    // 后端不可用时保持空数据
  }
}

// ========== 即时反馈状态（Sprint 12） ==========
const comboCount = ref(0)          // 连击计数
const showCorrectFloat = ref(false) // 答对积分飘字
const shakeOptionId = ref('')       // 答错震动选项ID
let correctFloatTimer = null
let shakeTimer = null

// Sprint 14: 难度调整提示
const difficultyAdjustMsg = ref('')
const showDifficultyHint = ref(false)  // 连续答错提示

// ========== 计算属性 ==========
const currentQuestion = computed(() => quizQuestions.value[currentIndex.value] || null)

const thinkingMode = computed(() => config.practiceMode === 'thinking')

const answeredCount = computed(() => {
  return quizQuestions.value.filter(q => userAnswers.value[q.id]).length
})

const timerDisplay = computed(() => {
  const m = Math.floor(elapsedSeconds.value / 60)
  const s = elapsedSeconds.value % 60
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
})

const questionTypeTag = computed(() => {
  const q = currentQuestion.value
  if (!q) return 'info'
  const map = { single_choice: '', multi_choice: 'success', true_false: 'warning', fill_blank: 'danger', calculation: 'danger' }
  return map[q.question_type] || 'info'
})

const questionTypeLabel = computed(() => {
  const q = currentQuestion.value
  if (!q) return ''
  return typeLabelMap[q.question_type] || q.question_type
})

const scoreColor = computed(() => {
  const acc = resultData.value.accuracy
  if (acc >= 90) return '#FFD700'
  if (acc >= 70) return '#67C23A'
  if (acc >= 60) return '#E6A23C'
  return '#f56c6c'
})

const scoreComment = computed(() => {
  const acc = resultData.value.accuracy
  if (acc >= 90) return '🏆 太棒了！优秀！'
  if (acc >= 70) return '👍 不错，继续加油！'
  if (acc >= 60) return '📚 及格了，还需努力！'
  return '💪 多加练习，你可以的！'
})

const wrongItems = computed(() => {
  return (resultData.value.results || []).filter(r => !r.is_correct)
})

const weakKnowledgePoints = computed(() => {
  const kpMap = {}
  for (const item of wrongItems.value) {
    const kpId = item.knowledge_point_id
    if (!kpId) continue
    if (!kpMap[kpId]) {
      kpMap[kpId] = {
        id: kpId,
        title: item.knowledge_point_title || item.knowledge_point_title || null,
        count: 0,
      }
    }
    kpMap[kpId].count++
  }
  return Object.values(kpMap).sort((a, b) => b.count - a.count).slice(0, 5)
})

// ========== 即时反馈计算属性（Sprint 12） ==========
const comboSize = computed(() => {
  if (comboCount.value >= 8) return 'combo-large'
  if (comboCount.value >= 5) return 'combo-medium'
  return 'combo-normal'
})

// ========== 方法 ==========

/** 全选知识点 */
const selectAllKnowledgePoints = () => {
  config.knowledgePointIds = knowledgePoints.value.map(kp => kp.id)
}

/** Sprint 14: 自适应开关切换 */
const onAdaptiveChange = async (val) => {
  if (val) {
    // 开启自适应时，清除手动难度
    config.difficulty = null
    // 加载当前难度等级
    await loadDifficultyLevel()
  }
}

/** 知识点 id → title 映射表（用于结果页薄弱知识点显示名称） */
const knowledgePointMap = computed(() => {
  const map = {}
  for (const kp of knowledgePoints.value) {
    map[kp.id] = kp.title
  }
  return map
})

/** 科目显示标签（加学段前缀，避免同名混淆） */
const stageLabels = { primary: '小学', middle: '初中', high: '高中' }
const getSubjectLabel = (subject) => {
  const prefix = stageLabels[subject.stage] || ''
  return prefix ? `${prefix}${subject.name}` : subject.name
}

/** 加载科目列表 */
const loadSubjects = async () => {
  try {
    const res = await getSubjects()
    subjects.value = Array.isArray(res) ? res : (res.data || [])
  } catch (error) {
    console.error('获取科目失败:', error)
  }
}

/** 科目变更 → 加载知识点 */
const onSubjectChange = async () => {
  config.knowledgePointIds = []
  knowledgePoints.value = []
  if (!config.subjectId) return
  try {
    const res = await getKnowledgePoints(config.subjectId)
    const list = Array.isArray(res) ? res : (res.data || [])
    knowledgePoints.value = list.slice(0, 200) // 最多展示200个，防止列表过长
    // Sprint 14: 获取自适应难度等级
    if (config.adaptive) {
      await loadDifficultyLevel()
    }
  } catch (error) {
    console.error('获取知识点失败:', error)
  }
}

/** Sprint 14: 加载用户当前难度等级 */
const loadDifficultyLevel = async () => {
  if (!config.subjectId) return
  try {
    const res = await getDifficultyLevel(config.subjectId)
    adaptiveInfo.value = {
      difficulty_level: res.difficulty_level || 3,
      consecutive_correct: res.consecutive_correct || 0,
      consecutive_wrong: res.consecutive_wrong || 0,
      is_new: res.is_new || false,
    }
  } catch (error) {
    console.error('获取难度等级失败:', error)
  }
}

const BASE_URL_PRACTICE = import.meta.env.VITE_API_BASE_URL || ''

/** 补全题目图片 URL */
function questionImgSrc(url) {
  if (!url) return ''
  if (url.startsWith('http')) return url
  if (url.startsWith('/uploads')) return url  // nginx 直接服务
  return BASE_URL_PRACTICE + url
}

/** 填空题：插入数学符号 */
const insertToFillBlank = ({ latex }) => {
  const q = currentQuestion.value
  if (!q) return
  userAnswers.value[q.id] = (userAnswers.value[q.id] || '') + latex
}

/** 多选题切换选项 */
const toggleMultiAnswer = (questionId, key) => {
  const current = userAnswers.value[questionId] || ''
  const keys = current ? current.split(',').filter(Boolean) : []
  const idx = keys.indexOf(key)
  if (idx >= 0) {
    keys.splice(idx, 1)
  } else {
    keys.push(key)
  }
  keys.sort()
  userAnswers.value[questionId] = keys.join(',')
}

/** 处理选项点击（讲解模式支持 + 即时反馈） */
const handleOptionClick = (questionId, value) => {
  userAnswers.value[questionId] = value
  if (thinkingMode.value) {
    showThinkingPanel.value = true
    thinkingSubmitted.value = false
    currentThinking.value = userThinkingMap.value[questionId] || ''
    currentJudged.value = null
  } else {
    // 普通模式：即时判题反馈
    const q = quizQuestions.value.find(qq => qq.id === questionId)
    if (q) {
      let isCorrect = false
      if (q.question_type === 'single_choice' || q.question_type === 'true_false') {
        isCorrect = value === q.options?.find(o => o.is_correct)?.option_key
      }
      if (isCorrect) {
        comboCount.value++
        showCorrectFloat.value = true
        clearTimeout(correctFloatTimer)
        correctFloatTimer = setTimeout(() => { showCorrectFloat.value = false }, 2000)
      } else {
        comboCount.value = 0
        shakeOptionId.value = questionId + '-' + value
        clearTimeout(shakeTimer)
        shakeTimer = setTimeout(() => { shakeOptionId.value = '' }, 500)
      }
    }
  }
}

/** 处理多选点击（讲解模式支持） */
const handleMultiToggle = (questionId, key) => {
  toggleMultiAnswer(questionId, key)
  if (thinkingMode.value) {
    showThinkingPanel.value = true
    thinkingSubmitted.value = false
    currentThinking.value = userThinkingMap.value[questionId] || ''
    currentJudged.value = null
  }
}

/** 判题函数（讲解模式用，前端即时判题） */
const judgeCurrentQuestion = () => {
  const q = currentQuestion.value
  if (!q) return
  const userAns = (userAnswers.value[q.id] || '').trim()

  let isCorrect = false
  let correctAnswerStr = ''

  if (q.question_type === 'single_choice' || q.question_type === 'true_false') {
    const correctOpt = q.options?.find(o => o.is_correct)
    if (correctOpt) {
      correctAnswerStr = correctOpt.option_key + '. ' + correctOpt.option_text
      isCorrect = userAns === correctOpt.option_key
    }
  } else if (q.question_type === 'multi_choice') {
    const correctKeys = q.options?.filter(o => o.is_correct).map(o => o.option_key).sort().join(',')
    isCorrect = userAns === correctKeys
    const correctOpts = q.options?.filter(o => o.is_correct)
    correctAnswerStr = correctOpts?.map(o => o.option_key + '. ' + o.option_text).join('；') || ''
  } else if (q.question_type === 'fill_blank' || q.question_type === 'calculation') {
    correctAnswerStr = q.fill_answer || ''
    isCorrect = userAns.toLowerCase() === correctAnswerStr.toLowerCase().trim()
  }

  currentJudged.value = {
    is_correct: isCorrect,
    correct_answer: correctAnswerStr,
    explanation: q.explanation || ''
  }

  // 即时反馈：连击+飘字+震动（讲解模式）
  if (isCorrect) {
    comboCount.value++
    showCorrectFloat.value = true
    clearTimeout(correctFloatTimer)
    correctFloatTimer = setTimeout(() => { showCorrectFloat.value = false }, 2000)
  } else {
    comboCount.value = 0
    shakeOptionId.value = currentQuestion.value.id + '-' + userAns
    clearTimeout(shakeTimer)
    shakeTimer = setTimeout(() => { shakeOptionId.value = '' }, 500)
  }
}

/** 提交思路（讲解模式） */
const handleSubmitThinking = () => {
  const thinking = currentThinking.value.trim()
  if (thinking.length < 10) {
    ElMessage.warning('请至少输入10个字的思路说明')
    return
  }
  const q = currentQuestion.value
  if (q) {
    userThinkingMap.value[q.id] = thinking
  }
  judgeCurrentQuestion()
  thinkingSubmitted.value = true
}

/** 讲解模式：看完解析后下一题 */
const handleThinkingNext = () => {
  showThinkingPanel.value = false
  thinkingSubmitted.value = false
  currentThinking.value = ''
  currentJudged.value = null
  if (currentIndex.value < quizQuestions.value.length - 1) {
    currentIndex.value++
  }
}

/** 开始练习 */
const handleStartQuiz = async () => {
  loading.value = true
  // Sprint 14: 清除上次提示
  difficultyAdjustMsg.value = ''
  showDifficultyHint.value = false
  try {
    const payload = {
      subject_id: config.subjectId,
      count: config.count,
      mode: config.mode,
    }
    if (config.questionType) payload.question_type = config.questionType
    if (config.difficulty && !config.adaptive) payload.difficulty = config.difficulty
    // 支持多知识点传数组（单个时也传数组形式，后端兼容）
    if (config.knowledgePointIds.length > 0) {
      payload.knowledge_point_ids = config.knowledgePointIds
    }
    // Sprint 14: 自适应难度
    if (config.adaptive) {
      payload.adaptive = true
    }

    const res = await startQuiz(payload)
    quizSessionId.value = res.quiz_session_id
    quizQuestions.value = res.questions || []
    if (quizQuestions.value.length === 0) {
      ElMessage.warning('没有符合条件的题目，请调整筛选条件')
      return
    }
    // 初始化答题状态
    currentIndex.value = 0
    userAnswers.value = {}
    questionStartTime.value = Date.now()
    startTimer()
    mode.value = 'quiz'
  } catch (error) {
    const msg = error.response?.data?.detail || error.message || '获取题目失败'
    ElMessage.error(msg)
  } finally {
    loading.value = false
  }
}

/** 开始计时 */
const startTimer = () => {
  stopTimer()
  elapsedSeconds.value = 0
  timerInterval = setInterval(() => {
    elapsedSeconds.value++
  }, 1000)
}

/** 停止计时 */
const stopTimer = () => {
  if (timerInterval) {
    clearInterval(timerInterval)
    timerInterval = null
  }
}

/** 上一题 */
const prevQuestion = () => {
  if (currentIndex.value > 0) currentIndex.value--
}

/** 下一题 */
const nextQuestion = () => {
  if (thinkingMode.value && userAnswers.value[currentQuestion.value?.id] && !thinkingSubmitted.value) {
    showThinkingPanel.value = true
    thinkingSubmitted.value = false
    currentThinking.value = userThinkingMap.value[currentQuestion.value?.id] || ''
    currentJudged.value = null
    ElMessage.warning('请先完成思路讲解')
    return
  }
  if (!userAnswers.value[currentQuestion.value?.id]) {
    ElMessage.warning('当前题未作答，建议先选择再继续')
  }
  if (currentIndex.value < quizQuestions.value.length - 1) currentIndex.value++
}

/** 下一题或提交 */
const handleNextOrSubmit = () => {
  if (thinkingMode.value && !thinkingSubmitted.value && userAnswers.value[currentQuestion.value?.id]) {
    showThinkingPanel.value = true
    thinkingSubmitted.value = false
    currentThinking.value = userThinkingMap.value[currentQuestion.value?.id] || ''
    currentJudged.value = null
    return
  }
  if (currentIndex.value < quizQuestions.value.length - 1) {
    nextQuestion()
  } else {
    handleSubmit()
  }
}

/** 提交全部答案 */
const handleSubmit = async () => {
  const unanswered = quizQuestions.value.filter(q => !userAnswers.value[q.id]).length
  if (unanswered > 0) {
    try {
      await ElMessageBox.confirm(
        `还有 ${unanswered} 道题未作答，未作答的将计为错误。确定提交吗？`,
        '提示',
        { confirmButtonText: '确定提交', cancelButtonText: '继续答题', type: 'warning' }
      )
    } catch {
      return // 用户取消
    }
  }

  submitting.value = true
  try {
    const answers = quizQuestions.value.map(q => ({
      question_id: q.id,
      user_answer: (userAnswers.value[q.id] || '').trim(),
      time_spent_seconds: Math.round(elapsedSeconds.value / quizQuestions.value.length),
      thinking: userThinkingMap.value[q.id] || null,
    }))

    const res = await submitQuiz({
      quiz_session_id: quizSessionId.value,
      answers,
      adaptive: config.adaptive,  // Sprint 14: 传递自适应标记
    })

    resultData.value = res
    stopTimer()

    // Sprint 14: 难度调整提示
    if (config.adaptive) {
      if (res.difficulty_adjusted && res.new_level) {
        difficultyAdjustMsg.value = `难度已调整为 ${res.new_level} 星（${difficultyLabels[res.new_level] || ''}）`
        // 更新本地缓存
        adaptiveInfo.value.difficulty_level = res.new_level
      }
      if (res.consecutive_wrong_hint) {
        showDifficultyHint.value = true
      }
    }

    // 保存到历史记录
    saveHistory(res)

    mode.value = 'result'
  } catch (error) {
    const msg = error.response?.data?.detail || error.message || '提交失败'
    ElMessage.error(msg)
  } finally {
    submitting.value = false
  }
}

/** 保存历史记录（后端已在 submitQuiz 中自动保存，这里不再需要 localStorage） */
const saveHistory = (result) => {
  // 后端自动记录答题历史，无需前端保存
}

/** 加载历史记录（已由 loadStatsHistory 替代） */
const loadHistory = () => {
  // 已废弃，改用 loadStatsData
}

/** 重置回 start */
const resetQuiz = () => {
  stopTimer()
  mode.value = 'start'
  quizQuestions.value = []
  userAnswers.value = {}
  currentIndex.value = 0
  resultData.value = { total: 0, correct_count: 0, accuracy: 0, results: [] }
  elapsedSeconds.value = 0
  // Sprint 14: 清除难度调整提示
  difficultyAdjustMsg.value = ''
  showDifficultyHint.value = false
}

/** 薄弱知识点跳转费曼学习 */
const goFeynmanFromResult = (item) => {
  const kpId = item.id
  const kpTitle = item.title || knowledgePointMap.value[kpId] || ''
  router.push({ path: '/student/feynman', query: { kpId, kpTitle } })
}

/** Sprint 14: 跳转薄弱知识点（连续答错提示用） */
const goToKnowledgeReview = () => {
  router.push({ path: '/student/wrong-questions' })
}

// ========== 生命周期 ==========
onMounted(async () => {
  await loadSubjects()

  // URL 参数 mode=stats 直接进入统计模式
  if (route.query.mode === 'stats') {
    mode.value = 'stats'
    loadStatsData()
    return
  }

  // 读取路由参数（从复习页跳转时传入的知识点和模式）
  const queryKpId = route.query.knowledge_point_id || route.query.kpId || route.query.kp_id
  if (queryKpId) {
    const kpId = parseInt(queryKpId)
    // 找到知识点所属的科目
    const allSubjects = await getSubjects()
    const subjectsList = Array.isArray(allSubjects) ? allSubjects : (allSubjects.data || [])
    for (const sub of subjectsList) {
      const kps = await getKnowledgePoints(sub.id)
      const kpList = Array.isArray(kps) ? kps : (kps.data || [])
      const found = kpList.find(kp => kp.id === kpId)
      if (found) {
        config.subjectId = sub.id
        knowledgePoints.value = kpList
        config.knowledgePointIds = [kpId]
        if (route.query.mode) {
          config.practiceMode = route.query.mode
        }
        ElMessage({ message: '已为你预设知识点，可直接开始练习', type: 'success', duration: 2500 })
        break
      }
    }
  }
})

onUnmounted(() => {
  stopTimer()
})
</script>

<style scoped>
.practice-page {
  padding: 24px;
  background: var(--bg-page);
  min-height: calc(100vh - 120px);
}

/* ========== Start 模式 ========== */
.start-mode {
  display: flex;
  justify-content: center;
  padding-top: 20px;
}

.start-container {
  display: flex;
  gap: 32px;
  align-items: stretch;
  max-width: 960px;
  width: 100%;
}

.filter-card {
  background: var(--bg-card);
  border-radius: 12px;
  padding: 28px;
  width: 320px;
  flex-shrink: 0;
  box-shadow: var(--shadow-card);
}

.filter-card h3 {
  margin: 0 0 24px 0;
  color: #2d5a27;
  font-size: 18px;
}

.filter-item {
  margin-bottom: 20px;
}

.filter-item label {
  display: block;
  margin-bottom: 8px;
  color: var(--text-secondary);
  font-size: 14px;
  font-weight: 500;
}

.hint-text {
  color: var(--text-hint);
  font-size: 12px;
  font-weight: normal;
}

.filter-label-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}

.filter-label-row label {
  margin-bottom: 0;
  color: var(--text-secondary);
  font-size: 14px;
  font-weight: 500;
}

.kp-quick-actions {
  display: flex;
  align-items: center;
  gap: 4px;
}

.kp-action-btn {
  font-size: 12px;
  color: #2d5a27;
  cursor: pointer;
  padding: 0 4px;
}

.kp-action-btn:hover {
  text-decoration: underline;
}

.kp-action-sep {
  font-size: 12px;
  color: var(--text-hint);
}

.kp-selected-tip {
  margin-top: 6px;
  font-size: 12px;
  color: #2d5a27;
  font-weight: 500;
}

.type-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.type-chips :deep(.el-check-tag) {
  border-radius: 16px;
  padding: 6px 14px;
  font-size: 13px;
}

.difficulty-stars {
  display: flex;
  align-items: center;
  gap: 4px;
}

.star-btn {
  font-size: 24px;
  color: #ddd;
  cursor: pointer;
  transition: color 0.2s, transform 0.15s;
}

.star-btn:hover {
  transform: scale(1.15);
}

.star-btn.active {
  color: #FFB800;
}

.difficulty-label {
  margin-left: 8px;
  font-size: 13px;
  color: #FFB800;
  font-weight: 500;
}

/* Sprint 14: 自适应难度 */
.adaptive-switch {
  display: flex;
  align-items: center;
  gap: 6px;
}

.adaptive-label {
  font-size: 13px;
  color: var(--text-secondary);
  font-weight: normal;
}

.adaptive-info {
  background: linear-gradient(135deg, rgba(45, 90, 39, 0.06), rgba(45, 90, 39, 0.02));
  border: 1px solid rgba(45, 90, 39, 0.15);
  border-radius: 10px;
  padding: 14px 16px;
}

html.dark .adaptive-info {
  background: rgba(45, 90, 39, 0.12);
  border-color: rgba(45, 90, 39, 0.25);
}

.adaptive-level-display {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 8px;
}

.adaptive-level-text {
  font-size: 13px;
  color: var(--text-secondary);
}

.adaptive-stars {
  display: flex;
  gap: 2px;
}

.adaptive-star {
  font-size: 18px;
}

.adaptive-level-name {
  font-size: 14px;
  color: #2d5a27;
  font-weight: 600;
}

.adaptive-stats {
  display: flex;
  gap: 12px;
  margin-bottom: 6px;
  flex-wrap: wrap;
}

.stat-correct {
  font-size: 12px;
  color: #67C23A;
}

.stat-wrong {
  font-size: 12px;
  color: #f56c6c;
}

.stat-new {
  font-size: 12px;
  color: var(--text-hint);
}

.adaptive-desc {
  font-size: 12px;
  color: var(--text-hint);
}

/* 难度调整提示 */
.difficulty-adjust-notice {
  margin-bottom: 20px;
}

.difficulty-hint-notice {
  margin-bottom: 20px;
}

.count-group {
  display: flex;
  flex-wrap: wrap;
}

.mode-group {
  display: flex;
  flex-wrap: wrap;
  margin-bottom: 4px;
}

.mode-hint {
  font-size: 12px;
  color: var(--text-hint);
  margin-top: 4px;
}

.welcome-card {
  background: var(--bg-card);
  border-radius: 12px;
  padding: 48px;
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  box-shadow: var(--shadow-card);
  text-align: center;
}

.welcome-icon {
  font-size: 72px;
  margin-bottom: 16px;
}

.welcome-card h2 {
  margin: 0 0 12px 0;
  color: #2d5a27;
  font-size: 28px;
}

.subtitle {
  color: var(--text-secondary);
  font-size: 16px;
  margin-bottom: 32px;
}

.tips {
  text-align: left;
  background: #f8fff8;
  border-radius: 8px;
  padding: 16px 24px;
  border: 1px solid #e0f0e0;
}

html.dark .tips {
  background: rgba(45, 90, 39, 0.1);
  border-color: var(--border-color);
}

.tip-item {
  margin: 8px 0;
  color: var(--text-secondary);
  font-size: 14px;
}

.start-btn {
  background: linear-gradient(135deg, #4CAF50 0%, #2d5a27 100%) !important;
  border: none !important;
  height: 48px !important;
  font-size: 16px !important;
}

/* ========== Quiz 模式 ========== */
.quiz-mode {
  max-width: 800px;
  margin: 0 auto;
}

.progress-header {
  background: var(--bg-card);
  border-radius: 12px;
  padding: 20px 28px;
  margin-bottom: 20px;
  box-shadow: var(--shadow-card);
}

.progress-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.progress-text {
  font-size: 15px;
  color: var(--text-primary);
}

.progress-text strong {
  color: #2d5a27;
  font-size: 18px;
}

.timer-text {
  font-size: 18px;
  font-weight: 600;
  color: var(--text-secondary);
  font-variant-numeric: tabular-nums;
}

.question-card {
  background: var(--bg-card);
  border-radius: 12px;
  padding: 32px;
  margin-bottom: 20px;
  box-shadow: var(--shadow-card);
}

.question-meta {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
}

.difficulty-inline {
  display: flex;
  gap: 1px;
}

.star-small {
  font-size: 14px;
  color: #ddd;
}

.star-small.filled {
  color: #FFB800;
}

.question-title {
  font-size: 18px;
  color: var(--text-primary);
  margin: 0 0 28px 0;
  line-height: 1.8;
  font-weight: 500;
  display: flex;
  gap: 4px;
}

.q-num {
  flex-shrink: 0;
}

/* 题目图片 */
.question-image-wrap {
  margin: 0 0 20px 0;
  text-align: center;
}

.question-image {
  max-width: 100%;
  max-height: 300px;
  border-radius: 8px;
  border: 1px solid var(--border-color, #e4e7ed);
}

.options-group {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.option-item {
  padding: 16px 20px;
  border-radius: 10px;
  border: 2px solid var(--border-color);
  cursor: pointer;
  transition: all 0.2s;
  display: flex;
  align-items: center;
  gap: 12px;
  background: var(--bg-card);
}

.option-item:hover {
  border-color: #4CAF50;
  background: var(--option-hover);
}

.option-item.selected {
  background: var(--tag-selected-bg);
  border-color: #2d5a27;
}

.option-item.multi .multi-key {
  font-size: 18px;
  color: var(--text-hint);
  transition: color 0.2s;
}

.option-item.multi.selected .multi-key {
  color: #2d5a27;
}

.option-key {
  font-weight: 700;
  color: #2d5a27;
  font-size: 16px;
  min-width: 20px;
}

.option-text {
  color: var(--text-primary);
  font-size: 15px;
  line-height: 1.5;
  flex: 1;
}

/* MarkdownKatex 在选项中的内联样式 */
.option-text :deep(.markdown-content) {
  display: inline;
}

.option-text :deep(.markdown-content p) {
  margin: 0;
  display: inline;
}

.multi-hint,
.fill-hint {
  font-size: 12px;
  color: var(--text-hint);
  margin-top: 8px;
}

/* 判断题按钮 */
.tf-group {
  display: flex;
  gap: 20px;
}

.tf-btn {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
  padding: 32px 20px;
  border-radius: 12px;
  border: 2px solid var(--border-color);
  cursor: pointer;
  transition: all 0.2s;
  background: var(--bg-card);
}

.tf-btn:hover {
  border-color: #4A90D9;
  background: var(--option-hover);
}

.tf-btn.selected {
  background: var(--tag-selected-bg);
  border-color: #2d5a27;
}

.tf-icon {
  font-size: 40px;
}

.tf-label {
  font-size: 16px;
  font-weight: 500;
  color: var(--text-primary);
}

/* 填空题 */
.fill-blank-group :deep(.el-input__wrapper) {
  padding: 12px 16px;
  font-size: 16px;
  border-radius: 10px;
}

/* 导航栏 */
.quiz-nav {
  display: flex;
  justify-content: center;
  gap: 12px;
}

/* 答题卡 */
.answer-sheet-grid {
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  gap: 10px;
  margin-bottom: 16px;
}

.sheet-cell {
  width: 100%;
  aspect-ratio: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 8px;
  border: 2px solid var(--border-color);
  font-size: 14px;
  font-weight: 500;
  cursor: pointer;
  color: var(--text-secondary);
  transition: all 0.2s;
}

.sheet-cell.answered {
  background: var(--tag-selected-bg);
  border-color: #2d5a27;
  color: #2d5a27;
}

.sheet-cell.current {
  border-color: #4A90D9;
  background: rgba(74, 144, 217, 0.1);
  color: #4A90D9;
}

.sheet-cell:hover {
  border-color: #4CAF50;
}

.sheet-legend {
  display: flex;
  gap: 16px;
  margin-bottom: 8px;
}

.legend-item {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  color: var(--text-secondary);
}

.dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  display: inline-block;
}

.answered-dot { background: #2d5a27; }
.current-dot { background: #4A90D9; }
.unanswered-dot { background: #ddd; }

.sheet-info {
  font-size: 14px;
  color: var(--text-hint);
  text-align: center;
}

/* ========== Result 模式 ========== */
.result-mode {
  max-width: 800px;
  margin: 0 auto;
}

.result-card {
  background: var(--bg-card);
  border-radius: 12px;
  padding: 40px;
  box-shadow: var(--shadow-card);
}

.score-section {
  display: flex;
  align-items: center;
  gap: 48px;
  margin-bottom: 36px;
  justify-content: center;
}

.score-circle-wrap {
  flex-shrink: 0;
}

.score-inner {
  text-align: center;
}

.score-num {
  font-size: 42px;
  font-weight: bold;
  color: var(--text-primary);
}

.score-sep {
  font-size: 28px;
  color: var(--text-hint);
  margin: 0 4px;
}

.score-total-num {
  font-size: 22px;
  color: var(--text-hint);
}

.score-info {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.accuracy-text {
  font-size: 18px;
  color: var(--text-secondary);
}

.accuracy-text strong {
  font-size: 32px;
  color: #2d5a27;
}

.time-text {
  font-size: 16px;
  color: var(--text-secondary);
}

.score-comment {
  font-size: 20px;
  color: var(--text-secondary);
}

/* 薄弱知识点 */
.weak-section {
  margin-bottom: 36px;
}

.weak-section h3 {
  font-size: 18px;
  color: var(--text-primary);
  margin: 0 0 16px 0;
  padding-bottom: 12px;
  border-bottom: 2px solid #f0f0f0;
}

.weak-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.weak-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 16px;
  border-radius: 8px;
  background: rgba(245, 108, 108, 0.05);
  border: 1px solid rgba(245, 108, 108, 0.15);
}

.weak-rank {
  width: 24px;
  height: 24px;
  border-radius: 50%;
  background: #f56c6c;
  color: white;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: 700;
  flex-shrink: 0;
}

.weak-rank.rank-1 { background: #f56c6c; }
.weak-rank.rank-2 { background: #fa8c16; }
.weak-rank.rank-3 { background: #faad14; }
.weak-rank.rank-4 { background: #a0a0a0; }
.weak-rank.rank-5 { background: #bdbdbd; }

.weak-name {
  flex: 1;
  color: var(--text-primary);
  font-size: 14px;
}

.weak-right {
  display: flex;
  align-items: center;
  flex-shrink: 0;
}

/* 错题回顾 */
.wrong-questions h3 {
  color: var(--text-primary);
  font-size: 18px;
  margin-bottom: 20px;
  padding-bottom: 12px;
  border-bottom: 2px solid #f0f0f0;
}

.wrong-item {
  background: var(--bg-page);
  border-radius: 8px;
  padding: 20px;
  margin-bottom: 16px;
  border-left: 4px solid #f56c6c;
}

.wrong-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
}

.wrong-badge {
  background: #f56c6c;
  color: white;
  padding: 3px 10px;
  border-radius: 4px;
  font-size: 12px;
  font-weight: 600;
}

.wrong-question-text {
  font-size: 15px;
  color: var(--text-primary);
  margin: 0 0 12px 0;
  line-height: 1.7;
}

.wrong-question-text :deep(.markdown-content),
.explanation :deep(.markdown-content) {
  display: inline;
}

.wrong-question-text :deep(.markdown-content p),
.explanation :deep(.markdown-content p) {
  margin: 0;
  display: inline;
}

.answer-row {
  display: flex;
  flex-wrap: wrap;
  gap: 20px;
  margin-bottom: 10px;
  font-size: 14px;
}

.your-answer { color: #f56c6c; font-weight: 500; }
.correct-answer { color: #67C23A; font-weight: 600; }

.explanation {
  color: var(--text-secondary);
  font-size: 13px;
  margin: 0;
  padding-top: 10px;
  border-top: 1px dashed var(--border-color);
  line-height: 1.7;
}

.result-actions {
  display: flex;
  justify-content: center;
  gap: 16px;
  margin-top: 32px;
}

.restart-btn {
  background: linear-gradient(135deg, #4CAF50 0%, #2d5a27 100%) !important;
  border: none !important;
  padding: 12px 48px !important;
  font-size: 16px !important;
}

/* ========== History 模式 ========== */
.history-mode {
  max-width: 800px;
  margin: 0 auto;
}

.history-card {
  background: var(--bg-card);
  border-radius: 12px;
  padding: 32px;
  box-shadow: var(--shadow-card);
}

.history-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 24px;
}

.history-header h2 {
  margin: 0;
  color: var(--text-primary);
  font-size: 20px;
}

.history-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.history-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 20px;
  border-radius: 8px;
  border: 1px solid var(--border-color);
  transition: background 0.2s;
}

.history-item:hover {
  background: var(--option-hover);
}

.history-info {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.history-date {
  font-size: 15px;
  font-weight: 500;
  color: var(--text-primary);
}

.history-meta {
  font-size: 13px;
  color: var(--text-hint);
}

/* ========== Stats 模式 ========== */
.stats-mode {
  max-width: 900px;
  margin: 0 auto;
}

.filter-bar {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 20px;
  padding: 16px 20px;
  background: var(--bg-card);
  border-radius: 12px;
  box-shadow: var(--shadow-card);
}

.stats-cards {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
  margin-bottom: 28px;
}

.stat-card {
  background: var(--bg-card);
  border-radius: 12px;
  padding: 20px;
  display: flex;
  align-items: center;
  gap: 16px;
  box-shadow: var(--shadow-card);
  transition: transform 0.2s;
}

.stat-card:hover {
  transform: translateY(-2px);
}

.stat-icon {
  width: 52px;
  height: 52px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.stat-info {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.stat-value {
  font-size: 28px;
  font-weight: 700;
  color: var(--text-primary);
  line-height: 1;
}

.stat-label {
  font-size: 13px;
  color: var(--text-hint);
}

.empty-state {
  padding: 60px 0;
}

.stats-section {
  margin-bottom: 28px;
}

.stats-section-title {
  font-size: 18px;
  color: var(--text-primary);
  margin: 0 0 16px 0;
  padding-bottom: 12px;
  border-bottom: 2px solid var(--border-color);
}

.weak-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.weak-item {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 14px 18px;
  background: var(--bg-card);
  border-radius: 10px;
  box-shadow: var(--shadow-card);
  cursor: pointer;
  transition: background 0.2s, transform 0.15s;
}

.weak-item:hover {
  background: var(--option-hover);
  transform: translateX(4px);
}

.weak-rank {
  width: 26px;
  height: 26px;
  border-radius: 50%;
  background: linear-gradient(135deg, #f56c6c, #ff7875);
  color: white;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: 700;
  flex-shrink: 0;
}

.weak-info {
  flex: 1;
  min-width: 0;
}

.weak-name {
  font-size: 15px;
  font-weight: 500;
  color: var(--text-primary);
  margin-bottom: 4px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.weak-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  color: var(--text-hint);
}

.weak-accuracy {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.accuracy-num {
  font-size: 14px;
  font-weight: 600;
  min-width: 40px;
  text-align: right;
}

.stats-history-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.stats-history-item {
  background: var(--bg-card);
  border-radius: 10px;
  box-shadow: var(--shadow-card);
  overflow: hidden;
}

.stats-history-main {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 20px;
  cursor: pointer;
  transition: background 0.2s;
}

.stats-history-main:hover {
  background: var(--option-hover);
}

.stats-history-left {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.stats-history-date {
  font-size: 15px;
  font-weight: 500;
  color: var(--text-primary);
}

.stats-history-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  color: var(--text-hint);
}

.stats-history-right {
  display: flex;
  align-items: center;
  gap: 12px;
}

.stats-history-accuracy {
  font-size: 22px;
  font-weight: 700;
}

.stats-expand-icon {
  color: var(--text-hint);
  transition: transform 0.3s;
  font-size: 16px;
}

.stats-expand-icon.expanded {
  transform: rotate(180deg);
}

.stats-history-detail {
  padding: 0 20px 16px;
  border-top: 1px solid var(--border-color);
  animation: slideDown 0.3s ease;
}

@keyframes slideDown {
  from { opacity: 0; max-height: 0; }
  to { opacity: 1; max-height: 500px; }
}

.stats-detail-item {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 10px 0;
  border-bottom: 1px dashed var(--border-color);
  font-size: 13px;
  line-height: 1.6;
}

.stats-detail-item:last-child {
  border-bottom: none;
}

.stats-detail-icon {
  flex-shrink: 0;
  margin-top: 2px;
}

.stats-detail-text {
  color: var(--text-secondary);
  flex: 1;
}

.stats-detail-answer {
  color: #f56c6c;
  font-size: 12px;
  white-space: nowrap;
}

.pagination-wrap {
  display: flex;
  justify-content: center;
  margin-top: 16px;
}

/* ========== 讲解模式 ========== */
.thinking-panel {
  background: var(--bg-card);
  border-radius: 12px;
  padding: 24px 28px;
  margin-bottom: 20px;
  box-shadow: var(--shadow-card);
  border: 2px solid #4A90D9;
}

.thinking-input .thinking-title {
  margin: 0 0 8px 0;
  font-size: 18px;
  color: #4A90D9;
}

.thinking-input .thinking-hint {
  margin: 0 0 16px 0;
  font-size: 13px;
  color: var(--text-hint);
}

.thinking-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 12px;
}

.thinking-char-count {
  font-size: 13px;
  color: var(--text-hint);
}

.thinking-char-count.enough {
  color: #67C23A;
  font-weight: 600;
}

/* 判题结果 */
.thinking-result {
  text-align: left;
}

.judge-badge {
  display: inline-block;
  padding: 6px 16px;
  border-radius: 20px;
  font-size: 16px;
  font-weight: 600;
  margin-bottom: 16px;
}

.judge-badge.correct {
  background: rgba(103, 194, 58, 0.1);
  color: #67C23A;
}

.judge-badge.wrong {
  background: rgba(245, 108, 108, 0.1);
  color: #f56c6c;
}

.correct-answer-show {
  padding: 12px 16px;
  background: rgba(103, 194, 58, 0.08);
  border-radius: 8px;
  margin-bottom: 12px;
  font-size: 14px;
  color: var(--text-primary);
}

.explanation-show {
  padding: 12px 16px;
  background: rgba(74, 144, 217, 0.08);
  border-radius: 8px;
  margin-bottom: 12px;
  font-size: 14px;
  color: var(--text-primary);
  line-height: 1.7;
}

.my-thinking-show {
  padding: 12px 16px;
  background: rgba(255, 184, 0, 0.08);
  border-radius: 8px;
  margin-bottom: 16px;
  font-size: 14px;
  color: var(--text-primary);
  line-height: 1.7;
}

.thinking-next-btn {
  width: 100%;
  height: 44px !important;
  font-size: 15px !important;
}

/* 过渡动画 */
.slide-up-enter-active,
.slide-up-leave-active {
  transition: all 0.3s ease;
}

.slide-up-enter-from,
.slide-up-leave-to {
  opacity: 0;
  transform: translateY(20px);
}

/* 结果页思路回顾 */
.thinking-review {
  color: #FFB800;
  font-style: italic;
}

/* ========== 响应式 ========== */
@media (max-width: 768px) {
  .practice-page {
    padding: 12px;
  }

  .start-mode {
    padding-top: 0;
  }

  .start-container {
    flex-direction: column;
    gap: 20px;
  }

  .filter-card {
    width: 100%;
  }

  .welcome-card {
    padding: 32px 20px;
  }

  .question-card {
    padding: 20px 16px;
  }

  .question-title {
    font-size: 16px;
  }

  .tf-group {
    flex-direction: column;
    gap: 12px;
  }

  .tf-btn {
    padding: 20px;
  }

  .score-section {
    flex-direction: column;
    gap: 24px;
  }

  .result-card {
    padding: 24px 16px;
  }

  .answer-row {
    flex-direction: column;
    gap: 8px;
  }

  .result-actions {
    flex-direction: column;
  }

  .result-actions .el-button {
    width: 100%;
  }

  .quiz-nav {
    flex-wrap: wrap;
  }

  .answer-sheet-grid {
    grid-template-columns: repeat(4, 1fr);
  }
}

/* ===== 480px 移动端断点 ===== */
@media (max-width: 480px) {
  .practice-page { padding: 8px; }

  /* 筛选卡片 */
  .filter-card { padding: 16px; }
  .filter-card h3 { font-size: 16px; margin-bottom: 16px; }
  .filter-item { margin-bottom: 14px; }
  .type-chips { gap: 6px; }
  .type-chips :deep(.el-check-tag) { padding: 5px 10px; font-size: 12px; }
  .count-group :deep(.el-radio-button__inner),
  .mode-group :deep(.el-radio-button__inner) {
    padding: 6px 10px !important;
    font-size: 12px;
  }
  .welcome-card { padding: 20px 16px; }
  .welcome-icon { font-size: 48px; }
  .welcome-card h2 { font-size: 20px; }
  .tip-item { font-size: 13px; }
  .start-btn { height: 44px !important; font-size: 15px !important; }

  /* 答题区域 */
  .progress-header { padding: 14px 16px; margin-bottom: 12px; }
  .progress-text { font-size: 13px; }
  .progress-text strong { font-size: 15px; }
  .timer-text { font-size: 15px; }
  .combo-badge { font-size: 11px; padding: 2px 6px; }

  .question-card { padding: 16px 12px; margin-bottom: 12px; }
  .question-title { font-size: 15px; margin: 0 0 20px 0; }
  .q-num { font-size: 14px; flex-shrink: 0; }

  /* 选项按钮全宽 + 触摸目标 44px */
  .option-item {
    padding: 14px 16px;
    min-height: 44px;
    border-radius: 8px;
  }
  .option-key { font-size: 15px; min-width: 18px; }
  .option-text { font-size: 14px; }

  /* 判断题按钮 */
  .tf-btn {
    padding: 20px 12px;
    min-height: 44px;
  }
  .tf-icon { font-size: 32px; }
  .tf-label { font-size: 14px; }

  /* 填空题 */
  .fill-blank-group :deep(.el-input__wrapper) { padding: 10px 12px; font-size: 15px; }

  /* 底部导航按钮 */
  .quiz-nav {
    position: sticky;
    bottom: 0;
    background: var(--bg-card);
    padding: 12px 8px;
    margin: 0 -8px;
    box-shadow: 0 -2px 12px rgba(0,0,0,0.08);
    gap: 8px;
    justify-content: center;
    padding-bottom: max(12px, env(safe-area-inset-bottom));
  }
  .quiz-nav :deep(.el-button) { min-height: 44px; font-size: 13px; padding: 0 12px; }

  /* 答题卡 */
  .answer-sheet-grid { grid-template-columns: repeat(4, 1fr); gap: 8px; }
  .sheet-cell { min-height: 44px; font-size: 13px; }

  /* 结果页 */
  .result-card { padding: 20px 12px; }
  .score-section { gap: 20px; }
  .score-num { font-size: 32px; }
  .score-sep { font-size: 22px; }
  .score-total-num { font-size: 18px; }
  .accuracy-text { font-size: 15px; }
  .accuracy-text strong { font-size: 24px; }
  .score-comment { font-size: 16px; }
  .weak-item { padding: 10px 12px; flex-wrap: wrap; }
  .weak-right { width: 100%; justify-content: flex-start; padding-left: 36px; }
  .wrong-item { padding: 14px 12px; }
  .result-actions { flex-direction: column; margin-top: 20px; gap: 10px; }
  .result-actions :deep(.el-button) { width: 100%; min-height: 44px; }
  .restart-btn { padding: 10px 0 !important; }

  /* 讲解模式 */
  .thinking-panel { padding: 16px 12px; }
  .thinking-input .thinking-title { font-size: 15px; }
  .thinking-next-btn { min-height: 44px !important; }

  /* 历史记录 */
  .history-card { padding: 16px 12px; }
  .history-header h2 { font-size: 17px; }
  .history-item { padding: 12px; }

  /* 无横向滚动 */
  .practice-page { overflow-x: hidden; }
  .question-card { overflow-x: hidden; }
}

/* 减少动画偏好 */
@media (prefers-reduced-motion: reduce) {
  .slide-up-enter-active,
  .slide-up-leave-active { transition: none; }
  .tf-btn, .option-item, .score-btn { transition: none; }
}
</style>
