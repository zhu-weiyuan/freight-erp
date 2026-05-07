<template>
  <transition name="slide-up">
    <div v-if="showPrompt" class="pwa-prompt">
      <div class="pwa-content">
        <div class="pwa-icon">
          <el-icon :size="28"><Download /></el-icon>
        </div>
        <div class="pwa-text">
          <div class="pwa-title">添加到主屏幕</div>
          <div class="pwa-desc">将 FreightFlow 添加到手机桌面，快速访问</div>
        </div>
        <el-button type="primary" size="small" round @click="installApp">安装</el-button>
        <el-icon class="pwa-close" @click="dismiss"><Close /></el-icon>
      </div>
    </div>
  </transition>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted } from 'vue'
import { Download, Close } from '@element-plus/icons-vue'

const showPrompt = ref(false)
let deferredPrompt: any = null
const DISMISSED_KEY = 'pwa-prompt-dismissed'

onMounted(() => {
  // Don't show if already dismissed or installed
  if (localStorage.getItem(DISMISSED_KEY)) return

  // Check if already installed (standalone display mode)
  if (window.matchMedia('(display-mode: standalone)').matches) return

  // Listen for beforeinstallprompt
  window.addEventListener('beforeinstallprompt', handleBeforeInstallPrompt)

  // Show after delay if event fires
  setTimeout(() => {
    if (deferredPrompt && !localStorage.getItem(DISMISSED_KEY)) {
      showPrompt.value = true
    }
  }, 10_000) // Show after 10s of usage
})

onUnmounted(() => {
  window.removeEventListener('beforeinstallprompt', handleBeforeInstallPrompt)
})

const handleBeforeInstallPrompt = (e: Event) => {
  e.preventDefault()
  deferredPrompt = e
}

const installApp = async () => {
  if (!deferredPrompt) return

  deferredPrompt.prompt()
  const { outcome } = await deferredPrompt.userChoice

  if (outcome === 'accepted') {
    console.log('[PWA] User accepted install')
  }

  deferredPrompt = null
  showPrompt.value = false
}

const dismiss = () => {
  showPrompt.value = false
  localStorage.setItem(DISMISSED_KEY, 'true')
}
</script>

<style scoped>
.pwa-prompt {
  position: fixed;
  bottom: 70px;
  left: 16px;
  right: 16px;
  z-index: 999;
  max-width: 400px;
  margin: 0 auto;
}

.pwa-content {
  display: flex;
  align-items: center;
  gap: 12px;
  background: #fff;
  border-radius: 12px;
  padding: 14px 16px;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.15);
  position: relative;
}

.pwa-icon {
  width: 44px;
  height: 44px;
  border-radius: 10px;
  background: linear-gradient(135deg, #409eff, #66b1ff);
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  flex-shrink: 0;
}

.pwa-text {
  flex: 1;
  min-width: 0;
}

.pwa-title {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 2px;
}

.pwa-desc {
  font-size: 12px;
  color: #909399;
  line-height: 1.3;
}

.pwa-close {
  position: absolute;
  top: 4px;
  right: 4px;
  cursor: pointer;
  color: #c0c4cc;
  font-size: 16px;
}

/* Only show on mobile */
@media (min-width: 769px) {
  .pwa-prompt { display: none; }
}

/* Transitions */
.slide-up-enter-active,
.slide-up-leave-active {
  transition: transform 0.3s ease, opacity 0.3s ease;
}
.slide-up-enter-from,
.slide-up-leave-to {
  transform: translateY(20px);
  opacity: 0;
}
</style>
