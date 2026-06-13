<template>
  <div class="text-formula-content" v-html="renderedContent"></div>
</template>

<script setup>
import { computed } from 'vue'
import katex from 'katex'
import 'katex/dist/katex.min.css'

const props = defineProps({
  content: {
    type: String,
    default: ''
  }
})

const katexConfig = { throwOnError: false, strict: false }

function escapeHtml(str) {
  return str
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/\n/g, '<br>')
}

const renderedContent = computed(() => {
  if (!props.content) return ''

  let text = props.content

  // 移除零宽字符等不可见字符
  text = text.replace(/[\u200B-\u200D\uFEFF\u00AD]/g, '')

  // 处理转义的换行符和反斜杠
  text = text.replace(/\\n/g, '\n').replace(/\\r/g, '\r').replace(/\\\\/g, '\\')

  const parts = []
  let lastIdx = 0

  // 处理 $...$、$$...$$、\(...\)、\[...\] 格式
  const regex = /\$\$([\s\S]+?)\$\$|\$([^$\n]+?)\$|\\\[([\s\S]+?)\\\]|\\\(([^)]+?)\\\)/g
  let match

  while ((match = regex.exec(text)) !== null) {
    if (match.index > lastIdx) {
      const plainText = text.slice(lastIdx, match.index)
      parts.push(escapeHtml(plainText))
    }

    let formula, displayMode

    if (match[1] !== undefined) {
      // $$...$$ - 块级公式
      formula = match[1].trim()
      displayMode = true
    } else if (match[2] !== undefined) {
      // $...$ - 行内公式
      formula = match[2].trim()
      displayMode = false
    } else if (match[3] !== undefined) {
      // \[...\] - 块级公式
      formula = match[3].trim()
      displayMode = true
    } else if (match[4] !== undefined) {
      // \(...\) - 行内公式
      formula = match[4].trim()
      displayMode = false
    } else {
      continue
    }

    try {
      const html = katex.renderToString(formula, { ...katexConfig, displayMode })
      if (displayMode) {
        parts.push(`<div class="katex-block">${html}</div>`)
      } else {
        parts.push(html)
      }
    } catch (e) {
      console.warn('[KaTeX]', e.message, 'Formula:', formula)
      parts.push(escapeHtml(match[0]))
    }

    lastIdx = match.index + match[0].length
  }

  if (lastIdx < text.length) {
    parts.push(escapeHtml(text.slice(lastIdx)))
  }

  return parts.join('')
})
</script>

<style scoped>
.text-formula-content {
  word-break: break-word;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
  line-height: 1.6;
}

.text-formula-content :deep(.katex) {
  font-size: 1em;
}

.text-formula-content :deep(.katex-block) {
  display: flex;
  justify-content: center;
  margin: 12px 0;
  overflow-x: auto;
  padding: 8px 0;
}

.text-formula-content :deep(.katex-block .katex) {
  display: inline-block;
}
</style>