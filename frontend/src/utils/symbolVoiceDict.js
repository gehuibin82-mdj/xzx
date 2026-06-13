/**
 * 语音识别 → LaTeX 符号自动转换
 *
 * 将浏览器语音识别的中文读法转为 LaTeX 数学/物理/化学符号
 * 例如："x的平方加二x加一等于零" → "x^2 + 2x + 1 = 0"
 *
 * 用法：
 *   import { convertVoiceToLatex } from '@/utils/symbolVoiceDict'
 *   const latex = convertVoiceToLatex('x的平方等于四')
 *   // => 'x^2 = 4'
 */

// ==================== 基础运算 ====================
const mathOperators = [
  // 运算读法
  { from: /加\b/g,               to: ' + ' },
  { from: /减\b/g,               to: ' - ' },
  { from: /乘以?\b/g,            to: ' \\times ' },
  { from: /除以?\b/g,            to: ' \\div ' },
  { from: /等于?\b/g,            to: ' = ' },
  { from: /不等于?\b/g,          to: ' \\neq ' },
  { from: /大于?等于?\b/g,       to: ' \\geq ' },
  { from: /小于?等于?\b/g,       to: ' \\leq ' },
  { from: /大于?\b/g,            to: ' > ' },
  { from: /小于?\b/g,            to: ' < ' },
  { from: /约等于?\b/g,          to: ' \\approx ' },
  { from: /不小于?\b/g,          to: ' \\geq ' },
  { from: /不大于?\b/g,          to: ' \\leq ' },
  { from: /加减/g,               to: ' \\pm ' },
  { from: /正负/g,               to: ' \\pm ' },
]

// ==================== 幂与根 ====================
const powerAndRoot = [
  // 中文数字 → 阿拉伯数字（用于上标）
  { from: /零/g,  to: '0' },
  { from: /一/g,  to: '1' },
  { from: /二/g,  to: '2' },
  { from: /三/g,  to: '3' },
  { from: /四/g,  to: '4' },
  { from: /五/g,  to: '5' },
  { from: /六/g,  to: '6' },
  { from: /七/g,  to: '7' },
  { from: /八/g,  to: '8' },
  { from: /九/g,  to: '9' },
  { from: /十/g,  to: '10' },
  // 幂运算
  { from: /的平方/g,  to: '^{2}' },
  { from: /的立方/g,  to: '^{3}' },
  { from: /的(四次方|四次幂)/g,  to: '^{4}' },
  { from: /的(五次方|五次幂)/g,  to: '^{5}' },
  { from: /的(六次方|六次幂)/g,  to: '^{6}' },
  { from: /的(n次方|n次幂)/g,   to: '^{n}' },
  { from: /的平方根/g, to: '\\sqrt{}' },
  { from: /开根号/g,    to: '\\sqrt{}' },
  { from: /开方/g,      to: '\\sqrt{}' },
  { from: /的立方根/g, to: '\\sqrt[3]{}' },
  { from: /开三次方/g,  to: '\\sqrt[3]{}' },
  // 倒数
  { from: /的倒数/g, to: '\\frac{1}{}' },
]

// ==================== 分数与小数 ====================
const fractions = [
  // "x分之y" → \frac{y}{x}
  { from: /([\d]+或一二三四五六七八九十]+)分之([\d]+)/g,
    to: (_match, denomStr, numer) => {
      const denom = zhNum(denomStr)
      return `\\frac{${numer}}{${denom}}`
    }
  },
  { from: /([一二三四五六七八九十]+)分之([\d]+)/g,
    to: (_match, denomStr, numer) => {
      const denom = zhNum(denomStr)
      return `\\frac{${numer}}{${denom}}`
    }
  },
  // "二分之一" → \frac{1}{2}
  { from: /([一二三四五六七八九十]+)分之([一二三四五六七八九十]+?)(?=[，。；、\s]|$)/g,
    to: (_match, denomStr, numerStr) => {
      const denom = zhNum(denomStr)
      const numer = zhNum(numerStr)
      return `\\frac{${numer}}{${denom}}`
    }
  },
]

