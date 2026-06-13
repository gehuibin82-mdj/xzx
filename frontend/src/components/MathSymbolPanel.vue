<template>
  <!-- 折叠式数学符号快捷面板 -->
  <div class="math-panel">
    <div class="panel-toggle" @click="expanded = !expanded">
      <span class="toggle-icon">Σ</span>
      <span class="toggle-text">{{ expanded ? '收起符号面板' : '数学符号' }}</span>
      <span class="toggle-arrow" :class="{ rotated: expanded }">▾</span>
    </div>

    <transition name="slide">
      <div v-if="expanded" class="panel-body">
        <!-- Tab 切换 -->
        <div class="tab-bar">
          <span
            v-for="tab in tabs"
            :key="tab.key"
            class="tab-item"
            :class="{ active: activeTab === tab.key }"
            @click="activeTab = tab.key"
          >{{ tab.label }}</span>
        </div>

        <!-- 符号按钮区 -->
        <div class="symbol-grid">
          <button
            v-for="sym in currentSymbols"
            :key="sym.latex"
            class="sym-btn"
            :title="sym.tip || sym.label"
            @click="insertSymbol(sym)"
          >
            <span class="sym-preview" v-html="sym.preview"></span>
            <span class="sym-label">{{ sym.label }}</span>
          </button>
        </div>

        <!-- LaTeX 手动输入 -->
        <div class="latex-input-row">
          <span class="latex-prefix">$</span>
          <input
            ref="latexInput"
            v-model="latexInput"
            class="latex-input"
            placeholder="输入 LaTeX 如 \\frac{a}{b}，回车插入"
            @keyup.enter="insertLatex"
          />
          <span class="latex-suffix">$</span>
          <button class="latex-insert-btn" @click="insertLatex">插入</button>
        </div>

        <!-- 常用公式模板 -->
        <div class="template-section">
          <span class="template-label">常用模板：</span>
          <button
            v-for="tpl in templates"
            :key="tpl.latex"
            class="tpl-btn"
            @click="insertTemplate(tpl)"
          >
            {{ tpl.label }}
          </button>
        </div>
      </div>
    </transition>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'

const props = defineProps({
  // 目标 textarea 的 ref（通过 template ref 传入）
  targetRef: { type: Object, default: null },
})

const emit = defineEmits(['insert'])

const expanded = ref(false)
const activeTab = ref('basic')
const latexInput = ref('')

// ============ 符号数据 ============

const tabs = [
  { key: 'basic', label: '基础' },
  { key: 'bracket', label: '括号/排版' },
  { key: 'greek', label: '希腊字母' },
  { key: 'calc', label: '微积分' },
  { key: 'set', label: '集合' },
  { key: 'geo', label: '几何' },
  { key: 'arrow', label: '箭头/逻辑' },
  { key: 'physics', label: '物理' },
  { key: 'chemistry', label: '化学' },
]

