import { createRouter, createWebHistory } from 'vue-router'
import type { RouteRecordRaw } from 'vue-router'

const routes: RouteRecordRaw[] = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('@/views/auth/Login.vue'),
    meta: { title: '登录', public: true },
  },
  {
    path: '/',
    component: () => import('@/layouts/MainLayout.vue'),
    redirect: '/dashboard',
    children: [
      {
        path: 'dashboard',
        name: 'Dashboard',
        component: () => import('@/views/dashboard/Dashboard.vue'),
        meta: { title: '仪表盘', icon: 'Odometer' },
      },
      {
        path: 'customers',
        name: 'Customers',
        component: () => import('@/views/customers/CustomerList.vue'),
        meta: { title: '客户管理', icon: 'User' },
      },
      {
        path: 'customers/:id',
        name: 'CustomerDetail',
        component: () => import('@/views/customers/CustomerDetail.vue'),
        meta: { title: '客户详情', hidden: true },
      },
      {
        path: 'orders',
        name: 'Orders',
        component: () => import('@/views/orders/OrderList.vue'),
        meta: { title: '订单管理', icon: 'List' },
      },
      {
        path: 'orders/:id',
        name: 'OrderDetail',
        component: () => import('@/views/orders/OrderDetail.vue'),
        meta: { title: '订单详情', hidden: true },
      },
      {
        path: 'billing',
        name: 'Billing',
        component: () => import('@/views/billing/BillingList.vue'),
        meta: { title: '费用结算', icon: 'Money' },
      },
      {
        path: 'charge-templates',
        name: 'ChargeTemplates',
        component: () => import('@/views/billing/ChargeTemplateList.vue'),
        meta: { title: '费用模板', icon: 'PriceTag' },
      },
      {
        path: 'exchange-rates',
        name: 'ExchangeRates',
        component: () => import('@/views/billing/ExchangeRateList.vue'),
        meta: { title: '汇率管理', icon: 'Coin' },
      },
      {
        path: 'shipments',
        name: 'Shipments',
        component: () => import('@/views/shipments/ScheduleList.vue'),
        meta: { title: '船期管理', icon: 'Ship' },
      },
      {
        path: 'invoices',
        name: 'Invoices',
        component: () => import('@/views/invoices/InvoiceList.vue'),
        meta: { title: '发票管理', icon: 'Document' },
      },
      {
        path: 'documents',
        name: 'Documents',
        component: () => import('@/views/documents/DocumentsList.vue'),
        meta: { title: '单证管理', icon: 'Files' },
      },
      {
        path: 'search',
        name: 'Search',
        component: () => import('@/views/search/Search.vue'),
        meta: { title: '全局搜索', icon: 'Search' },
      },
      {
        path: 'audit',
        name: 'AuditLog',
        component: () => import('@/views/audit/AuditLog.vue'),
        meta: { title: '审计日志', icon: 'Document' },
      },
      {
        path: 'tenants',
        name: 'Tenants',
        component: () => import('@/views/tenants/TenantList.vue'),
        meta: { title: '租户管理', icon: 'OfficeBuilding' },
      },
      {
        path: 'tenants/:id',
        name: 'TenantDetail',
        component: () => import('@/views/tenants/TenantDetail.vue'),
        meta: { title: '租户详情', hidden: true },
      },
      // ─── Reports ──────────────────────────────
      {
        path: 'reports',
        name: 'Reports',
        component: () => import('@/views/reports/ReportList.vue'),
        meta: { title: '数据分析', icon: 'DataAnalysis' },
      },
      {
        path: 'reports/customer-revenue',
        name: 'CustomerRevenue',
        component: () => import('@/views/reports/CustomerRevenue.vue'),
        meta: { title: '客户收入分析', hidden: true },
      },
      {
        path: 'reports/route-volume',
        name: 'RouteVolume',
        component: () => import('@/views/reports/RouteVolume.vue'),
        meta: { title: '航线货量分析', hidden: true },
      },
      {
        path: 'reports/profit-analysis',
        name: 'ProfitAnalysis',
        component: () => import('@/views/reports/ProfitAnalysis.vue'),
        meta: { title: '利润分析', hidden: true },
      },
      {
        path: 'reports/monthly-summary',
        name: 'MonthlySummary',
        component: () => import('@/views/reports/MonthlySummary.vue'),
        meta: { title: '月度业务汇总', hidden: true },
      },
      {
        path: 'notifications',
        name: 'Notifications',
        component: () => import('@/views/notifications/NotificationCenter.vue'),
        meta: { title: '通知中心', icon: 'Bell' },
      },
    ],
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

// Navigation guard
router.beforeEach(async (to, _from, next) => {
  const token = localStorage.getItem('token')
  if (!to.meta.public && !token) {
    return next({ path: '/login', replace: true })
  }
  if (to.path === '/login' && token) {
    return next({ path: '/', replace: true })
  }
  if (token && to.path !== '/login') {
    try {
      const { useUserStore } = await import('@/stores/user')
      // Pinia may not be ready during HMR — guard against it
      const userStore = useUserStore()
      if (userStore && !userStore.userInfo) {
        await userStore.fetchUserInfo()
      }
    } catch (e: any) {
      // If error is NOT a Pinia initialization error, treat as auth failure
      const msg = String(e)
      if (!msg.includes('getActivePinia') && !msg.includes('Pinia')) {
        localStorage.removeItem('token')
        return next({ path: '/login', replace: true })
      }
    }
  }
  return next()
})

export default router
