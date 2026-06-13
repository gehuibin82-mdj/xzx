<template>
  <div class="lr-player">
    <!-- 启动页：选择视频 + 字幕配置 -->
    <div class="setup-screen" v-if="!videoLoaded">
      <!-- 文件信息卡片 -->
      <div class="file-card" v-if="videoFile">
        <div class="file-icon">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" width="24" height="24"><rect x="2" y="3" width="20" height="14" rx="2" ry="2"/><line x1="8" y1="21" x2="16" y2="21"/><line x1="12" y1="17" x2="12" y2="21"/></svg>
        </div>
        <div class="file-info">
          <div class="file-name">{{ videoFile.name }}</div>
          <div class="file-meta">{{ videoFile.type?.split('/')[1]?.toUpperCase() || 'MP4' }} · {{ formatFileSize(videoFile.size) }}</div>
        </div>
        <button class="file-remove" @click="videoFile = null">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="16" height="16"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
        </button>
      </div>

      <!-- 选择视频按钮（无文件时显示） -->
      <div class="pick-video-row" v-if="!videoFile">
        <button class="pick-video-btn" @click="pickVideo">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" width="20" height="20"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>
          <span>选择视频文件</span>
        </button>
      </div>

      <!-- 字幕配置 -->
      <div class="setup-config">

        <!-- 字幕选项 -->
        <div class="subtitle-options">
          <div class="opt-title">字幕 <span class="opt-required">*</span></div>
          <div class="opt-desc">请选择字幕选项以继续</div>

          <label class="opt-item" :class="{ active: subtitleOption === 'embedded' }">
            <input type="radio" v-model="subtitleOption" value="embedded">
            <span class="opt-radio"></span>
            <span class="opt-icon">☰</span>
            <span class="opt-label">使用内嵌字幕轨道</span>
            <span class="opt-status">（无可用字幕）</span>
          </label>

          <label class="opt-item" :class="{ active: subtitleOption === 'file' }" @click="pickSubtitle">
            <input type="radio" v-model="subtitleOption" value="file">
            <span class="opt-radio"></span>
            <span class="opt-icon">📄</span>
            <span class="opt-label">字幕文件</span>
          </label>
          <input type="file" ref="subtitleInput" accept=".srt,.vtt,.txt" @change="onSubtitlePicked" style="display:none">

          <label class="opt-item" :class="{ active: subtitleOption === 'asr' }">
            <input type="radio" v-model="subtitleOption" value="asr">
            <span class="opt-radio"></span>
            <span class="opt-icon">🎙️</span>
            <span class="opt-label">从音频生成（语音识别）</span>
          </label>

          <label class="opt-item" :class="{ active: subtitleOption === 'opensubtitles' }">
            <input type="radio" v-model="subtitleOption" value="opensubtitles">
            <span class="opt-radio"></span>
            <span class="opt-icon">☁️</span>
            <span class="opt-label">OpenSubtitles</span>
          </label>
        </div>

        <!-- 状态栏 -->
        <div class="setup-status">
          <div class="status-label">SYSTEM STATUS</div>
          <div class="status-time">{{ statusTime }}</div>
          <div class="status-msg">{{ setupStatus }}</div>
        </div>

        <!-- 播放按钮 -->
        <button class="play-btn" :disabled="!canPlay" @click="handlePlay">
          <svg viewBox="0 0 24 24" fill="currentColor" width="16" height="16"><polygon points="6,3 20,12 6,21"/></svg>
          <span>{{ playButtonText }}</span>
        </button>
        <button class="play-btn clear-cache-play-btn" v-if="segments.length > 0 || localStorageSubtitlesExist()" @click="clearAllSubtitleCache" title="清除所有字幕缓存">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="14" height="14"><polyline points="3,6 5,6 21,6"/><path d="M19 6v14a2 2 0 01-2 2H7a2 2 0 01-2-2V6m3 0V4a2 2 0 012-2h4a2 2 0 012 2v2"/></svg>
          <span>清除缓存</span>
        </button>
        <button class="play-btn re-recognize-play-btn" v-if="segments.length > 0 && !isAsrProcessing && !isTranslating" @click="handleReRecognizePlay" title="清除ASR缓存，重新识别语音并播放">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="16" height="16"><path d="M17 1l4 4-4 4"/><path d="M3 11V9a4 4 0 0 1 4-4h14"/><path d="M7 23l-4-4 4-4"/><path d="M21 13v2a4 4 0 0 1-4 4H3"/></svg>
          <span>重新识别</span>
        </button>
        <div class="processing-bar" v-if="isProcessing">
          <div class="pb-header">
            <span class="pb-step">{{ processingStepText }}</span>
            <span class="pb-percent">{{ processingProgress }}%</span>
          </div>
          <div class="pb-track">
            <div class="pb-fill" :style="{ width: processingProgress + '%' }"></div>
          </div>
        </div>
      </div>

      <input type="file" ref="videoInput" accept="video/*" @change="onVideoPicked" style="display:none">
    </div>

    <div class="player-card" v-else>
      <!-- 顶部栏 -->
      <div class="player-header">
        <div class="ph-left">
          <button class="ph-back" @click="resetPlayer">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="18" height="18"><polyline points="15,18 9,12 15,6"/></svg>
          </button>
          <button class="ph-tool" :class="{ active: subtitleLang === 'en' }" @click="subtitleLang = 'en'" v-if="segments.length > 0">英文</button>
          <button class="ph-tool" :class="{ active: subtitleLang === 'cn' }" @click="subtitleLang = 'cn'" v-if="segments.length > 0">中文</button>
          <button class="ph-tool" :class="{ active: subtitleLang === 'both' }" @click="subtitleLang = 'both'" v-if="segments.length > 0">双语</button>
          <button class="ph-tool" :class="{ active: sentenceMode }" @click="sentenceMode = true" v-if="segments.length > 0">逐句</button>
          <button class="ph-tool" :class="{ active: !sentenceMode }" @click="sentenceMode = false" v-if="segments.length > 0">连续</button>
          <button class="ph-tool" :class="{ active: practiceEnabled && practiceMode === 'repeat' }" @click="togglePractice('repeat')" v-if="segments.length > 0 && sentenceMode">🎤跟读</button>
          <button class="ph-tool" :class="{ active: practiceEnabled && practiceMode === 'dictation' }" @click="togglePractice('dictation')" v-if="segments.length > 0 && sentenceMode">✍️听写</button>
          <button class="ph-tool retranslate-btn" @click="translateSubtitles(true)" v-if="segments.length > 0 && !isTranslating" title="清除缓存并重新翻译">重新翻译</button>
          <button class="ph-tool retranscribe-btn" @click="reRecognize()" v-if="segments.length > 0 && !isAsrProcessing" title="清除ASR缓存并重新识别语音">重新识别</button>
          <button class="ph-tool retranscribe-btn" disabled v-if="isAsrProcessing">识别中...</button>
          <button class="ph-tool retranslate-btn" disabled v-if="isTranslating">翻译中...</button>
          <button class="ph-tool" :class="{ active: miniPlayer }" @click="miniPlayer = !miniPlayer" title="迷你播放器">📺</button>
          <button class="ph-tool" @click="exportSRT" v-if="segments.length > 0">导出SRT</button>
          <!-- 音视频同步偏移控件 -->
          <span class="sync-offset-group" v-if="segments.length > 0">
            <button class="ph-tool sync-offset-btn" @click="adjustSync(-100)" title="字幕提前100ms">◀◀</button>
            <button class="ph-tool sync-offset-btn" @click="adjustSync(-50)" title="字幕提前50ms">◀</button>
            <span class="sync-offset-val" :class="{ active: syncOffset !== 0 }" :title="'当前同步偏移：' + (syncOffset >= 0 ? '+' : '') + syncOffset + 'ms（正数=字幕延后）'">{{ syncOffset >= 0 ? '+' : '' }}{{ syncOffset }}ms</span>
            <button class="ph-tool sync-offset-btn" @click="adjustSync(50)" title="字幕延后50ms">▶</button>
            <button class="ph-tool sync-offset-btn" @click="adjustSync(100)" title="字幕延后100ms">▶▶</button>
            <button class="ph-tool sync-offset-reset" @click="syncOffset = 0; saveSyncOffset(); handleSyncOffsetChange(0)" v-if="syncOffset !== 0" title="重置偏移">↺</button>
          </span>
          <button class="ph-tool" @click="resetPlayer">重新选择</button>
        </div>
        <button class="ph-search">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="16" height="16"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
        </button>
        <button class="ph-tool mobile-toggle" @click="mobileShowRight = !mobileShowRight" v-if="segments.length > 0">{{ mobileShowRight ? '字幕' : '字幕' }}</button>
      </div>

      <div class="player-progress-bar" v-if="isProcessing">
        <div class="ppb-info">
          <span class="ppb-step">{{ processingStepText }}</span>
          <span class="ppb-percent">{{ processingProgress }}%</span>
        </div>
        <div class="ppb-track">
          <div class="ppb-fill" :style="{ width: processingProgress + '%' }"></div>
        </div>
      </div>

      <!-- 主体：左视频 + 右内容 -->
      <div class="player-body">
        <!-- 左侧：视频 + 当前字幕 + 控制 -->
        <div class="left-section" :class="{ 'mini-player': miniPlayer }">
          <div class="video-box" :class="{ 'mini-player': miniPlayer }">
            <VideoCore ref="videoCoreRef" @tick="handleTick" @time-update="handleTimeUpdate" @play-state="isPlaying = $event" @loaded-metadata="onVideoLoaded" @error="onVideoError" @video-click="onVideoClick" @ended="onEnded" @rate-change="onVideoRateChange" />
          </div>
          <div class="video-controls">
            <!-- 波形可视化进度条 -->
            <WaveformBar
              v-if="videoCoreRef?.videoRef?.src && duration > 0"
              :video-src="videoCoreRef?.videoRef?.src"
              :duration="duration"
              :current-time="currentTime"
              :segments="segments"
              :sync-offset="syncOffset"
              @seek="onWaveformSeek"
              @ab-select="onAbSelect"
              @ab-clear="onAbClear"
            />
            <div class="vc-progress-row">
              <span class="vc-time">{{ fmtTime(currentTime) }} / {{ fmtTime(duration) }}</span>
              <div class="vc-progress" @click="onProgressClick" ref="progressRef">
                <div class="vc-progress-fill" :style="{ width: progressPercent + '%' }"></div>
              </div>
              <select class="vc-rate" :value="playbackSpeed" @change="onRateChange">
                <option v-for="r in [0.5, 0.75, 1, 1.25, 1.5, 2]" :key="r" :value="r">{{ r }}x</option>
              </select>
            </div>
            <!-- 字幕+练习一体化面板 -->
            <div class="stage-panel" v-if="segments.length > 0">
              <div class="sp-main">
                <div class="sp-subtitle" :class="{ blurred: showPanel && practiceEnabled && practiceMode === 'dictation' }">
                  <div class="sp-subtitle-row1">
                    <button class="sp-mode-tag" v-if="showPanel && sentenceMode && practiceEnabled" @click="repeatResult && !isEvaluating && practiceMode === 'repeat' ? onRepeatRetry() : null" :title="repeatResult && !isEvaluating && practiceMode === 'repeat' ? '重新跟读' : ''">{{ practiceMode === 'repeat' ? '🎤' : '✍️' }}</button>
                    <div class="sp-controls">
                      <button class="sp-ctrl" @click="onPlayClick" :title="isPlaying ? '暂停' : '播放'">
                        <svg v-if="!isPlaying" viewBox="0 0 24 24" fill="currentColor" width="18" height="18"><polygon points="6,3 20,12 6,21"/></svg>
                        <svg v-else viewBox="0 0 24 24" fill="currentColor" width="18" height="18"><rect x="5" y="3" width="4" height="18"/><rect x="15" y="3" width="4" height="18"/></svg>
                      </button>
                      <button class="sp-ctrl" @click="prevSentence" title="上一句"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="16" height="16"><polyline points="15,18 9,12 15,6"/><line x1="6" y1="6" x2="6" y2="18"/></svg></button>
                      <button class="sp-ctrl" @click="nextSentence" title="下一句"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="16" height="16"><polyline points="9,18 15,12 9,6"/><line x1="18" y1="6" x2="18" y2="18"/></svg></button>
                      <button class="sp-ctrl" @click="repeatSegment" title="重复"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="16" height="16"><path d="M17 1l4 4-4 4"/><path d="M3 11V9a4 4 0 0 1 4-4h14"/><path d="M7 23l-4-4 4-4"/><path d="M21 13v2a4 4 0 0 1-4 4H3"/></svg></button>
                    </div>
                    <div class="sp-en" v-if="subtitleLang !== 'cn'" v-html="currentSubEnHtml"></div>
                  </div>
                  <div class="sp-row2">
                    <div class="sp-zh" v-if="subtitleLang !== 'en' && currentSubZh">{{ currentSubZh }}</div>
                  </div>
                </div>

                <RepeatReadPanel
                  :show-panel="showPanel && sentenceMode && practiceEnabled"
                  :mode="practiceMode"
                  :is-recording="isRecording"
                  :is-evaluating="isEvaluating"
                  :repeat-result="repeatResult"
                  :best-result="bestResult"
                  :recording-duration="recordingDuration"
                  :original-text="currentOriginalText"
                  :zh-original="currentZhText"
                  :history="getRepeatHistory(currentOriginalText)"
                  @update:mode="practiceMode = $event"
                  @start-recording="startRecording"
                  @stop-recording="onRepeatStopRecording"
                  @skip="onRepeatSkip"
                  @retry="onRepeatRetry"
                  @next="onRepeatNext"
                  @replay="onPracticeReplay"
                />
              </div>

              <!-- 词典面板 -->
              <div class="dict-panel" :class="{ show: wordPopupVisible }">
                <div class="dp-hd">
                  <div class="dp-hd-left">
                    <span class="dp-word">{{ currentWord }}</span>
                    <span class="dp-pos-badge" v-if="wordPos">{{ wordPos }}</span>
                    <span class="dp-oxford-badge" v-if="wordOxford">OXFORD 3000</span>
                  </div>
                  <button class="dp-close" @click="closeWordPopup">&times;</button>
                </div>

                <div class="dp-tabs">
                  <button class="dp-tab" :class="{ active: dictTab === 'meaning' }" @click="dictTab = 'meaning'">释义</button>
                  <button class="dp-tab" :class="{ active: dictTab === 'examples' }" @click="dictTab = 'examples'">例句</button>
                  <button class="dp-tab" :class="{ active: dictTab === 'grammar' }" @click="dictTab = 'grammar'">语法</button>
                </div>

                <div class="dp-body">
                  <div class="dp-loading" v-if="wordLoading"><span class="dp-spin"></span>查询中...</div>
                  <div class="dp-err" v-else-if="wordNotFound">未找到释义</div>
                  <template v-else-if="dictTab === 'meaning'">
                    <div class="dp-ph-row" v-if="phonetic || wordFrq > 0 || wordCollins > 0">
                      <span class="dp-ph" v-if="phonetic">{{ phonetic }}</span>
                      <button class="dp-audio" @click="playWordAudio" title="发音">🔊</button>
                      <span class="dp-collins" v-if="wordCollins > 0" :title="'柯林斯 ' + wordCollins + ' 星'">
                        <span v-for="s in wordCollins" :key="s" class="dp-star">★</span>
                      </span>
                      <span class="dp-frq" v-if="wordFrq > 0" :title="'COCA词频排名: ' + wordFrq">📊 {{ wordFrq }}</span>
                    </div>
                    <div class="dp-tags" v-if="wordTag">
                      <span class="dp-tag" v-for="(t, ti) in wordTag.split(' ').filter(x=>x)" :key="ti">{{ t }}</span>
                    </div>
                    <div class="dp-section">
                      <div class="dp-bilingual">
                        <template v-for="(cnLine, li) in (meaningCn || '').split('\\n').filter(l=>l.trim())" :key="'cn'+li">
                          <div class="dp-bi-row">
                            <div class="dp-bi-cn">{{ cnLine }}</div>
                            <div class="dp-bi-en" v-if="meaningEn && meaningEn.split('\\n').filter(l=>l.trim())[li]" v-html="colorizeDefinition(meaningEn.split('\\n').filter(l=>l.trim())[li])"></div>
                          </div>
                        </template>
                        <template v-if="meaningEn && !meaningCn">
                          <div class="dp-bi-row" v-for="(enLine, li) in meaningEn.split('\\n').filter(l=>l.trim())" :key="'en'+li">
                            <div class="dp-bi-en" v-html="colorizeDefinition(enLine)"></div>
                          </div>
                        </template>
                      </div>
                    </div>
                    <div class="dp-section" v-if="wordDetail">
                      <div class="dp-detail">
                        <template v-for="(line, li) in wordDetail.split('\\n').filter(l=>l.trim())" :key="li">
                          <div class="dp-detail-line">{{ line }}</div>
                        </template>
                      </div>
                    </div>
                  </template>
                  <template v-else-if="dictTab === 'examples'">
                    <div class="dp-section" v-if="context">
                      <div class="dp-section-title">📄 当前文本</div>
                      <div class="dp-example-current">
                        <template v-for="(part, pi) in context.split(/(\b[A-Za-z']+\b)/)" :key="pi">
                          <span v-if="/\b[A-Za-z']+\b/.test(part) && part.toLowerCase() === currentWord.toLowerCase()" class="dp-hl-word">{{ part }}</span>
                          <span v-else>{{ part }}</span>
                        </template>
                      </div>
                      <div class="dp-example-cn" v-if="currentSegIndex >= 0 && chineseSubtitles[currentSegIndex]?.text">{{ chineseSubtitles[currentSegIndex].text }}</div>
                    </div>
                    <div class="dp-section" v-if="wordExamples || wordExample">
                      <div class="dp-section-title">💬 例句</div>
                      <div v-for="(pair, pi) in (wordExamples || wordExample || '').split('\n\n').filter(p => p.trim())" :key="pi" class="dp-example-pair">
                        <div v-for="(line, li) in pair.split('\n').filter(l => l.trim())" :key="li" :class="li === 0 ? 'dp-example-en' : 'dp-example-chn'">
                          <template v-for="(part, poi) in line.split(/(\b[A-Za-z']+\b)/)" :key="poi">
                            <span v-if="/\b[A-Za-z']+\b/.test(part) && part.toLowerCase() === currentWord.toLowerCase()" class="dp-hl-word">{{ part }}</span>
                            <span v-else>{{ part }}</span>
                          </template>
                        </div>
                      </div>
                    </div>
                    <div class="dp-empty-tab" v-if="!wordExamples && !wordExample && !context">暂无例句</div>
                  </template>
                  <template v-else-if="dictTab === 'grammar'">
                    <div class="dp-ph-row" v-if="phonetic">
                      <span class="dp-ph">{{ phonetic }}</span>
                      <button class="dp-audio" @click="playWordAudio" title="发音">🔊</button>
                    </div>
                    <div class="dp-section" v-if="wordGrammar">
                      <template v-for="(line, li) in wordGrammar.split('\\n').filter(l=>l.trim())" :key="li">
                        <div class="dp-grammar-line">{{ line }}</div>
                      </template>
                    </div>
                    <div class="dp-section" v-if="wordExchange">
                      <div class="dp-section-title">🔄 变形</div>
                      <div class="dp-exchange-list">
                        <span
                          v-for="(ex, ei) in parseExchange(wordExchange)"
                          :key="ei"
                          class="dp-ex-tag"
                          @click="lookupWord(ex.word)"
                        >{{ ex.label ? ex.label + ': ' : '' }}{{ ex.word }}</span>
                      </div>
                    </div>
                    <div class="dp-empty-tab" v-if="!wordGrammar && !wordExchange">暂无语法信息</div>
                  </template>
                </div>

                <div class="dp-ft">
                  <button class="dp-btn dp-collect" :class="{ added: inWordBook }" @click="handleAddToWordBook">
                    {{ inWordBook ? '✓ 已收藏' : '⭐ 收藏' }}
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- 右侧：字幕列表 -->
        <div class="right-section" :class="{ 'mobile-show': mobileShowRight, expanded: miniPlayer }">
          <div class="rs-tabs">
            <span class="rs-tab active">文本</span>
            <span class="rs-tab">词语</span>
          </div>
          <div class="sub-list" ref="subListRef" :class="{ blurred: showPanel && practiceEnabled && practiceMode === 'dictation' }">
            <div v-for="(seg, idx) in segments" :key="idx" class="sub-item" :class="{ active: idx === currentSegIndex, past: idx < currentSegIndex, editing: editingIdx === idx }">
              <div class="sub-marker"></div>
              <button class="sub-play-btn" @click.stop="playSegment(idx)" title="播放此句">
                <svg viewBox="0 0 24 24" fill="currentColor" width="14" height="14"><polygon points="6,3 20,12 6,21"/></svg>
              </button>
              <button class="sub-edit-btn" @click.stop="startEdit(idx)" title="编辑">✏️</button>
              <div class="sub-text" @click="editingIdx === idx ? null : jumpToSegment(idx)">
                <template v-if="editingIdx === idx">
                  <div class="sub-edit-row"><span class="sub-edit-label">EN</span><input class="sub-edit-input" v-model="editEnText" /></div>
                  <div class="sub-edit-row"><span class="sub-edit-label">中</span><input class="sub-edit-input zh" v-model="editZhText" /></div>
                  <div class="sub-edit-row">
                    <span class="sub-edit-label">起</span><input class="sub-edit-input time" v-model="editStart" />
                    <span class="sub-edit-label">止</span><input class="sub-edit-input time" v-model="editEnd" />
                  </div>
                  <div class="sub-edit-actions">
                    <button class="sub-edit-save" @click.stop="saveEdit(idx)">✓ 保存</button>
                    <button class="sub-edit-del" @click.stop="deleteSeg(idx)">✕ 删除</button>
                    <button class="sub-edit-insert" @click.stop="insertSeg(idx, 0)">↑ 前插</button>
                    <button class="sub-edit-insert" @click.stop="insertSeg(idx, 1)">↓ 后插</button>
                    <button class="sub-edit-cancel" @click.stop="editingIdx = -1">取消</button>
                  </div>
                </template>
                <template v-else>
                  <div class="sub-en" v-if="subtitleLang !== 'cn'" v-html="buildWordTokens(seg.text)" @dblclick.stop="startEdit(idx)" @click.stop="handleSubtitleClick($event)"></div>
                  <div class="sub-zh" v-if="subtitleLang !== 'en' && (chineseSubtitles[idx]?.text || segments[idx]?.chinese_text)" @dblclick.stop="startEdit(idx)">{{ chineseSubtitles[idx]?.text || segments[idx]?.chinese_text }}</div>
                </template>
              </div>
            </div>
            <div v-if="segments.length === 0" class="sub-empty">
              <p>暂无字幕</p>
              <button class="btn-primary" @click="showAsrPanel = true">生成字幕</button>
            </div>
          </div>
        </div>
      </div>
    </div>

    <AsrPanel :visible="showAsrPanel" :status="asrStatus" :cache-hit="asrCacheHit" :upload-percent="asrUploadPercent" :process-step="asrProcessStep" :process-percent="asrProcessPercent" :segment-count="segments.length" :error-message="asrErrorMsg" :estimated-duration="duration" :asr-settings="asrSettings" @close="showAsrPanel = false" @start-generate="startAsrGenerate" @cancel-generate="cancelAsrGenerate" @apply-subtitle="applyAsrSubtitle" />
    <div class="overlay" v-if="showAsrPanel" @click="showAsrPanel = false"></div>
  </div>
