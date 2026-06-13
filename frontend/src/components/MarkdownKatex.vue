<template>
  <div class="math-content" v-html="renderedContent"></div>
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

function cleanLatex(latex) {
  if (!latex) return ''
  return latex
    .replace(/\\\\/g, '\\')
    // 修复 \text{______} 等 KaTeX 无法渲染的填空模式
    // 将连续下划线替换为带下划线的空白（填空效果）
    .replace(/\\text\{(_{2,})\}/g, (_, underscores) => {
      const width = Math.min(underscores.length * 0.5, 3)
      return `\\underline{\\hspace{${width}cm}}`
    })
    // 也处理 \text 中混有下划线和其他文字的情况，转义下划线
    .replace(/\\text\{([^}]*)\}/g, (match, content) => {
      if (content.includes('_') && !content.includes('\\_')) {
        return `\\text{${content.replace(/_/g, '\\_')}}`
      }
      return match
    })
    .replace(/°/g, '^{\\circ}')
    .replace(/²/g, '^2')
    .replace(/³/g, '^3')
    .trim()
}

const renderedContent = computed(() => {
  if (!props.content) return ''

  let text = props.content

  // 预处理：处理转义的换行符和反斜杠
  // 将 \\n 转换为实际换行（使得 escapeHtml 能正确转换为 <br>）
  // 将 \\r 转换为实际回车
  // 将 \\\\ 转换为 \（双重转义还原）
  text = text.replace(/\\n/g, '\n').replace(/\\r/g, '\r').replace(/\\\\/g, '\\')

  const parts = []
  let lastIdx = 0

  const regex = /\$\$([\s\S]+?)\$\$|\$([^$\n]+?)\$|\\\[([\s\S]+?)\\\]|\\\(([^)]+?)\\\)/g
  let match

  while ((match = regex.exec(text)) !== null) {
    if (match.index > lastIdx) {
      const plainText = text.slice(lastIdx, match.index)
      parts.push(escapeHtml(plainText))
    }

    let formula, displayMode

    if (match[1] !== undefined) {
      // $$...$$
      formula = cleanLatex(match[1])
      displayMode = true
    } else if (match[2] !== undefined) {
      // $...$
      formula = cleanLatex(match[2])
      displayMode = false
    } else if (match[3] !== undefined) {
      // \[...\]
      formula = cleanLatex(match[3])
      displayMode = true
    } else if (match[4] !== undefined) {
      // \(...\)
      formula = cleanLatex(match[4])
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

  // 注意：不能对整个HTML做 \n→<br> 替换，因为 KaTeX 渲染的 HTML 中
  // SVG path 的 d 属性等内部可能包含换行符，替换后会破坏 SVG 结构
  // 导致 "Expected path command" 错误
  return parts.join('')
})
</script>

<style scoped>
.math-content {
  word-break: break-word;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
  line-height: 1.6;
}

.math-content :deep(.katex) {
  font-size: 1em;
}

.math-content :deep(.katex-block) {
  display: flex;
  justify-content: center;
  margin: 12px 0;
  overflow-x: auto;
  padding: 8px 0;
}

.math-content :deep(.katex-block .katex) {
  display: inline-block;
}
</style>