const symbols = {
  basic: [
    { label: '±', latex: '\\pm', preview: '±' },
    { label: '×', latex: '\\times', preview: '×' },
    { label: '÷', latex: '\\div', preview: '÷' },
    { label: '≠', latex: '\\neq', preview: '≠' },
    { label: '≈', latex: '\\approx', preview: '≈' },
    { label: '≤', latex: '\\leq', preview: '≤' },
    { label: '≥', latex: '\\geq', preview: '≥' },
    { label: '<', latex: '<', preview: '<' },
    { label: '>', latex: '>', preview: '>' },
    { label: '∞', latex: '\\infty', preview: '∞' },
    { label: '°', latex: '^{\\circ}', preview: '°' },
    { label: '%', latex: '\\%', preview: '%' },
    { label: '‰', latex: '\\permil', preview: '‰' },
    { label: '…', latex: '\\cdots', preview: '…' },
    { label: '·', latex: '\\cdot', preview: '·' },
    { label: '∴', latex: '\\therefore', preview: '∴' },
    { label: '∵', latex: '\\because', preview: '∵' },
    { label: '¼', latex: '\\frac{1}{4}', preview: '¼' },
    { label: '½', latex: '\\frac{1}{2}', preview: '½' },
    { label: '¾', latex: '\\frac{3}{4}', preview: '¾' },
    { label: '²', latex: '^2', preview: '²' },
    { label: '³', latex: '^3', preview: '³' },
    { label: '√', latex: '\\sqrt{}', preview: '√' },
    { label: '∛', latex: '\\sqrt[3]{}', preview: '∛' },
  ],
  bracket: [
    { label: '(', latex: '(', preview: '(' },
    { label: ')', latex: ')', preview: ')' },
    { label: '[', latex: '[', preview: '[' },
    { label: ']', latex: ']', preview: ']' },
    { label: '{', latex: '\\{', preview: '{' },
    { label: '}', latex: '\\}', preview: '}' },
    { label: '|x|', latex: '|x|', preview: '|x|' },
    { label: '‖x‖', latex: '\\|x\\|', preview: '‖x‖' },
    { label: '⌊x⌋', latex: '\\lfloor x \\rfloor', preview: '⌊x⌋', tip: '向下取整' },
    { label: '⌈x⌉', latex: '\\lceil x \\rceil', preview: '⌈x⌉', tip: '向上取整' },
    { label: '大括号', latex: '\\begin{cases} a \\\\ b \\end{cases}', preview: '{', tip: '方程组大括号' },
    { label: '左大括号', latex: '\\left\\{', preview: '{', tip: '自适应左大括号' },
    { label: '右大括号', latex: '\\right\\}', preview: '}', tip: '自适应右大括号' },
    { label: '左圆括号', latex: '\\left(', preview: '(', tip: '自适应左圆括号' },
    { label: '右圆括号', latex: '\\right)', preview: ')', tip: '自适应右圆括号' },
    { label: '左方括号', latex: '\\left[', preview: '[', tip: '自适应左方括号' },
    { label: '右方括号', latex: '\\right]', preview: ']', tip: '自适应右方括号' },
    { label: '行间公式', latex: '\\[ ... \\]', preview: '[]', tip: '独立行公式（在LaTeX输入框使用）' },
    { label: '换行', latex: '\\\\', preview: '↵', tip: '公式内换行' },
    { label: '矩阵行', latex: 'a & b \\\\ c & d', preview: 'ab↵cd', tip: '矩阵行（&分隔列）' },
  ],
  greek: [
    { label: 'α', latex: '\\alpha', preview: 'α' },
    { label: 'β', latex: '\\beta', preview: 'β' },
    { label: 'γ', latex: '\\gamma', preview: 'γ' },
    { label: 'δ', latex: '\\delta', preview: 'δ' },
    { label: 'ε', latex: '\\epsilon', preview: 'ε' },
    { label: 'θ', latex: '\\theta', preview: 'θ' },
    { label: 'λ', latex: '\\lambda', preview: 'λ' },
    { label: 'μ', latex: '\\mu', preview: 'μ' },
    { label: 'π', latex: '\\pi', preview: 'π' },
    { label: 'ρ', latex: '\\rho', preview: 'ρ' },
    { label: 'σ', latex: '\\sigma', preview: 'σ' },
    { label: 'τ', latex: '\\tau', preview: 'τ' },
    { label: 'φ', latex: '\\varphi', preview: 'φ' },
    { label: 'ω', latex: '\\omega', preview: 'ω' },
    { label: 'Δ', latex: '\\Delta', preview: 'Δ' },
    { label: 'Θ', latex: '\\Theta', preview: 'Θ' },
    { label: 'Σ', latex: '\\Sigma', preview: 'Σ' },
    { label: 'Φ', latex: '\\Phi', preview: 'Φ' },
    { label: 'Ω', latex: '\\Omega', preview: 'Ω' },
  ],
  calc: [
    { label: '∫', latex: '\\int', preview: '∫' },
    { label: '∬', latex: '\\iint', preview: '∬' },
    { label: '∮', latex: '\\oint', preview: '∮' },
    { label: '∑', latex: '\\sum', preview: '∑' },
    { label: '∏', latex: '\\prod', preview: '∏' },
    { label: 'lim', latex: '\\lim', preview: 'lim' },
    { label: '∂', latex: '\\partial', preview: '∂' },
    { label: '∇', latex: '\\nabla', preview: '∇' },
    { label: 'sin', latex: '\\sin', preview: 'sin' },
    { label: 'cos', latex: '\\cos', preview: 'cos' },
    { label: 'tan', latex: '\\tan', preview: 'tan' },
    { label: 'log', latex: '\\log', preview: 'log' },
    { label: 'ln', latex: '\\ln', preview: 'ln' },
    { label: 'd/dx', latex: '\\frac{d}{dx}', preview: 'd/dx' },
    { label: '→0', latex: '\\to 0', preview: '→0' },
  ],
  set: [
    { label: '∈', latex: '\\in', preview: '∈' },
    { label: '∉', latex: '\\notin', preview: '∉' },
    { label: '⊂', latex: '\\subset', preview: '⊂' },
    { label: '⊃', latex: '\\supset', preview: '⊃' },
    { label: '⊆', latex: '\\subseteq', preview: '⊆' },
    { label: '∪', latex: '\\cup', preview: '∪' },
    { label: '∩', latex: '\\cap', preview: '∩' },
    { label: '∅', latex: '\\emptyset', preview: '∅' },
    { label: '∀', latex: '\\forall', preview: '∀' },
    { label: '∃', latex: '\\exists', preview: '∃' },
    { label: '¬', latex: '\\neg', preview: '¬' },
    { label: '≡', latex: '\\equiv', preview: '≡' },
    { label: '∝', latex: '\\propto', preview: '∝' },
    { label: '≅', latex: '\\cong', preview: '≅' },
  ],
  geo: [
    { label: '∠', latex: '\\angle', preview: '∠' },
    { label: '△', latex: '\\triangle', preview: '△' },
    { label: '⊥', latex: '\\perp', preview: '⊥' },
    { label: '∥', latex: '\\parallel', preview: '∥' },
    { label: '°', latex: '^{\\circ}', preview: '°' },
    { label: '′', latex: "'", preview: '′' },
    { label: '″', latex: "''", preview: '″' },
    { label: '≅', latex: '\\cong', preview: '≅' },
    { label: '∼', latex: '\\sim', preview: '∼' },
    { label: '⊕', latex: '\\oplus', preview: '⊕' },
    { label: '⊗', latex: '\\otimes', preview: '⊗' },
    { label: '⊙', latex: '\\odot', preview: '⊙' },
  ],
  arrow: [
    { label: '→', latex: '\\rightarrow', preview: '→' },
    { label: '←', latex: '\\leftarrow', preview: '←' },
    { label: '↔', latex: '\\leftrightarrow', preview: '↔' },
    { label: '⇒', latex: '\\Rightarrow', preview: '⇒' },
    { label: '⇐', latex: '\\Leftarrow', preview: '⇐' },
    { label: '⇔', latex: '\\Leftrightarrow', preview: '⇔' },
    { label: '↗', latex: '\\nearrow', preview: '↗' },
    { label: '↘', latex: '\\searrow', preview: '↘' },
    { label: '∧', latex: '\\land', preview: '∧' },
    { label: '∨', latex: '\\lor', preview: '∨' },
    { label: '⊕', latex: '\\oplus', preview: '⊕' },
    { label: '□', latex: '\\square', preview: '□' },
    { label: '◇', latex: '\\diamond', preview: '◇' },
  ],
  physics: [
    { label: 'F', latex: '\\vec{F}', preview: 'F⃗', tip: '力矢量' },
    { label: 'v', latex: '\\vec{v}', preview: 'v⃗', tip: '速度矢量' },
    { label: 'a', latex: '\\vec{a}', preview: 'a⃗', tip: '加速度矢量' },
    { label: 'p', latex: '\\vec{p}', preview: 'p⃗', tip: '动量矢量' },
    { label: 'E', latex: '\\vec{E}', preview: 'E⃗', tip: '电场矢量' },
    { label: 'B', latex: '\\vec{B}', preview: 'B⃗', tip: '磁感应强度矢量' },
    { label: '→', latex: '\\vec{AB}', preview: 'AB⃗', tip: '位移/线段矢量' },
    { label: '°', latex: '^{\\circ}', preview: '°', tip: '度' },
    { label: 'N', latex: '\\text{N}', preview: 'N', tip: '牛顿' },
    { label: 'kg', latex: '\\text{kg}', preview: 'kg', tip: '千克' },
    { label: 'm/s', latex: '\\text{m/s}', preview: 'm/s', tip: '米每秒' },
    { label: 'm/s²', latex: '\\text{m/s}^2', preview: 'm/s²', tip: '米每秒平方' },
    { label: 'J', latex: '\\text{J}', preview: 'J', tip: '焦耳' },
    { label: 'W', latex: '\\text{W}', preview: 'W', tip: '瓦特' },
    { label: 'Pa', latex: '\\text{Pa}', preview: 'Pa', tip: '帕斯卡' },
    { label: 'Hz', latex: '\\text{Hz}', preview: 'Hz', tip: '赫兹' },
    { label: 'C', latex: '\\text{C}', preview: 'C', tip: '库仑' },
    { label: 'V', latex: '\\text{V}', preview: 'V', tip: '伏特' },
    { label: 'Ω', latex: '\\Omega', preview: 'Ω', tip: '欧姆' },
    { label: 'A', latex: '\\text{A}', preview: 'A', tip: '安培' },
    { label: 'T', latex: '\\text{T}', preview: 'T', tip: '特斯拉' },
    { label: 'Δx', latex: '\\Delta x', preview: 'Δx', tip: '变化量' },
    { label: 'Δt', latex: '\\Delta t', preview: 'Δt', tip: '时间变化' },
    { label: 'μ₀', latex: '\\mu_0', preview: 'μ₀', tip: '真空磁导率' },
    { label: 'ε₀', latex: '\\varepsilon_0', preview: 'ε₀', tip: '真空电容率' },
    { label: 'ρ', latex: '\\rho', preview: 'ρ', tip: '密度/电阻率' },
    { label: 'η', latex: '\\eta', preview: 'η', tip: '效率' },
    { label: 'λ', latex: '\\lambda', preview: 'λ', tip: '波长' },
    { label: 'f', latex: 'f', preview: 'f', tip: '频率' },
    { label: 'T', latex: 'T', preview: 'T', tip: '周期/温度' },
  ],
  chemistry: [
    { label: '→', latex: '\\rightarrow', preview: '→', tip: '反应箭头' },
    { label: '⇌', latex: '\\rightleftharpoons', preview: '⇌', tip: '可逆反应' },
    { label: '↑', latex: '\\uparrow', preview: '↑', tip: '气体生成' },
    { label: '↓', latex: '\\downarrow', preview: '↓', tip: '沉淀生成' },
    { label: 'Δ', latex: '\\Delta', preview: 'Δ', tip: '加热' },
    { label: 'H₂O', latex: '\\text{H}_2\\text{O}', preview: 'H₂O', tip: '水' },
    { label: 'CO₂', latex: '\\text{CO}_2', preview: 'CO₂', tip: '二氧化碳' },
    { label: 'O₂', latex: '\\text{O}_2', preview: 'O₂', tip: '氧气' },
    { label: 'H₂', latex: '\\text{H}_2', preview: 'H₂', tip: '氢气' },
    { label: 'N₂', latex: '\\text{N}_2', preview: 'N₂', tip: '氮气' },
    { label: 'Cl₂', latex: '\\text{Cl}_2', preview: 'Cl₂', tip: '氯气' },
    { label: 'NaOH', latex: '\\text{NaOH}', preview: 'NaOH', tip: '氢氧化钠' },
    { label: 'HCl', latex: '\\text{HCl}', preview: 'HCl', tip: '盐酸' },
    { label: 'H₂SO₄', latex: '\\text{H}_2\\text{SO}_4', preview: 'H₂SO₄', tip: '硫酸' },
    { label: 'HNO₃', latex: '\\text{HNO}_3', preview: 'HNO₃', tip: '硝酸' },
    { label: 'NaCl', latex: '\\text{NaCl}', preview: 'NaCl', tip: '氯化钠' },
    { label: 'CaCO₃', latex: '\\text{CaCO}_3', preview: 'CaCO₃', tip: '碳酸钙' },
    { label: 'Fe₂O₃', latex: '\\text{Fe}_2\\text{O}_3', preview: 'Fe₂O₃', tip: '氧化铁' },
    { label: 'mol', latex: '\\text{mol}', preview: 'mol', tip: '摩尔' },
    { label: 'g/mol', latex: '\\text{g/mol}', preview: 'g/mol', tip: '摩尔质量' },
    { label: 'L/mol', latex: '\\text{L/mol}', preview: 'L/mol', tip: '摩尔体积' },
    { label: 'mol/L', latex: '\\text{mol/L}', preview: 'mol/L', tip: '摩尔浓度' },
    { label: 'pH', latex: '\\text{pH}', preview: 'pH', tip: 'pH值' },
    { label: 'e⁻', latex: 'e^{-}', preview: 'e⁻', tip: '电子' },
    { label: 'n', latex: 'n', preview: 'n', tip: '物质的量' },
    { label: 'm', latex: 'm', preview: 'm', tip: '质量' },
    { label: 'M', latex: 'M', preview: 'M', tip: '摩尔质量' },
    { label: 'V', latex: 'V', preview: 'V', tip: '体积' },
    { label: 'c', latex: 'c', preview: 'c', tip: '浓度' },
    { label: 'ρ', latex: '\\rho', preview: 'ρ', tip: '密度' },
  ],
}

