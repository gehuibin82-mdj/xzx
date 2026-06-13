/**
 * 断点续播 — 记录每个视频的播放位置到 localStorage
 */
import { ref } from 'vue'

const STORAGE_PREFIX = 'ep_progress_'

export function usePlayerProgress() {
  const savedPosition = ref(0)

  /** 计算视频文件 hash（MD5前16位）— 用 SparkMD5 或简单取文件大小+名称 */
  function computeFileKey(file) {
    // 简单方案：文件名+大小作为 key（后续可升级为 MD5）
    const key = `${file.name}_${file.size}`
    return key.replace(/[^a-zA-Z0-9_]/g, '_').substring(0, 32)
  }

  /** 保存播放位置 */
  function savePosition(file, position) {
    try {
      const key = STORAGE_PREFIX + computeFileKey(file)
      localStorage.setItem(key, JSON.stringify({
        position,
        timestamp: Date.now()
      }))
    } catch { /* 静默 */ }
  }

  /** 读取播放位置 */
  function loadPosition(file) {
    try {
      const key = STORAGE_PREFIX + computeFileKey(file)
      const data = localStorage.getItem(key)
      if (data) {
        const parsed = JSON.parse(data)
        savedPosition.value = parsed.position || 0
        return savedPosition.value
      }
    } catch { /* 静默 */ }
    return 0
  }

  /** 清除播放位置 */
  function clearPosition(file) {
    try {
      const key = STORAGE_PREFIX + computeFileKey(file)
      localStorage.removeItem(key)
    } catch { /* 静默 */ }
  }

  return {
    savedPosition,
    computeFileKey,
    savePosition,
    loadPosition,
    clearPosition
  }
}
