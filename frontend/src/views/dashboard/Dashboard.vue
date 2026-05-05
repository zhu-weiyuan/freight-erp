<template>
  <div class="dashboard">
    <el-row :gutter="20">
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-value">{{ summary.total_orders }}</div>
          <div class="stat-label">总订单</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card warning">
          <div class="stat-value">{{ summary.pending_orders }}</div>
          <div class="stat-label">待处理</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card info">
          <div class="stat-value">{{ summary.in_transit_orders }}</div>
          <div class="stat-label">运输中</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card success">
          <div class="stat-value">{{ summary.active_customers }}</div>
          <div class="stat-label">活跃客户</div>
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="20" style="margin-top: 20px">
      <el-col :span="12">
        <el-card shadow="hover">
          <template #header>财务概览</template>
          <el-descriptions :column="2" border>
            <el-descriptions-item label="本月应收">
              ¥{{ summary.monthly_receivable?.toFixed(2) || '0.00' }}
            </el-descriptions-item>
            <el-descriptions-item label="本月已收">
              ¥{{ summary.monthly_paid?.toFixed(2) || '0.00' }}
            </el-descriptions-item>
          </el-descriptions>
          <el-alert
            v-if="summary.overdue_invoices > 0"
            :title="`有 ${summary.overdue_invoices} 张发票逾期`"
            type="error"
            :closable="false"
            show-icon
            style="margin-top: 16px"
          />
        </el-card>
      </el-col>
      <el-col :span="12">
        <el-card shadow="hover">
          <template #header>最近订单</template>
          <el-table :data="recentOrders" style="width: 100%" size="small">
            <el-table-column prop="order_no" label="订单号" />
            <el-table-column prop="status" label="状态" width="80">
              <template #default="{ row }">
                <el-tag :type="statusType(row.status)" size="small">{{ statusLabel(row.status) }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="port_of_loading" label="起运港" width="80" />
            <el-table-column prop="port_of_discharge" label="目的港" width="80" />
          </el-table>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { getDashboard } from '@/api/modules'

const summary = ref<any>({})
const recentOrders = ref<any[]>([])

const statusType = (status: string) => {
  const map: Record<string, string> = {
    pending: '',
    booking: 'warning',
    booked: '',
    in_transit: 'info',
    completed: 'success',
    cancelled: 'danger',
  }
  return map[status] || ''
}

const statusLabel = (status: string) => {
  const map: Record<string, string> = {
    pending: '待处理',
    booking: '订舱中',
    booked: '已订舱',
    in_transit: '运输中',
    completed: '已完成',
    cancelled: '已取消',
  }
  return map[status] || status
}

onMounted(async () => {
  try {
    const res = await getDashboard()
    summary.value = res.data.summary
    recentOrders.value = res.data.recent_orders
  } catch (e) {
    console.error('Failed to load dashboard:', e)
  }
})
</script>

<style scoped>
.stat-card {
  text-align: center;
  padding: 20px 0;
}
.stat-value {
  font-size: 32px;
  font-weight: bold;
  color: #409eff;
}
.stat-card.warning .stat-value { color: #e6a23c; }
.stat-card.info .stat-value { color: #909399; }
.stat-card.success .stat-value { color: #67c23a; }
.stat-label {
  margin-top: 8px;
  color: #909399;
  font-size: 14px;
}
</style>