const templates = [
  { label: '分数 a/b', latex: '\\frac{a}{b}' },
  { label: '根号', latex: '\\sqrt{x}' },
  { label: 'n次根号', latex: '\\sqrt[n]{x}' },
  { label: 'x²', latex: 'x^2' },
  { label: 'x上标', latex: 'x^{n}' },
  { label: 'x下标', latex: 'x_{i}' },
  { label: '求和', latex: '\\sum_{i=1}^{n}' },
  { label: '定积分', latex: '\\int_{a}^{b}' },
  { label: '极限', latex: '\\lim_{x \\to \\infty}' },
  { label: '矩阵2x2', latex: '\\begin{pmatrix} a & b \\\\ c & d \\end{pmatrix}' },
  { label: 'F=ma', latex: '\\vec{F}=m\\vec{a}' },
  { label: 'E=mc²', latex: 'E=mc^2' },
  { label: 'v=s/t', latex: 'v=\\frac{s}{t}' },
  { label: '化学方程式', latex: '\\text{A}+\\text{B}\\rightarrow\\text{C}+\\text{D}' },
  { label: '可逆反应', latex: '\\text{A}+\\text{B}\\rightleftharpoons\\text{C}+\\text{D}' },
  { label: '二元一次方程组', latex: '\\begin{cases} a_1x + b_1y = c_1 \\\\ a_2x + b_2y = c_2 \\end{cases}' },
  { label: '三元一次方程组', latex: '\\begin{cases} a_1x + b_1y + c_1z = d_1 \\\\ a_2x + b_2y + c_2z = d_2 \\\\ a_3x + b_3y + c_3z = d_3 \\end{cases}' },
  { label: '分段函数', latex: 'f(x) = \\begin{cases} x^2 & (x \\geq 0) \\\\ -x & (x < 0) \\end{cases}' },
  { label: '不等式组', latex: '\\begin{cases} x + 1 > 0 \\\\ x - 2 < 0 \\end{cases}' },
]