</template>

<script setup>
defineOptions({ name: 'EnglishPlayer' })
import { ref, computed, onMounted, onUnmounted, onActivated, onDeactivated, nextTick, watch } from 'vue'
import { ElMessage } from 'element-plus'
import VideoCore from './components/VideoCore.vue'
import AsrPanel from './components/AsrPanel.vue'
import WaveformBar from './components/WaveformBar.vue'
import RepeatReadPanel from './components/RepeatReadPanel.vue'
import { useSubtitles } from './composables/useSubtitles.js'
import { useWordLookup } from './composables/useWordLookup.js'
import { usePlayerProgress } from './composables/usePlayerProgress.js'
import { useWordPos } from './composables/useWordPos.js'
import { useAsrUpload } from './composables/useAsrUpload.js'
import { useTranslation } from './composables/useTranslation.js'
import { usePlayback } from './composables/usePlayback.js'
import { useRepeatRead } from './composables/useRepeatRead.js'

const { segments, loadSubtitleFile, loadSubtitleJson, findSegmentAt, parseSubtitle, parseBilingualSRT, generateSRT, clear: clearSubtitles } = useSubtitles()
const { wordPopupVisible, currentWord, wordPhonetic, wordMeaningEn, wordMeaningCn, wordContext, wordLoading, wordNotFound, wordInBook, wordPos, wordExchange, wordFrq, wordSource, wordDetail, wordExample, wordExamples, wordCollins, wordOxford, wordTag, wordGrammar, lookupWord, handleAddToWordBook, playWordAudio, closeWordPopup, parseExchange } = useWordLookup()
const { savePosition, loadPosition } = usePlayerProgress()
const { buildWordTokens, colorizeDefinition } = useWordPos()

