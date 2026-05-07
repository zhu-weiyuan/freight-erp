import { ref, onMounted, onUnmounted } from 'vue'

export function useOnlineStatus() {
  const isOnline = ref(typeof navigator !== 'undefined' ? navigator.onLine : true)
  const showOfflineBanner = ref(false)
  const showReconnectToast = ref(false)

  let reconnectTimer: ReturnType<typeof setTimeout> | null = null

  const handleOnline = () => {
    isOnline.value = true
    showOfflineBanner.value = false
    // Show reconnection toast for 3s
    showReconnectToast.value = true
    if (reconnectTimer) clearTimeout(reconnectTimer)
    reconnectTimer = setTimeout(() => {
      showReconnectToast.value = false
    }, 3000)
  }

  const handleOffline = () => {
    isOnline.value = false
    showOfflineBanner.value = true
    showReconnectToast.value = false
  }

  onMounted(() => {
    window.addEventListener('online', handleOnline)
    window.addEventListener('offline', handleOffline)
    // Initial check
    if (!navigator.onLine) {
      handleOffline()
    }
  })

  onUnmounted(() => {
    window.removeEventListener('online', handleOnline)
    window.removeEventListener('offline', handleOffline)
    if (reconnectTimer) clearTimeout(reconnectTimer)
  })

  return { isOnline, showOfflineBanner, showReconnectToast }
}
