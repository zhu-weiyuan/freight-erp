<template>
  <div class="page">
    <el-tabs v-model="activeTab" type="card" @tab-change="onTabChange">
      <el-tab-pane label="租户列表" name="list" />
      <el-tab-pane label="配额管理" name="quota" />
    </el-tabs>

    <!-- ─── 租户列表 Tab ─────────────────────────────────── -->
    <template v-if="activeTab === 'list'">
      <div class="page-header">
        <h2>租户管理</h2>
        <el-button type="primary" @click="showCreateDialog">新建租户</el-button>
      </div>

      <!-- 筛选栏 -->
      <el-card shadow="never" style="margin-bottom: 16px;">
        <el-form inline>
          <el-form-item label="状态">
            <el-select v-model="filters.status" clearable size="small" placeholder="全部" style="width: 120px;">
              <el-option label="正常" value="active" />
              <el-option label="暂停" value="suspended" />
              <el-option label="已取消" value="cancelled" />
            </el-select>
          </el-form-item>
          <el-form-item label="套餐">
            <el-select v-model="filters.plan" clearable size="small" placeholder="全部" style="width: 120px;">
              <el-option label="免费版" value="free" />
              <el-option label="基础版" value="basic" />
              <el-option label="专业版" value="pro" />
              <el-option label="企业版" value="enterprise" />
            </el-select>
          </el-form-item>
          <el-form-item>
            <el-button type="primary" @click="fetchData" :loading="loading">查询</el-button>
            <el-button @click="resetFilters">重置</el-button>
          </el-form-item>
        </el-form>
      </el-card>

      <!-- 租户列表 -->
      <el-card shadow="never">
        <el-table :data="tenants" stripe border v-loading="loading" style="width: 100%;">
          <el-table-column prop="id" label="ID" width="60" align="center" />
          <el-table-column prop="name" label="公司名称" min-width="150" />
          <el-table-column prop="slug" label="标识" width="120" />
          <el-table-column prop="plan" label="套餐" width="90" align="center">
            <template #default="{ row }">
              <el-tag :type="planTagType(row.plan)" size="small">{{ planLabel(row.plan) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="status" label="状态" width="80" align="center">
            <template #default="{ row }">
              <el-tag :type="statusTagType(row.status)" size="small">{{ statusLabel(row.status) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="用户数" width="80" align="center">
            <template #default="{ row }">
              {{ statsMap[row.id]?.user_count ?? '-' }}
            </template>
          </el-table-column>
          <el-table-column label="订单配额" width="100" align="center">
            <template #default="{ row }">
              {{ row.max_orders_per_month ?? '∞' }}
            </template>
          </el-table-column>
          <el-table-column prop="contact_email" label="联系邮箱" min-width="140" />
          <el-table-column label="操作" width="180" align="center" fixed="right">
            <template #default="{ row }">
              <el-button size="small" link type="primary" @click="viewDetail(row.id)">详情</el-button>
              <el-button size="small" link type="warning" @click="editTenant(row)">编辑</el-button>
              <el-popconfirm
                title="确定删除该租户？"
                confirm-button-text="确定"
                cancel-button-text="取消"
                @confirm="handleDelete(row.id)"
              >
                <template #reference>
                  <el-button size="small" link type="danger">删除</el-button>
                </template>
              </el-popconfirm>
            </template>
          </el-table-column>
        </el-table>

        <!-- 分页 -->
        <div class="pagination-wrap">
          <el-pagination
            v-model:current-page="page"
            :page-size="pageSize"
            :total="total"
            layout="total, prev, pager, next"
            small
            @current-change="fetchData"
          />
        </div>
      </el-card>

      <!-- 创建/编辑对话框 -->
      <el-dialog
        v-model="dialogVisible"
        :title="isEdit ? '编辑租户' : '新建租户'"
        width="520px"
        destroy-on-close
      >
        <el-form ref="formRef" :model="form" :rules="rules" label-width="90px">
          <el-form-item label="公司名称" prop="name">
            <el-input v-model="form.name" placeholder="输入公司名称" maxlength="100" />
          </el-form-item>
          <el-form-item label="标识" prop="slug" v-if="!isEdit">
            <el-input v-model="form.slug" placeholder="自动生成（可选）" maxlength="50" />
          </el-form-item>
          <el-form-item label="套餐" prop="plan">
            <el-select v-model="form.plan" style="width: 100%;">
              <el-option label="免费版 (5用户/100订单)" value="free" />
              <el-option label="基础版 (20用户/1000订单)" value="basic" />
              <el-option label="专业版 (100用户/不限订单)" value="pro" />
              <el-option label="企业版 (不限)" value="enterprise" />
            </el-select>
          </el-form-item>
          <template v-if="isEdit">
            <el-form-item label="状态">
              <el-select v-model="form.status" style="width: 100%;">
                <el-option label="正常" value="active" />
                <el-option label="暂停" value="suspended" />
                <el-option label="已取消" value="cancelled" />
              </el-select>
            </el-form-item>
          </template>
          <el-form-item label="联系人">
            <el-input v-model="form.contact_name" placeholder="联系人姓名" />
          </el-form-item>
          <el-form-item label="联系邮箱">
            <el-input v-model="form.contact_email" placeholder="联系邮箱" />
          </el-form-item>
          <el-form-item label="联系电话">
            <el-input v-model="form.contact_phone" placeholder="联系电话" />
          </el-form-item>
        </el-form>
        <template #footer>
          <el-button @click="dialogVisible = false">取消</el-button>
          <el-button type="primary" @click="handleSubmit" :loading="submitting">确定</el-button>
        </template>
      </el-dialog>
    </template>

    <!-- ─── 配额管理 Tab ─────────────────────────────────── -->
    <template v-if="activeTab === 'quota'">
      <div class="page-header">
        <h2>配额管理</h2>
        <el-button @click="fetchQuotaData" :loading="quotaLoading">
          <el-icon><Refresh /></el-icon> 刷新
        </el-button>
      </div>

      <!-- 配额概览卡片 -->
      <el-row :gutter="16" style="margin-bottom: 20px;" v-loading="quotaLoading">
        <el-col :xs="24" :sm="12" :md="6" v-for="card in quotaCards" :key="card.label">
          <el-card shadow="hover" class="quota-overview-card">
            <div class="quota-card-icon" :style="{ background: card.color + '18', color: card.color }">
              <el-icon :size="28"><component :is="card.icon" /></el-icon>
            </div>
            <div class="quota-card-info">
              <div class="quota-card-value">{{ card.value }}</div>
              <div class="quota-card-label">{{ card.label }}</div>
            </div>
          </el-card>
        </el-col>
      </el-row>

      <!-- 各租户配额详情 -->
      <el-card shadow="never">
        <template #header>
          <div style="display: flex; justify-content: space-between; align-items: center;">
            <span>租户配额详情</span>
            <el-select v-model="quotaFilterPlan" placeholder="按套餐筛选" clearable size="small" style="width: 140px;" @change="fetchQuotaData">
              <el-option label="免费版" value="free" />
              <el-option label="基础版" value="basic" />
              <el-option label="专业版" value="pro" />
              <el-option label="企业版" value="enterprise" />
            </el-select>
          </div>
        </template>

        <el-table :data="quotaRows" stripe border v-loading="quotaLoading">
          <el-table-column prop="name" label="租户名称" min-width="140" />
          <el-table-column prop="plan" label="套餐" width="90" align="center">
            <template #default="{ row }">
              <el-tag :type="planTagType(row.plan)" size="small">{{ planLabel(row.plan) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="用户配额" width="200" align="center">
            <template #default="{ row }">
              <div class="quota-cell">
                <span class="quota-text">{{ row.user_count }} / {{ row.max_users ?? '∞' }}</span>
                <el-progress
                  :percentage="row.userPercent"
                  :status="row.userPercent >= 100 ? 'exception' : row.userPercent >= 80 ? 'warning' : ''"
                  :stroke-width="6"
                  :show-text="false"
                  style="width: 100px; margin-top: 4px;"
                />
              </div>
            </template>
          </el-table-column>
          <el-table-column label="订单配额/月" width="200" align="center">
            <template #default="{ row }">
              <div class="quota-cell">
                <span class="quota-text">{{ row.order_count }} / {{ row.max_orders ?? '∞' }}</span>
                <el-progress
                  :percentage="row.orderPercent"
                  :status="row.orderPercent >= 100 ? 'exception' : row.orderPercent >= 80 ? 'warning' : ''"
                  :stroke-width="6"
                  :show-text="false"
                  style="width: 100px; margin-top: 4px;"
                />
              </div>
            </template>
          </el-table-column>
          <el-table-column prop="invoice_count" label="发票数" width="80" align="center">
            <template #default="{ row }">
              {{ row.invoice_count ?? 0 }}
            </template>
          </el-table-column>
          <el-table-column label="操作" width="120" align="center">
            <template #default="{ row }">
              <el-button size="small" link type="primary" @click="viewDetail(row.id)">详情</el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-card>
    </template>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { Refresh, User, List, Document, OfficeBuilding } from '@element-plus/icons-vue'
import { listTenants, createTenant, updateTenant, deleteTenant, getTenantStats } from '@/api/modules'

const router = useRouter()
const activeTab = ref('list')

// ─── 租户列表 ──────────────────────────────────────────────

const loading = ref(false)
const tenants = ref<any[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = 20
const statsMap = ref<Record<number, any>>({})

const filters = reactive({ status: '', plan: '' })

const resetFilters = () => {
  filters.status = ''
  filters.plan = ''
  page.value = 1
  fetchData()
}

const fetchData = async () => {
  loading.value = true
  try {
    const params: any = { skip: (page.value - 1) * pageSize, limit: pageSize }
    if (filters.status) params.status = filters.status
    if (filters.plan) params.plan = filters.plan
    const res = await listTenants(params)
    tenants.value = res.data.items || []
    total.value = res.data.total || 0

    // Fetch stats for each tenant
    const promises = tenants.value.map((t: any) =>
      getTenantStats(t.id).then(r => ({ id: t.id, stats: r.data })).catch(() => ({ id: t.id, stats: null }))
    )
    const results = await Promise.all(promises)
    statsMap.value = {}
    for (const r of results) {
      if (r.stats) statsMap.value[r.id] = r.stats
    }
  } catch (e: any) {
    ElMessage.error('查询失败：' + (e.message || '未知错误'))
  } finally {
    loading.value = false
  }
}

// Dialog
const dialogVisible = ref(false)
const isEdit = ref(false)
const editingId = ref<number | null>(null)
const submitting = ref(false)
const formRef = ref<FormInstance>()
const form = reactive({
  name: '',
  slug: '',
  plan: 'free',
  status: 'active',
  contact_name: '',
  contact_email: '',
  contact_phone: '',
})

const rules: FormRules = {
  name: [{ required: true, message: '请输入公司名称', trigger: 'blur' }],
}

const showCreateDialog = () => {
  isEdit.value = false
  editingId.value = null
  form.name = ''
  form.slug = ''
  form.plan = 'free'
  form.status = 'active'
  form.contact_name = ''
  form.contact_email = ''
  form.contact_phone = ''
  dialogVisible.value = true
}

const editTenant = (row: any) => {
  isEdit.value = true
  editingId.value = row.id
  form.name = row.name
  form.slug = row.slug
  form.plan = row.plan
  form.status = row.status
  form.contact_name = row.contact_name || ''
  form.contact_email = row.contact_email || ''
  form.contact_phone = row.contact_phone || ''
  dialogVisible.value = true
}

const handleSubmit = async () => {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return
  submitting.value = true
  try {
    if (isEdit.value && editingId.value) {
      await updateTenant(editingId.value, { ...form })
      ElMessage.success('更新成功')
    } else {
      await createTenant({ ...form })
      ElMessage.success('创建成功')
    }
    dialogVisible.value = false
    fetchData()
  } catch (e: any) {
    ElMessage.error('操作失败：' + (e.response?.data?.detail || e.message))
  } finally {
    submitting.value = false
  }
}

const handleDelete = async (id: number) => {
  try {
    await deleteTenant(id)
    ElMessage.success('删除成功')
    fetchData()
  } catch (e: any) {
    ElMessage.error('删除失败：' + (e.response?.data?.detail || e.message))
  }
}

const viewDetail = (id: number) => router.push(`/tenants/${id}`)

// ─── 配额管理 ──────────────────────────────────────────────

const quotaLoading = ref(false)
const quotaRows = ref<any[]>([])
const quotaFilterPlan = ref('')

const quotaCards = ref([
  { label: '租户总数', value: 0, icon: 'OfficeBuilding', color: '#409eff' },
  { label: '总用户数', value: 0, icon: 'User', color: '#67c23a' },
  { label: '总订单数', value: 0, icon: 'List', color: '#e6a23c' },
  { label: '总发票数', value: 0, icon: 'Document', color: '#f56c6c' },
])

const fetchQuotaData = async () => {
  quotaLoading.value = true
  try {
    const params: any = { skip: 0, limit: 200 }
    if (quotaFilterPlan.value) params.plan = quotaFilterPlan.value
    const res = await listTenants(params)
    const allTenants = res.data.items || []

    // Fetch stats for all tenants in parallel
    const statsResults = await Promise.all(
      allTenants.map((t: any) =>
        getTenantStats(t.id).then(r => ({ id: t.id, stats: r.data })).catch(() => ({ id: t.id, stats: null }))
      )
    )

    let totalUsers = 0
    let totalOrders = 0
    let totalInvoices = 0

    quotaRows.value = allTenants.map((t: any) => {
      const s = statsResults.find(r => r.id === t.id)?.stats || {}
      const userCount = s.user_count ?? 0
      const orderCount = s.order_count ?? 0
      const invoiceCount = s.invoice_count ?? 0
      const maxUsers = t.max_users
      const maxOrders = t.max_orders_per_month

      totalUsers += userCount
      totalOrders += orderCount
      totalInvoices += invoiceCount

      return {
        id: t.id,
        name: t.name,
        plan: t.plan,
        user_count: userCount,
        max_users: maxUsers,
        userPercent: maxUsers ? Math.min(100, Math.round((userCount / maxUsers) * 100)) : 0,
        order_count: orderCount,
        max_orders: maxOrders,
        orderPercent: maxOrders ? Math.min(100, Math.round((orderCount / maxOrders) * 100)) : 0,
        invoice_count: invoiceCount,
      }
    })

    // Update overview cards
    quotaCards.value = [
      { label: '租户总数', value: allTenants.length, icon: 'OfficeBuilding', color: '#409eff' },
      { label: '总用户数', value: totalUsers, icon: 'User', color: '#67c23a' },
      { label: '总订单数', value: totalOrders, icon: 'List', color: '#e6a23c' },
      { label: '总发票数', value: totalInvoices, icon: 'Document', color: '#f56c6c' },
    ]
  } catch (e: any) {
    ElMessage.error('加载配额数据失败：' + (e.message || '未知错误'))
  } finally {
    quotaLoading.value = false
  }
}

// ─── Helpers ──────────────────────────────────────────────

const planLabel = (p: string) => ({ free: '免费版', basic: '基础版', pro: '专业版', enterprise: '企业版' }[p] || p)
const planTagType = (p: string) => ({ free: 'info', basic: '', pro: 'warning', enterprise: 'danger' }[p] || '')
const statusLabel = (s: string) => ({ active: '正常', suspended: '暂停', cancelled: '已取消' }[s] || s)
const statusTagType = (s: string) => ({ active: 'success', suspended: 'warning', cancelled: 'danger' }[s] || '')

const onTabChange = (tab: string) => {
  if (tab === 'quota') fetchQuotaData()
}

onMounted(() => fetchData())
</script>

<style scoped>
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}
.page-header h2 { margin: 0; }
.pagination-wrap {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}

/* 配额概览卡片 */
.quota-overview-card {
  display: flex;
  align-items: center;
  padding: 12px;
}
.quota-overview-card :deep(.el-card__body) {
  display: flex;
  align-items: center;
  width: 100%;
  gap: 16px;
  padding: 16px;
}
.quota-card-icon {
  width: 56px;
  height: 56px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.quota-card-info { flex: 1; }
.quota-card-value { font-size: 24px; font-weight: bold; color: #303133; }
.quota-card-label { margin-top: 2px; color: #909399; font-size: 13px; }

/* 配额单元格 */
.quota-cell {
  display: flex;
  flex-direction: column;
  align-items: center;
}
.quota-text {
  font-size: 12px;
  color: #606266;
}

@media (max-width: 768px) {
  .page-header { margin-bottom: 12px; }
  .page-header h2 { font-size: 16px; }
}
</style>
