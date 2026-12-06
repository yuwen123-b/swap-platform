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
// PWA：Service Worker 注册已由 vite-plugin-pwa 接管
//   build 时自动生成 sw.js / workbox-*.js，并向 index.html 注入
//   registerSW.js 完成注册（registerType: 'autoUpdate'，新版本自动接管）。
//   dev 环境插件默认不启用 SW，不干扰 Vite HMR。
// ============================================================