// AB 循环区间
const abLoop = ref({ a: null, b: null })

const videoLoaded = ref(false)
const videoFile = ref(null)
const dropHighlight = ref(false)
const showAsrPanel = ref(false)
const subtitleLang = ref('both')
const mobileShowRight = ref(false)
const subListRef = ref(null)
const progressRef = ref(null)
const videoCoreRef = ref(null)
const videoInput = ref(null)
const subtitleInput = ref(null)
const subtitleOption = ref('')
const editingIdx = ref(-1)
const editEnText = ref('')
const editZhText = ref('')
const editStart = ref('')
const editEnd = ref('')
const setupStatus = ref('System ready. Awaiting input...')
const dictTab = ref('meaning')
let lastSaveTime = 0

const {
  currentSegIndex, sentenceMode, isPlaying, playbackSpeed, currentTime, duration,
  syncOffset,
  onTick, onTimeUpdate, onPlayClick, prevSentence, nextSentence, repeatSegment,
  playSegment: playSegmentInternal, jumpToSegment: jumpToSegmentInternal,
  seekToSegment, onPlay, onPause, onEnded, handleRateChange, handleSyncOffsetChange,
  resetPlayback, resetSentenceState
} = usePlayback({ segments, videoCoreRef, findSegmentAt })

const {
  isRecording, isEvaluating, repeatResult, bestResult, recordingDuration, showPanel, repeatHistory,
  startRecording, stopRecording, submitRepeatRead, resetRepeatRead, clearBestResult, hidePanel,
  getRepeatHistory, resetRepeatHistory,
  onAutoStop
} = useRepeatRead()

onAutoStop(async () => {
  await submitRepeatRead(currentOriginalText.value)
})

const {
  asrStatus, asrCacheHit, asrUploadPercent, asrProcessStep, asrProcessPercent,
  asrErrorMsg, asrJobId, asrCachedSubtitle, asrSettings, isAsrProcessing,
  uploadAndRecognize, startAsrGenerate, cancelAsrGenerate, checkCache,
  loadAsrSettings, startPolling, stopPolling, resetAsr
} = useAsrUpload({ videoFile, duration, loadSubtitleJson, setupStatus })

const {
  chineseSubtitles, isTranslating, translationProgress, translateSubtitles, clearTranslation
} = useTranslation({ segments, videoFile, setupStatus })

const statusTime = computed(() => {
  const now = new Date()
  return `${now.getHours().toString().padStart(2,'0')}:${now.getMinutes().toString().padStart(2,'0')}:${now.getSeconds().toString().padStart(2,'0')}`
})

const canPlay = computed(() => {
  if (!videoFile.value) return false
  if (subtitleOption.value === 'file') return segments.value.length > 0
  if (subtitleOption.value === 'asr') return true
  if (subtitleOption.value === 'embedded') return false
  if (subtitleOption.value === 'opensubtitles') return false
  return false
})

const playButtonText = computed(() => {
  if (isTranslating.value) return '翻译中...'
  if (asrStatus.value === 'uploading') return '上传中...'
  if (asrStatus.value === 'processing') return '识别中...'
  return '播放'
})

const phonetic = computed(() => wordPhonetic.value)
const meaningEn = computed(() => wordMeaningEn.value)
const meaningCn = computed(() => wordMeaningCn.value)
const context = computed(() => wordContext.value)
const inWordBook = computed(() => wordInBook.value)

const progressPercent = computed(() => duration.value > 0 ? (currentTime.value / duration.value * 100) : 0)

