<template>
  <div v-loading="loading">
    <el-card>
      <template #header>
        <div class="card-header">
          <span>订单详情 - {{ order?.order_no }}</span>
          <div>
            <el-button @click="$router.back()">返回</el-button>
            <el-button type="primary" @click="showStatusDialog">更新状态</el-button>
          </div>
        </div>
      </template>

      <el-descriptions :column="2" border v-if="order">
        <el-descriptions-item label="订单号">{{ order.order_no }}</el-descriptions-item>
        <el-descriptions-item label="状态">
          <el-tag :type="statusType(order.status)">{{ statusLabel(order.status) }}</el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="运输方式">{{ order.transport_mode }}</el-descriptions-item>
        <el-descriptions-item label="贸易条款">{{ order.trade_term }}</el-descriptions-item>
        <el-descriptions-item label="起运港">{{ order.port_of_loading || '-' }}</el-descriptions-item>
        <el-descriptions-item label="目的港">{{ order.port_of_discharge || '-' }}</el-descriptions-item>
        <el-descriptions-item label="箱型">{{ order.container_type || '-' }}</el-descriptions-item>
        <el-descriptions-item label="箱数">{{ order.container_count }}</el-descriptions-item>
        <el-descriptions-item label="总重量">{{ order.total_weight }} kg</el-descriptions-item>
        <el-descriptions-item label="总体积">{{ order.total_volume }} CBM</el-descriptions-item>
        <el-descriptions-item label="提单号">{{ order.bl_no || '-' }}</el-descriptions-item>
        <el-descriptions-item label="订舱号">{{ order.booking_no || '-' }}</el-descriptions-item>
      </el-descriptions>
    </el-card>

    <!-- Status Update Dialog -->
    <el-dialog v-model="statusDialogVisible" title="更新订单状态" width="400px">
      <el-form>
        <el-form-item label="新状态">
          <el-select v-model="newStatus" style="width: 100%">
            <el-option label="待处理" value="pending" />
            <el-option label="订舱中" value="booking" />
            <el-option label="已订舱" value="booked" />
            <el-option label="拖车已安排" value="pickup_scheduled" />
            <el-option label="已报关" value="customs_declared" />
            <el-option label="已装船" value="loaded" />
            <el-option label="运输中" value="in_transit" />
            <el-option label="已到港" value="arrived" />
            <el-option label="已清关" value="customs_cleared" />
            <el-option label="派送中" value="delivering" />
            <el-option label="已完成" value="completed" />
            <el-option label="已取消" value="cancelled" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="statusDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleStatusUpdate">确认</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { getOrder, updateOrderStatus } from '@/api/modules'

const route = useRoute()
const order = ref<any>(null)
const loading = ref(false)
const statusDialogVisible = ref(false)
const newStatus = ref('')

const statusType = (status: string) => {
  const map: Record<string, string> = { pending: '', booking: 'warning', booked: '', in_transit: 'info', completed: 'success', cancelled: 'danger' }
  return map[status] || ''
}

const statusLabel = (status: string) => {
  const map: Record<string, string> = { pending: '待处理', booking: '订舱中', booked: '已订舱', in_transit: '运输中', completed: '已完成', cancelled: '已取消' }
  return map[status] || status
}

const showStatusDialog = () => {
  newStatus.value = order.value?.status || ''
  statusDialogVisible.value = true
}

const handleStatusUpdate = async () => {
  try {
    await updateOrderStatus(Number(route.params.id), newStatus.value)
    ElMessage.success('状态已更新')
    statusDialogVisible.value = false
    // Reload
    const res = await getOrder(Number(route.params.id))
    order.value = res.data
  } catch (e) {
    ElMessage.error('更新失败')
  }
}

onMounted(async () => {
  loading.value = true
  try {
    const res = await getOrder(Number(route.params.id))
    order.value = res.data
  } catch (e) {
    console.error('Failed to load order:', e)
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.card-header { display: flex; justify-content: space-between; align-items: center; }
</style>
