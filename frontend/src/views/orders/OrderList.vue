<template>
  <div>
    <el-card>
      <template #header>
        <div class="card-header">
          <span>订单列表</span>
          <el-button type="primary" @click="showAddDialog">新增订单</el-button>
        </div>
      </template>

      <el-form :inline="true" :model="searchForm" class="search-form">
        <el-form-item label="订单号">
          <el-input v-model="searchForm.keyword" placeholder="搜索订单号" clearable @keyup.enter="loadData" />
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="searchForm.status" clearable placeholder="全部">
            <el-option label="待处理" value="pending" />
            <el-option label="订舱中" value="booking" />
            <el-option label="已订舱" value="booked" />
            <el-option label="运输中" value="in_transit" />
            <el-option label="已完成" value="completed" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="loadData">搜索</el-button>
        </el-form-item>
      </el-form>

      <el-table :data="orders" v-loading="loading" stripe>
        <el-table-column prop="order_no" label="订单号" width="160" />
        <el-table-column prop="shipper_name" label="发货人" min-width="120" />
        <el-table-column prop="consignee_name" label="收货人" min-width="120" />
        <el-table-column prop="transport_mode" label="运输方式" width="80">
          <template #default="{ row }">
            {{ ({ sea: '海运', air: '空运', rail: '铁路', truck: '陆运' } as Record<string, string>)[row.transport_mode] || row.transport_mode }}
          </template>
        </el-table-column>
        <el-table-column prop="port_of_loading" label="起运港" width="80" />
        <el-table-column prop="port_of_discharge" label="目的港" width="80" />
        <el-table-column prop="status" label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="statusType(row.status)" size="small">{{ statusLabel(row.status) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="etd" label="预计离港" width="120">
          <template #default="{ row }">{{ formatDate(row.etd) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="150" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="$router.push(`/orders/${row.id}`)">详情</el-button>
            <el-button link type="primary" @click="editOrder(row)">编辑</el-button>
          </template>
        </el-table-column>
      </el-table>

      <el-pagination
        v-model:current-page="page"
        :page-size="pageSize"
        :total="total"
        layout="total, prev, pager, next"
        style="margin-top: 16px; justify-content: flex-end"
        @change="loadData"
      />
    </el-card>

    <!-- Add/Edit Dialog -->
    <el-dialog v-model="dialogVisible" :title="isEdit ? '编辑订单' : '新增订单'" width="700px">
      <el-form :model="form" label-width="120px">
        <el-row>
          <el-col :span="12">
            <el-form-item label="运输方式">
              <el-select v-model="form.transport_mode">
                <el-option label="海运" value="sea" />
                <el-option label="空运" value="air" />
                <el-option label="铁路" value="rail" />
                <el-option label="陆运" value="truck" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="贸易条款">
              <el-select v-model="form.trade_term">
                <el-option label="FOB" value="FOB" />
                <el-option label="CIF" value="CIF" />
                <el-option label="EXW" value="EXW" />
                <el-option label="DDP" value="DDP" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-row>
          <el-col :span="12">
            <el-form-item label="起运港">
              <el-input v-model="form.port_of_loading" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="目的港">
              <el-input v-model="form.port_of_discharge" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row>
          <el-col :span="12">
            <el-form-item label="箱型">
              <el-select v-model="form.container_type">
                <el-option label="20GP" value="20GP" />
                <el-option label="40GP" value="40GP" />
                <el-option label="40HQ" value="40HQ" />
                <el-option label="45HQ" value="45HQ" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="箱数">
              <el-input-number v-model="form.container_count" :min="1" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row>
          <el-col :span="12">
            <el-form-item label="总重量(kg)">
              <el-input-number v-model="form.total_weight" :min="0" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="总体积(CBM)">
              <el-input-number v-model="form.total_volume" :min="0" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="备注">
          <el-input v-model="form.remarks" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSave">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { listOrders, createOrder, updateOrder } from '@/api/modules'

const orders = ref<any[]>([])
const loading = ref(false)
const page = ref(1)
const pageSize = ref(50)
const total = ref(0)

const searchForm = reactive({ keyword: '', status: '' })

const dialogVisible = ref(false)
const isEdit = ref(false)
const editingId = ref<number | null>(null)
const form = reactive({
  transport_mode: 'sea',
  trade_term: 'FOB',
  port_of_loading: '',
  port_of_discharge: '',
  container_type: '',
  container_count: 1,
  total_weight: 0,
  total_volume: 0,
  remarks: '',
})

const statusType = (status: string) => {
  const map: Record<string, string> = { pending: '', booking: 'warning', booked: '', in_transit: 'info', completed: 'success', cancelled: 'danger' }
  return map[status] || ''
}

const statusLabel = (status: string) => {
  const map: Record<string, string> = { pending: '待处理', booking: '订舱中', booked: '已订舱', in_transit: '运输中', arrived: '已到港', completed: '已完成', cancelled: '已取消' }
  return map[status] || status
}

const formatDate = (d: string) => d ? new Date(d).toLocaleString('zh-CN') : '-'

const loadData = async () => {
  loading.value = true
  try {
    const res = await listOrders({
      skip: (page.value - 1) * pageSize.value,
      limit: pageSize.value,
      keyword: searchForm.keyword || undefined,
      status: searchForm.status || undefined,
    })
    orders.value = res.data.items
    total.value = res.data.total
  } catch (e) {
    ElMessage.error('加载失败')
  } finally {
    loading.value = false
  }
}

const showAddDialog = () => {
  isEdit.value = false
  editingId.value = null
  Object.assign(form, { transport_mode: 'sea', trade_term: 'FOB', port_of_loading: '', port_of_discharge: '', container_type: '', container_count: 1, total_weight: 0, total_volume: 0, remarks: '' })
  dialogVisible.value = true
}

const editOrder = (row: any) => {
  isEdit.value = true
  editingId.value = row.id
  Object.assign(form, row)
  dialogVisible.value = true
}

const handleSave = async () => {
  try {
    if (isEdit.value && editingId.value) {
      await updateOrder(editingId.value, form)
      ElMessage.success('更新成功')
    } else {
      await createOrder(form)
      ElMessage.success('创建成功')
    }
    dialogVisible.value = false
    loadData()
  } catch (e: any) {
    ElMessage.error(e.response?.data?.detail || '保存失败')
  }
}

onMounted(loadData)
</script>

<style scoped>
.card-header { display: flex; justify-content: space-between; align-items: center; }
.search-form { margin-bottom: 16px; }
</style>
