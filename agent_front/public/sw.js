/**
 * 闲物焕新 PWA Service Worker（手写轻量版，不依赖 Workbox）
 *
 * 缓存策略（三条互斥）：
 *   1. /assets/*      → Cache-First：Vite 产物文件名带内容 hash，内容变文件名必变，
 *                       命中即永不冲突；miss 时回源并写入缓存。
 *   2. /api/*         → Network-Only：后端经 ngrok 隧道中转，接口响应一律不缓存，
 *                       杜绝"列表看到旧数据"。
 *   3. 页面导航（SPA route + index.html）→ Network-First：在线拿最新壳；
 *                       失败回退缓存壳，断网仍可打开应用看到离线提示。
 *
 * 版本号 CACHE_VERSION 变更即触发旧缓存整体清理，保证升级后不残留脏数据。
 */
const CACHE_VERSION = 'pwa-v1'
const SHELL_CACHE = `${CACHE_VERSION}-shell`
const ASSET_CACHE = `${CACHE_VERSION}-assets`
const OFFLINE_URL = '/offline.html'

// 预缓存：应用壳 + 离线兜底页（安装成功才算 activated，保证断网首开可用）
self.addEventListener('install', (event) => {
  event.waitUntil(
    caches
      .open(SHELL_CACHE)
      .then((cache) => cache.addAll(['/', OFFLINE_URL]))
      .then(() => self.skipWaiting())
  )
})

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(
          keys
            .filter((k) => !k.startsWith(CACHE_VERSION))
            .map((k) => caches.delete(k))
        )
      )
      .then(() => self.clients.claim())
  )
})

self.addEventListener('fetch', (event) => {
  const url = new URL(event.request.url)
  if (event.request.method !== 'GET' || url.origin !== self.location.origin) return

  // 1) /api/*：network-only，绝不读缓存
  if (url.pathname.startsWith('/api/')) return

  // 2) /assets/* 与 icons：cache-first（内容 hash / 不可变资源）
  if (url.pathname.startsWith('/assets/') || url.pathname.startsWith('/icons/')) {
    event.respondWith(
      caches.open(ASSET_CACHE).then(async (cache) => {
        const hit = await cache.match(event.request)
        if (hit) return hit
        try {
          const resp = await fetch(event.request)
          if (resp.ok) cache.put(event.request, resp.clone())
          return resp
        } catch {
          return new Response('', { status: 504, statusText: 'Offline' })
        }
      })
    )
    return
  }

  // 3) 页面导航：network-first，失败回退缓存壳 → 离线页
  if (event.request.mode === 'navigate') {
    event.respondWith(
      (async () => {
        try {
          const resp = await fetch(event.request)
          const cache = await caches.open(SHELL_CACHE)
          cache.put('/', resp.clone()) // SPA 单壳，无论命中哪个路由都刷新壳
          return resp
        } catch {
          const cache = await caches.open(SHELL_CACHE)
          return (
            (await cache.match('/')) ||
            (await cache.match(OFFLINE_URL)) ||
            new Response('网络不可用', { status: 503, headers: { 'Content-Type': 'text/plain; charset=utf-8' } })
          )
        }
      })()
    )
  }
})
