<template>
  <div id="app-root">
    <!-- Offline Banner -->
    <transition name="slide-down">
      <div v-if="showOfflineBanner" class="offline-banner">
        <el-icon><WarningFilled /></el-icon>
        <span>离线模式 — 部分功能可能不可用</span>
      </div>
    </transition>

    <!-- Reconnect Toast -->
    <transition name="fade">
      <div v-if="showReconnectToast" class="reconnect-toast">
        <el-icon><Check /></el-icon>
        <span>已重新连接</span>
      </div>
    </transition>

    <!-- Error boundary fallback -->
    <div v-if="hasError" class="error-page">
      <div style="text-align:center; padding: 60px 20px;">
        <div style="font-size: 48px; margin-bottom: 16px;">⚠️</div>
        <h2>页面加载出错</h2>
        <p style="color: #909399; max-width: 500px; margin: 0 auto 20px;">{{ errorMsg }}</p>
        <el-button type="primary" @click="reloadPage">重新加载</el-button>
        <el-button @click="goLogin" style="margin-left: 12px;">返回登录</el-button>
      </div>
    </div>

    <template v-else>
      <router-view />

      <!-- Mobile Bottom Navigation (hide on login) -->
      <BottomNav v-if="!isLoginPage" />

      <!-- PWA Install Prompt (hide on login) -->
      <PwaInstallPrompt v-if="!isLoginPage" />
    </template>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, provide } from 'vue'
import { useRoute } from 'vue-router'
import { WarningFilled, Check } from '@element-plus/icons-vue'
import { useOnlineStatus } from '@/composables/useOnlineStatus'
import BottomNav from '@/components/common/BottomNav.vue'
import PwaInstallPrompt from '@/components/common/PwaInstallPrompt.vue'

const route = useRoute()
const hasError = ref(false)
const errorMsg = ref('')

// Error boundary provider pattern
provide('app-error', { hasError, errorMsg })

const isLoginPage = computed(() => route.path === '/login')

function reloadPage() {
  hasError.value = false
  window.location.reload()
}
function goLogin() {
  hasError.value = false
  window.location.href = '/login'
}

const { showOfflineBanner, showReconnectToast } = useOnlineStatus()
</script>

<style>
html, body {
  margin: 0;
  padding: 0;
  height: 100%;
}
#app-root {
  height: 100%;
  display: flex;
  flex-direction: column;
}

/* Offline Banner */
.offline-banner {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  z-index: 9999;
  background: #e6a23c;
  color: #fff;
  text-align: center;
  padding: 8px 16px;
  font-size: 13px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.15);
}

.reconnect-toast {
  position: fixed;
  top: 40px;
  left: 50%;
  transform: translateX(-50%);
  z-index: 9999;
  background: #67c23a;
  color: #fff;
  padding: 8px 20px;
  border-radius: 20px;
  font-size: 13px;
  display: flex;
  align-items: center;
  gap: 6px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
}

/* Transitions */
.slide-down-enter-active,
.slide-down-leave-active {
  transition: transform 0.3s ease;
}
.slide-down-enter-from,
.slide-down-leave-to {
  transform: translateY(-100%);
}
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.3s ease;
}
.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}

/* Error page */
.error-page {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #f5f7fa;
}
</style>
