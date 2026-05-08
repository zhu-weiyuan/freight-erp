<template>
  <div class="notification-center">
    <!-- Summary cards -->
    <el-row :gutter="16" class="summary-row">
      <el-col :span="6">
        <el-card shadow="hover" class="summary-card">
          <div class="summary-value">{{ summary.total_unread || 0 }}</div>
          <div class="summary-label">未读通知</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="summary-card">
          <div class="summary-value order">{{ summary.order_changes || 0 }}</div>
          <div class="summary-label">订单变更</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="summary-card">
          <div class="summary-value warning">{{ summary.warnings || 0 }}</div>
          <div class="summary-label">预警提醒</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="summary-card">
          <div class="summary-value overdue">{{ summary.overdue_invoices || 0 }}</div>
          <div class="summary-label">逾期发票</div>
        </el-card>
      </el-col>
    </el-row>

    <!-- Notification list -->
    <el-card>
      <template #header>
        <div class="card-header">
          <span>通知列表</span>
          <div class="header-actions">
            <el-radio-group v-model="filterTab" size="small" @change="loadNotifications">
              <el-radio-button value="all">全部</el-radio-button>
              <el-radio-button value="unread">未读</el-radio-button>
            </el-radio-group>
            <el-select v-model="typeFilter" placeholder="类型筛选" clearable size="small" style="width: 130px; margin-left: 8px" @change="loadNotifications">
              <el-option label="全部类型" value="" />
              <el-option label="订单变更" value="order" />
              <el-option label="船期预警" value="schedule_warning" />
              <el-option label="截关提醒" value="cutoff_warning" />
              <el-option label="逾期发票" value="overdue_invoice" />
              <el-option label="信用额度" value="credit_warning" />
              <el-option label="系统通知" value="system" />
            </el-select>
            <el-button type="primary" size="small" @click="markAllRead" :disabled="summary.total_unread === 0" style="margin-left: 8px">
              全部已读
            </el-button>
            <el-button size="small" @click="loadNotifications" :loading="loading">
              <el-icon><Refresh /></el-icon> 刷新
            </el-button>
          </div>
        </div>
      </template>

      <el-table :data="notifications" v-loading="loading" stripe :empty-text="notifications.length === 0 ? '暂无通知' : ''">
        <el-table-column label="类型" width="100">
          <template #default="{ row }">
            <el-tag size="small" :type="getTypeTagType(row.type)">
              {{ getTypeLabel(row.type) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="title" label="标题" width="160" />
        <el-table-column prop="message" label="内容" min-width="300" show-overflow-tooltip />
        <el-table-column label="状态" width="80">
          <template #default="{ row }">
            <el-tag size="small" :type="row.is_read ? 'info' : 'danger'" effect="light">
              {{ row.is_read ? '已读' : '未读' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="时间" width="170">
          <template #default="{ row }">
            {{ formatTime(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="120" fixed="right">
          <template #default="{ row }">
            <el-button v-if="!row.is_read" size="small" link type="primary" @click="markAsRead(row.id)">
              标记已读
            </el-button>
            <span v-else class="text-muted">—</span>
          </template>
        </el-table-column>
      </el-table>

      <!-- Pagination -->
      <div class="pagination-wrapper">
        <el-pagination
          background
          layout="total, sizes, prev, pager, next"
          :total="total"
          :page-sizes="[20, 50, 100]"
          :page-size="pageSize"
          v-model:current-page="page"
          @size-change="loadNotifications"
          @current-change="loadNotifications"
        />
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { Refresh } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import request from '@/utils/request'

const loading = ref(false)
const notifications = ref<any[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const filterTab = ref('all')  // 'all' | 'unread'
const typeFilter = ref('')

const summary = ref({
  total_unread: 0,
  order_changes: 0,
  warnings: 0,
  overdue_invoices: 0,
  credit_warnings: 0,
})

async function loadSummary() {
  try {
    const { data } = await request.get('/notifications/summary')
    summary.value = data
  } catch (e: any) {
    // Non-critical
  }
}

async function loadNotifications() {
  loading.value = true
  try {
    const params: Record<string, any> = {
      skip: (page.value - 1) * pageSize.value,
      limit: pageSize.value,
    }
    if (filterTab.value === 'unread') params.unread_only = true
    if (typeFilter.value) params.type_filter = typeFilter.value

    const { data } = await request.get('/notifications/', { params })
    notifications.value = data.items || []
    total.value = data.total || 0
  } catch (e: any) {
    ElMessage.error('加载通知失败')
  } finally {
    loading.value = false
  }
}

async function markAsRead(id: number) {
  try {
    await request.patch(`/notifications/${id}/read`)
    ElMessage.success('已标记为已读')
    loadNotifications()
    loadSummary()
  } catch (e: any) {
    ElMessage.error('操作失败')
  }
}

async function markAllRead() {
  try {
    const { data } = await request.post('/notifications/read-all')
    ElMessage.success(`已标记 ${data.count} 条通知为已读`)
    loadNotifications()
    loadSummary()
  } catch (e: any) {
    ElMessage.error('操作失败')
  }
}

function getTypeLabel(type: string): string {
  const map: Record<string, string> = {
    order: '订单',
    invoice: '发票',
    shipment: '货运',
    document: '单证',
    schedule_warning: '船期预警',
    cutoff_warning: '截关提醒',
    overdue_invoice: '逾期发票',
    credit_warning: '信用额度',
    system: '系统',
  }
  return map[type] || type
}

function getTypeTagType(type: string): string {
  const map: Record<string, string> = {
    order: '',
    invoice: 'success',
    shipment: 'warning',
    document: 'info',
    schedule_warning: 'warning',
    cutoff_warning: 'danger',
    overdue_invoice: 'danger',
    credit_warning: 'warning',
    system: 'info',
  }
  return map[type] || 'info'
}

function formatTime(dt: string | undefined): string {
  if (!dt) return ''
  return dt.replace('T', ' ').slice(0, 19)
}

onMounted(() => {
  loadSummary()
  loadNotifications()
})
</script>

<style scoped>
.notification-center {
  padding: 4px;
}

.summary-row {
  margin-bottom: 16px;
}

.summary-card {
  text-align: center;
  cursor: default;
}

.summary-value {
  font-size: 32px;
  font-weight: bold;
  color: #409eff;
}

.summary-value.order {
  color: #409eff;
}

.summary-value.warning {
  color: #e6a23c;
}

.summary-value.overdue {
  color: #f56c6c;
}

.summary-label {
  font-size: 13px;
  color: #909399;
  margin-top: 4px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 4px;
  flex-wrap: wrap;
}

.pagination-wrapper {
  display: flex;
  justify-content: flex-end;
  margin-top: 12px;
}

.text-muted {
  color: #c0c4cc;
}
</style>