const currentSymbols = computed(() => symbols[activeTab.value] || [])

// ============ 插入逻辑 ============

function insertSymbol(sym) {
  emit('insert', { type: 'inline', latex: sym.latex })
}

function insertLatex() {
  const val = latexInput.value.trim()
  if (!val) return
  emit('insert', { type: 'inline', latex: val })
  latexInput.value = ''
}

function insertTemplate(tpl) {
  emit('insert', { type: 'inline', latex: tpl.latex })
}
</script>

<style scoped>
.math-panel {
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  overflow: hidden;
  background: #fafbfc;
}

html.dark .math-panel {
  background: rgba(255, 255, 255, 0.05);
  border-color: var(--border-color);
}

/* 折叠按钮 */
.panel-toggle {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  cursor: pointer;
  user-select: none;
  transition: background 0.2s;
}

.panel-toggle:hover {
  background: rgba(0, 0, 0, 0.04);
}

html.dark .panel-toggle:hover {
  background: rgba(255, 255, 255, 0.06);
}

.toggle-icon {
  font-size: 18px;
  font-weight: bold;
  color: #4A90D9;
}

.toggle-text {
  font-size: 13px;
  color: var(--text-primary);
  font-weight: 500;
}

.toggle-arrow {
  margin-left: auto;
  font-size: 12px;
  color: var(--text-hint);
  transition: transform 0.3s;
}

