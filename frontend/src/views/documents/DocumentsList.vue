<template>
  <div class="documents-list">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>单证管理</span>
          <el-button type="primary" @click="showGenerateDialog">生成单证</el-button>
        </div>
      </template>

      <!-- 搜索栏 -->
      <el-form :inline="true" :model="searchForm" class="search-bar">
        <el-form-item label="单证类型">
          <el-select v-model="searchForm.docType" placeholder="全部" clearable>
            <el-option label="提单 B/L" value="bill_of_lading" />
            <el-option label="商业发票" value="commercial_invoice" />
            <el-option label="装箱单" value="packing_list" />
            <el-option label="报关委托书" value="customs_declaration" />
            <el-option label="原产地证" value="certificate_of_origin" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="searchForm.status" placeholder="全部" clearable>
            <el-option label="草稿" value="draft" />
            <el-option label="已生成" value="generated" />
            <el-option label="已确认" value="confirmed" />
            <el-option label="已归档" value="archived" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="loadDocuments">搜索</el-button>
        </el-form-item>
      </el-form>

      <!-- 数据表格 -->
      <el-table :data="documents" v-loading="loading" stripe>
        <el-table-column prop="docNo" label="单证编号" width="160" />
        <el-table-column prop="docType" label="类型" width="120">
          <template #default="{ row }">
            {{ typeLabel(row.docType) }}
          </template>
        </el-table-column>
        <el-table-column prop="title" label="标题" min-width="150" />
        <el-table-column prop="status" label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="statusType(row.status)" size="small">
              {{ statusLabel(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="pdfGeneratedAt" label="生成时间" width="160">
          <template #default="{ row }">
            {{ formatDate(row.pdfGeneratedAt) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="250" fixed="right">
          <template #default="{ row }">
            <el-button size="small" type="success" @click="downloadPDF(row)" :disabled="!row.pdfPath">下载</el-button>
            <el-button size="small" type="primary" @click="confirmDoc(row)" v-if="row.status === 'generated'">确认</el-button>
            <el-button size="small" @click="archiveDoc(row)" v-if="['generated','confirmed'].includes(row.status)">归档</el-button>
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
          @size-change="loadDocuments"
          @current-change="loadDocuments"
        />
      </div>
    </el-card>

    <!-- 生成单证弹窗 -->
    <el-dialog v-model="generateVisible" title="生成单证 PDF" width="500px">
      <el-form :model="genForm" label-width="100px">
        <el-form-item label="单证类型">
          <el-select v-model="genForm.docType" style="width: 100%">
            <el-option label="提单 B/L (英文)" value="bill_of_lading_en" />
            <el-option label="提单 B/L (中文)" value="bill_of_lading_zh" />
            <el-option label="装箱单 (英文)" value="packing_list_en" />
            <el-option label="商业发票 (英文)" value="commercial_invoice_en" />
            <el-option label="报关委托书 (中文)" value="customs_declaration_zh" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="generateVisible = false">取消</el-button>
        <el-button type="primary" @click="generatePDF" :loading="generating">生成</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { api } from '@/api'

const typeMap: Record<string, string> = {
  bill_of_lading: '提单 B/L', commercial_invoice: '商业发票', packing_list: '装箱单',
  customs_declaration: '报关委托书', certificate_of_origin: '原产地证',
  insurance_certificate: '保险单', mate_receipt: '大副收据', delivery_order: '提货单 D/O', other: '其他',
}
const statusMap: Record<string, string> = {
  draft: '草稿', generated: '已生成', confirmed: '已确认', archived: '已归档', void: '作废',
}
const statusTypeMap: Record<string, string> = {
  draft: 'info', generated: '', confirmed: 'success', archived: 'warning', void: 'danger',
}

const typeLabel = (t: string) => typeMap[t] || t
const statusLabel = (s: string) => statusMap[s] || s
const statusType = (s: string) => statusTypeMap[s] || 'info'
const formatDate = (d?: string) => d ? new Date(d).toLocaleString('zh-CN') : '-'

const documents = ref<any[]>([])
const loading = ref(false)
const generateVisible = ref(false)
const generating = ref(false)

const searchForm = reactive({ docType: '', status: '' })
const pagination = reactive({ page: 1, pageSize: 20, total: 0 })
const genForm = reactive({ docType: 'bill_of_lading_en' as string })

const loadDocuments = async () => {
  loading.value = true
  try {
    const params: any = { skip: (pagination.page - 1) * pagination.pageSize, limit: pagination.pageSize }
    if (searchForm.docType) params.doc_type = searchForm.docType
    if (searchForm.status) params.status_filter = searchForm.status
    const resp = await api.get('/api/v1/documents/', { params })
    documents.value = resp.data.items || resp.data
    pagination.total = resp.data.total || 0
  } catch (e: any) {
    ElMessage.error('加载失败: ' + (e.response?.data?.detail || e.message))
  } finally {
    loading.value = false
  }
}

const showGenerateDialog = () => { generateVisible.value = true }

const generatePDF = async () => {
  generating.value = true
  const [docType, language] = genForm.docType.split('_') as [string, string]
  try {
    const sampleData: Record<string, any> = {
      bill_of_lading: { bl_no: 'BL-TEST', shipper: 'Test Shipper', consignee: 'Test Consignee', vessel: 'Test Vessel', pol: 'Shanghai', pod: 'LA' },
      packing_list: { packing_no: 'PL-TEST', shipper: 'Shipper', consignee: 'Consignee', containers: [] },
      commercial_invoice: { invoice_no: 'CI-TEST', company_name: 'Company', customer_name: 'Customer', lines: [], total: 0 },
      customs_declaration: { ref_no: 'CD-TEST', principal_name: 'Principal', broker_name: 'Broker', goods: [] },
    }
    const resp = await api.post('/api/v1/documents/generate', {
      doc_type: docType, language, data: sampleData[docType] || {},
    })
    ElMessage.success(`PDF 生成成功 (${resp.data.filename})`)
    generateVisible.value = false
    loadDocuments()
  } catch (e: any) {
    ElMessage.error('生成失败: ' + (e.response?.data?.detail || e.message))
  } finally {
    generating.value = false
  }
}

const downloadPDF = async (row: any) => {
  try {
    const resp = await api.get(`/api/v1/documents/download/${row.id}`, { responseType: 'blob' })
    const url = window.URL.createObjectURL(new Blob([resp.data]))
    const a = document.createElement('a')
    a.href = url
    a.download = `${row.docNo}.pdf`
    a.click()
    window.URL.revokeObjectURL(url)
  } catch (e: any) {
    ElMessage.error('下载失败: ' + (e.response?.data?.detail || e.message))
  }
}

const confirmDoc = async (row: any) => {
  try {
    await api.post(`/api/v1/documents/${row.id}/confirm`)
    ElMessage.success('已确认')
    loadDocuments()
  } catch (e: any) {
    ElMessage.error(e.response?.data?.detail || '确认失败')
  }
}

const archiveDoc = async (row: any) => {
  try {
    await api.post(`/api/v1/documents/${row.id}/archive`)
    ElMessage.success('已归档')
    loadDocuments()
  } catch (e: any) {
    ElMessage.error(e.response?.data?.detail || '归档失败')
  }
}

onMounted(loadDocuments)
</script>

<style scoped>
.documents-list { padding: 20px; }
.card-header { display: flex; justify-content: space-between; align-items: center; }
.search-bar { margin-bottom: 16px; }
.pagination { margin-top: 16px; display: flex; justify-content: flex-end; }
</style>