const isProcessing = computed(() => isAsrProcessing.value || isTranslating.value)

const processingProgress = computed(() => {
  if (isAsrProcessing.value && !isTranslating.value) {
    if (asrStatus.value === 'uploading') return Math.round(asrUploadPercent.value * 0.3)
    if (asrStatus.value === 'processing') return Math.round(30 + asrProcessPercent.value * 0.3)
    return 0
  }
  if (isTranslating.value) {
    return Math.round(60 + translationProgress.value * 0.4)
  }
  return 0
})

const processingStepText = computed(() => {
  if (asrStatus.value === 'uploading') return '上传视频中...'
  if (asrStatus.value === 'processing') return asrProcessStep.value || '语音识别中...'
  if (isTranslating.value) return '翻译字幕中...'
  return ''
})

const currentSubEnHtml = computed(() => {
  if (currentSegIndex.value < 0 || currentSegIndex.value >= segments.value.length) return ''
  return buildWordTokens(segments.value[currentSegIndex.value]?.text)
})

const currentSubZh = computed(() => {
  if (currentSegIndex.value < 0 || currentSegIndex.value >= chineseSubtitles.value.length) return ''
  return chineseSubtitles.value[currentSegIndex.value]?.text || ''
})

watch(currentSegIndex, (idx, oldIdx) => {
  if (idx !== oldIdx) clearBestResult()
  if (idx >= 0 && subListRef.value) {
    const el = subListRef.value.children[idx]
    if (el) el.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
  }
})

watch(sentenceMode, () => {
  resetSentenceState()
  hidePanel()
})

const miniPlayer = ref(false)
const practiceEnabled = ref(true)
const practiceMode = ref('repeat')
const currentOriginalText = computed(() => {
  const idx = currentSegIndex.value
  if (idx >= 0 && idx < segments.value.length) return segments.value[idx].text
  return ''
})

const currentZhText = computed(() => {
  const idx = currentSegIndex.value
  if (idx >= 0 && idx < chineseSubtitles.value.length) return chineseSubtitles.value[idx]?.text || ''
  return ''
})

function togglePractice(mode) {
  if (practiceEnabled.value && practiceMode.value === mode) {
    practiceEnabled.value = false
  } else {
    practiceEnabled.value = true
    practiceMode.value = mode
  }
}

watch(isPlaying, (playing) => {
  if (!playing && sentenceMode.value && practiceEnabled.value && currentOriginalText.value) {
    showPanel.value = true
  }
})

watch(currentTime, (t) => {
  if (videoFile.value && Date.now() - lastSaveTime > 5000) {
    savePosition(videoFile.value, t)
    lastSaveTime = Date.now()
  }
})

function jumpToSegment(idx) {
  hidePanel()
  jumpToSegmentInternal(idx)
}

function playSegment(idx) {
  hidePanel()
  playSegmentInternal(idx)
}

async function onRepeatStopRecording() {
  await stopRecording()
  await submitRepeatRead(currentOriginalText.value)
}

function onRepeatSkip() {
  hidePanel()
  onPlayClick()
}

async function onRepeatRetry() {
  resetRepeatRead()
  await startRecording()
}

function onRepeatNext() {
  hidePanel()
  onPlayClick()
}

function onPracticeReplay() {
  repeatSegment()
}

function pickVideo() { resetSentenceState(); videoInput.value?.click() }
function pickSubtitle() { subtitleInput.value?.click() }

function onVideoPicked(e) { const files = Array.from(e.target.files); if (files.length > 0) { videoFile.value = files[0]; subtitleOption.value = '' } }

function formatFileSize(bytes) {
  if (!bytes) return '0 B'
  if (bytes < 1024) return bytes + ' B'
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB'
  return (bytes / (1024 * 1024)).toFixed(1) + ' MB'
}

async function handlePlay() {
  if (!videoFile.value || !subtitleOption.value) return
  loadSyncOffset()
  if (restoreSubtitles()) {
    const zhKey = LS_PREFIX_ZH + getVideoKey()
    try { const d = localStorage.getItem(zhKey); if (d) chineseSubtitles.value = JSON.parse(d) } catch {}
    videoLoaded.value = true
    nextTick(() => { videoCoreRef.value?.loadFile(videoFile.value) })
    ElMessage.success(`已恢复 ${segments.value.length} 条字幕（上次编辑/识别结果）`)
    return
  }
  if (subtitleOption.value === 'asr') {
    setupStatus.value = 'Starting ASR recognition...'
    asrStatus.value = 'uploading'; asrUploadPercent.value = 0
    isAsrProcessing.value = true
    try {
      const res = await uploadAndRecognize(false)
      if (res?.immediate) {
        setupStatus.value = 'ASR complete. Starting translation...'
        await translateSubtitles()
        videoLoaded.value = true
        nextTick(() => { videoCoreRef.value?.loadFile(videoFile.value) })
      } else {
        await new Promise((resolve, reject) => {
          startPolling(
            async () => {
              setupStatus.value = 'ASR complete. Starting translation...'
              await translateSubtitles()
              videoLoaded.value = true
              nextTick(() => { videoCoreRef.value?.loadFile(videoFile.value) })
              resolve()
            },
            () => { reject(new Error('ASR processing failed')) }
          )
        })
      }
    } catch (e) {
      asrStatus.value = 'error'; asrErrorMsg.value = e.response?.data?.detail || e.message || '生成失败'
      ElMessage.error('语音识别失败：' + (e.message || '未知错误'))
    } finally { isAsrProcessing.value = false }
  } else if (subtitleOption.value === 'file') {
    // 字幕文件模式：已有完整字幕，不自动翻译（可手动点击翻译按钮）
    videoLoaded.value = true
    nextTick(() => { videoCoreRef.value?.loadFile(videoFile.value) })
  } else {
    videoLoaded.value = true
    nextTick(() => { videoCoreRef.value?.loadFile(videoFile.value) })
  }
}

async function handleReRecognizePlay() {
  if (!videoFile.value) return
  isAsrProcessing.value = true
  clearTranslation()
  try {
    const res = await uploadAndRecognize(true)
    if (res?.immediate) {
      setupStatus.value = 'ASR complete. Starting translation...'
      await translateSubtitles(true)
      videoLoaded.value = true
      nextTick(() => { videoCoreRef.value?.loadFile(videoFile.value) })
      ElMessage.success(`重新识别完成！${res.count} 条字幕`)
      return
    }
    await new Promise((resolve, reject) => {
      startPolling(
        async () => {
          setupStatus.value = 'ASR complete. Starting translation...'
          await translateSubtitles(true)
          videoLoaded.value = true
          nextTick(() => { videoCoreRef.value?.loadFile(videoFile.value) })
          ElMessage.success('重新识别完成！')
          resolve()
        },
        () => { reject(new Error('ASR processing failed')) }
      )
    })
  } catch (e) {
    asrStatus.value = 'error'
    asrErrorMsg.value = e.response?.data?.detail || e.message || '重新识别失败'
    ElMessage.error('重新识别失败：' + (e.message || '未知错误'))
  } finally { isAsrProcessing.value = false }
}

async function reRecognize() { await handleReRecognizePlay() }

async function onSubtitlePicked(e) {
  const file = e.target.files[0]
  if (file) {
    subtitleOption.value = 'file'
    const text = await file.text()
    // 优先检测是否为中英双语 SRT（同一时间轴中英各一条交替排列）
    const bilingual = parseBilingualSRT(text)
    if (bilingual) {
      segments.value = bilingual.enSegments
      chineseSubtitles.value = bilingual.zhSubtitles
      ElMessage.success(`已加载双语字幕：${bilingual.enSegments.length} 条英文 + ${bilingual.zhSubtitles.length} 条中文`)
      setupStatus.value = 'Bilingual subtitle file loaded. Ready to play.'
      return
    }
    // 非双语文件，按文件名判断
    const name = file.name.toLowerCase()
    if (name.includes('chinese') || name.includes('cn') || name.includes('中文')) {
      chineseSubtitles.value = parseSubtitle(text)
      ElMessage.success('中文字幕已加载')
    } else {
      const count = await loadSubtitleFile(file)
      if (count > 0) { ElMessage.success('已加载 ' + count + ' 条字幕'); setupStatus.value = 'Subtitle file loaded. Ready to play.' }
      else { setupStatus.value = 'Failed to load subtitle file.' }
    }
  }
}

function onDrop(e) { dropHighlight.value = false; const files = Array.from(e.dataTransfer.files).filter(f => f.type.startsWith('video/')); if (files.length > 0) loadVideoFile(files[0]) }

function loadVideoFile(file) {
  videoFile.value = file; videoLoaded.value = true
  nextTick(() => { videoCoreRef.value?.loadFile(file); checkCache(file); const pos = loadPosition(file); if (pos > 5) setTimeout(() => videoCoreRef.value?.seek(pos), 500) })
}

function onVideoLoaded(meta) { duration.value = meta.duration }
function onVideoError() { ElMessage.error('视频加载失败'); videoLoaded.value = false }
function onVideoClick() { resetSentenceState(); if (isPlaying.value) videoCoreRef.value?.pause() }

// === 波形事件处理 ===
function onWaveformSeek(time) {
  resetSentenceState()
  hidePanel()
  const adjustedTime = time - syncOffset.value / 1000
  const targetIdx = findSegmentAt(adjustedTime)
  if (targetIdx >= 0) currentSegIndex.value = targetIdx
  videoCoreRef.value?.seek(time)
}

function onAbSelect({ a, b }) {
  abLoop.value = { a, b }
}

function onAbClear() {
  abLoop.value = { a: null, b: null }
}