.toggle-arrow.rotated {
  transform: rotate(180deg);
}

/* 面板内容 */
.panel-body {
  padding: 12px;
  border-top: 1px solid #e4e7ed;
}

/* Tab 栏 */
.tab-bar {
  display: flex;
  gap: 4px;
  margin-bottom: 10px;
  overflow-x: auto;
  flex-wrap: wrap;
}

.tab-item {
  padding: 4px 10px;
  font-size: 12px;
  color: var(--text-secondary);
  border-radius: 14px;
  cursor: pointer;
  transition: all 0.2s;
  white-space: nowrap;
  border: 1px solid transparent;
}

.tab-item:hover {
  background: rgba(74, 144, 217, 0.08);
}

.tab-item.active {
  background: #4A90D9;
  color: #fff;
  border-color: #4A90D9;
}

/* 符号网格 */
.symbol-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(56px, 1fr));
  gap: 4px;
  margin-bottom: 10px;
  max-height: 200px;
  overflow-y: auto;
}

.sym-btn {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  padding: 6px 4px;
  border: 1px solid #eee;
  border-radius: 6px;
  background: #fff;
  cursor: pointer;
  transition: all 0.15s;
}

html.dark .sym-btn {
  background: rgba(255, 255, 255, 0.06);
  border-color: rgba(255, 255, 255, 0.1);
}

