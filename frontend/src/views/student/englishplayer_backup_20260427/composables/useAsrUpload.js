import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import { checkSubtitleCache, uploadVideoChunk, generateSubtitle, getAsrStatus, cancelAsr, getAsrSettings } from '@/api/index.js'

export function useAsrUpload({ videoFile, duration, loadSubtitleJson, setupStatus }) {
  const asrStatus = ref('idle')
  const asrCacheHit = ref(false)
  const asrUploadPercent = ref(0)
  const asrProcessStep = ref('')
  const asrProcessPercent = ref(0)
  const asrErrorMsg = ref('')
  const asrJobId = ref('')
  const asrCachedSubtitle = ref(null)
  const asrSettings = ref({ provider: 'tencent', apiKey: '' })
  const isAsrProcessing = ref(false)
  let asrPollTimer = null

  async function uploadAndRecognize(force = false) {
    if (!videoFile.value) return null
    const CHUNK_SIZE = 5 * 1024 * 1024; const file = videoFile.value; const totalChunks = Math.ceil(file.size / CHUNK_SIZE); const fileId = 'ep_' + file.size + '_' + Date.now(); const fileHash = (file.name + '_' + file.size).replace(/[^a-zA-Z0-9]/g, '').substring(0, 16)
    for (let i = 0; i < totalChunks; i++) {
      const chunk = file.slice(i * CHUNK_SIZE, Math.min((i + 1) * CHUNK_SIZE, file.size))
      const fd = new FormData(); fd.append('chunk', chunk); fd.append('chunkIndex', i); fd.append('totalChunks', totalChunks); fd.append('fileId', fileId); fd.append('fileName', file.name); fd.append('fileSize', file.size); fd.append('fileHash', fileHash)
      await uploadVideoChunk(fd)
      if (!force) asrUploadPercent.value = Math.round((i + 1) / totalChunks * 100)
    }
    asrStatus.value = 'processing'; asrProcessStep.value = force ? '正在重新识别语音...' : '正在提取音频...'; asrProcessPercent.value = 0
    setupStatus.value = force ? 'Re-recognizing speech...' : 'Extracting audio...'
    const genRes = await generateSubtitle({ file_id: fileId, file_name: file.name, file_size: file.size, file_hash: fileHash, duration: duration.value || 0, force })
    const genData = genRes?.data || genRes
    if (genData?.subtitle_json) {
      const count = loadSubtitleJson(genData.subtitle_json)
      if (count > 0) { asrStatus.value = 'done'; return { count, immediate: true } }
    }
    asrJobId.value = genData?.job_id
    return { count: 0, immediate: false }
  }

  function startPolling(onDone, onError) {
    if (!asrJobId.value) return
    stopPolling()
    asrPollTimer = setInterval(async () => {
      try {
        const res = await getAsrStatus(asrJobId.value); const data = res?.data || res
        asrProcessStep.value = data.current_step || '处理中...'; asrProcessPercent.value = data.progress || 0
        if (data.status === 'completed') {
          stopPolling()
          if (data.result || data.subtitle_json) loadSubtitleJson(data.result || data.subtitle_json)
          asrStatus.value = 'done'
          onDone?.()
        } else if (data.status === 'failed') {
          stopPolling()
          asrStatus.value = 'error'; asrErrorMsg.value = data.error || '生成失败'
          onError?.()
        }
      } catch {}
    }, 3000)
  }

  function stopPolling() {
    if (asrPollTimer) { clearInterval(asrPollTimer); asrPollTimer = null }
  }

  async function startAsrGenerate() {
    if (asrCacheHit.value && asrCachedSubtitle.value) { const count = loadSubtitleJson(asrCachedSubtitle.value); if (count > 0) asrStatus.value = 'done'; return }
    asrStatus.value = 'uploading'; asrUploadPercent.value = 0
    try {
      const res = await uploadAndRecognize(false)
      if (res?.immediate) { asrStatus.value = 'done'; return }
      startPolling()
    } catch (e) { asrStatus.value = 'error'; asrErrorMsg.value = e.response?.data?.detail || e.message || '生成失败' }
  }

  async function cancelAsrGenerate() { if (asrJobId.value) { try { await cancelAsr(asrJobId.value) } catch {} } stopPolling(); asrStatus.value = 'idle' }

  async function checkCache(file) {
    try { const hash = (file.name + '_' + file.size).replace(/[^a-zA-Z0-9]/g, '').substring(0, 16); const res = await checkSubtitleCache(hash, file.size); if (res?.found || res?.data?.found) { asrCacheHit.value = true; asrCachedSubtitle.value = res?.subtitle_json || res?.data?.subtitle_json } } catch {}
  }

  async function loadAsrSettings() { try { const res = await getAsrSettings(); if (res?.data || res) asrSettings.value = res?.data || res } catch {} }

  function resetAsr() {
    stopPolling()
    asrStatus.value = 'idle'; asrCacheHit.value = false; asrUploadPercent.value = 0
    asrProcessStep.value = ''; asrProcessPercent.value = 0; asrErrorMsg.value = ''
    asrJobId.value = ''; asrCachedSubtitle.value = null; isAsrProcessing.value = false
  }

  return {
    asrStatus, asrCacheHit, asrUploadPercent, asrProcessStep, asrProcessPercent,
    asrErrorMsg, asrJobId, asrCachedSubtitle, asrSettings, isAsrProcessing,
    uploadAndRecognize, startAsrGenerate, cancelAsrGenerate, checkCache,
    loadAsrSettings, startPolling, stopPolling, resetAsr
  }
}
