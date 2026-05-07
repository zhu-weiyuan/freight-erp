import { createApp } from 'vue'
import { createPinia } from 'pinia'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import { ElMessage } from 'element-plus'

import '@/assets/mobile.css'

import App from './App.vue'
import router from './router'

const app = createApp(App)

app.use(createPinia())
app.use(router)
app.use(ElementPlus, { locale: zhCn })

// Global error handler — prevent white screen on component errors
app.config.errorHandler = (err, instance, info) => {
  console.error('[Vue Error]', err)
  console.error('[Component]', instance?.$?.type?.__name || 'unknown')
  console.error('[Info]', info)
  
  // Show user-friendly error message
  const msg = (err as Error).message || String(err)
  if (!msg.includes('Chunk') && !msg.includes('Failed to fetch')) {
    ElMessage.error(`页面加载失败: ${msg.slice(0, 100)}`)
  }
}

app.mount('#app')

// ─── Service Worker Registration (PWA) ──────────────────────
// Disabled in dev to avoid HMR conflicts
if (import.meta.env.PROD && 'serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js').then(
      (registration) => {
        console.log('[SW] Registered:', registration.scope)
        setInterval(() => registration.update(), 60_000)
      },
      (err) => {
        console.warn('[SW] Registration failed:', err)
      },
    )
  })
}
