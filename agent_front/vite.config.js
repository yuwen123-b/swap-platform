import vue from '@vitejs/plugin-vue'
import { defineConfig, loadEnv } from 'vite'
import Components from 'unplugin-vue-components/vite'
import AutoImport from 'unplugin-auto-import/vite'
import { ElementPlusResolver } from 'unplugin-vue-components/resolvers'
import { VitePWA } from 'vite-plugin-pwa'

export default defineConfig(({ mode }) => {
  // base 改为环境变量驱动：
  //   部署在站点根（现状）→ 不设，默认 '/'
  //   部署在子目录（如 https://x.com/h5/）→ 构建时 VITE_BASE=/h5/ npm run build
  // 默认值与改造前完全一致，不影响现有部署方式。
  // 注意：走子目录时还需路由配合，已改为 createWebHistory(import.meta.env.BASE_URL)。
  const env = loadEnv(mode, process.cwd(), '')
  const base = env.VITE_BASE || '/'

  return {
    base,
    plugins: [
      vue(),
      // Element Plus 按需自动导入：模板里的 <el-*> 组件与 v-loading 指令
      // 由 Components 插件按实际使用注入，不再全量打包一个 2MB 的组件库。
      Components({ resolvers: [ElementPlusResolver()] }),
      // ElMessage / ElMessageBox 等函数式 API 也按需注入（含其样式）
      AutoImport({ resolvers: [ElementPlusResolver()] }),
      // ===================== PWA（vite-plugin-pwa 接管） =====================
      // 之前的手写 public/sw.js + manifest.webmanifest 已删除，全部由本插件生成：
      //   - manifest.json（应用清单，注入 index.html 的 <link rel="manifest">）
      //   - sw.js + workbox-*.js（预缓存构建产物）
      //   - registerSW.js（自动注册脚本，build 时注入 index.html）
      // 缓存策略：
      //   - 所有构建产物（带 hash 的 js/css/图标）→ 预缓存 install 时全部落 Cache Storage
      //   - 页面导航 → 精确匹配预缓存的 index.html，断网也能打开应用壳
      //   - /api/* 与签名图片 URL → 不做任何运行时缓存，永远走网络（杜绝旧数据）
      VitePWA({
        registerType: 'autoUpdate', // 新版本 SW 安装后自动接管，下次访问即新版
        manifestFilename: 'manifest.json',
        includeAssets: ['icons/apple-touch-icon.png'],
        manifest: {
          name: '社区旧物互换智能体平台',
          short_name: '闲物焕新',
          description: '社区旧物循环 AI 平台：AI 辅助发布、智能定价、旧物互换闭环',
          lang: 'zh-CN',
          id: '/',
          start_url: '/',
          scope: '/',
          display: 'standalone',        // 添加到主屏后全屏运行、无浏览器地址栏
          orientation: 'portrait',
          theme_color: '#2f855a',
          background_color: '#ffffff',
          icons: [
            { src: '/icons/pwa-192.png', sizes: '192x192', type: 'image/png', purpose: 'any' },
            { src: '/icons/pwa-512.png', sizes: '512x512', type: 'image/png', purpose: 'any' },
            { src: '/icons/pwa-maskable-192.png', sizes: '192x192', type: 'image/png', purpose: 'maskable' },
            { src: '/icons/pwa-maskable-512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
          ],
        },
        workbox: {
          // Three.js 等 chunk 体积大，默认 2MB 上限会把它们排除在预缓存外导致离线白屏
          maximumFileSizeToCacheInBytes: 4 * 1024 * 1024,
          // SPA 导航回退：断网时用预缓存的 index.html 打开应用壳（由前端自身提示接口异常）
          navigateFallback: '/index.html',
          navigateFallbackDenylist: [/^\/api\//, /^\/uploads\//],
          cleanupOutdatedCaches: true, // 新版本上线后清掉旧缓存
        },
      }),
    ],
    build: {
      // 移动端基线：iOS 14 / Safari 14 / Chrome 87 起完整支持本项目用到的
      // ES2020 语法与 CSS 特性。显式声明（而非依赖默认 'modules'）是为了
      // 未来升级 Vite 时行为不漂移。
      target: ['chrome87', 'safari14', 'ios14'],
      cssTarget: ['chrome87', 'safari14', 'ios14'],
    },
    server: {
      // 0.0.0.0 = 允许同一局域网内的手机直接访问，真机自测必备
      host: '0.0.0.0',
      port: 5173,
      proxy: {
        '/api': {
          target: 'http://127.0.0.1:8000',
          changeOrigin: true,
        },
      },
    },
  }
})