// AB 循环检查：在 timeupdate 中由包装函数调用
function checkAbLoop(t) {
  if (!sentenceMode.value && abLoop.value.a !== null && abLoop.value.b !== null) {
    const a = abLoop.value.a - syncOffset.value / 1000
    const b = abLoop.value.b - syncOffset.value / 1000
    if (t >= b) {
      videoCoreRef.value?.seek(a)
    }
  }
}

// rAF 高精度 tick：驱动字幕显示 + AB 循环检查
function handleTick(payload) {
  onTick(payload)
  checkAbLoop(payload.currentTime)
}

// timeupdate 备用：处理 rAF 暂停间隙的更新
function handleTimeUpdate(payload) {
  onTimeUpdate(payload)
}

// 视频速度变化 → 通知 usePlayback 重新计算逐句暂停定时器
function onVideoRateChange(rate) {
  handleRateChange(rate)
  playbackSpeed.value = rate
}

function onProgressClick(e) {
  resetSentenceState()
  hidePanel()
  if (!progressRef.value || !duration.value) return
  const rect = progressRef.value.getBoundingClientRect()
  const pct = (e.clientX - rect.left) / rect.width
  const seekTime = Math.max(0, Math.min(duration.value, pct * duration.value))
  // 应用同步偏移查找对应字幕段
  const adjustedTime = seekTime - syncOffset.value / 1000
  const targetIdx = findSegmentAt(adjustedTime)
  if (targetIdx >= 0) currentSegIndex.value = targetIdx
  videoCoreRef.value?.seek(seekTime)
}

function onRateChange(e) {
  const rate = +e.target.value
  playbackSpeed.value = rate
  videoCoreRef.value?.setRate(rate)
  handleRateChange(rate) // 通知 usePlayback 重新计算逐句暂停定时器
}

function fmtTime(s) {
  if (!s || isNaN(s)) return '0:00'
  const m = Math.floor(s / 60), sec = Math.floor(s % 60)
  return `${m}:${sec.toString().padStart(2, '0')}`
}

function fmtTimeMs(s) {
  if (!s || isNaN(s)) return '0:00.000'
  const m = Math.floor(s / 60)
  const sec = Math.floor(s % 60)
  const ms = Math.round((s % 1) * 1000)
  return `${m}:${sec.toString().padStart(2, '0')}.${ms.toString().padStart(3, '0')}`
}

function resetPlayer() {
  if (videoFile.value && currentTime.value > 0) savePosition(videoFile.value, currentTime.value)
  if (videoFile.value) {
    const key = getVideoKey()
    localStorage.removeItem(LS_PREFIX_SEG + key)
    localStorage.removeItem(LS_PREFIX_ZH + key)
  }
  syncOffset.value = 0
  videoLoaded.value = false; videoFile.value = null
  resetPlayback()
  clearSubtitles(); clearTranslation(); resetAsr()
  showAsrPanel.value = false; subtitleLang.value = 'both'
  closeWordPopup()
  practiceEnabled.value = true
  showPanel.value = false
}

function handleSubtitleClick(e) {
  const el = e.target.closest('.wt')
  if (el) {
    const word = el.dataset.word
    if (word) {
      const ctx = currentSegIndex.value >= 0 ? segments.value[currentSegIndex.value]?.text : ''
      lookupWord(word, ctx)
      videoCoreRef.value?.pause()
    }
  }
}

function startEdit(idx) {
  editingIdx.value = idx
  editEnText.value = segments.value[idx]?.text || ''
  editZhText.value = chineseSubtitles.value[idx]?.text || ''
  editStart.value = fmtTimeMs(segments.value[idx]?.start || 0)
  editEnd.value = fmtTimeMs(segments.value[idx]?.end || 0)
}

function parseEditTime(s) {
  const parts = s.split(':')
  if (parts.length === 2) return parseFloat(parts[0]) * 60 + parseFloat(parts[1])
  if (parts.length === 3) return parseFloat(parts[0]) * 3600 + parseFloat(parts[1]) * 60 + parseFloat(parts[2])
  return parseFloat(s) || 0
}

function saveEdit(idx) {
  if (editingIdx.value !== idx) return
  if (segments.value[idx]) {
    segments.value[idx].text = editEnText.value
    segments.value[idx].start = parseEditTime(editStart.value)
    segments.value[idx].end = parseEditTime(editEnd.value)
  }
  if (chineseSubtitles.value[idx]) {
    chineseSubtitles.value[idx].text = editZhText.value
    chineseSubtitles.value[idx].start = parseEditTime(editStart.value)
    chineseSubtitles.value[idx].end = parseEditTime(editEnd.value)
  } else if (editZhText.value) {
    chineseSubtitles.value[idx] = { text: editZhText.value, start: parseEditTime(editStart.value), end: parseEditTime(editEnd.value) }
  }
  editingIdx.value = -1
  persistSubtitles()
}

function deleteSeg(idx) {
  segments.value.splice(idx, 1)
  chineseSubtitles.value.splice(idx, 1)
  if (currentSegIndex.value >= segments.value.length) currentSegIndex.value = segments.value.length - 1
  editingIdx.value = -1
  persistSubtitles()
}

function insertSeg(idx, offset) {
  const insertIdx = idx + offset
  const prevEnd = insertIdx > 0 ? segments.value[insertIdx - 1].end : 0
  const nextStart = insertIdx < segments.value.length ? segments.value[insertIdx].start : prevEnd + 1
  segments.value.splice(insertIdx, 0, { text: '', start: prevEnd, end: nextStart })
  chineseSubtitles.value.splice(insertIdx, 0, { text: '', start: prevEnd, end: nextStart })
  editingIdx.value = -1
  nextTick(() => startEdit(insertIdx))
  persistSubtitles()
}

const LS_PREFIX_SEG = 'ep_seg_'
const LS_PREFIX_ZH = 'ep_zh_'

function getVideoKey() {
  if (!videoFile.value) return ''
  return videoFile.value.name + '_' + videoFile.value.size + '_' + (videoFile.value.lastModified || 0)
}

function persistSubtitles() {
  if (!videoFile.value) return
  const key = getVideoKey()
  localStorage.setItem(LS_PREFIX_SEG + key, JSON.stringify(segments.value))
  localStorage.setItem(LS_PREFIX_ZH + key, JSON.stringify(chineseSubtitles.value))
}

function restoreSubtitles() {
  if (!videoFile.value) return false
  const key = getVideoKey()
  try {
    const segData = localStorage.getItem(LS_PREFIX_SEG + key)
    if (segData) { const arr = JSON.parse(segData); if (arr.length > 0) { segments.value = arr; return true } }
  } catch {}
  return false
}

function localStorageSubtitlesExist() {
  try { return Object.keys(localStorage).some(k => k.startsWith('ep_seg_') || k.startsWith('ep_zh_') || k.startsWith('segments_') || k.startsWith('chineseSubtitles_')) } catch { return false }
}

// ===== 音视频同步偏移持久化 =====
const LS_PREFIX_SYNC = 'ep_sync_'

function getSyncKey() {
  if (!videoFile.value) return ''
  return videoFile.value.name + '_' + videoFile.value.size
}

function loadSyncOffset() {
  if (!videoFile.value) return
  const key = getSyncKey()
  try {
    const val = localStorage.getItem(LS_PREFIX_SYNC + key)
    if (val !== null) syncOffset.value = parseInt(val) || 0
  } catch {}
}

function saveSyncOffset() {
  if (!videoFile.value) return
  const key = getSyncKey()
  try {
    if (syncOffset.value === 0) {
      localStorage.removeItem(LS_PREFIX_SYNC + key)
    } else {
      localStorage.setItem(LS_PREFIX_SYNC + key, String(syncOffset.value))
    }
  } catch {}
}

function adjustSync(delta) {
  syncOffset.value += delta
  saveSyncOffset()
  handleSyncOffsetChange(syncOffset.value)
}

function clearAllSubtitleCache() {
  try {
    let count = 0
    const toRemove = []
    Object.keys(localStorage).forEach(k => {
      if (k.startsWith('ep_seg_') || k.startsWith('ep_zh_') || k.startsWith('segments_') || k.startsWith('chineseSubtitles_')) {
        toRemove.push(k)
        count++
      }
    })
    toRemove.forEach(k => localStorage.removeItem(k))
    ElMessage.success(`已清除 ${count} 条字幕缓存`)
  } catch { ElMessage.error('清除缓存失败') }
}

function applyAsrSubtitle() { showAsrPanel.value = false; asrStatus.value = 'idle' }

