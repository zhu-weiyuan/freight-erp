/* FreightFlow PWA Service Worker */

const CACHE_NAME = 'freightflow-v1'
const API_CACHE = 'freightflow-api-v1'

// 预缓存核心页面资源（安装时缓存）
const PRECACHE_URLS = [
  '/',
  '/login',
  '/dashboard',
  '/orders',
  '/manifest.json',
]

// ─── Install: 预缓存静态资源 ──────────────────────────────

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => {
      console.log('[SW] Precaching core resources')
      return cache.addAll(PRECACHE_URLS)
    })
  )
  self.skipWaiting() // 安装后立即激活
})

// ─── Activate: 清理旧缓存 ──────────────────────────────

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) => {
      return Promise.all(
        keys.filter((key) => key !== CACHE_NAME && key !== API_CACHE)
          .map((key) => {
            console.log('[SW] Deleting old cache:', key)
            return caches.delete(key)
          })
      )
    })
  )
  self.clients.claim() // 立即接管所有客户端
})

// ─── Fetch: Cache First (静态) / Stale-While-Revalidate (API) ──

self.addEventListener('fetch', (event) => {
  const url = new URL(event.request.url)

  // API 请求：Stale While Revalidate
  if (url.pathname.startsWith('/api/')) {
    event.respondWith(
      caches.open(API_CACHE).then((cache) => {
        return cache.match(event.request).then((cached) => {
          const fetchPromise = fetch(event.request)
            .then((response) => {
              if (response && response.status === 200) {
                cache.put(event.request, response.clone())
              }
              return response
            })
            .catch(() => {
              // 网络失败时返回缓存
              return cached || new Response('Offline', {
                status: 503,
                statusText: 'Service Unavailable',
              })
            })
          // 先返回缓存（如果有），后台更新
          return cached || fetchPromise
        })
      })
    )
    return
  }

  // 静态资源：Cache First
  if (
    event.request.destination === 'script' ||
    event.request.destination === 'style' ||
    event.request.destination === 'font' ||
    event.request.destination === 'image'
  ) {
    event.respondWith(
      caches.match(event.request).then((cached) => {
        return cached || fetch(event.request).then((response) => {
          if (response && response.status === 200) {
            const responseToCache = response.clone()
            caches.open(CACHE_NAME).then((cache) => {
              cache.put(event.request, responseToCache)
            })
          }
          return response
        })
      })
    )
    return
  }

  // HTML 导航：Network First（确保拿到最新页面）
  if (event.request.mode === 'navigate') {
    event.respondWith(
      fetch(event.request)
        .then((response) => response)
        .catch(() => caches.match('/')) // 离线时返回首页
    )
    return
  }

  // 其他请求：直接使用网络
  event.respondWith(fetch(event.request))
})