.sym-btn:hover {
  border-color: #4A90D9;
  background: rgba(74, 144, 217, 0.08);
  transform: translateY(-1px);
}

.sym-btn:active {
  transform: scale(0.95);
}

.sym-preview {
  font-size: 18px;
  line-height: 1;
  color: var(--text-primary);
}

.sym-label {
  font-size: 10px;
  color: var(--text-hint);
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* LaTeX 手动输入行 */
.latex-input-row {
  display: flex;
  align-items: center;
  gap: 4px;
  margin-bottom: 10px;
}

.latex-prefix,
.latex-suffix {
  font-size: 16px;
  font-weight: bold;
  color: #4A90D9;
  flex-shrink: 0;
}

.latex-input {
  flex: 1;
  padding: 6px 10px;
  border: 1px solid #dcdfe6;
  border-radius: 6px;
  font-size: 13px;
  font-family: 'Courier New', monospace;
  outline: none;
  transition: border-color 0.2s;
}

.latex-input:focus {
  border-color: #4A90D9;
}

html.dark .latex-input {
  background: rgba(0, 0, 0, 0.2);
  border-color: rgba(255, 255, 255, 0.15);
  color: var(--text-primary);
}

.latex-insert-btn {
  padding: 6px 14px;
  background: #4A90D9;
  color: #fff;
  border: none;
  border-radius: 6px;
  font-size: 12px;
  cursor: pointer;
  flex-shrink: 0;
  transition: background 0.2s;
}

.latex-insert-btn:hover {
  background: #3a7bc8;
}

/* 常用模板 */
.template-section {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.template-label {
  font-size: 12px;
  color: var(--text-hint);
  flex-shrink: 0;
}

.tpl-btn {
  padding: 3px 8px;
  font-size: 11px;
  color: #4A90D9;
  background: rgba(74, 144, 217, 0.08);
  border: 1px solid rgba(74, 144, 217, 0.2);
  border-radius: 12px;
  cursor: pointer;
  transition: all 0.15s;
  white-space: nowrap;
}

.tpl-btn:hover {
  background: rgba(74, 144, 217, 0.18);
  border-color: #4A90D9;
}

/* 过渡动画 */
.slide-enter-active,
.slide-leave-active {
  transition: max-height 0.3s ease, opacity 0.3s ease;
  max-height: 400px;
  overflow: hidden;
}

.slide-enter-from,
.slide-leave-to {
  max-height: 0;
  opacity: 0;
}

/* 响应式 */
@media (max-width: 768px) {
  .symbol-grid {
    grid-template-columns: repeat(auto-fill, minmax(48px, 1fr));
  }
}
</style>