function exportSRT() {
  const srt = segments.value.map((seg, i) => {
    const start = fmtSRTTime(seg.start)
    const end = fmtSRTTime(seg.end)
    const zh = chineseSubtitles.value[i]?.text || ''
    const text = zh ? `${seg.text}\n${zh}` : seg.text
    return `${i + 1}\n${start} --> ${end}\n${text}\n`
  }).join('\n')
  const blob = new Blob([srt], { type: 'text/srt;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = (videoFile.value?.name?.replace(/\.[^.]+$/, '') || 'subtitles') + '.srt'
  a.click()
  URL.revokeObjectURL(url)
}

function fmtSRTTime(s) {
  const h = Math.floor(s / 3600)
  const m = Math.floor((s % 3600) / 60)
  const sec = Math.floor(s % 60)
  const ms = Math.floor((s % 1) * 1000)
  return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:${String(sec).padStart(2, '0')},${String(ms).padStart(3, '0')}`
}

let _clickHandlerAttached = false
function ensureClickHandler() {
  if (!_clickHandlerAttached) {
    document.addEventListener('click', handleSubtitleClick)
    _clickHandlerAttached = true
  }
}
onMounted(async () => { ensureClickHandler(); await loadAsrSettings() })
onActivated(() => { ensureClickHandler() })
onUnmounted(() => { document.removeEventListener('click', handleSubtitleClick); _clickHandlerAttached = false; stopPolling() })

onDeactivated(() => {
  if (videoFile.value && currentTime.value > 0) savePosition(videoFile.value, currentTime.value)
  videoCoreRef.value?.pause()
})

onActivated(() => {
  if (videoFile.value && videoLoaded.value) {
    const pos = loadPosition(videoFile.value)
    if (pos > 0 && Math.abs(pos - currentTime.value) > 2) {
      nextTick(() => videoCoreRef.value?.seek(pos))
    }
  }
})
</script>

<style scoped>
.lr-player {
  --bg: #0d1117; --bg2: #161b22; --bg3: #21262d;
  --accent: #a371f7; --accent2: #8957e5; --orange: #f0883e; --cyan: #58a6ff;
  --text: #e6edf3; --text2: #8b949e; --text3: #484f58;
  --border: #30363d; --border2: #3d444d;
  background: var(--bg);
  min-height: 100%;
}

/* ===== 启动页 ===== */
.setup-screen { background: var(--bg); padding: 40px; min-height: 500px; border-radius: 12px; max-width: 600px; margin: 0 auto; }
.pick-video-row { margin-bottom: 16px; }
.pick-video-btn { display: flex; align-items: center; justify-content: center; gap: 8px; width: 100%; padding: 14px; background: var(--bg2); border: 2px dashed var(--border2); border-radius: 10px; color: var(--text2); font-size: 14px; cursor: pointer; transition: all 0.2s; }
.pick-video-btn:hover { border-color: var(--accent); background: rgba(163,113,247,0.08); color: var(--text); }
.drop-zone { border: 2px dashed var(--border2); border-radius: 16px; padding: 48px 32px; text-align: center; cursor: pointer; transition: all 0.3s; background: rgba(22,27,34,0.6); min-width: 340px; max-width: 480px; }
.drop-zone:hover, .drop-zone.active { border-color: var(--accent); background: rgba(163,113,247,0.08); }
.drop-zone svg { color: var(--text2); margin-bottom: 12px; }
.drop-zone p { color: var(--text2); font-size: 14px; margin: 8px 0; }
.start-btn { background: linear-gradient(135deg, var(--accent), var(--accent2)); color: white; border: none; padding: 12px 28px; border-radius: 8px; font-size: 14px; cursor: pointer; margin-top: 12px; transition: all 0.2s; }
.start-btn:hover { opacity: 0.9; transform: translateY(-1px); }

/* 配置页 */
.setup-config { display: flex; flex-direction: column; gap: 16px; }
.file-card { display: flex; align-items: center; gap: 12px; padding: 14px 16px; background: var(--bg2); border: 1px solid var(--border); border-radius: 10px; }
.file-icon { color: var(--accent); display: flex; }
.file-info { flex: 1; }
.file-name { font-size: 14px; color: var(--text); font-weight: 500; }
.file-meta { font-size: 12px; color: var(--text3); margin-top: 2px; }
.file-remove { background: none; border: none; color: var(--text3); cursor: pointer; padding: 4px; border-radius: 4px; }
.file-remove:hover { color: #ef4444; background: rgba(239,68,68,0.1); }

.subtitle-options { background: var(--bg2); border: 1px solid var(--border); border-radius: 10px; padding: 16px; }
.opt-title { font-size: 14px; font-weight: 600; color: var(--text); margin-bottom: 4px; }
.opt-required { color: #ef4444; }
.opt-desc { font-size: 12px; color: var(--text3); margin-bottom: 12px; }
.opt-item { display: flex; align-items: center; gap: 10px; padding: 10px 12px; border-radius: 8px; cursor: pointer; transition: all 0.15s; margin-bottom: 4px; }
.opt-item:hover { background: rgba(163,113,247,0.06); }
.opt-item.active { background: rgba(163,113,247,0.1); border: 1px solid var(--accent); }
.opt-item input[type="radio"] { display: none; }
.opt-radio { width: 16px; height: 16px; border: 2px solid var(--border2); border-radius: 50%; flex-shrink: 0; transition: all 0.15s; }
.opt-item.active .opt-radio { border-color: var(--accent); background: var(--accent); box-shadow: inset 0 0 0 3px var(--bg2); }
.opt-icon { font-size: 14px; }
.opt-label { font-size: 13px; color: var(--text); flex: 1; }
.opt-status { font-size: 12px; color: var(--text3); }

.setup-status { background: var(--bg2); border: 1px solid var(--border); border-radius: 8px; padding: 10px 14px; }
.status-label { font-size: 10px; color: var(--text3); letter-spacing: 1px; font-weight: 600; display: flex; justify-content: space-between; }
.status-time { font-size: 10px; color: var(--text3); }
.status-msg { font-size: 12px; color: var(--text2); margin-top: 4px; font-family: monospace; }

.play-btn { display: flex; align-items: center; justify-content: center; gap: 8px; width: 100%; padding: 12px; background: linear-gradient(135deg, var(--accent), var(--accent2)); color: white; border: none; border-radius: 8px; font-size: 14px; cursor: pointer; transition: all 0.2s; }
.play-btn:hover:not(:disabled) { opacity: 0.9; transform: translateY(-1px); }
.play-btn:disabled { opacity: 0.4; cursor: not-allowed; }
.re-recognize-play-btn { background: linear-gradient(135deg, #409eff, #337ecc); margin-top: 8px; }
.clear-cache-play-btn { background: linear-gradient(135deg, #484f58, #30363d); margin-top: 8px; }

.processing-bar { margin-top: 10px; }
.pb-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px; }
.pb-step { font-size: 13px; color: var(--text2); }
.pb-percent { font-size: 13px; color: var(--accent); font-weight: 600; font-variant-numeric: tabular-nums; }
.pb-track { width: 100%; height: 6px; background: var(--bg3); border-radius: 3px; overflow: hidden; }
.pb-fill { height: 100%; background: linear-gradient(90deg, var(--accent), var(--orange)); border-radius: 3px; transition: width 0.3s ease; }

/* ===== 播放器卡片 ===== */
.player-card { background: var(--bg); border-radius: 12px; border: 1px solid var(--border); overflow: hidden; }

.player-progress-bar { padding: 6px 12px; background: var(--bg2); border-bottom: 1px solid var(--border); }
.ppb-info { display: flex; justify-content: space-between; align-items: center; margin-bottom: 4px; }
.ppb-step { font-size: 11px; color: var(--text2); }
.ppb-percent { font-size: 11px; color: var(--accent); font-weight: 600; font-variant-numeric: tabular-nums; }
.ppb-track { width: 100%; height: 4px; background: var(--bg3); border-radius: 2px; overflow: hidden; }
.ppb-fill { height: 100%; background: linear-gradient(90deg, var(--accent), var(--orange)); border-radius: 2px; transition: width 0.3s ease; }

/* 顶部栏 */
.player-header { display: flex; align-items: center; justify-content: space-between; min-height: 44px; padding: 6px 12px; background: var(--bg2); border-bottom: 1px solid var(--border); }
.ph-left { display: flex; align-items: center; gap: 4px; flex-wrap: wrap; overflow: visible; }
.ph-back, .ph-search { background: none; border: none; color: var(--text2); cursor: pointer; padding: 6px; border-radius: 6px; display: flex; align-items: center; }
.ph-back:hover, .ph-search:hover { background: var(--bg3); color: var(--text); }
.ph-tool { background: var(--bg3); border: 1px solid var(--border); color: var(--text2); padding: 3px 10px; border-radius: 5px; font-size: 11px; cursor: pointer; transition: all 0.15s; }
.ph-tool:hover { background: var(--accent); border-color: var(--accent); color: white; }
.ph-tool.active { background: var(--accent); border-color: var(--accent); color: white; }
.retranslate-btn { border-color: #e6a23c; color: #e6a23c; }
.retranslate-btn:hover { background: #e6a23c; border-color: #e6a23c; color: white; }
.retranscribe-btn { border-color: #409eff; color: #409eff; }
.retranscribe-btn:hover { background: #409eff; border-color: #409eff; color: white; }
.ph-tool:disabled { opacity: 0.5; cursor: not-allowed; }
.ph-tabs { display: none; }
.ph-tab { display: none; }

/* 音视频同步偏移控件 */
.sync-offset-group {
  display: inline-flex; align-items: center; gap: 1px;
  background: var(--bg2); border: 1px solid var(--border); border-radius: 5px;
  padding: 0 2px; margin: 0 2px;
}
.sync-offset-btn {
  padding: 3px 4px !important; font-size: 9px !important;
  border: none !important; background: none !important;
  color: var(--text3) !important;
}
.sync-offset-btn:hover {
  background: var(--bg3) !important; color: var(--accent) !important;
}
.sync-offset-val {
  font-size: 11px; color: var(--text3); padding: 2px 6px;
  font-variant-numeric: tabular-nums; min-width: 50px; text-align: center;
  font-family: monospace;
}
.sync-offset-val.active {
  color: var(--accent); font-weight: 600;
}
.sync-offset-reset {
  padding: 3px 6px !important; font-size: 12px !important;
  border: none !important; background: none !important;
  color: var(--orange) !important;
}
.sync-offset-reset:hover {
  background: var(--bg3) !important; color: var(--accent) !important;
}

/* 主体：左右分栏 */
.player-body { display: flex; height: calc(100vh - 44px - 76px); }

/* 左侧：视频 */
.left-section { width: 55%; min-width: 360px; display: flex; flex-direction: column; border-right: 1px solid var(--border); overflow: hidden; transition: all 0.3s ease; }
.left-section.mini-player { width: 35%; min-width: 240px; }
.video-box { height: 280px; background: #000; position: relative; transition: height 0.3s ease; }
.video-box.mini-player { height: 160px; }
.video-box :deep(.video-wrap) { border-radius: 0; height: 100%; }
.video-box :deep(.video-wrap video) { object-fit: contain; height: 100%; }

.stage-panel {
  background: linear-gradient(180deg, rgba(13,17,23,0.95) 0%, rgba(22,27,34,0.98) 100%);
  border: 1px solid var(--border);
  border-radius: 12px;
  margin: 8px 10px;
  overflow: hidden;
  position: relative;
  display: flex;
}
.sp-main { flex: 1; min-width: 0; display: flex; flex-direction: column; }
.stage-panel::before {
  content: '';
  position: absolute;
  top: 0; left: 0; right: 0;
  height: 1px;
  background: linear-gradient(90deg, transparent, var(--accent), transparent);
  opacity: 0.6;
}
.sp-subtitle {
  padding: 16px 20px;
  text-align: center;
  transition: filter 0.3s;
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.sp-subtitle-row1 {
  display: flex;
  align-items: center;
  gap: 10px;
}
.sp-mode-tag {
  font-size: 20px;
  flex-shrink: 0;
  background: none;
  border: none;
  cursor: pointer;
  padding: 0;
}
.sp-en { flex: 1; min-width: 0; text-align: center; font-size: 28px; line-height: 1.5; color: var(--text); font-weight: 500; }
.sp-row2 { display: flex; align-items: baseline; gap: 8px; }
.sp-row2 .sp-zh { flex: 1; text-align: center; font-size: 20px; line-height: 1.3; color: var(--cyan); }
.sp-controls {
  display: flex;
  gap: 2px;
  flex-shrink: 0;
}
.sp-ctrl {
  width: 30px;
  height: 30px;
  border: none;
  background: rgba(163,113,247,0.1);
  border-radius: 6px;
  color: #a371f7;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.2s;
}
.sp-ctrl:hover {
  background: rgba(163,113,247,0.25);
  color: #e6edf3;
}
.sp-en :deep(.wt) { cursor: pointer; padding: 2px 5px; border-radius: 3px; transition: all 0.15s; }
.sp-en :deep(.wt):hover { background: var(--orange); color: white; }
.sp-en :deep(.ih) { font-size: 18px; margin: 0 2px; font-weight: 700; vertical-align: baseline; }
.sp-en :deep(.ih-rise) { color: #7ee787; }
.sp-en :deep(.ih-fall) { color: #ffa657; }
.sp-en :deep(.ih-slight) { color: #8b949e; font-size: 14px; }
.sp-en :deep(.ih-link) { color: #79c0ff; }
.sp-en :deep(.wt-noun) { color: #7ee787; }
.sp-en :deep(.wt-verb) { color: #79c0ff; }
.sp-en :deep(.wt-adj) { color: #ffa657; }
.sp-en :deep(.wt-adv) { color: #d2a8ff; }
.sp-en :deep(.wt-prep) { color: #ff7b72; }
.sp-en :deep(.wt-pron) { color: #56d4dd; }
.sp-en :deep(.wt-conj) { color: #e3b341; }
.sp-en :deep(.wt-art) { color: #8b949e; }
.sp-en :deep(.wt-other) { color: var(--text); }

/* 视频控制 */
.video-controls { padding: 10px 14px; background: var(--bg); border-top: 1px solid var(--border); }
.vc-progress-row { display: flex; align-items: center; gap: 8px; margin-bottom: 10px; }
.vc-progress { flex: 1; height: 4px; background: var(--bg3); border-radius: 2px; cursor: pointer; position: relative; }
.vc-progress:hover { height: 6px; }
.vc-progress-fill { height: 100%; background: linear-gradient(90deg, var(--accent), var(--orange)); border-radius: 2px; transition: width 0.1s; }
.vc-time { font-size: 11px; color: var(--text3); font-variant-numeric: tabular-nums; white-space: nowrap; min-width: 80px; }
.vc-rate { background: var(--bg3); border: 1px solid var(--border); color: var(--text2); padding: 2px 4px; border-radius: 4px; font-size: 11px; outline: none; }
.vc-btns { display: flex; align-items: center; gap: 6px; }
.vc-btns button { background: none; border: none; color: var(--text2); cursor: pointer; display: flex; align-items: center; justify-content: center; transition: all 0.15s; border-radius: 6px; }
.vc-btns button:hover { background: var(--bg3); color: var(--text); }
.vc-play { padding: 8px; }
.vc-play svg { width: 22px; height: 22px; }
.vc-nav { padding: 6px; }
.vc-nav svg { width: 20px; height: 20px; }

/* 右侧：字幕列表 + 词典面板 */
.right-section { flex: 1; display: flex; flex-direction: column; min-width: 500px; gap: 0; border-left: none; overflow: hidden; }
.right-section.expanded .sub-list { width: 60%; transition: width 0.3s ease; }
.rs-tabs {
  display: flex;
  gap: 0;
  border-bottom: 1px solid var(--border);
  background: var(--bg2);
  flex-shrink: 0;
}
.rs-tab {
  padding: 8px 20px;
  font-size: 13px;
  font-weight: 600;
  color: var(--text3);
  cursor: pointer;
  border-bottom: 2px solid transparent;
  transition: all 0.2s;
}
.rs-tab:hover { color: var(--text2); }
.rs-tab.active { color: var(--accent); border-bottom-color: var(--accent); }
.sub-list { width: 55%; overflow-y: auto; padding: 4px 8px; flex: 1; min-width: 220px; border-right: 1px solid var(--border); }
.sub-list::-webkit-scrollbar { width: 5px; }
.sub-list::-webkit-scrollbar-thumb { background: var(--border2); border-radius: 3px; }
.sub-item { display: flex; align-items: center; padding: 8px 10px; cursor: pointer; transition: all 0.15s; border-left: 3px solid transparent; position: relative; }
.sub-item:hover { background: rgba(163,113,247,0.06); }
.sub-item.active { background: rgba(163,113,247,0.08); border-left-color: var(--accent); }
.sub-item.past { opacity: 0.4; }
.sub-marker { width: 3px; flex-shrink: 0; align-self: stretch; }
.sub-item.active .sub-marker { background: var(--accent); }
.sub-play-btn {
  opacity: 0; width: 24px; height: 24px; border-radius: 50%; border: none;
  background: var(--accent); color: white; cursor: pointer;
  display: flex; align-items: center; justify-content: center;
  margin-right: 6px; flex-shrink: 0; transition: opacity 0.15s;
  padding: 0;
}
.sub-item:hover .sub-play-btn { opacity: 1; }
.sub-play-btn:hover { background: var(--accent2); transform: scale(1.1); }
.sub-edit-btn {
  opacity: 0; background: none; border: 1px solid var(--border); color: var(--text3);
  cursor: pointer; width: 22px; height: 22px; border-radius: 4px; font-size: 10px;
  display: flex; align-items: center; justify-content: center;
  margin-right: 4px; flex-shrink: 0; transition: opacity 0.15s; padding: 0;
}
.sub-item:hover .sub-edit-btn { opacity: 1; }
.sub-edit-btn:hover { border-color: var(--accent); color: var(--accent); }
.sub-item.editing { background: rgba(163,113,247,0.08); border-left-color: var(--accent); }
.sub-edit-row { display: flex; align-items: center; gap: 4px; margin-bottom: 3px; }
.sub-edit-label { font-size: 10px; color: var(--text3); min-width: 18px; text-align: right; }
.sub-edit-input {
  flex: 1; background: var(--bg); border: 1px solid var(--border); color: var(--text);
  font-size: 13px; padding: 3px 6px; border-radius: 4px; outline: none;
}
.sub-edit-input:focus { border-color: var(--accent); }
.sub-edit-input.zh { color: var(--cyan); font-size: 12px; }
.sub-edit-input.time { width: 80px; flex: none; font-size: 12px; font-variant-numeric: tabular-nums; }
.sub-edit-actions { display: flex; gap: 4px; margin-top: 4px; }
.sub-edit-save { background: var(--accent); border: none; color: white; cursor: pointer; padding: 3px 10px; border-radius: 4px; font-size: 12px; }
.sub-edit-del { background: #ef4444; border: none; color: white; cursor: pointer; padding: 3px 10px; border-radius: 4px; font-size: 12px; }
.sub-edit-cancel { background: var(--bg3); border: 1px solid var(--border); color: var(--text2); cursor: pointer; padding: 3px 10px; border-radius: 4px; font-size: 12px; }
.sub-edit-insert { background: #409eff; border: none; color: white; cursor: pointer; padding: 3px 10px; border-radius: 4px; font-size: 12px; }
.sub-text { flex: 1; min-width: 0; }
.sub-en { font-size: 13.5px; line-height: 1.5; color: var(--text); }
.sub-en :deep(.ih) { font-size: 13px; margin: 0 1px; font-weight: 700; vertical-align: baseline; }
.sub-en :deep(.ih-rise) { color: #7ee787; }
.sub-en :deep(.ih-fall) { color: #ffa657; }
.sub-en :deep(.ih-slight) { color: #8b949e; font-size: 11px; }
.sub-en :deep(.ih-link) { color: #79c0ff; }
.sub-item.active .sub-en { font-weight: 600; }
.sub-zh { font-size: 12px; line-height: 1.4; color: var(--cyan); margin-top: 2px; opacity: 0.75; }
.sub-item.active .sub-zh { opacity: 0.9; }
.sub-item :deep(.wt) { cursor: pointer; padding: 0 2px; border-radius: 2px; transition: all 0.12s; }
.sub-item :deep(.wt):hover { background: var(--orange); color: white; }
.sub-empty { text-align: center; padding: 40px 20px; color: var(--text3); }
.sub-empty p { margin-bottom: 12px; }
.btn-primary { background: linear-gradient(135deg, var(--accent), var(--accent2)); color: white; border: none; padding: 8px 20px; border-radius: 6px; font-size: 13px; cursor: pointer; }

/* 词典面板 */
.dict-panel { width: 0; min-width: 0; display: flex; flex-direction: column; background: var(--bg2); border-left: 1px solid var(--border); opacity: 0; transition: all 0.25s ease; pointer-events: none; overflow-y: auto; }
.dict-panel.show { width: 280px; min-width: 280px; opacity: 1; pointer-events: auto; }
.dict-panel::-webkit-scrollbar { width: 4px; }
.dict-panel::-webkit-scrollbar-thumb { background: var(--border); border-radius: 2px; }

.dp-hd { display: flex; align-items: center; justify-content: space-between; padding: 12px 16px; border-bottom: 1px solid var(--border); position: sticky; top: 0; background: var(--bg2); z-index: 1; }
.dp-hd-left { display: flex; align-items: baseline; gap: 8px; }
.dp-word { font-size: 24px; font-weight: 700; color: var(--text); letter-spacing: 0.5px; }
.dp-pos-badge { font-size: 11px; font-weight: 600; text-transform: uppercase; padding: 2px 7px; border-radius: 4px; background: rgba(126,231,135,0.15); color: #7ee787; letter-spacing: 0.5px; }
.dp-oxford-badge { font-size: 10px; font-weight: 700; padding: 2px 6px; border-radius: 4px; background: rgba(56,189,248,0.15); color: #38bdf8; letter-spacing: 0.5px; border: 1px solid rgba(56,189,248,0.3); }
.dp-pos-badge.verb { background: rgba(121,192,255,0.15); color: #79c0ff; }
.dp-pos-badge.adj { background: rgba(255,166,87,0.15); color: #ffa657; }
.dp-pos-badge.adv { background: rgba(210,168,255,0.15); color: #d2a8ff; }
.dp-pos-badge.pron { background: rgba(86,212,221,0.15); color: #56d4dd; }
.dp-pos-badge.prep { background: rgba(255,123,114,0.15); color: #ff7b72; }
.dp-pos-badge.conj { background: rgba(227,179,65,0.15); color: #e3b341; }
.dp-close { background: none; border: 1px solid transparent; color: var(--text3); font-size: 20px; cursor: pointer; width: 28px; height: 28px; display: flex; align-items: center; justify-content: center; border-radius: 6px; transition: all 0.15s; }
.dp-close:hover { color: var(--text); background: var(--bg3); border-color: var(--border); }

.dp-tabs { display: flex; border-bottom: 1px solid var(--border); background: var(--bg2); }
.dp-tab { flex: 1; padding: 7px 0; font-size: 12px; font-weight: 600; color: var(--text3); background: none; border: none; border-bottom: 2px solid transparent; cursor: pointer; transition: all 0.15s; }
.dp-tab:hover { color: var(--text); }
.dp-tab.active { color: var(--accent); border-bottom-color: var(--accent); }

.dp-grammar-line { font-size: 13px; color: var(--text); line-height: 1.8; padding: 2px 0; }
.dp-empty-tab { text-align: center; padding: 30px 0; color: var(--text3); font-size: 13px; }

.dp-body { padding: 14px 16px; flex: 1; overflow-y: auto; }
.dp-loading { display: flex; align-items: center; gap: 8px; color: var(--text2); font-size: 14px; padding: 20px 0; }
.dp-spin { width: 14px; height: 14px; border: 2px solid var(--border); border-top-color: var(--accent); border-radius: 50%; animation: spin 0.8s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
.dp-err { color: var(--text3); font-size: 14px; text-align: center; padding: 24px 0; }

.dp-ph-row { display: flex; align-items: center; gap: 10px; margin-bottom: 12px; flex-wrap: wrap; }
.dp-ph { font-size: 16px; color: var(--text2); font-style: italic; }
.dp-audio { background: none; border: 1px solid var(--border); cursor: pointer; width: 30px; height: 30px; display: flex; align-items: center; justify-content: center; border-radius: 6px; font-size: 14px; transition: all 0.15s; }
.dp-audio:hover { background: var(--accent); border-color: var(--accent); }
.dp-frq { font-size: 12px; color: var(--text3); padding: 2px 6px; border-radius: 4px; background: var(--bg); }

.dp-collins { display: inline-flex; gap: 1px; }
.dp-star { color: #ffa657; font-size: 14px; }

.dp-tags { display: flex; flex-wrap: wrap; gap: 4px; margin-bottom: 10px; }
.dp-tag { font-size: 12px; padding: 2px 7px; border-radius: 4px; background: var(--bg); color: var(--text3); border: 1px solid var(--border); }

.dp-trans { margin-bottom: 14px; }
.dp-trans-line { font-size: 15px; color: var(--cyan); line-height: 1.7; word-break: break-word; font-weight: 500; }
.dp-trans-line + .dp-trans-line { margin-top: 2px; }

.dp-bilingual { display: flex; flex-direction: column; gap: 8px; }
.dp-bi-row { padding: 6px 10px; background: var(--bg); border-radius: 6px; border-left: 3px solid var(--accent); }
.dp-bi-cn { font-size: 14px; color: var(--cyan); line-height: 1.6; font-weight: 500; word-break: break-word; }
.dp-bi-en { font-size: 14px; color: #ffffff; line-height: 1.5; margin-top: 3px; word-break: break-word; }

.dp-section { margin-top: 14px; padding-top: 12px; border-top: 1px solid var(--border); }
.dp-section:first-of-type { margin-top: 0; padding-top: 0; border-top: none; }
.dp-section-title { font-size: 13px; font-weight: 600; color: var(--accent); text-transform: uppercase; letter-spacing: 0.8px; margin-bottom: 8px; }
.dp-def-list { display: flex; flex-direction: column; gap: 4px; }
.dp-def-item { font-size: 13px; color: var(--text2); line-height: 1.6; word-break: break-word; padding-left: 8px; border-left: 2px solid var(--border); }
.dp-detail { display: flex; flex-direction: column; gap: 3px; }
.dp-detail-line { font-size: 13px; color: var(--text3); line-height: 1.5; word-break: break-word; }

.dp-example-current { font-size: 14px; line-height: 1.7; color: var(--text); padding: 8px 10px; background: var(--bg); border-radius: 6px; border-left: 3px solid var(--accent); }
.dp-example-cn { font-size: 12px; color: var(--cyan); line-height: 1.5; margin-top: 4px; padding: 4px 10px; background: var(--bg); border-radius: 4px; border-left: 3px solid rgba(126,231,135,0.4); }
.dp-example-dict { font-size: 14px; line-height: 1.7; color: var(--text); padding: 8px 10px; background: var(--bg); border-radius: 6px; border-left: 3px solid #7ee787; margin-bottom: 4px; }
.dp-example-pair { padding: 8px 10px; background: var(--bg); border-radius: 6px; border-left: 3px solid #7ee787; margin-bottom: 6px; }
.dp-example-en { font-size: 14px; line-height: 1.7; color: var(--text); }
.dp-example-chn { font-size: 12px; color: var(--cyan); line-height: 1.5; margin-top: 2px; }
.dp-hl-word { color: var(--orange); font-weight: 700; cursor: default; padding: 0 1px; border-radius: 2px; background: rgba(230,162,60,0.12); }

.dp-exchange-section { margin-top: 14px; padding-top: 12px; border-top: 1px solid var(--border); }
.dp-exchange-list { display: flex; flex-wrap: wrap; gap: 4px; }
.dp-ex-tag { display: inline-block; padding: 3px 9px; border: 1px solid var(--border); border-radius: 4px; font-size: 13px; color: var(--accent); cursor: pointer; transition: all 0.15s; }
.dp-ex-tag:hover { background: var(--accent); color: white; border-color: var(--accent); }

.dp-source { margin-top: 12px; font-size: 12px; color: var(--text3); opacity: 0.6; }

.dp-ft { padding: 10px 16px; border-top: 1px solid var(--border); position: sticky; bottom: 0; background: var(--bg2); }
.dp-btn { width: 100%; padding: 9px 16px; border-radius: 6px; font-size: 14px; cursor: pointer; transition: all 0.15s; border: 1px solid var(--border); background: var(--bg3); color: var(--text2); font-weight: 500; }
.dp-btn:hover { background: var(--accent); border-color: var(--accent); color: white; }
.dp-btn.added { background: rgba(56,189,124,0.12); border-color: #38bdf8; color: #38bdf8; }

.overlay { position: fixed; inset: 0; background: rgba(0,0,0,0.6); z-index: 199; backdrop-filter: blur(4px); }

.blurred { filter: blur(8px); user-select: none; pointer-events: none; }

.mobile-toggle { display: none; }
@media (max-width: 768px) {
  .player-body { flex-direction: column; height: auto; }
  .left-section { width: 100%; min-width: 0; border-right: none; }
  .video-box { height: 200px; }
  .right-section { display: none; position: fixed; inset: 0; z-index: 100; min-width: 0; background: var(--bg); }
  .right-section.mobile-show { display: flex; }
  .mobile-toggle { display: inline-flex; }
  .sp-en { font-size: 20px; }
  .sp-row2 .sp-zh { font-size: 16px; }
  .dict-panel.show { width: 260px; min-width: 260px; }
  .left-section.mini-player { width: 100%; min-width: 0; }
  .video-box.mini-player { height: 200px; }
}
</style>