// ==================== 希腊字母（中文读音） ====================
const greekLetters = [
  { from: /阿尔法/g,  to: '\\alpha ' },
  { from: /贝塔/g,    to: '\\beta ' },
  { from: /伽马/g,    to: '\\gamma ' },
  { from: /德尔塔/g,  to: '\\Delta ' },
  { from: /伊普西龙/g, to: '\\epsilon ' },
  { from: /泽塔/g,    to: '\\zeta ' },
  { from: /伊塔/g,    to: '\\eta ' },
  { from: /西塔/g,    to: '\\theta ' },
  { from: /约塔/g,    to: '\\theta ' },
  { from: /卡帕/g,    to: '\\kappa ' },
  { from: /拉姆达/g,  to: '\\lambda ' },
  { from: /缪/g,      to: '\\mu ' },
  { from: /纽/g,      to: '\\nu ' },
  { from: /克西/g,    to: '\\xi ' },
  { from: /派\b/g,    to: '\\pi ' },
  { from: /柔/g,      to: '\\rho ' },
  { from: /西格玛/g,  to: '\\sigma ' },
  { from: /陶/g,      to: '\\tau ' },
  { from: /宇普西龙/g, to: '\\upsilon ' },
  { from: /斐/g,      to: '\\phi ' },
  { from: /卡/g,      to: '\\chi ' },
  { from: /普西/g,    to: '\\psi ' },
  { from: /欧米伽/g,  to: '\\Omega ' },
  // 常见简读
  { from: /α/g,  to: '\\alpha ' },
  { from: /β/g,  to: '\\beta ' },
  { from: /γ/g,  to: '\\gamma ' },
  { from: /θ/g,  to: '\\theta ' },
  { from: /π/g,  to: '\\pi ' },
  { from: /Σ/g,  to: '\\Sigma ' },
  { from: /σ/g,  to: '\\sigma ' },
  { from: /φ/g,  to: '\\phi ' },
  { from: /ω/g,  to: '\\omega ' },
  { from: /λ/g,  to: '\\lambda ' },
  { from: /δ/g,  to: '\\delta ' },
]

// ==================== 物理量/符号 ====================
const physicsSymbols = [
  // 物理量读法
  { from: /速度/g,     to: 'v' },
  { from: /加速度/g,   to: 'a' },
  { from: /力/g,       to: 'F' },
  { from: /重力/g,     to: 'G' },
  { from: /摩擦力/g,   to: 'f' },
  { from: /支持力/g,   to: 'N' },
  { from: /弹力/g,     to: 'F_N' },
  { from: /质量/g,     to: 'm' },
  { from: /密度/g,     to: '\\rho' },
  { from: /压强/g,     to: 'p' },
  { from: /功/g,       to: 'W' },
  { from: /功率/g,     to: 'P' },
  { from: /动能/g,     to: 'E_k' },
  { from: /势能/g,     to: 'E_p' },
  { from: /能量/g,     to: 'E' },
  { from: /热量/g,     to: 'Q' },
  { from: /温度/g,     to: 'T' },
  { from: /摄氏度/g,   to: '°C' },
  { from: /电流/g,     to: 'I' },
  { from: /电压/g,     to: 'U' },
  { from: /电阻/g,     to: 'R' },
  { from: /电功率/g,   to: 'P' },
  { from: /电荷量/g,   to: 'Q' },
  { from: /电容/g,     to: 'C' },
  { from: /频率/g,     to: 'f' },
  { from: /周期/g,     to: 'T' },
  { from: /波长/g,     to: '\\lambda' },
  { from: /光速/g,     to: 'c' },
  { from: /折射率/g,   to: 'n' },
  { from: /焦距/g,     to: 'f' },
  { from: /物距/g,     to: 'u' },
  { from: /像距/g,     to: 'v' },
  { from: /磁感应强度/g, to: 'B' },
  { from: /磁场/g,     to: 'B' },
  // 常数
  { from: /重力加速度/g,   to: 'g' },
  { from: /万有引力常数/g, to: 'G' },
  { from: /阿伏伽德罗常数/g, to: 'N_A' },
  { from: /普朗克常数/g,   to: 'h' },
  // 单位读法
  { from: /米每秒/g,       to: 'm/s' },
  { from: /米每秒平方/g,   to: 'm/s^2' },
  { from: /千克/g,         to: 'kg' },
  { from: /牛顿/g,         to: 'N' },
  { from: /焦耳/g,         to: 'J' },
  { from: /瓦特/g,         to: 'W' },
  { from: /帕斯卡/g,       to: 'Pa' },
  { from: /安培/g,         to: 'A' },
  { from: /伏特/g,         to: 'V' },
  { from: /欧姆/g,         to: '\\Omega' },
  { from: /库仑/g,         to: 'C' },
  { from: /赫兹/g,         to: 'Hz' },
  { from: /摩尔/g,         to: 'mol' },
  { from: /开尔文/g,       to: 'K' },
  // 物理公式读法
  { from: /的平方成正比/g, to: ' \\propto ' },
  { from: /成反比/g,       to: ' \\propto \\frac{1}{}' },
  { from: /趋于零/g,       to: ' \\to 0' },
  { from: /趋近于/g,       to: ' \\to ' },
  { from: /趋向于/g,       to: ' \\to ' },
]

