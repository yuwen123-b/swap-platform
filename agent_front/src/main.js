import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import router from './router'
import './styles/global.css'

// ============================================================
// Element Plus 按需导入（vite.config.js 的 Components + AutoImport 插件）
// 组件（<el-button>/<el-config-provider> 等）与 v-loading 指令由插件自动注入，
// 不再引入全量 'element-plus/dist/index.css'（那份 552KB 是首屏 CSS 的主要来源）。
//
// 但以下三处是「源码里手动 import / 模板全局使用」的，插件不会自动带样式，
// 需显式声明，避免按需后弹窗/指令样式丢失：
//   1) ElMessage / ElMessageBox：189 + 26 处函数式调用
//   2) loading 指令：7 处 v-loading
// 这三块样式体积极小（合计约 10KB），换取按需后的功能完整性。
// ============================================================
import 'element-plus/es/components/message/style/css'
import 'element-plus/es/components/message-box/style/css'
import 'element-plus/es/components/loading/style/css'

createApp(App).use(createPinia()).use(router).mount('#app')

// ============================================================
// PWA Service Worker 注册（仅生产环境）
//   - dev 不注册：避免缓存干扰 Vite HMR 与模块预转换
//   - import.meta.env.PROD 由 Vite 构建期常量折叠，dev 下此分支不会执行
// ============================================================
if (import.meta.env.PROD && 'serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js').catch((err) => {
      // 注册失败不影响应用功能，仅退化为普通 Web 应用
      console.warn('[PWA] Service Worker 注册失败:', err)
    })
  })
}
