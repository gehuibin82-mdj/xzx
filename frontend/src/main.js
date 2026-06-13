import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import router from './router'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'
import './assets/main.css'  // ✅ 新增：全局响应式样式
import './assets/theme.css'  // ✅ 亮色/暗色主题变量
import * as ElementPlusIconsVue from '@element-plus/icons-vue'
import EChart from '@/components/EChart.vue'

const app = createApp(App)
const pinia = createPinia()

// 注册所有图标
for (const [key, component] of Object.entries(ElementPlusIconsVue)) {
  app.component(key, component)
}

// 注册全局图表组件
app.component('EChart', EChart)

app.use(pinia)
app.use(router)
app.use(ElementPlus)
app.mount('#app')