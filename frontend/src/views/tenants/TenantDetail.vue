<template>
  <div class="page" v-loading="loading">
    <div class="page-header">
      <h2>
        <el-button link @click="$router.back()">
          <el-icon><ArrowLeft /></el-icon>
        </el-button>
        租户详情
      </h2>
    </div>

    <el-row :gutter="20" v-if="tenant">
      <!-- 基本信息 -->
      <el-col :span="14">
        <el-card shadow="never" style="margin-bottom: 16px;">
          <template #header>基本信息</template>
          <el-descriptions :column="2" border>
            <el-descriptions-item label="ID">{{ tenant.id }}</el-descriptions-item>
            <el-descriptions-item label="标识 (slug)">{{ tenant.slug }}</el-descriptions-item>
            <el-descriptions-item label="公司名称">{{ tenant.name }}</el-descriptions-item>
            <el-descriptions-item label="套餐">
              <el-tag :type="planTagType(tenant.plan)" size="small">{{ planLabel(tenant.plan) }}</el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="状态">
              <el-tag :type="statusTagType(tenant.status)" size="small">{{ statusLabel(tenant.status) }}</el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="用户配额">
              {{ tenant.max_users ?? '∞' }}
            </el-descriptions-item>
            <el-descriptions-item label="订单配额/月">
              {{ tenant.max_orders_per_month ?? '∞' }}
            </el-descriptions-item>
            <el-descriptions-item label="创建时间">
              {{ formatDate(tenant.created_at) }}
            </el-descriptions-item>
          </el-descriptions>
        </el-card>

        <!-- 联系信息 -->
        <el-card shadow="never" style="margin-bottom: 16px;">
          <template #header>联系信息</template>
          <el-descriptions :column="1" border>
            <el-descriptions-item label="联系人">{{ tenant.contact_name || '-' }}</el-descriptions-item>
            <el-descriptions-item label="邮箱">{{ tenant.contact_email || '-' }}</el-descriptions-item>
            <el-descriptions-item label="电话">{{ tenant.contact_phone || '-' }}</el-descriptions-item>
          </el-descriptions>
        </el-card>

        <!-- 配额使用 -->
        <el-card shadow="never" style="margin-bottom: 16px;">
          <template #header>配额使用情况</template>
          <div class="quota-section">
            <div class="quota-item">
              <div class="quota-header">
                <span>用户数</span>
                <span>{{ stats?.user_count ?? 0 }} / {{ tenant.max_users ?? '∞' }}</span>
              </div>
              <el-progress
                :percentage="userPercent"
                :status="userPercent >= 100 ? 'exception' : userPercent >= 80 ? 'warning' : ''"
                :stroke-width="12"
              />
            </div>
            <div class="quota-item">
              <div class="quota-header">
                <span>订单数</span>
                <span>{{ stats?.order_count ?? 0 }} / {{ tenant.max_orders_per_month ?? '∞' }}</span>
              </div>
              <el-progress
                :percentage="orderPercent"
                :status="orderPercent >= 100 ? 'exception' : orderPercent >= 80 ? 'warning' : ''"
                :stroke-width="12"
              />
            </div>
          </div>
        </el-card>
      </el-col>

      <!-- 统计卡片 -->
      <el-col :span="10">
        <el-row :gutter="16" style="margin-bottom: 16px;">
          <el-col :span="12">
            <el-card shadow="hover" class="stat-card blue">
              <div class="stat-value">{{ stats?.user_count ?? 0 }}</div>
              <div class="stat-label">用户数</div>
            </el-card>
          </el-col>
          <el-col :span="12">
            <el-card shadow="hover" class="stat-card green">
              <div class="stat-value">{{ stats?.order_count ?? 0 }}</div>
              <div class="stat-label">订单数</div>
            </el-card>
          </el-col>
        </el-row>
        <el-row :gutter="16" style="margin-bottom: 16px;">
          <el-col :span="24">
            <el-card shadow="hover" class="stat-card orange">
              <div class="stat-value">{{ stats?.invoice_count ?? 0 }}</div>
              <div class="stat-label">发票数</div>
            </el-card>
          </el-col>
        </el-row>

        <!-- 该租户下的用户列表 -->
        <el-card shadow="never">
          <template #header>
            <div style="display: flex; justify-content: space-between; align-items: center;">
              <span>用户列表</span>
              <el-button size="small" @click="fetchUsers" :loading="usersLoading">刷新</el-button>
            </div>
          </template>
          <el-table :data="users" stripe border size="small" v-loading="usersLoading">
            <el-table-column prop="id" label="ID" width="60" align="center" />
            <el-table-column prop="username" label="用户名" min-width="100" />
            <el-table-column prop="email" label="邮箱" min-width="140" />
            <el-table-column prop="role" label="角色" width="90" align="center">
              <template #default="{ row }">
                <el-tag size="small">{{ roleLabel(row.role) }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="is_active" label="状态" width="70" align="center">
              <template #default="{ row }">
                <el-tag :type="row.is_active ? 'success' : 'danger'" size="small">
                  {{ row.is_active ? '正常' : '禁用' }}
                </el-tag>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { ArrowLeft } from '@element-plus/icons-vue'
import { getTenant, getTenantStats } from '@/api/modules'

const route = useRoute()
const tenantId = Number(route.params.id)

const loading = ref(false)
const tenant = ref<any>(null)
const stats = ref<any>(null)
const usersLoading = ref(false)
const users = ref<any[]>([])

const formatDate = (d: string) => {
  if (!d) return '-'
  return new Date(d).toLocaleString('zh-CN', { year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' })
}

const userPercent = computed(() => {
  const max = tenant.value?.max_users
  if (max === null || max === undefined) return 0
  return Math.min(100, Math.round(((stats.value?.user_count ?? 0) / max) * 100))
})

const orderPercent = computed(() => {
  const max = tenant.value?.max_orders_per_month
  if (max === null || max === undefined) return 0
  return Math.min(100, Math.round(((stats.value?.order_count ?? 0) / max) * 100))
})

const planLabel = (p: string) => ({ free: '免费版', basic: '基础版', pro: '专业版', enterprise: '企业版' }[p] || p)
const planTagType = (p: string) => ({ free: 'info', basic: '', pro: 'warning', enterprise: 'danger' }[p] || '')
const statusLabel = (s: string) => ({ active: '正常', suspended: '暂停', cancelled: '已取消' }[s] || s)
const statusTagType = (s: string) => ({ active: 'success', suspended: 'warning', cancelled: 'danger' }[s] || '')
const roleLabel = (r: string) => {
  const map: Record<string, string> = {
    super_admin: '超管', admin: '管理员', sales: '销售', operator: '操作员', finance: '财务', viewer: '只读',
  }
  return map[r] || r
}

const fetchTenant = async () => {
  loading.value = true
  try {
    const [tRes, sRes] = await Promise.all([
      getTenant(tenantId),
      getTenantStats(tenantId),
    ])
    tenant.value = tRes.data
    stats.value = sRes.data
  } catch (e: any) {
    ElMessage.error('加载失败：' + (e.message || '未知错误'))
  } finally {
    loading.value = false
  }
}

const fetchUsers = async () => {
  usersLoading.value = true
  try {
    // Reuse listCustomers with tenant filter — but we don't have a dedicated API yet.
    // For now, show empty and note that user listing per-tenant needs backend support.
    users.value = []
  } catch {
    users.value = []
  } finally {
    usersLoading.value = false
  }
}

onMounted(() => {
  fetchTenant()
  fetchUsers()
})
</script>

<style scoped>
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}
.page-header h2 { margin: 0; font-size: 18px; }
.stat-card { text-align: center; padding: 16px 0; }
.stat-value { font-size: 28px; font-weight: bold; color: #303133; }
.stat-card.blue .stat-value { color: #409eff; }
.stat-card.green .stat-value { color: #67c23a; }
.stat-card.orange .stat-value { color: #e6a23c; }
.stat-label { margin-top: 4px; color: #909399; font-size: 13px; }
.quota-section { padding: 8px 0; }
.quota-item { margin-bottom: 20px; }
.quota-header { display: flex; justify-content: space-between; margin-bottom: 8px; font-size: 13px; color: #606266; }
</style>
