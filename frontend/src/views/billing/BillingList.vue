<template>
  <div>
    <el-card>
      <template #header>
        <div class="card-header">
          <span>费用结算</span>
          <el-button type="primary" @click="showAddDialog">新建账单</el-button>
        </div>
      </template>

      <el-form :inline="true" :model="searchForm" class="search-form">
        <el-form-item label="类型">
          <el-select v-model="searchForm.invoice_type" clearable placeholder="全部">
            <el-option label="应收" value="receivable" />
            <el-option label="应付" value="payable" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="searchForm.status" clearable placeholder="全部">
            <el-option label="草稿" value="draft" />
            <el-option label="已开具" value="issued" />
            <el-option label="部分支付" value="partially_paid" />
            <el-option label="已付清" value="paid" />
            <el-option label="逾期" value="overdue" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="loadData">搜索</el-button>
        </el-form-item>
      </el-form>

      <el-table :data="invoices" v-loading="loading" stripe>
        <el-table-column prop="invoice_no" label="发票号" width="180" />
        <el-table-column prop="invoice_type" label="类型" width="80">
          <template #default="{ row }">
            <el-tag :type="row.invoice_type === 'receivable' ? '' : 'warning'" size="small">
              {{ row.invoice_type === 'receivable' ? '应收' : '应付' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="status" label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="statusType(row.status)" size="small">{{ statusLabel(row.status) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="currency" label="币种" width="60" />
        <el-table-column prop="subtotal" label="小计" width="100">
          <template #default="{ row }">{{ row.subtotal?.toFixed(2) }}</template>
        </el-table-column>
        <el-table-column prop="tax_amount" label="税额" width="80">
          <template #default="{ row }">{{ row.tax_amount?.toFixed(2) }}</template>
        </el-table-column>
        <el-table-column prop="total_amount" label="总金额" width="100">
          <template #default="{ row }">{{ row.total_amount?.toFixed(2) }}</template>
        </el-table-column>
        <el-table-column prop="paid_amount" label="已付" width="80">
          <template #default="{ row }">{{ row.paid_amount?.toFixed(2) }}</template>
        </el-table-column>
        <el-table-column prop="due_date" label="到期日" width="100">
          <template #default="{ row }">{{ row.due_date || '-' }}</template>
        </el-table-column>
        <el-table-column label="操作" width="150" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="viewInvoice(row)">详情</el-button>
            <el-button v-if="row.status === 'draft'" link type="success" @click="handleIssue(row)">开具</el-button>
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

    <!-- Add Invoice Dialog -->
    <el-dialog v-model="dialogVisible" title="新建账单" width="700px">
      <el-form :model="form" label-width="100px">
        <el-row>
          <el-col :span="12">
            <el-form-item label="类型">
              <el-select v-model="form.invoice_type">
                <el-option label="应收" value="receivable" />
                <el-option label="应付" value="payable" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="币种">
              <el-select v-model="form.currency">
                <el-option label="CNY" value="CNY" />
                <el-option label="USD" value="USD" />
                <el-option label="EUR" value="EUR" />
                <el-option label="JPY" value="JPY" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="税率(%)">
          <el-input-number v-model="form.tax_rate" :min="0" :max="1" :step="0.01" :precision="2" />
        </el-form-item>
        <el-form-item label="付款条款">
          <el-input v-model="form.payment_terms" placeholder="如: T/T 30 days" />
        </el-form-item>
      </el-form>

      <div style="margin-top: 16px">
        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px">
          <span>费用明细</span>
          <el-button size="small" @click="addLine">添加行</el-button>
        </div>
        <el-table :data="form.lines" size="small">
          <el-table-column prop="description" label="费用描述" min-width="150">
            <template #default="{ row }">
              <el-input v-model="row.description" size="small" />
            </template>
          </el-table-column>
          <el-table-column prop="category" label="类别" width="120">
            <template #default="{ row }">
              <el-select v-model="row.category" size="small">
                <el-option label="海运费" value="ocean_freight" />
                <el-option label="空运费" value="air_freight" />
                <el-option label="THC" value="thc" />
                <el-option label="文件费" value="documentation" />
                <el-option label="报关费" value="customs_clearance" />
                <el-option label="提送货费" value="pickup_delivery" />
                <el-option label="其他" value="other" />
              </el-select>
            </template>
          </el-table-column>
          <el-table-column prop="quantity" label="数量" width="80">
            <template #default="{ row }">
              <el-input-number v-model="row.quantity" :min="0" size="small" />
            </template>
          </el-table-column>
          <el-table-column prop="unit_price" label="单价" width="100">
            <template #default="{ row }">
              <el-input-number v-model="row.unit_price" :min="0" size="small" />
            </template>
          </el-table-column>
          <el-table-column prop="amount" label="金额" width="100">
            <template #default="{ row }">{{ (row.quantity * row.unit_price).toFixed(2) }}</template>
          </el-table-column>
          <el-table-column width="50">
            <template #default="{ $index }">
              <el-button link type="danger" size="small" @click="form.lines.splice($index, 1)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
      </div>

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
import { listInvoices, createInvoice } from '@/api/modules'

const invoices = ref<any[]>([])
const loading = ref(false)
const page = ref(1)
const pageSize = ref(50)
const total = ref(0)

const searchForm = reactive({ invoice_type: '', status: '' })

const dialogVisible = ref(false)
const form = reactive({
  invoice_type: 'receivable',
  currency: 'USD',
  tax_rate: 0.06,
  payment_terms: '',
  lines: [{ description: '', category: '', quantity: 1, unit_price: 0 }],
})

const statusType = (status: string) => {
  const map: Record<string, string> = { draft: 'info', issued: '', partially_paid: 'warning', paid: 'success', overdue: 'danger' }
  return map[status] || ''
}

const statusLabel = (status: string) => {
  const map: Record<string, string> = { draft: '草稿', issued: '已开具', partially_paid: '部分支付', paid: '已付清', overdue: '逾期' }
  return map[status] || status
}

const loadData = async () => {
  loading.value = true
  try {
    const res = await listInvoices({
      skip: (page.value - 1) * pageSize.value,
      limit: pageSize.value,
      invoice_type: searchForm.invoice_type || undefined,
      status: searchForm.status || undefined,
    })
    invoices.value = res.data.items
    total.value = res.data.total
  } catch (e) {
    ElMessage.error('加载失败')
  } finally {
    loading.value = false
  }
}

const showAddDialog = () => {
  form.lines = [{ description: '', category: '', quantity: 1, unit_price: 0 }]
  dialogVisible.value = true
}

const addLine = () => {
  form.lines.push({ description: '', category: '', quantity: 1, unit_price: 0 })
}

const handleSave = async () => {
  try {
    await createInvoice(form)
    ElMessage.success('创建成功')
    dialogVisible.value = false
    loadData()
  } catch (e: any) {
    ElMessage.error(e.response?.data?.detail || '保存失败')
  }
}

const viewInvoice = (_row: any) => {
  // TODO: implement detail view
  ElMessage.info('发票详情功能开发中')
}

const handleIssue = async (_row: any) => {
  // TODO: implement issue invoice API call
  ElMessage.info('开具发票功能开发中')
}

onMounted(loadData)
</script>

<style scoped>
.card-header { display: flex; justify-content: space-between; align-items: center; }
.search-form { margin-bottom: 16px; }
</style>
