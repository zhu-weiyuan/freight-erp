<template>
  <div class="invoice-list">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>发票管理</span>
          <el-button type="primary" @click="showCreateDialog">新增发票</el-button>
        </div>
      </template>

      <!-- 搜索栏 -->
      <el-form :inline="true" :model="searchForm" class="search-bar">
        <el-form-item label="发票编号">
          <el-input v-model="searchForm.keyword" placeholder="输入编号搜索" clearable />
        </el-form-item>
        <el-form-item label="类型">
          <el-select v-model="searchForm.invoiceType" placeholder="全部" clearable>
            <el-option label="应收" value="receivable" />
            <el-option label="应付" value="payable" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="searchForm.status" placeholder="全部" clearable>
            <el-option label="草稿" value="draft" />
            <el-option label="已开具" value="issued" />
            <el-option label="部分付款" value="partial_paid" />
            <el-option label="已付清" value="paid" />
            <el-option label="逾期" value="overdue" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="loadInvoices">搜索</el-button>
          <el-button @click="resetSearch">重置</el-button>
        </el-form-item>
      </el-form>

      <!-- 数据表格 -->
      <el-table :data="invoices" v-loading="loading" stripe>
        <el-table-column prop="invoiceNo" label="发票编号" width="160" />
        <el-table-column prop="invoiceType" label="类型" width="80">
          <template #default="{ row }">
            <el-tag :type="row.invoiceType === 'receivable' ? '' : 'warning'">
              {{ row.invoiceType === 'receivable' ? '应收' : '应付' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="customerName" label="客户/供应商" min-width="150" />
        <el-table-column prop="totalAmount" label="总金额" width="120">
          <template #default="{ row }">
            {{ row.currency }} {{ row.totalAmount?.toFixed(2) || '0.00' }}
          </template>
        </el-table-column>
        <el-table-column prop="paidAmount" label="已付金额" width="120">
          <template #default="{ row }">
            {{ row.currency }} {{ row.paidAmount?.toFixed(2) || '0.00' }}
          </template>
        </el-table-column>
        <el-table-column prop="dueDate" label="到期日" width="120">
          <template #default="{ row }">
            <span :class="{ overdue: isOverdue(row.dueDate, row.status) }">
              {{ formatDate(row.dueDate) }}
            </span>
          </template>
        </el-table-column>
        <el-table-column prop="status" label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="statusType(row.status)">
              {{ statusLabel(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="200" fixed="right">
          <template #default="{ row }">
            <el-button size="small" @click="viewDetail(row)">详情</el-button>
            <el-button size="small" type="primary" @click="editInvoice(row)">编辑</el-button>
            <el-button size="small" type="danger" @click="deleteInvoice(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>

      <!-- 分页 -->
      <div class="pagination">
        <el-pagination
          v-model:current-page="pagination.page"
          v-model:page-size="pagination.pageSize"
          :total="pagination.total"
          :page-sizes="[10, 20, 50]"
          layout="total, sizes, prev, pager, next"
          @size-change="loadInvoices"
          @current-change="loadInvoices"
        />
      </div>
    </el-card>

    <!-- 新增/编辑弹窗 -->
    <el-dialog v-model="dialogVisible" :title="isEdit ? '编辑发票' : '新增发票'" width="700px">
      <el-form :model="form" :rules="rules" ref="formRef" label-width="100px">
        <el-form-item label="类型" prop="invoiceType">
          <el-radio-group v-model="form.invoiceType">
            <el-radio value="receivable">应收</el-radio>
            <el-radio value="payable">应付</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="客户ID" prop="customerId">
          <el-input-number v-model="form.customerId" :min="1" />
        </el-form-item>
        <el-form-item label="订单号">
          <el-input v-model="form.orderNo" placeholder="关联订单号（可选）" />
        </el-form-item>
        <el-form-item label="币种" prop="currency">
          <el-select v-model="form.currency" style="width: 150px">
            <el-option label="USD" value="USD" />
            <el-option label="CNY" value="CNY" />
            <el-option label="EUR" value="EUR" />
            <el-option label="JPY" value="JPY" />
          </el-select>
        </el-form-item>
        <el-form-item label="税率(%)" prop="taxRate">
          <el-input-number v-model="form.taxRate" :min="0" :max="100" :step="0.5" />
        </el-form-item>
        <el-form-item label="付款条件">
          <el-input v-model="form.paymentTerms" placeholder="如: Net 30" />
        </el-form-item>
        <el-form-item label="到期日" prop="dueDate">
          <el-date-picker v-model="form.dueDate" type="date" placeholder="选择日期" style="width: 100%" />
        </el-form-item>

        <!-- 行项目 -->
        <el-divider content-position="left">费用明细</el-divider>
        <el-table :data="form.lines" size="small">
          <el-table-column prop="description" label="描述" min-width="200">
            <template #default="{ $index }">
              <el-input v-model="form.lines[$index].description" size="small" />
            </template>
          </el-table-column>
          <el-table-column prop="quantity" label="数量" width="100">
            <template #default="{ $index }">
              <el-input-number v-model="form.lines[$index].quantity" :min="0" size="small" />
            </template>
          </el-table-column>
          <el-table-column prop="unitPrice" label="单价" width="120">
            <template #default="{ $index }">
              <el-input-number v-model="form.lines[$index].unitPrice" :min="0" size="small" />
            </template>
          </el-table-column>
          <el-table-column prop="amount" label="金额" width="120">
            <template #default="{ $index }">
              {{ (form.lines[$index].quantity * form.lines[$index].unitPrice).toFixed(2) }}
            </template>
          </el-table-column>
          <el-table-column label="操作" width="80">
            <template #default="{ $index }">
              <el-button size="small" type="danger" @click="removeLine($index)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
        <el-button type="primary" link @click="addLine" style="margin-top: 8px">+ 添加行项目</el-button>

        <el-form-item label="备注">
          <el-input v-model="form.notes" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitForm" :loading="submitting">保存</el-button>
      </template>
    </el-dialog>

    <!-- 详情弹窗 -->
    <el-dialog v-model="detailVisible" title="发票详情" width="800px">
      <div v-if="currentInvoice">
        <el-descriptions :column="2" border>
          <el-descriptions-item label="发票编号">{{ currentInvoice.invoiceNo }}</el-descriptions-item>
          <el-descriptions-item label="状态">
            <el-tag :type="statusType(currentInvoice.status)">
              {{ statusLabel(currentInvoice.status) }}
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="类型">
            {{ currentInvoice.invoiceType === 'receivable' ? '应收' : '应付' }}
          </el-descriptions-item>
          <el-descriptions-item label="币种">{{ currentInvoice.currency }}</el-descriptions-item>
          <el-descriptions-item label="客户/供应商">{{ currentInvoice.customerName || '-' }}</el-descriptions-item>
          <el-descriptions-item label="到期日">{{ formatDate(currentInvoice.dueDate) }}</el-descriptions-item>
        </el-descriptions>

        <h4 style="margin: 16px 0 8px">费用明细</h4>
        <el-table :data="currentInvoice.lines || []" size="small" border>
          <el-table-column prop="description" label="描述" />
          <el-table-column prop="quantity" label="数量" width="80" />
          <el-table-column prop="unitPrice" label="单价" width="100">
            <template #default="{ row }">{{ row.unitPrice?.toFixed(2) }}</template>
          </el-table-column>
          <el-table-column prop="amount" label="金额" width="100">
            <template #default="{ row }">{{ row.amount?.toFixed(2) }}</template>
          </el-table-column>
        </el-table>

        <div class="invoice-summary">
          <el-descriptions :column="3" border>
            <el-descriptions-item label="小计">
              {{ currentInvoice.currency }} {{ (currentInvoice.subtotal || 0).toFixed(2) }}
            </el-descriptions-item>
            <el-descriptions-item label="税额">
              {{ currentInvoice.currency }} {{ (currentInvoice.taxAmount || 0).toFixed(2) }}
            </el-descriptions-item>
            <el-descriptions-item label="总计">
              <strong>{{ currentInvoice.currency }} {{ (currentInvoice.totalAmount || 0).toFixed(2) }}</strong>
            </el-descriptions-item>
          </el-descriptions>
        </div>

        <div class="payment-section" v-if="currentInvoice.paidAmount > 0">
          <h4>付款记录</h4>
          <p>已付: {{ currentInvoice.currency }} {{ currentInvoice.paidAmount?.toFixed(2) }} /
             剩余: {{ currentInvoice.currency }} {{ (currentInvoice.totalAmount - currentInvoice.paidAmount).toFixed(2) }}</p>
        </div>
      </div>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { FormInstance } from 'element-plus'
import api from '@/api'

// 状态映射
const statusMap: Record<string, string> = {
  draft: '草稿', issued: '已开具', partial_paid: '部分付款', paid: '已付清', overdue: '逾期',
}
const statusTypeMap: Record<string, string> = {
  draft: 'info', issued: '', partial_paid: 'warning', paid: 'success', overdue: 'danger',
}
const statusLabel = (s: string) => statusMap[s] || s
const statusType = (s: string) => statusTypeMap[s] || 'info'
const formatDate = (d: string | undefined) => d ? new Date(d).toLocaleDateString('zh-CN') : '-'
// eslint-disable-next-line @typescript-eslint/no-unused-vars
const isOverdue = (_d?: string, status?: string) => status === 'overdue'

// 数据
const invoices = ref<any[]>([])
const loading = ref(false)
const dialogVisible = ref(false)
const detailVisible = ref(false)
const isEdit = ref(false)
const submitting = ref(false)
const formRef = ref<FormInstance>()
const currentInvoice = ref<any>(null)

const searchForm = reactive({ keyword: '', invoiceType: '', status: '' })
const pagination = reactive({ page: 1, pageSize: 20, total: 0 })

interface InvoiceLine { description: string; quantity: number; unitPrice: number }
const emptyForm = {
  invoiceType: 'receivable' as string, customerId: 0, orderNo: '',
  currency: 'USD', taxRate: 6, paymentTerms: '', dueDate: '',
  lines: [{ description: '', quantity: 1, unitPrice: 0 }] as InvoiceLine[],
  notes: '',
}
const form = reactive({ ...emptyForm })

const rules = {
  invoiceType: [{ required: true, message: '请选择类型', trigger: 'change' }],
  currency: [{ required: true, message: '请选择币种', trigger: 'change' }],
}

// 加载数据
const loadInvoices = async () => {
  loading.value = true
  try {
    const resp = await api.get('/api/v1/invoices', {
      params: { skip: (pagination.page - 1) * pagination.pageSize, limit: pagination.pageSize },
    })
    invoices.value = resp.data.items || resp.data
    pagination.total = resp.data.total || 0
  } catch (e: any) {
    ElMessage.error('加载发票失败: ' + (e.response?.data?.detail || e.message))
  } finally {
    loading.value = false
  }
}

const resetSearch = () => {
  searchForm.keyword = ''
  searchForm.invoiceType = ''
  searchForm.status = ''
  pagination.page = 1
  loadInvoices()
}

// 行项目操作
const addLine = () => form.lines.push({ description: '', quantity: 1, unitPrice: 0 })
const removeLine = (index: number) => { if (form.lines.length > 1) form.lines.splice(index, 1) }

// 弹窗操作
const showCreateDialog = () => {
  isEdit.value = false
  Object.assign(form, { ...emptyForm, lines: [{ description: '', quantity: 1, unitPrice: 0 }] })
  dialogVisible.value = true
}

const editInvoice = (row: any) => {
  isEdit.value = true
  Object.assign(form, {
    ...row,
    lines: row.lines?.map((l: any) => ({ ...l })) || [{ description: '', quantity: 1, unitPrice: 0 }],
  })
  dialogVisible.value = true
}

const viewDetail = (row: any) => {
  currentInvoice.value = row
  detailVisible.value = true
}

// 提交表单
const submitForm = async () => {
  await formRef.value?.validate()
  submitting.value = true
  try {
    const payload = { ...form }
    if (isEdit.value) {
      await api.put(`/api/v1/invoices/${(form as any).id}`, payload)
      ElMessage.success('发票更新成功')
    } else {
      await api.post('/api/v1/invoices', payload)
      ElMessage.success('发票创建成功')
    }
    dialogVisible.value = false
    loadInvoices()
  } catch (e: any) {
    ElMessage.error('保存失败: ' + (e.response?.data?.detail || e.message))
  } finally {
    submitting.value = false
  }
}

// 删除
const deleteInvoice = async (row: any) => {
  try {
    await ElMessageBox.confirm(`确定删除发票 ${row.invoiceNo}？`, '确认', { type: 'warning' })
    await api.delete(`/api/v1/invoices/${row.id}`)
    ElMessage.success('删除成功')
    loadInvoices()
  } catch (e: any) {
    if (e !== 'cancel') ElMessage.error('删除失败: ' + (e.response?.data?.detail || e.message))
  }
}

onMounted(loadInvoices)
</script>

<style scoped>
.invoice-list { padding: 20px; }
.card-header { display: flex; justify-content: space-between; align-items: center; }
.search-bar { margin-bottom: 16px; }
.pagination { margin-top: 16px; display: flex; justify-content: flex-end; }
.invoice-summary { margin-top: 16px; }
.payment-section { margin-top: 16px; padding: 12px; background: #f5f7fa; border-radius: 4px; }
.overdue { color: #f56c6c; font-weight: bold; }
</style>
