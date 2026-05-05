import { ref, computed, onMounted, onUnmounted } from 'vue'

interface Notification {
  id: string
  type: 'order' | 'invoice' | 'shipment' | 'document' | 'system'
  title: string
  message: string
  time: string
  read: boolean
}

const wsUrl = ref<string>('')
const ws = ref<WebSocket | null>(null)
const status = ref<'connected' | 'disconnected' | 'connecting'>('disconnected')
const notifications = ref<Notification[]>([])
const unreadCount = computed(() => notifications.value.filter(n => !n.read).length)

let reconnectTimer: ReturnType<typeof setTimeout> | null = null
const MAX_RECONNECT_DELAY = 30000
let reconnectDelay = 1000

export function useWebSocket() {
  const connect = () => {
    const token = localStorage.getItem('token')
    if (!token) return

    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    wsUrl.value = `${protocol}//${window.location.host}/ws?token=${token}`

    status.value = 'connecting'

    try {
      ws.value = new WebSocket(wsUrl.value)
    } catch (e) {
      console.error('WebSocket connection failed:', e)
      scheduleReconnect()
      return
    }

    ws.value.onopen = () => {
      console.log('[WS] Connected')
      status.value = 'connected'
      reconnectDelay = 1000 // Reset delay on successful connection
    }

    ws.value.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data)
        const notification: Notification = {
          id: `notif_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`,
          type: data.type || 'system',
          title: data.title || '系统通知',
          message: data.message || JSON.stringify(data),
          time: new Date().toLocaleString('zh-CN'),
          read: false,
        }
        notifications.value.unshift(notification)
        // Keep max 50 notifications
        if (notifications.value.length > 50) {
          notifications.value = notifications.value.slice(0, 50)
        }
      } catch (e) {
        console.error('[WS] Parse error:', e)
      }
    }

    ws.value.onerror = (event) => {
      console.error('[WS] Error:', event)
    }

    ws.value.onclose = (event) => {
      console.log(`[WS] Closed (${event.code})`)
      status.value = 'disconnected'
      if (!event.wasClean) {
        scheduleReconnect()
      }
    }
  }

  const scheduleReconnect = () => {
    if (reconnectTimer) clearTimeout(reconnectTimer)
    reconnectTimer = setTimeout(() => {
      console.log(`[WS] Reconnecting in ${reconnectDelay}ms...`)
      reconnectDelay = Math.min(reconnectDelay * 2, MAX_RECONNECT_DELAY)
      connect()
    }, reconnectDelay)
  }

  const disconnect = () => {
    if (reconnectTimer) clearTimeout(reconnectTimer)
    if (ws.value) {
      ws.value.close(1000, 'Client disconnect')
      ws.value = null
    }
    status.value = 'disconnected'
  }

  const markAllRead = () => {
    notifications.value.forEach(n => n.read = true)
  }

  const removeNotification = (id: string) => {
    notifications.value = notifications.value.filter(n => n.id !== id)
  }

  onMounted(connect)
  onUnmounted(disconnect)

  return {
    status,
    notifications,
    unreadCount,
    markAllRead,
    removeNotification,
    disconnect,
    reconnect: connect,
  }
}
