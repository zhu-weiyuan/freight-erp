<template>
  <div class="schedule-list">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>船期管理</span>
          <el-button type="primary" @click="showCreateDialog">新增船期</el-button>
        </div>
      </template>

      <!-- 搜索栏 -->
      <el-form :inline="true" :model="searchForm" class="search-bar">
        <el-form-item label="船名航次">
          <el-input v-model="searchForm.vesselName" placeholder="输入船名或航次" clearable />
        </el-form-item>
        <el-form-item label="航线">
          <el-input v-model="searchForm.route" placeholder="起运港-目的港" clearable />
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="searchForm.status" placeholder="全部" clearable>
            <el-option label="待确认" value="pending" />
            <el-option label="已确认" value="confirmed" />
            <el-option label="已开船" value="departed" />
            <el-option label="已到港" value="arrived" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="loadSchedules">搜索</el-button>
          <el-button @click="resetSearch">重置</el-button>
        </el-form-item>
      </el-form>

      <!-- 数据表格 -->
      <el-table :data="schedules" v-loading="loading" stripe>
        <el-table-column prop="scheduleNo" label="船期编号" width="140" />
        <el-table-column prop="vesselName" label="船名航次" width="160" />
        <el-table-column prop="carrier" label="船公司" width="120" />
        <el-table-column prop="route" label="航线" min-width="180" />
        <el-table-column prop="etd" label="开船日期" width="120">
          <template #default="{ row }">
            {{ formatDate(row.etd) }}
          </template>
        </el-table-column>
        <el-table-column prop="eta" label="到港日期" width="120">
          <template #default="{ row }">
            {{ formatDate(row.eta) }}
          </template>
        </el-table-column>
        <el-table-column prop="status" label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="statusType(row.status)">
              {{ statusLabel(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="160" align="center" fixed="right">
          <template #default="{ row }">
            <div class="action-btns">
              <el-button size="small" link type="primary" @click="viewDetail(row)">详情</el-button>
              <el-button size="small" link type="primary" @click="editSchedule(row)">编辑</el-button>
              <el-button size="small" link type="danger" @click="deleteSchedule(row)">删除</el-button>
            </div>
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
          @size-change="loadSchedules"
          @current-change="loadSchedules"
        />
      </div>
    </el-card>

    <!-- 新增/编辑弹窗 -->
    <el-dialog v-model="dialogVisible" :title="isEdit ? '编辑船期' : '新增船期'" width="600px">
      <el-form :model="form" :rules="rules" ref="formRef" label-width="100px">
        <el-form-item label="船名航次" prop="vesselName">
          <el-input v-model="form.vesselName" placeholder="如: COSCO SHANGHAI / 2401E" />
        </el-form-item>
        <el-form-item label="船公司" prop="carrier">
          <el-select v-model="form.carrier" placeholder="选择船公司" style="width: 100%">
            <el-option label="COSCO (中远)" value="COSCO" />
            <el-option label="MSC (地中海)" value="MSC" />
            <el-option label="CMA CGM" value="CMA_CGM" />
            <el-option label="EVERGREEN (长荣)" value="EVERGREEN" />
            <el-option label="ONE" value="ONE" />
            <el-option label="HAPAG-LLOYD (赫伯罗特)" value="HAPAG_LLOYD" />
            <el-option label="YANGMING (阳明)" value="YANGMING" />
            <el-option label="其他" value="OTHER" />
          </el-select>
        </el-form-item>
        <el-form-item label="起运港" prop="portOfLoading">
          <el-input v-model="form.portOfLoading" placeholder="如: Shanghai, CN" />
        </el-form-item>
        <el-form-item label="目的港" prop="portOfDischarge">
          <el-input v-model="form.portOfDischarge" placeholder="如: Los Angeles, US" />
        </el-form-item>
        <el-form-item label="开船日期" prop="etd">
          <el-date-picker v-model="form.etd" type="datetime" placeholder="选择日期" style="width: 100%" />
        </el-form-item>
        <el-form-item label="到港日期" prop="eta">
          <el-date-picker v-model="form.eta" type="datetime" placeholder="选择日期" style="width: 100%" />
        </el-form-item>
        <el-form-item label="截关时间" prop="cutoffTime">
          <el-date-picker v-model="form.cutoffTime" type="datetime" placeholder="SI截止" style="width: 100%" />
        </el-form-item>
        <el-form-item label="总舱位(TEU)" prop="totalTcu">
          <el-input-number v-model="form.totalTcu" :min="0" :max="10000" />
        </el-form-item>
        <el-form-item label="已用舱位" prop="usedTcu">
          <el-input-number v-model="form.usedTcu" :min="0" :max="form.totalTcu || 0" />
        </el-form-item>
        <el-form-item label="状态" prop="status">
          <el-select v-model="form.status" placeholder="选择状态" style="width: 100%">
            <el-option label="待确认" value="pending" />
            <el-option label="已确认" value="confirmed" />
            <el-option label="已开船" value="departed" />
            <el-option label="已到港" value="arrived" />
          </el-select>
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.remarks" type="textarea" :rows="3" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitForm" :loading="submitting">保存</el-button>
      </template>
    </el-dialog>

    <!-- 详情弹窗 -->
    <el-dialog v-model="detailVisible" title="船期详情" width="700px">
      <el-descriptions :column="2" border v-if="currentSchedule">
        <el-descriptions-item label="船期编号">{{ currentSchedule.scheduleNo }}</el-descriptions-item>
        <el-descriptions-item label="状态">
          <el-tag :type="statusType(currentSchedule.status)">
            {{ statusLabel(currentSchedule.status) }}
          </el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="船名航次">{{ currentSchedule.vesselName }}</el-descriptions-item>
        <el-descriptions-item label="船公司">{{ currentSchedule.carrier }}</el-descriptions-item>
        <el-descriptions-item label="航线">
          {{ currentSchedule.portOfLoading }} → {{ currentSchedule.portOfDischarge }}
        </el-descriptions-item>
        <el-descriptions-item label="舱位">
          {{ currentSchedule.usedTcu || 0 }} / {{ currentSchedule.totalTcu || 0 }} TEU
        </el-descriptions-item>
        <el-descriptions-item label="开船日期">{{ formatDate(currentSchedule.etd) }}</el-descriptions-item>
        <el-descriptions-item label="到港日期">{{ formatDate(currentSchedule.eta) }}</el-descriptions-item>
        <el-descriptions-item label="截关时间">{{ formatDate(currentSchedule.cutoffTime) }}</el-descriptions-item>
        <el-descriptions-item label="备注" :span="2">{{ currentSchedule.remarks || '-' }}</el-descriptions-item>
      </el-descriptions>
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
  pending: '待确认',
  confirmed: '已确认',
  departed: '已开船',
  arrived: '已到港',
}

const statusTypeMap: Record<string, string> = {
  pending: 'info',
  confirmed: '',
  departed: 'warning',
  arrived: 'success',
}

const statusLabel = (s: string) => statusMap[s] || s
const statusType = (s: string) => statusTypeMap[s] || 'info'
const formatDate = (d?: string) => d ? new Date(d).toLocaleString('zh-CN') : '-'

// 数据
const schedules = ref<any[]>([])
const loading = ref(false)
const dialogVisible = ref(false)
const detailVisible = ref(false)
const isEdit = ref(false)
const submitting = ref(false)
const formRef = ref<FormInstance>()
const currentSchedule = ref<any>(null)

const searchForm = reactive({ vesselName: '', route: '', status: '' })
const pagination = reactive({ page: 1, pageSize: 20, total: 0 })

const emptyForm = {
  vesselName: '', carrier: '', portOfLoading: '', portOfDischarge: '',
  etd: '', eta: '', cutoffTime: '', totalTcu: 0, usedTcu: 0,
  status: 'pending' as string, remarks: '',
}
const form = reactive({ ...emptyForm })

const rules = {
  vesselName: [{ required: true, message: '请输入船名航次', trigger: 'blur' }],
  carrier: [{ required: true, message: '请选择船公司', trigger: 'change' }],
  portOfLoading: [{ required: true, message: '请输入起运港', trigger: 'blur' }],
  portOfDischarge: [{ required: true, message: '请输入目的港', trigger: 'blur' }],
}

// 加载数据
const loadSchedules = async () => {
  loading.value = true
  try {
    const resp = await api.get('/shipments/schedules', {
      params: { skip: (pagination.page - 1) * pagination.pageSize, limit: pagination.pageSize },
    })
    schedules.value = resp.data.items || resp.data
    pagination.total = resp.data.total || 0
  } catch (e: any) {
    ElMessage.error('加载船期失败: ' + (e.response?.data?.detail || e.message))
  } finally {
    loading.value = false
  }
}

const resetSearch = () => {
  searchForm.vesselName = ''
  searchForm.route = ''
  searchForm.status = ''
  pagination.page = 1
  loadSchedules()
}

// 弹窗操作
const showCreateDialog = () => {
  isEdit.value = false
  Object.assign(form, emptyForm)
  dialogVisible.value = true
}

const editSchedule = (row: any) => {
  isEdit.value = true
  Object.assign(form, {
    ...row,
    etd: row.etd ? new Date(row.etd) : '',
    eta: row.eta ? new Date(row.eta) : '',
    cutoffTime: row.cutoffTime ? new Date(row.cutoffTime) : '',
  })
  dialogVisible.value = true
}

const viewDetail = (row: any) => {
  currentSchedule.value = row
  detailVisible.value = true
}

// 提交表单
const submitForm = async () => {
  await formRef.value?.validate()
  submitting.value = true
  try {
    const payload = { ...form }
    if (isEdit.value) {
      await api.put(`/shipments/schedules/${(form as any).id}`, payload)
      ElMessage.success('船期更新成功')
    } else {
      await api.post('/shipments/schedules', payload)
      ElMessage.success('船期创建成功')
    }
    dialogVisible.value = false
    loadSchedules()
  } catch (e: any) {
    ElMessage.error('保存失败: ' + (e.response?.data?.detail || e.message))
  } finally {
    submitting.value = false
  }
}

// 删除
const deleteSchedule = async (row: any) => {
  try {
    await ElMessageBox.confirm(`确定删除船期 ${row.scheduleNo}？`, '确认', { type: 'warning' })
    await api.delete(`/shipments/schedules/${row.id}`)
    ElMessage.success('删除成功')
    loadSchedules()
  } catch (e: any) {
    if (e !== 'cancel') ElMessage.error('删除失败: ' + (e.response?.data?.detail || e.message))
  }
}

onMounted(loadSchedules)
</script>

<style scoped>
.schedule-list { padding: 20px; }
.card-header { display: flex; justify-content: space-between; align-items: center; }
.search-bar { margin-bottom: 16px; }
.pagination { margin-top: 16px; display: flex; justify-content: flex-end; }
.action-btns { display: flex; gap: 4px; justify-content: center; white-space: nowrap; }
</style>
