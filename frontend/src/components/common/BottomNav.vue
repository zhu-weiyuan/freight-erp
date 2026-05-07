<template>
  <div class="bottom-nav" v-if="isVisible">
    <div
      v-for="tab in tabs"
      :key="tab.path"
      class="nav-item"
      :class="{ active: isActive(tab.path) }"
      @click="$router.push(tab.path)"
    >
      <el-icon :size="22">
        <component :is="tab.icon" />
      </el-icon>
      <span class="nav-label">{{ tab.label }}</span>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted } from 'vue'
import { useRoute } from 'vue-router'
import {
  Odometer, List, Van, DataAnalysis, User,
} from '@element-plus/icons-vue'

const route = useRoute()
const isVisible = ref(false)

const tabs = [
  { path: '/dashboard', label: '首页', icon: 'Odometer' },
  { path: '/orders', label: '订单', icon: 'List' },
  { path: '/shipments', label: '货运', icon: 'Van' },
  { path: '/reports', label: '报表', icon: 'DataAnalysis' },
  { path: '/customers', label: '客户', icon: 'User' },
]

const isActive = (path: string) => {
  return route.path === path || route.path.startsWith(path + '/')
}

const checkMobile = () => {
  isVisible.value = window.innerWidth < 768
}

onMounted(() => {
  checkMobile()
  window.addEventListener('resize', checkMobile)
})

onUnmounted(() => {
  window.removeEventListener('resize', checkMobile)
})
</script>

<style scoped>
.bottom-nav {
  position: fixed;
  bottom: 0;
  left: 0;
  right: 0;
  z-index: 1000;
  display: flex;
  background: #fff;
  border-top: 1px solid #e6e6e6;
  box-shadow: 0 -2px 10px rgba(0, 0, 0, 0.05);
  height: 56px;
}

.nav-item {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
  color: #909399;
  font-size: 10px;
  cursor: pointer;
  transition: color 0.2s;
  -webkit-tap-highlight-color: transparent;
  user-select: none;
}

.nav-item:active {
  background: #f5f7fa;
}

.nav-item.active {
  color: #409eff;
}

.nav-label {
  font-size: 10px;
  line-height: 1;
}
</style>
