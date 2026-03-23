<template>
  <div class="markdown-content" v-html="renderedContent"></div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import MarkdownIt from 'markdown-it'
import katex from 'katex'
import 'katex/dist/katex.min.css'

const props = defineProps({
  content: {
    type: String,
    default: ''
  }
})

const md = new MarkdownIt({
  html: true,
  linkify: true,
  typographer: true
})

// 配置 KaTeX 渲染
md.inline.ruler.push('math_inline', (state, silent) => {
  const pos = state.pos
  const src = state.src
  
  // 匹配 $...$ 格式的行内公式
  if (src.charCodeAt(pos) === 0x24 /* $ */ && src.charCodeAt(pos + 1) !== 0x24) {
    let end = pos + 1
    while (end < src.length && src.charCodeAt(end) !== 0x24) {
      end++
    }
    
    if (end < src.length && src.charCodeAt(end) === 0x24) {
      if (!silent) {
        const token = state.push('math_inline', 'math', 0)
        token.content = src.slice(pos + 1, end)
        token.markup = '$'
      }
      state.pos = end + 1
      return true
    }
  }
  return false
})

// 匹配 $$...$$ 格式的块级公式
md.block.ruler.before('fence', 'math_block', (state, start, end, silent) => {
  const pos = state.bMarks[start] + state.tShift[start]
  const src = state.src
  
  if (src.charCodeAt(pos) !== 0x24 /* $ */ || src.charCodeAt(pos + 1) !== 0x24) {
    return false
  }
  
  let next = start + 1
  while (next < end) {
    if (src.charCodeAt(state.bMarks[next] + state.tShift[next]) !== 0x24 ||
        src.charCodeAt(state.bMarks[next] + state.tShift[next] + 1) !== 0x24) {
      next++
      continue
    }
    break
  }
  
  if (next >= end) return false
  
  if (!silent) {
    const token = state.push('math_block', 'math', 0)
    token.content = src.slice(pos + 2, state.bMarks[next] + state.tShift[next])
    token.markup = '$$'
    token.block = true
    token.map = [start, next + 1]
  }
  
  state.line = next + 1
  return true
})

// 渲染行内公式
md.renderer.rules.math_inline = (tokens, idx) => {
  try {
    return katex.renderToString(tokens[idx].content, {
      throwOnError: false,
      displayMode: false
    })
  } catch (error) {
    console.error('KaTeX render error:', error)
    return `<span style="color: red;" title="${error.message}">$${tokens[idx].content}$</span>`
  }
}

// 渲染块级公式
md.renderer.rules.math_block = (tokens, idx) => {
  try {
    return katex.renderToString(tokens[idx].content, {
      throwOnError: false,
      displayMode: true
    })
  } catch (error) {
    console.error('KaTeX render error:', error)
    return `<div style="color: red; padding: 10px; border: 1px dashed red;" title="${error.message}">$$${tokens[idx].content}$$</div>`
  }
}

// 计算渲染后的内容
const renderedContent = computed(() => {
  if (!props.content) return ''
  
  try {
    return md.render(props.content)
  } catch (error) {
    console.error('Markdown render error:', error)
    return `<p style="color: red;">渲染失败: ${error.message}</p>`
  }
})
</script>

<style scoped>
.markdown-content {
  line-height: 1.8;
  color: #303133;
}

/* 确保 KaTeX 公式样式正确 */
:deep(.katex) {
  font-size: 1.1em;
  margin: 0.5em 0;
}

:deep(.katex-display) {
  margin: 1em 0;
  text-align: center;
}

/* Markdown 基本样式 */
:deep(h1), :deep(h2), :deep(h3), :deep(h4), :deep(h5), :deep(h6) {
  margin: 1em 0 0.5em;
  font-weight: bold;
  color: #303133;
}

:deep(h1) { font-size: 1.8em; }
:deep(h2) { font-size: 1.5em; }
:deep(h3) { font-size: 1.3em; }
:deep(h4) { font-size: 1.1em; }

:deep(p) {
  margin: 0.5em 0;
}

:deep(ul), :deep(ol) {
  margin: 0.5em 0;
  padding-left: 2em;
}

:deep(li) {
  margin: 0.3em 0;
}

:deep(blockquote) {
  border-left: 4px solid #409eff;
  padding-left: 1em;
  margin: 0.5em 0;
  color: #606266;
  background: #f5f7fa;
  padding: 0.5em 1em;
}

:deep(code) {
  background: #f4f4f4;
  padding: 0.2em 0.4em;
  border-radius: 3px;
  font-family: 'Courier New', monospace;
  font-size: 0.9em;
}

:deep(pre) {
  background: #f5f7fa;
  padding: 1em;
  border-radius: 4px;
  overflow-x: auto;
  margin: 0.5em 0;
}

:deep(pre code) {
  background: none;
  padding: 0;
}

:deep(strong) {
  font-weight: bold;
}

:deep(em) {
  font-style: italic;
}

:deep(a) {
  color: #409eff;
  text-decoration: none;
}

:deep(a:hover) {
  text-decoration: underline;
}

:deep(img) {
  max-width: 100%;
  height: auto;
  border-radius: 4px;
  margin: 0.5em 0;
}

:deep(hr) {
  border: none;
  border-top: 1px solid #e4e7ed;
  margin: 1em 0;
}
</style>