// ==================== 化学符号 ====================
const chemistrySymbols = [
  // 元素中文名 → 化学式
  { from: /氢/g,   to: 'H' },
  { from: /氦/g,   to: 'He' },
  { from: /锂/g,   to: 'Li' },
  { from: /铍/g,   to: 'Be' },
  { from: /硼/g,   to: 'B' },
  { from: /碳/g,   to: 'C' },
  { from: /氮/g,   to: 'N' },
  { from: /氧/g,   to: 'O' },
  { from: /氟/g,   to: 'F' },
  { from: /氖/g,   to: 'Ne' },
  { from: /钠/g,   to: 'Na' },
  { from: /镁/g,   to: 'Mg' },
  { from: /铝/g,   to: 'Al' },
  { from: /硅/g,   to: 'Si' },
  { from: /磷/g,   to: 'P' },
  { from: /硫/g,   to: 'S' },
  { from: /氯/g,   to: 'Cl' },
  { from: /氩/g,   to: 'Ar' },
  { from: /钾/g,   to: 'K' },
  { from: /钙/g,   to: 'Ca' },
  { from: /铁/g,   to: 'Fe' },
  { from: /铜/g,   to: 'Cu' },
  { from: /锌/g,   to: 'Zn' },
  { from: /银/g,   to: 'Ag' },
  { from: /金/g,   to: 'Au' },
  { from: /铂/g,   to: 'Pt' },
  { from: /汞/g,   to: 'Hg' },
  { from: /铅/g,   to: 'Pb' },
  { from: /锰/g,   to: 'Mn' },
  { from: /钡/g,   to: 'Ba' },
  { from: /钨/g,   to: 'W' },
  // 化学常见词汇
  { from: /摩尔/g,     to: 'mol' },
  { from: /摩尔每升/g, to: 'mol/L' },
  { from: /反应物/g,   to: '反应物' },
  { from: /生成物/g,   to: '生成物' },
  { from: /催化剂/g,   to: '催化剂' },
]

// ==================== 数学词汇 ====================
const mathVocabulary = [
  { from: /正弦/g,     to: '\\sin ' },
  { from: /余弦/g,     to: '\\cos ' },
  { from: /正切/g,     to: '\\tan ' },
  { from: /余切/g,     to: '\\cot ' },
  { from: /对数/g,     to: '\\log ' },
  { from: /自然对数/g, to: '\\ln ' },
  { from: /绝对值/g,   to: '| |' },
  { from: /因为/g,     to: '\\because ' },
  { from: /所以/g,     to: '\\therefore ' },
  { from: /垂直于/g,   to: ' \\perp ' },
  { from: /平行于/g,   to: ' \\parallel ' },
  { from: /角/g,       to: '\\angle ' },
  { from: /三角形/g,   to: '\\triangle ' },
  { from: /垂直/g,     to: '\\perp' },
  { from: /平行/g,     to: '\\parallel' },
  { from: /无穷大/g,   to: '\\infty' },
  { from: /无穷/g,     to: '\\infty' },
  { from: /属于/g,     to: '\\in ' },
  { from: /包含/g,     to: '\\subset ' },
  { from: /交集/g,     to: '\\cap ' },
  { from: /并集/g,     to: '\\cup ' },
  { from: /空集/g,     to: '\\emptyset ' },
  { from: /积分/g,     to: '\\int ' },
  { from: /求和/g,     to: '\\sum ' },
  { from: /极限/g,     to: '\\lim ' },
  { from: /求导/g,     to: '\\frac{d}{dx} ' },
  { from: /偏导/g,     to: '\\frac{\\partial}{\\partial x} ' },
  { from: /向量/g,     to: '\\vec{}' },
]

