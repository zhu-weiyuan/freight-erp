<template>
  <el-container class="layout">
    <!-- Desktop sidebar -->
    <el-aside :width="isCollapse ? '64px' : '220px'" class="aside desktop-only">
      <div class="logo">
        <span v-if="!isCollapse">FreightFlow</span>
        <span v-else>FF</span>
      </div>
      <el-menu
        :default-active="activeMenu"
        :collapse="isCollapse"
        router
        background-color="#304156"
        text-color="#bfcbd9"
        active-text-color="#409eff"
      >
        <menu-items />
      </el-menu>
    </el-aside>

    <!-- Mobile drawer -->
    <el-drawer v-model="mobileMenuVisible" direction="ltr" size="280px" :with-header="false">
      <div class="drawer-logo"><span>FreightFlow ERP</span></div>
      <el-menu
        :default-active="activeMenu"
        router
        background-color="#304156"
        text-color="#bfcbd9"
        active-text-color="#409eff"
        @select="mobileMenuVisible = false"
      >
        <menu-items />
      </el-menu>
    </el-drawer>
    <div v-if="mobileMenuVisible" class="drawer-overlay" @click="mobileMenuVisible = false"></div>

    <el-container>
      <el-header class="header">
        <div class="header-left">
          <el-icon class="collapse-btn mobile-only" @click="mobileMenuVisible = true"><Menu /></el-icon>
          <el-icon class="collapse-btn desktop-only" @click="isCollapse = !isCollapse">
            <Fold v-if="!isCollapse" /><Expand v-else />
          </el-icon>
          <el-breadcrumb separator="/" class="desktop-only">
            <el-breadcrumb-item>{{ currentTitle }}</el-breadcrumb-item>
          </el-breadcrumb>
          <span class="mobile-title mobile-only">{{ currentTitle }}</span>
        </div>
        <div class="header-right">
          <NotificationBell />
          <el-dropdown @command="handleCommand">
            <span class="user-info">
              <el-icon><User /></el-icon>
              <span class="desktop-only">{{ userStore.userInfo?.full_name || userStore.userInfo?.username }}</span>
              <el-icon class="desktop-only"><ArrowDown /></el-icon>
            </span>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="logout">退出登录</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </el-header>
      <el-main class="main"><router-view /></el-main>
    </el-container>
  </el-container>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
import { useRoute } from 'vue-router'
import { useUserStore } from '@/stores/user'
import { Odometer, User, List, Money, Van, Document, Files, DocumentCopy, DataAnalysis, Suitcase, PriceTag, Fold, Expand, ArrowDown, Menu } from '@element-plus/icons-vue'
import NotificationBell from '@/components/NotificationBell.vue'

// Reusable menu items component
const MenuItems = {
  components: { Odometer, User, List, Money, Van, Document, Files, DocumentCopy, DataAnalysis, Suitcase, PriceTag },
  props: ['isSuperAdmin'],
  template: `
    <el-menu-item index="/dashboard"><el-icon><Odometer/></el-icon><template #title>仪表盘</template></el-menu-item>
    <el-menu-item index="/customers"><el-icon><User/></el-icon><template #title>客户管理</template></el-menu-item>
    <el-menu-item index="/orders"><el-icon><List/></el-icon><template #title>订单管理</template></el-menu-item>
    <el-menu-item index="/billing"><el-icon><Money/></el-icon><template #title>费用结算</template></el-menu-item>
    <el-menu-item index="/charge-templates"><el-icon><PriceTag/></el-icon><template #title>费用模板</template></el-menu-item>
    <el-menu-item index="/shipments"><el-icon><Van/></el-icon><template #title>船期管理</template></el-menu-item>
    <el-menu-item index="/invoices"><el-icon><Document/></el-icon><template #title>发票管理</template></el-menu-item>
    <el-menu-item index="/documents"><el-icon><Files/></el-icon><template #title>单证管理</template></el-menu-item>
    <el-menu-item index="/audit"><el-icon><DocumentCopy/></el-icon><template #title>审计日志</template></el-menu-item>
    <el-menu-item index="/reports"><el-icon><DataAnalysis/></el-icon><template #title>数据分析</template></el-menu-item>
    <el-menu-item v-if="isSuperAdmin" index="/tenants"><el-icon><Suitcase/></el-icon><template #title>租户管理</template></el-menu-item>
  `,
}

const route = useRoute()
const userStore = useUserStore()
const isCollapse = ref(false)
const mobileMenuVisible = ref(false)

onMounted(() => { window.addEventListener('resize', () => { if (window.innerWidth <= 768) isCollapse.value = true }) })
onBeforeUnmount(() => { window.removeEventListener('resize', () => {}) })

const activeMenu = computed(() => route.path)
const currentTitle = computed(() => (route.meta.title as string) || 'FreightFlow')
const isSuperAdmin = computed(() => userStore.userInfo?.role === 'super_admin')

const handleCommand = (cmd: string) => { if (cmd === 'logout') userStore.logout() }
</script>

<style scoped>
.layout { height: 100vh; }
.aside { background-color: #304156; transition: width 0.3s; overflow: hidden; }
.logo { height: 60px; line-height: 60px; text-align: center; color: #fff; font-size: 20px; font-weight: bold; background-color: #2b3a49; }
.drawer-logo { padding: 16px; color: #fff; font-size: 18px; font-weight: bold; background-color: #2b3a49; }
.header { display: flex; align-items: center; justify-content: space-between; border-bottom: 1px solid #e6e6e6; background: #fff; padding: 0 16px; height: 50px; }
.header-left { display: flex; align-items: center; gap: 12px; }
.collapse-btn { cursor: pointer; font-size: 20px; }
.header-right { display: flex; align-items: center; gap: 12px; }
.user-info { display: flex; align-items: center; gap: 4px; cursor: pointer; color: #606266; }
.mobile-title { font-size: 15px; font-weight: 500; color: #303133; }
.main { background: #f0f2f5; padding: 16px; }
.drawer-overlay { position: fixed; inset: 0; background: rgba(0,0,0,0.5); z-index: 1999; }

.mobile-only { display: none !important; }
.desktop-only { display: flex !important; }
@media (max-width: 768px) {
  .mobile-only { display: inline-flex !important; }
  .desktop-only { display: none !important; }
  .main { padding: 8px; }
  .header { padding: 0 8px; height: 48px; }
}
</style>

<style>
@media (max-width: 768px) {
  .el-table { font-size: 12px; }
  .el-table th, .el-table td { padding: 6px 3px !important; }
  .el-card__header { padding: 8px 10px !important; }
  .el-card__body { padding: 10px !important; }
  .el-form--inline .el-form-item { margin-right: 0; width: 100%; margin-bottom: 8px; }
  .el-pagination { justify-content: center; flex-wrap: wrap; }
  .el-dialog { width: 95% !important; max-width: 95%; }
}
</style>
