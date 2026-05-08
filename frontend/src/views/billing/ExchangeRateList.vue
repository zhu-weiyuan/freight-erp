<template>
  <div>
    <!-- Tabs: Rates / Currencies / Converter -->
    <el-card>
      <el-tabs v-model="activeTab" type="card">
        <el-tab-pane label="汇率管理" name="rates" />
        <el-tab-pane label="币种管理" name="currencies" />
        <el-tab-pane label="货币转换" name="converter" />
      </el-tabs>
    </el-card>

    <!-- ════════ Rates Tab ════════ -->
    <el-card v-if="activeTab === 'rates'" style="margin-top: 12px">
      <template #header>
        <div class="card-header">
          <span>汇率列表</span>
          <div>
            <el-button @click="initCurrencies" :loading="initLoading">初始化币种</el-button>
            <el-button type="primary" @click="showAddRateDialog">录入汇率</el-button>
          </div>
        </div>
      </template>

      <!-- Search -->
      <el-form :inline="true" :model="rateSearch" class="search-form">
        <el-form-item label="基准货币">
          <el-select v-model="rateSearch.base_currency" clearable placeholder="全部" style="width: 120px">
            <el-option v-for="c in currencyList" :key="c.code" :label="`${c.code} ${c.name}`" :value="c.code" />
          </el-select>
        </el-form-item>
        <el-form-item label="目标货币">
          <el-select v-model="rateSearch.target_currency" clearable placeholder="全部" style="width: 120px">
            <el-option v-for="c in currencyList" :key="c.code" :label="`${c.code} ${c.name}`" :value="c.code" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="loadRates">搜索</el-button>
          <el-button @click="resetRateSearch">重置</el-button>
        </el-form-item>
      </el-form>

      <!-- Table -->
      <el-table :data="rates" v-loading="rateLoading" stripe>
        <el-table-column prop="id" label="ID" width="60" />
        <el-table-column label="货币对" width="180">
          <template #default="{ row }">
            <el-tag size="small">{{ row.base_currency }}</el-tag>
            <span style="margin: 0 4px">→</span>
            <el-tag size="small" type="success">{{ row.target_currency }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="rate" label="汇率" width="120">
          <template #default="{ row }">
            <span class="rate-value">{{ row.rate.toFixed(6) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="rate_date" label="生效日期" width="120" />
        <el-table-column prop="source" label="来源" width="100">
          <template #default="{ row }">
            <el-tag size="small" :type="row.source === 'manual' ? 'info' : ''">{{ sourceLabel(row.source) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建时间" width="170">
          <template #default="{ row }">{{ formatDateTime(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="150" fixed="right">
          <template #default="{ row }">
            <el-button size="small" @click="showEditRateDialog(row)">编辑</el-button>
            <el-button size="small" type="danger" @click="deleteRate(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>

      <!-- Pagination -->
      <div class="pagination-wrapper">
        <el-pagination
          background
          layout="total, sizes, prev, pager, next"
          :total="rateTotal"
          :page-sizes="[20, 50, 100]"
          :page-size="ratePageSize"
          v-model:current-page="ratePage"
          @size-change="loadRates"
          @current-change="loadRates"
        />
      </div>
    </el-card>

    <!-- ════════ Currencies Tab ════════ -->
    <el-card v-if="activeTab === 'currencies'" style="margin-top: 12px">
      <template #header>
        <div class="card-header">
          <span>币种管理</span>
          <el-button type="primary" @click="showAddCurrencyDialog">新增币种</el-button>
        </div>
      </template>

      <el-table :data="currencyList" v-loading="currencyLoading" stripe>
        <el-table-column prop="code" label="代码" width="80" />
        <el-table-column prop="name" label="名称" width="150" />
        <el-table-column prop="symbol" label="符号" width="60" />
        <el-table-column label="基准货币" width="90">
          <template #default="{ row }">
            <el-tag v-if="row.is_base" size="small" type="warning">是</el-tag>
            <span v-else>—</span>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="80">
          <template #default="{ row }">
            <el-tag :type="row.is_active ? 'success' : 'danger'" size="small">
              {{ row.is_active ? '启用' : '停用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="150" fixed="right">
          <template #default="{ row }">
            <el-button size="small" @click="showEditCurrencyDialog(row)">编辑</el-button>
            <el-button v-if="!row.is_base" size="small" type="danger" @click="deleteCurrency(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- ════════ Converter Tab ════════ -->
    <el-card v-if="activeTab === 'converter'" style="margin-top: 12px">
      <template #header>
        <span>货币转换工具</span>
      </template>

      <el-form :model="convertForm" label-width="100px" style="max-width: 500px">
        <el-form-item label="金额">
          <el-input-number v-model="convertForm.amount" :min="0.01" :precision="2" :step="100" />
        </el-form-item>
        <el-form-item label="从币种">
          <el-select v-model="convertForm.from_currency" style="width: 160px">
            <el-option v-for="c in currencyList" :key="c.code" :label="`${c.code} ${c.name}`" :value="c.code" />
          </el-select>
        </el-form-item>
        <el-form-item label="到币种">
          <el-select v-model="convertForm.to_currency" style="width: 160px">
            <el-option v-for="c in currencyList" :key="c.code" :label="`${c.code} ${c.name}`" :value="c.code" />
          </el-select>
        </el-form-item>
        <el-form-item label="汇率日期">
          <el-date-picker v-model="convertForm.rate_date" type="date" value-format="YYYY-MM-DD" placeholder="留空=最新" style="width: 160px" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="doConvert" :loading="convertLoading">转换</el-button>
        </el-form-item>

        <!-- Result -->
        <el-result v-if="convertResult" icon="success" :title="convertResult.title" sub-title="">
          <template #default>
            <div class="convert-result">
              <div class="result-row">{{ convertResult.fromLabel }}</div>
              <div class="result-arrow">↓</div>
              <div class="result-row">{{ convertResult.toLabel }}</div>
              <div class="rate-info">汇率: {{ convertResult.rate.toFixed(6) }} ({{ convertResult.rateDate }})</div>
            </div>
          </template>
        </el-result>
      </el-form>
    </el-card>

    <!-- ════════ Dialogs ════════ -->

    <!-- Add/Edit Rate Dialog -->
    <el-dialog v-model="rateDialogVisible" :title="rateEditingId ? '编辑汇率' : '录入汇率'" width="480px">
      <el-form :model="rateForm" label-width="90px" ref="rateFormRef">
        <el-form-item label="基准货币" required>
          <el-select v-model="rateForm.base_currency" style="width: 160px">
            <el-option v-for="c in currencyList" :key="c.code" :label="`${c.code} ${c.name}`" :value="c.code" />
          </el-select>
        </el-form-item>
        <el-form-item label="目标货币" required>
          <el-select v-model="rateForm.target_currency" style="width: 160px">
            <el-option v-for="c in currencyList.filter(x => x.code !== rateForm.base_currency)" :key="c.code" :label="`${c.code} ${c.name}`" :value="c.code" />
          </el-select>
        </el-form-item>
        <el-form-item label="汇率" required>
          <el-input-number v-model="rateForm.rate" :min="0.000001" :precision="6" :step="0.01" style="width: 200px" />
        </el-form-item>
        <el-form-item label="生效日期">
          <el-date-picker v-model="rateForm.rate_date" type="date" value-format="YYYY-MM-DD" style="width: 160px" />
        </el-form-item>
        <el-form-item label="来源">
          <el-select v-model="rateForm.source" style="width: 160px">
            <el-option label="手动录入" value="manual" />
            <el-option label="央行公布" value="pboct" />
            <el-option label="ECB" value="ecb" />
            <el-option label="XE.com" value="xe" />
            <el-option label="其他" value="other" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="rateDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitRate" :loading="rateSubmitLoading">保存</el-button>
      </template>
    </el-dialog>

    <!-- Add/Edit Currency Dialog -->
    <el-dialog v-model="currencyDialogVisible" :title="currencyEditingCode ? '编辑币种' : '新增币种'" width="420px">
      <el-form :model="currencyForm" label-width="80px">
        <el-form-item label="代码" required>
          <el-input v-model="currencyForm.code" maxlength="10" placeholder="如: USD, CNY, EUR" :disabled="!!currencyEditingCode" />
        </el-form-item>
        <el-form-item label="名称" required>
          <el-input v-model="currencyForm.name" placeholder="如: 美元, 人民币" />
        </el-form-item>
        <el-form-item label="符号">
          <el-input v-model="currencyForm.symbol" maxlength="10" placeholder="如: $，￥" />
        </el-form-item>
        <el-form-item label="基准货币">
          <el-switch v-model="currencyForm.is_base" />
        </el-form-item>
        <el-form-item label="启用">
          <el-switch v-model="currencyForm.is_active" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="currencyDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitCurrency" :loading="currencySubmitLoading">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import request from '@/utils/request'

const activeTab = ref('rates')

// ─── Rates ────
const rates = ref<any[]>([])
const rateLoading = ref(false)
const rateTotal = ref(0)
const ratePage = ref(1)
const ratePageSize = ref(20)
const rateSearch = reactive({ base_currency: '', target_currency: '' })

async function loadRates() {
  rateLoading.value = true
  try {
    const params: any = { skip: (ratePage.value - 1) * ratePageSize.value, limit: ratePageSize.value }
    if (rateSearch.base_currency) params.base_currency = rateSearch.base_currency
    if (rateSearch.target_currency) params.target_currency = rateSearch.target_currency
    const { data } = await request.get('/exchange-rates/rates', { params })
    rates.value = data.items || []
    rateTotal.value = data.total || 0
  } catch (e: any) {
    ElMessage.error('加载汇率失败: ' + (e.message || e))
  } finally {
    rateLoading.value = false
  }
}

function resetRateSearch() {
  rateSearch.base_currency = ''
  rateSearch.target_currency = ''
  ratePage.value = 1
  loadRates()
}

// ─── Currencies ────
const currencyList = ref<any[]>([])
const currencyLoading = ref(false)
const initLoading = ref(false)

async function loadCurrencies() {
  currencyLoading.value = true
  try {
    const { data } = await request.get('/exchange-rates/currencies', { params: { is_active: true } })
    currencyList.value = data || []
  } catch (e: any) {
    ElMessage.error('加载币种失败: ' + (e.message || e))
  } finally {
    currencyLoading.value = false
  }
}

async function initCurrencies() {
  initLoading.value = true
  try {
    await request.post('/exchange-rates/currencies/init')
    ElMessage.success('默认币种已初始化')
    loadCurrencies()
  } catch (e: any) {
    ElMessage.error('初始化失败: ' + (e.message || e))
  } finally {
    initLoading.value = false
  }
}

// ─── Rate CRUD Dialogs ────
const rateDialogVisible = ref(false)
const rateEditingId = ref<number | null>(null)
const rateSubmitLoading = ref(false)
const rateForm = reactive({
  base_currency: 'USD',
  target_currency: '',
  rate: 1.0,
  rate_date: new Date().toISOString().slice(0, 10),
  source: 'manual' as string,
})

function showAddRateDialog() {
  rateEditingId.value = null
  Object.assign(rateForm, { base_currency: 'USD', target_currency: '', rate: 1.0, rate_date: new Date().toISOString().slice(0, 10), source: 'manual' })
  rateDialogVisible.value = true
}

function showEditRateDialog(row: any) {
  rateEditingId.value = row.id
  Object.assign(rateForm, {
    base_currency: row.base_currency,
    target_currency: row.target_currency,
    rate: row.rate,
    rate_date: row.rate_date,
    source: row.source || 'manual',
  })
  rateDialogVisible.value = true
}

async function submitRate() {
  if (!rateForm.base_currency || !rateForm.target_currency || !rateForm.rate) {
    ElMessage.warning('请填写必填字段')
    return
  }
  rateSubmitLoading.value = true
  try {
    if (rateEditingId.value) {
      await request.put(`/exchange-rates/rates/${rateEditingId.value}`, rateForm)
      ElMessage.success('汇率已更新')
    } else {
      await request.post('/exchange-rates/rates', rateForm)
      ElMessage.success('汇率已录入')
    }
    rateDialogVisible.value = false
    loadRates()
  } catch (e: any) {
    ElMessage.error('操作失败: ' + (e.message || e))
  } finally {
    rateSubmitLoading.value = false
  }
}

async function deleteRate(row: any) {
  try {
    await ElMessageBox.confirm(`确定删除汇率 ${row.base_currency}→${row.target_currency} (${row.rate})？`, '确认删除', { type: 'warning' })
    await request.delete(`/exchange-rates/rates/${row.id}`)
    ElMessage.success('已删除')
    loadRates()
  } catch (e: any) {
    if (e !== 'cancel') ElMessage.error('删除失败: ' + (e.message || e))
  }
}

// ─── Currency CRUD Dialogs ────
const currencyDialogVisible = ref(false)
const currencyEditingCode = ref<string | null>(null)
const currencySubmitLoading = ref(false)
const currencyForm = reactive({
  code: '',
  name: '',
  symbol: '',
  is_base: false as unknown as number,
  is_active: true as unknown as number,
})

function showAddCurrencyDialog() {
  currencyEditingCode.value = null
  Object.assign(currencyForm, { code: '', name: '', symbol: '', is_base: false, is_active: true })
  currencyDialogVisible.value = true
}

function showEditCurrencyDialog(row: any) {
  currencyEditingCode.value = row.code
  Object.assign(currencyForm, {
    code: row.code,
    name: row.name,
    symbol: row.symbol || '',
    is_base: !!row.is_base,
    is_active: !!row.is_active,
  })
  currencyDialogVisible.value = true
}

async function submitCurrency() {
  if (!currencyForm.code || !currencyForm.name) {
    ElMessage.warning('请填写代码和名称')
    return
  }
  currencySubmitLoading.value = true
  try {
    const payload = {
      ...currencyForm,
      is_base: currencyForm.is_base ? 1 : 0,
      is_active: currencyForm.is_active ? 1 : 0,
    }
    if (currencyEditingCode.value) {
      await request.put(`/exchange-rates/currencies/${currencyEditingCode.value}`, payload)
      ElMessage.success('币种已更新')
    } else {
      await request.post('/exchange-rates/currencies', payload)
      ElMessage.success('币种已新增')
    }
    currencyDialogVisible.value = false
    loadCurrencies()
  } catch (e: any) {
    ElMessage.error('操作失败: ' + (e.message || e))
  } finally {
    currencySubmitLoading.value = false
  }
}

async function deleteCurrency(row: any) {
  try {
    await ElMessageBox.confirm(`确定删除币种 ${row.code}？`, '确认删除', { type: 'warning' })
    await request.delete(`/exchange-rates/currencies/${row.code}`)
    ElMessage.success('已删除')
    loadCurrencies()
  } catch (e: any) {
    if (e !== 'cancel') ElMessage.error('删除失败: ' + (e.message || e))
  }
}

// ─── Converter ────
const convertForm = reactive({
  amount: 1000,
  from_currency: 'USD',
  to_currency: 'CNY',
  rate_date: '' as string | undefined,
})
const convertLoading = ref(false)
const convertResult = ref<any>(null)

async function doConvert() {
  if (!convertForm.from_currency || !convertForm.to_currency) {
    ElMessage.warning('请选择币种')
    return
  }
  convertLoading.value = true
  convertResult.value = null
  try {
    const payload: any = {
      amount: convertForm.amount,
      from_currency: convertForm.from_currency,
      to_currency: convertForm.to_currency,
    }
    if (convertForm.rate_date) payload.rate_date = convertForm.rate_date
    const { data } = await request.post('/exchange-rates/convert', payload)
    convertResult.value = {
      fromLabel: `${convertForm.amount.toFixed(2)} ${convertForm.from_currency}`,
      toLabel: `${data.result.toFixed(2)} ${convertForm.to_currency}`,
      rate: data.rate,
      rateDate: data.rate_date,
      title: `${convertForm.amount.toFixed(2)} ${convertForm.from_currency} = ${data.result.toFixed(2)} ${convertForm.to_currency}`,
    }
  } catch (e: any) {
    ElMessage.error('转换失败: ' + (e.message || e))
  } finally {
    convertLoading.value = false
  }
}

// ─── Helpers ────
function sourceLabel(source: string): string {
  const map: Record<string, string> = { manual: '手动', pboct: '央行', ecb: 'ECB', xe: 'XE.com', other: '其他' }
  return map[source] || source
}

function formatDateTime(dt: string | undefined): string {
  if (!dt) return ''
  return dt.replace('T', ' ').slice(0, 19)
}

onMounted(() => {
  loadCurrencies()
  loadRates()
})
</script>

<style scoped>
.card-header { display: flex; justify-content: space-between; align-items: center; }
.search-form { margin-bottom: 12px; }
.pagination-wrapper { display: flex; justify-content: flex-end; margin-top: 12px; }
.rate-value { font-weight: bold; color: #409eff; font-family: 'Courier New', monospace; }

.convert-result {
  text-align: center;
  padding: 20px;
}
.result-row {
  font-size: 28px;
  font-weight: bold;
  margin: 8px 0;
  color: #303133;
}
.result-arrow {
  font-size: 24px;
  color: #909399;
}
.rate-info {
  font-size: 13px;
  color: #909399;
  margin-top: 8px;
}
</style>
