<template>
  <div>
    <el-card>
      <template #header>
        <div class="card-header">
          <span>费用模板管理</span>
          <div>
            <el-button @click="loadCategories">刷新分类</el-button>
            <el-button @click="openApplyDialog">应用模板</el-button>
            <el-button type="primary" @click="showAddDialog">新建模板</el-button>
          </div>
        </div>
      </template>

      <!-- Search bar -->
      <el-form :inline="true" :model="searchForm" class="search-form">
        <el-form-item label="分类">
          <el-select v-model="searchForm.category" clearable placeholder="全部分类" style="width: 160px">
            <el-option v-for="c in categoryOptions" :key="c.value" :label="c.label" :value="c.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="发票类型">
          <el-select v-model="searchForm.invoice_type" clearable placeholder="全部" style="width: 120px">
            <el-option label="应收" value="receivable" />
            <el-option label="应付" value="payable" />
          </el-select>
        </el-form-item>
        <el-form-item label="关键词">
          <el-input v-model="searchForm.keyword" placeholder="模板名称/描述" clearable style="width: 180px" @clear="loadData" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="loadData">搜索</el-button>
          <el-button @click="resetSearch">重置</el-button>
        </el-form-item>
      </el-form>

      <!-- Template list -->
      <el-table :data="templates" v-loading="loading" stripe>
        <el-table-column prop="name" label="模板名称" min-width="150" />
        <el-table-column prop="category" label="分类" width="120">
          <template #default="{ row }">
            <el-tag size="small">{{ categoryLabel(row.category) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="invoice_type" label="发票类型" width="90">
          <template #default="{ row }">
            <el-tag :type="row.invoice_type === 'receivable' ? '' : 'warning'" size="small">
              {{ row.invoice_type === 'receivable' ? '应收' : '应付' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="unit_price" label="单价" width="100">
          <template #default="{ row }">{{ row.unit_price?.toFixed(2) }}</template>
        </el-table-column>
        <el-table-column prop="currency" label="币种" width="60" />
        <el-table-column prop="unit" label="计费单位" width="90">
          <template #default="{ row }">
            {{ unitLabel(row.unit) }}
          </template>
        </el-table-column>
        <el-table-column prop="description" label="描述" min-width="150" show-overflow-tooltip />
        <el-table-column prop="is_active" label="状态" width="70">
          <template #default="{ row }">
            <el-tag :type="row.is_active ? 'success' : 'info'" size="small">
              {{ row.is_active ? '启用' : '停用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="200" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="showEditDialog(row)">编辑</el-button>
            <el-button
              :link="true"
              :type="row.is_active ? 'warning' : 'success'"
              @click="toggleActive(row)"
            >
              {{ row.is_active ? '停用' : '启用' }}
            </el-button>
            <el-popconfirm title="确认删除此模板？" @confirm="handleDelete(row.id)">
              <template #reference>
                <el-button link type="danger">删除</el-button>
              </template>
            </el-popconfirm>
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

    <!-- Add / Edit Dialog -->
    <el-dialog v-model="dialogVisible" :title="isEdit ? '编辑费用模板' : '新建费用模板'" width="600px">
      <el-form :model="form" label-width="100px" ref="templateFormRef">
        <el-row>
          <el-col :span="12">
            <el-form-item label="模板名称" required>
              <el-input v-model="form.name" placeholder="如: 上海-美西海运费" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="分类" required>
              <el-select v-model="form.category" placeholder="选择分类" style="width: 100%">
                <el-option v-for="c in categoryOptions" :key="c.value" :label="c.label" :value="c.value" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-row>
          <el-col :span="12">
            <el-form-item label="发票类型" required>
              <el-select v-model="form.invoice_type" style="width: 100%">
                <el-option label="应收 (向客户收费)" value="receivable" />
                <el-option label="应付 (向供应商付款)" value="payable" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="币种">
              <el-select v-model="form.currency" style="width: 100%">
                <el-option label="USD - 美元" value="USD" />
                <el-option label="CNY - 人民币" value="CNY" />
                <el-option label="EUR - 欧元" value="EUR" />
                <el-option label="JPY - 日元" value="JPY" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-row>
          <el-col :span="12">
            <el-form-item label="单价" required>
              <el-input-number v-model="form.unit_price" :min="0" :precision="2" :step="10" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="计费单位">
              <el-select v-model="form.unit" style="width: 100%">
                <el-option label="固定费用" value="flat" />
                <el-option label="每箱 (per container)" value="per_container" />
                <el-option label="每吨 (per ton)" value="per_ton" />
                <el-option label="每立方米 (per CBM)" value="per_cbm" />
                <el-option label="每件 (per package)" value="per_pkg" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="描述">
          <el-input v-model="form.description" type="textarea" :rows="2" placeholder="费用说明，如: 上海港至洛杉矶港海运费" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSave" :loading="saving">保存</el-button>
      </template>
    </el-dialog>

    <!-- Apply Templates Dialog (quick invoice line generation) -->
    <el-dialog v-model="applyDialogVisible" title="应用模板生成费用明细" width="700px">
      <el-alert type="info" :closable="false" style="margin-bottom: 12px">
        选择启用的模板，快速生成发票行项目。数据将复制到剪贴板。
      </el-alert>
      <el-form label-width="80px">
        <el-form-item label="数量">
          <el-input-number v-model="applyQuantity" :min="1" :step="1" />
        </el-form-item>
      </el-form>
      <el-checkbox-group v-model="selectedTemplateIds">
        <el-table :data="activeTemplates">
          <el-table-column width="40">
            <template #default="{ row }">
              <el-checkbox :value="selectedTemplateIds.includes(row.id)" @change="toggleSelected(row.id)" />
            </template>
          </el-table-column>
          <el-table-column prop="name" label="模板名称" />
          <el-table-column prop="category" label="分类" width="100">
            <template #default="{ row }">{{ categoryLabel(row.category) }}</template>
          </el-table-column>
          <el-table-column prop="unit_price" label="单价" width="80">
            <template #default="{ row }">{{ row.unit_price?.toFixed(2) }}</template>
          </el-table-column>
          <el-table-column prop="unit" label="单位" width="80">
            <template #default="{ row }">{{ unitLabel(row.unit) }}</template>
          </el-table-column>
        </el-table>
      </el-checkbox-group>

      <!-- Preview generated lines -->
      <div v-if="previewLines.length > 0" style="margin-top: 16px">
        <div style="font-weight: bold; margin-bottom: 8px">预览 — 生成的费用明细:</div>
        <el-table :data="previewLines" size="small" border>
          <el-table-column prop="description" label="费用描述" min-width="200" />
          <el-table-column prop="category" label="类别" width="100" />
          <el-table-column prop="quantity" label="数量" width="60" />
          <el-table-column prop="unit_price" label="单价" width="80">
            <template #default="{ row }">{{ row.unit_price?.toFixed(2) }}</template>
          </el-table-column>
          <el-table-column prop="amount" label="金额" width="80">
            <template #default="{ row }">{{ row.amount?.toFixed(2) }}</template>
          </el-table-column>
        </el-table>
      </div>

      <template #footer>
        <el-button @click="applyDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleApply" :loading="applying" :disabled="selectedTemplateIds.length === 0">
          生成费用明细
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import {
  listChargeTemplates,
  createChargeTemplate,
  updateChargeTemplate,
  deleteChargeTemplate,
  getChargeCategories,
  applyChargeTemplates,
} from '@/api/modules'

// ── State ────────────────────────────────────────────────
const templates = ref<any[]>([])
const loading = ref(false)
const page = ref(1)
const pageSize = ref(50)
const total = ref(0)
const categoryOptions = ref<{ value: string; label: string }[]>([])

const searchForm = reactive({ category: '', invoice_type: '', keyword: '' })

// ── Dialog state ─────────────────────────────────────────
const dialogVisible = ref(false)
const isEdit = ref(false)
const editingId = ref<number | null>(null)
const saving = ref(false)

const form = reactive({
  name: '',
  category: '',
  invoice_type: 'receivable' as string,
  unit_price: 0,
  currency: 'USD',
  unit: 'flat' as string,
  description: '',
})

// ── Apply templates dialog ───────────────────────────────
const applyDialogVisible = ref(false)
const activeTemplates = ref<any[]>([])
const selectedTemplateIds = ref<number[]>([])
const applyQuantity = ref(1)
const previewLines = ref<any[]>([])
const applying = ref(false)

// ── Helpers ──────────────────────────────────────────────
const categoryLabel = (cat: string) => {
  const found = categoryOptions.value.find((c) => c.value === cat)
  return found ? found.label : cat
}

const unitLabel = (unit: string) => {
  const map: Record<string, string> = {
    flat: '固定',
    per_container: '每箱',
    per_ton: '每吨',
    per_cbm: '每CBM',
    per_pkg: '每件',
  }
  return map[unit] || unit
}

// ── Data loading ─────────────────────────────────────────
const loadData = async () => {
  loading.value = true
  try {
    const res = await listChargeTemplates({
      skip: (page.value - 1) * pageSize.value,
      limit: pageSize.value,
      category: searchForm.category || undefined,
      invoice_type: searchForm.invoice_type || undefined,
      keyword: searchForm.keyword || undefined,
    })
    templates.value = res.data.items
    total.value = res.data.total
  } catch (e: any) {
    ElMessage.error(e.response?.data?.detail || '加载失败')
  } finally {
    loading.value = false
  }
}

const loadCategories = async () => {
  try {
    const res = await getChargeCategories()
    categoryOptions.value = res.data
  } catch (e: any) {
    ElMessage.error('加载分类失败')
  }
}

const resetSearch = () => {
  searchForm.category = ''
  searchForm.invoice_type = ''
  searchForm.keyword = ''
  page.value = 1
  loadData()
}

// ── CRUD operations ──────────────────────────────────────
const showAddDialog = () => {
  isEdit.value = false
  editingId.value = null
  Object.assign(form, {
    name: '',
    category: '',
    invoice_type: 'receivable',
    unit_price: 0,
    currency: 'USD',
    unit: 'flat',
    description: '',
  })
  dialogVisible.value = true
}

const showEditDialog = (row: any) => {
  isEdit.value = true
  editingId.value = row.id
  Object.assign(form, {
    name: row.name,
    category: row.category,
    invoice_type: row.invoice_type,
    unit_price: row.unit_price,
    currency: row.currency,
    unit: row.unit,
    description: row.description || '',
  })
  dialogVisible.value = true
}

const handleSave = async () => {
  if (!form.name || !form.category) {
    ElMessage.warning('请填写模板名称和分类')
    return
  }
  saving.value = true
  try {
    if (isEdit.value && editingId.value) {
      await updateChargeTemplate(editingId.value, form)
      ElMessage.success('更新成功')
    } else {
      await createChargeTemplate(form)
      ElMessage.success('创建成功')
    }
    dialogVisible.value = false
    loadData()
  } catch (e: any) {
    ElMessage.error(e.response?.data?.detail || '保存失败')
  } finally {
    saving.value = false
  }
}

const handleDelete = async (id: number) => {
  try {
    await deleteChargeTemplate(id)
    ElMessage.success('已删除（软删除）')
    loadData()
  } catch (e: any) {
    ElMessage.error(e.response?.data?.detail || '删除失败')
  }
}

const toggleActive = async (row: any) => {
  try {
    await updateChargeTemplate(row.id, { is_active: !row.is_active })
    ElMessage.success(row.is_active ? '已停用' : '已启用')
    loadData()
  } catch (e: any) {
    ElMessage.error('操作失败')
  }
}

// ── Apply templates ──────────────────────────────────────
const openApplyDialog = async () => {
  applyDialogVisible.value = true
  selectedTemplateIds.value = []
  previewLines.value = []
  // Load active templates for selection
  try {
    const res = await listChargeTemplates({ skip: 0, limit: 200 })
    activeTemplates.value = res.data.items.filter((t: any) => t.is_active)
  } catch {
    // Use current list as fallback
    activeTemplates.value = templates.value.filter((t: any) => t.is_active)
  }
}

const toggleSelected = (id: number) => {
  const idx = selectedTemplateIds.value.indexOf(id)
  if (idx >= 0) {
    selectedTemplateIds.value.splice(idx, 1)
  } else {
    selectedTemplateIds.value.push(id)
  }
  updatePreview()
}

const updatePreview = () => {
  // Show local preview based on selected templates and quantity
  previewLines.value = activeTemplates.value
    .filter((t: any) => selectedTemplateIds.value.includes(t.id))
    .map((t: any) => {
      const qty = t.unit === 'flat' ? 1 : applyQuantity.value
      const amount = t.unit_price * (t.unit === 'flat' ? 1 : applyQuantity.value)
      return {
        description: `${t.name} (${unitLabel(t.unit)})`,
        category: categoryLabel(t.category),
        quantity: qty,
        unit_price: t.unit_price,
        amount: Math.round(amount * 100) / 100,
      }
    })
}

const handleApply = async () => {
  applying.value = true
  try {
    const res = await applyChargeTemplates({
      template_ids: selectedTemplateIds.value,
      quantity: applyQuantity.value,
    })
    previewLines.value = res.data.lines || []
    ElMessage.success(`已生成 ${previewLines.value.length} 条费用明细`)
    // In a real scenario, these lines would be passed to the invoice creation form
    // For now we just show them in the preview table
  } catch (e: any) {
    ElMessage.error(e.response?.data?.detail || '生成失败')
  } finally {
    applying.value = false
  }
}

// Watch for quantity changes to update preview
import { watch } from 'vue'
watch(applyQuantity, () => updatePreview())

onMounted(() => {
  loadData()
  loadCategories()
})
</script>

<style scoped>
.card-header { display: flex; justify-content: space-between; align-items: center; }
.search-form { margin-bottom: 16px; }
</style>
