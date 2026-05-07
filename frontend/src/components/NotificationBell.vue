<template>
  <div class="notification-bell">
    <el-badge :value="unreadCount" :hidden="unreadCount === 0" :max="99" class="bell-badge">
      <span class="bell-btn" @click="showPanel = !showPanel">
        <el-icon><Bell /></el-icon>
      </span>
    </el-badge>

    <!-- Status indicator -->
    <span class="ws-status" :class="status" @click="handleStatusClick">
      {{ statusText }}
    </span>

    <!-- Notification panel -->
    <transition name="slide-down">
      <div v-if="showPanel" class="notification-panel">
        <div class="panel-header">
          <span>通知中心</span>
          <div class="header-actions">
            <el-button size="small" text @click="markAllRead" v-if="unreadCount > 0">
              全部已读
            </el-button>
            <el-button size="small" text @click="clearAll">清空</el-button>
          </div>
        </div>

        <div class="panel-body" ref="panelBodyRef">
          <div v-if="notifications.length === 0" class="empty-state">
            <el-icon><ChatDotRound /></el-icon>
            <p>暂无通知</p>
          </div>

          <div
            v-for="notif in notifications"
            :key="notif.id"
            class="notification-item"
            :class="{ unread: !notif.read }"
            @click="onNotificationClick(notif)"
          >
            <el-icon class="notif-icon" :class="`icon-${notif.type}`">
              <component :is="typeIcon[notif.type]" />
            </el-icon>
            <div class="notif-content">
              <div class="notif-title">{{ notif.title }}</div>
              <div class="notif-message">{{ notif.message }}</div>
            </div>
            <div class="notif-meta">
              <span class="notif-time">{{ notif.time }}</span>
              <el-icon class="delete-icon" @click.stop="removeNotification(notif.id)">
                <Close />
              </el-icon>
            </div>
          </div>
        </div>

        <div class="panel-footer">
          <el-button text style="width: 100%" @click="showPanel = false">关闭</el-button>
        </div>
      </div>
    </transition>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useWebSocket } from '@/composables/useWebSocket'
import {
  Bell, ChatDotRound, Close,
} from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'

const showPanel = ref(false)

const {
  status,
  notifications,
  unreadCount,
  markAllRead,
  removeNotification,
} = useWebSocket()

const statusText = computed(() => {
  switch (status.value) {
    case 'connected': return '实时连接'
    case 'connecting': return '连接中...'
    case 'disconnected': return '已断开'
    default: return ''
  }
})

const typeIcon: Record<string, string> = {
  order: 'Box',
  invoice: 'Money',
  shipment: 'Van',
  document: 'Document',
  system: 'InfoFilled',
}

const handleStatusClick = () => {
  if (status.value === 'disconnected') {
    ElMessage.info('正在重连...')
  }
}

const clearAll = () => {
  notifications.value = []
}

const onNotificationClick = (notif: any) => {
  notif.read = true
  // Could navigate to related page based on type
}

// Close panel when clicking outside
const handleClickOutside = (e: MouseEvent) => {
  const target = e.target as HTMLElement
  if (!target.closest('.notification-bell')) {
    showPanel.value = false
  }
}

onMounted(() => {
  document.addEventListener('click', handleClickOutside)
})
onUnmounted(() => {
  document.removeEventListener('click', handleClickOutside)
})
</script>

<style scoped>
.notification-bell {
  position: relative;
  display: flex;
  align-items: center;
  gap: 8px;
}

.bell-badge {
  display: inline-block;
}
.bell-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  color: #606266;
  transition: color 0.2s;
  font-size: 20px;
}
.bell-btn:hover {
  color: #409eff;
}

.ws-status {
  font-size: 12px;
  cursor: pointer;
  padding: 2px 6px;
  border-radius: 3px;
}
.ws-status.connected { color: #67c23a; }
.ws-status.connecting { color: #e6a23c; }
.ws-status.disconnected { color: #f56c6c; }

/* Panel */
.notification-panel {
  position: absolute;
  top: 40px;
  right: -10px;
  width: 380px;
  max-height: 500px;
  background: #fff;
  border-radius: 8px;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.15);
  z-index: 1000;
  display: flex;
  flex-direction: column;
}

.panel-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 16px;
  border-bottom: 1px solid #ebeef5;
  font-weight: bold;
  font-size: 14px;
}

.header-actions {
  display: flex;
  gap: 8px;
}

.panel-body {
  flex: 1;
  overflow-y: auto;
  min-height: 100px;
  max-height: 350px;
}

.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 40px 20px;
  color: #909399;
}
.empty-state .el-icon {
  font-size: 48px;
  margin-bottom: 12px;
}

.notification-item {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 12px 16px;
  cursor: pointer;
  transition: background 0.2s;
  border-bottom: 1px solid #f2f3f5;
}
.notification-item:hover {
  background: #f5f7fa;
}
.notification-item.unread {
  background: #ecf5ff;
}

.notif-icon {
  font-size: 18px;
  flex-shrink: 0;
  margin-top: 2px;
}
.icon-order { color: #409eff; }
.icon-invoice { color: #67c23a; }
.icon-shipment { color: #e6a23c; }
.icon-document { color: #909399; }
.icon-system { color: #909399; }

.notif-content {
  flex: 1;
  min-width: 0;
}
.notif-title {
  font-size: 13px;
  font-weight: bold;
  color: #303133;
  margin-bottom: 2px;
}
.notif-message {
  font-size: 12px;
  color: #606266;
  line-height: 1.4;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.notif-meta {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 4px;
  flex-shrink: 0;
}
.notif-time {
  font-size: 11px;
  color: #909399;
}
.delete-icon {
  font-size: 14px;
  color: #c0c4cc;
  cursor: pointer;
}
.delete-icon:hover {
  color: #f56c6c;
}

.panel-footer {
  border-top: 1px solid #ebeef5;
  padding: 8px;
}

/* Transition */
.slide-down-enter-active,
.slide-down-leave-active {
  transition: all 0.2s ease;
}
.slide-down-enter-from,
.slide-down-leave-to {
  opacity: 0;
  transform: translateY(-10px);
}
</style>