// ==================== 辅助函数 ====================

/** 中文数字 → 阿拉伯数字 */
function zhNum(str) {
  const map = {
    '零': 0, '一': 1, '二': 2, '两': 2, '三': 3, '四': 4,
    '五': 5, '六': 6, '七': 7, '八': 8, '九': 9, '十': 10,
    '百': 100, '千': 1000
  }
  if (!str) return str

  // 如果全部是数字直接返回
  if (/^\d+$/.test(str)) return str

  // 简单的单字数字
  if (map[str] !== undefined) return map[str]

  // "十几" 这种
  if (str.length === 2 && str[0] === '十') {
    return 10 + (map[str[1]] || 0)
  }
  // "二十几"
  if (str.length === 2 && map[str[0]] && str[1] === '十') {
    return map[str[0]] * 10
  }
  // "二十几"
  if (str.length === 3 && map[str[0]] && str[1] === '十') {
    return map[str[0]] * 10 + (map[str[2]] || 0)
  }

  return str
}

// ==================== 主转换函数 ====================

/**
 * 将语音识别的中文文本转为 LaTeX 公式
 *
 * 策略：先用长匹配（分数等），再短匹配（运算符等），
 *       中文数字转换放在幂运算之前
 *
 * @param {string} text - 语音识别的原始中文文本
 * @returns {string} - 转换后的文本（含 LaTeX 公式）
 *
 * @example
 * convertVoiceToLatex('x的平方加2x加1等于0')
 * // => 'x^{2} + 2x + 1 = 0'
 *
 * convertVoiceToLatex('3分之2等于6分之4')
 * // => '\\frac{2}{3} = \\frac{4}{6}'
 *
 * convertVoiceToLatex('sin的阿尔法等于2分之根号3')
 * // => '\\sin \\alpha = \\frac{\\sqrt{}}{2}'
 */
export function convertVoiceToLatex(text) {
  if (!text || typeof text !== 'string') return text || ''

  let result = text

  // 注意顺序很重要！先处理长模式，再处理短模式

  // 1. 分数（长模式，必须先处理）
  for (const rule of fractions) {
    if (rule.to instanceof Function) {
      result = result.replace(rule.from, rule.to)
    } else {
      result = result.replace(rule.from, rule.to)
    }
  }

  // 2. 幂与根（含中文数字转换，在运算符之前）
  for (const rule of powerAndRoot) {
    result = result.replace(rule.from, rule.to)
  }

  // 3. 数学词汇（如"正弦"、"积分"等，在基础运算之前）
  for (const rule of mathVocabulary) {
    result = result.replace(rule.from, rule.to)
  }

  // 4. 物理量（在希腊字母之前，因为"西格玛"不会被误匹配）
  for (const rule of physicsSymbols) {
    result = result.replace(rule.from, rule.to)
  }

  // 5. 希腊字母
  for (const rule of greekLetters) {
    result = result.replace(rule.from, rule.to)
  }

  // 6. 基础运算（最后处理，因为"加"、"等于"等短词容易误匹配）
  for (const rule of mathOperators) {
    result = result.replace(rule.from, rule.to)
  }

  // 7. 化学符号（最后，因为"碳"、"氧"等单字容易误匹配）
  // 只对疑似化学语境时转换（前面有化学相关词）
  const chemKeywords = /化学|方程式|反应|元素|化合物|离子|分子|原子|摩尔|溶液|酸|碱|盐/
  if (chemKeywords.test(text)) {
    for (const rule of chemistrySymbols) {
      result = result.replace(rule.from, rule.to)
    }
  }

  // 清理多余空格
  result = result.replace(/  +/g, ' ').trim()

  return result
}

/**
 * 实时转换模式 - 只转换临时结果（用于录音时的实时显示）
 * 最终结果用 convertVoiceToLatex 完整转换
 */
export function convertVoiceRealtime(text) {
  return convertVoiceToLatex(text)
}
