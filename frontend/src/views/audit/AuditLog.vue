<template>
  <div class="audit-log-page">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>审计日志</span>
          <el-button type="primary" :loading="loading" @click="fetchLogs">
            <el-icon><Refresh /></el-icon>刷新
          </el-button>
        </div>
      </template>

      <!-- Filters -->
      <el-form :inline="true" :model="filters" class="filter-form">
        <el-form-item label="操作类型">
          <el-select v-model="filters.action" clearable placeholder="全部">
            <el-option label="创建" value="create" />
            <el-option label="更新" value="update" />
            <el-option label="删除" value="delete" />
            <el-option label="登录" value="login" />
            <el-option label="登出" value="logout" />
            <el-option label="导出" value="export" />
            <el-option label="导入" value="import" />
            <el-option label="审批" value="approve" />
            <el-option label="拒绝" value="reject" />
          </el-select>
        </el-form-item>
        <el-form-item label="资源类型">
          <el-select v-model="filters.resource_type" clearable placeholder="全部">
            <el-option label="订单" value="order" />
            <el-option label="客户" value="customer" />
            <el-option label="发票" value="invoice" />
            <el-option label="货运" value="shipment" />
            <el-option label="单证" value="document" />
            <el-option label="用户" value="user" />
          </el-select>
        </el-form-item>
        <el-form-item label="时间范围">
          <el-date-picker
            v-model="dateRange"
            type="daterange"
            range-separator="至"
            start-placeholder="开始"
            end-placeholder="结束"
            value-format="YYYY-MM-DD"
            @change="onDateChange"
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="fetchLogs">查询</el-button>
          <el-button @click="resetFilters">重置</el-button>
        </el-form-item>
      </el-form>

      <!-- Table -->
      <el-table :data="logs" v-loading="loading" stripe style="width: 100%">
        <el-table-column prop="id" label="ID" width="80" />
        <el-table-column prop="created_at" label="时间" width="180">
          <template #default="{ row }">
            {{ formatTime(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column prop="username" label="操作用户" width="120" />
        <el-table-column prop="action" label="操作" width="100">
          <template #default="{ row }">
            <el-tag :type="actionTagType[row.action] || ''" size="small">
              {{ actionLabel[row.action] || row.action }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="resource_type" label="资源类型" width="100">
          <template #default="{ row }">
            <el-tag size="small">{{ resourceLabel[row.resource_type] || row.resource_type }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="resource_id" label="资源ID" width="90" />
        <el-table-column prop="ip_address" label="IP地址" width="140" />
        <el-table-column prop="details" label="详情" min-width="200" show-overflow-tooltip />
      </el-table>

      <!-- Pagination -->
      <div class="pagination-wrapper">
        <el-pagination
          v-model:current-page="pagination.page"
          v-model:page-size="pagination.pageSize"
          :page-sizes="[20, 50, 100]"
          :total="pagination.total"
          layout="total, sizes, prev, pager, next"
          @size-change="fetchLogs"
          @current-change="fetchLogs"
        />
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { Refresh } from '@element-plus/icons-vue'
import { getAuditLogs } from '@/api'

const loading = ref(false)
const logs = ref<any[]>([])
const dateRange = ref<string[] | null>(null)

const filters = reactive({
  action: '',
  resource_type: '',
  start_date: '',
  end_date: '',
})

const pagination = reactive({
  page: 1,
  pageSize: 50,
  total: 0,
})

const fetchLogs = async () => {
  loading.value = true
  try {
    const params: any = {
      skip: (pagination.page - 1) * pagination.pageSize,
      limit: pagination.pageSize,
    }
    if (filters.action) params.action = filters.action
    if (filters.resource_type) params.resource_type = filters.resource_type
    if (filters.start_date) params.start_date = filters.start_date
    if (filters.end_date) params.end_date = filters.end_date

    const res = await getAuditLogs(params)
    logs.value = res.items || []
    pagination.total = res.total || 0
  } catch (e: any) {
    console.error('Failed to fetch audit logs:', e)
  } finally {
    loading.value = false
  }
}

const resetFilters = () => {
  filters.action = ''
  filters.resource_type = ''
  filters.start_date = ''
  filters.end_date = ''
  dateRange.value = null
  pagination.page = 1
  fetchLogs()
}

const onDateChange = (val: string[] | null) => {
  if (val && val.length === 2) {
    filters.start_date = val[0]
    filters.end_date = val[1]
  } else {
    filters.start_date = ''
    filters.end_date = ''
  }
}

const formatTime = (t: string) => {
  if (!t) return '-'
  const d = new Date(t)
  return d.toLocaleString('zh-CN')
}

const actionLabel: Record<string, string> = {
  create: '创建', update: '更新', delete: '删除',
  login: '登录', logout: '登出', export: '导出',
  import: '导入', approve: '审批', reject: '拒绝',
}

const actionTagType: Record<string, string> = {
  create: '', update: 'warning', delete: 'danger',
  login: 'success', logout: 'info', export: '',
  import: '', approve: 'success', reject: 'danger',
}

const resourceLabel: Record<string, string> = {
  order: '订单', customer: '客户', invoice: '发票',
  shipment: '货运', document: '单证', user: '用户',
}

onMounted(fetchLogs)
</script>

<style scoped>
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.filter-form {
  margin-bottom: 16px;
}
.pagination-wrapper {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}
</style>
