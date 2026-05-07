import { createApp } from 'vue'
import { createPinia } from 'pinia'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'
import zhCn from 'element-plus/es/locale/lang/zh-cn'

import '@/assets/mobile.css'

import App from './App.vue'
import { RouterView, RouterLink } from 'vue-router'
import router from './router'

const app = createApp(App)

app.use(createPinia())
app.use(router)
app.use(ElementPlus, { locale: zhCn })

// Explicitly register router components
app.component('RouterView', RouterView)
app.component('RouterLink', RouterLink)

app.mount('#app')

// ─── Service Worker Registration (PWA) ──────────────────────
if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js').then(
      (registration) => {
        console.log('[SW] Registered:', registration.scope)
        // Check for updates every 60s
        setInterval(() => registration.update(), 60_000)
      },
      (err) => {
        console.warn('[SW] Registration failed:', err)
      },
    )
  })
}
