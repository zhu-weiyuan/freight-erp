<template>
  <div class="tenant-page">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>租户管理</span>
          <el-button type="primary" @click="openCreateDialog">
            <el-icon><Plus /></el-icon>新建租户
          </el-button>
        </div>
      </template>

      <!-- Filters -->
      <el-form :inline="true" :model="filters" class="filter-form">
        <el-form-item label="状态">
          <el-select v-model="filters.status" clearable placeholder="全部">
            <el-option label="活跃" value="active" />
            <el-option label="暂停" value="suspended" />
            <el-option label="已注销" value="cancelled" />
          </el-select>
        </el-form-item>
        <el-form-item label="套餐">
          <el-select v-model="filters.plan" clearable placeholder="全部">
            <el-option label="免费版" value="free" />
            <el-option label="基础版" value="basic" />
            <el-option label="专业版" value="pro" />
            <el-option label="企业版" value="enterprise" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="fetchTenants">查询</el-button>
          <el-button @click="resetFilters">重置</el-button>
        </el-form-item>
      </el-form>

      <!-- Table -->
      <el-table :data="tenants" v-loading="loading" stripe style="width: 100%">
        <el-table-column prop="id" label="ID" width="80" />
        <el-table-column prop="name" label="公司名称" min-width="150" />
        <el-table-column prop="slug" label="标识" width="120" />
        <el-table-column prop="status" label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="statusType(row.status)">
              {{ statusLabel(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="plan" label="套餐" width="100">
          <template #default="{ row }">
            <el-tag :type="planType(row.plan)" effect="plain">
              {{ planLabel(row.plan) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="contact_name" label="联系人" width="100" />
        <el-table-column prop="contact_email" label="联系邮箱" min-width="150" />
        <el-table-column prop="created_at" label="创建时间" width="180">
          <template #default="{ row }">
            {{ formatTime(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="200" fixed="right">
          <template #default="{ row }">
            <el-button size="small" @click="viewStats(row)">统计</el-button>
            <el-button size="small" type="primary" @click="openEditDialog(row)">编辑</el-button>
            <el-popconfirm
              title="确定要删除该租户吗？"
              confirm-button-text="确定"
              cancel-button-text="取消"
              @confirm="deleteTenant(row.id)"
            >
              <template #reference>
                <el-button size="small" type="danger">删除</el-button>
              </template>
            </el-popconfirm>
          </template>
        </el-table-column>
      </el-table>

      <!-- Pagination -->
      <div class="pagination-wrapper">
        <el-pagination
          v-model:current-page="pagination.page"
          v-model:page-size="pagination.pageSize"
          :total="pagination.total"
          :page-sizes="[10, 20, 50]"
          layout="total, sizes, prev, pager, next, jumper"
          @size-change="fetchTenants"
          @current-change="fetchTenants"
        />
      </div>
    </el-card>

    <!-- Create/Edit Dialog -->
    <el-dialog
      v-model="dialogVisible"
      :title="isEdit ? '编辑租户' : '新建租户'"
      width="500px"
      @closed="resetForm"
    >
      <el-form :model="form" :rules="rules" ref="formRef" label-width="100px">
        <el-form-item label="公司名称" prop="name">
          <el-input v-model="form.name" placeholder="请输入公司名称" />
        </el-form-item>
        <el-form-item label="标识" prop="slug" v-if="!isEdit">
          <el-input v-model="form.slug" placeholder="自动生成或手动输入" />
        </el-form-item>
        <el-form-item label="套餐" prop="plan">
          <el-select v-model="form.plan" style="width: 100%">
            <el-option label="免费版 (5用户/100订单)" value="free" />
            <el-option label="基础版 (20用户/1000订单)" value="basic" />
            <el-option label="专业版 (100用户/不限)" value="pro" />
            <el-option label="企业版 (不限)" value="enterprise" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态" prop="status" v-if="isEdit">
          <el-select v-model="form.status" style="width: 100%">
            <el-option label="活跃" value="active" />
            <el-option label="暂停" value="suspended" />
            <el-option label="已注销" value="cancelled" />
          </el-select>
        </el-form-item>
        <el-form-item label="联系人">
          <el-input v-model="form.contact_name" placeholder="联系人姓名" />
        </el-form-item>
        <el-form-item label="联系邮箱">
          <el-input v-model="form.contact_email" type="email" placeholder="邮箱地址" />
        </el-form-item>
        <el-form-item label="联系电话">
          <el-input v-model="form.contact_phone" placeholder="电话号码" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submitForm">确定</el-button>
      </template>
    </el-dialog>

    <!-- Stats Dialog -->
    <el-dialog v-model="statsVisible" title="租户统计" width="400px">
      <el-descriptions :column="1" border v-if="stats">
        <el-descriptions-item label="租户ID">{{ stats.tenant_id }}</el-descriptions-item>
        <el-descriptions-item label="用户数">{{ stats.user_count }}</el-descriptions-item>
        <el-descriptions-item label="订单数">{{ stats.order_count }}</el-descriptions-item>
        <el-descriptions-item label="发票数">{{ stats.invoice_count }}</el-descriptions-item>
      </el-descriptions>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import {
  listTenants, createTenant, updateTenant, getTenantStats,
} from '@/api/modules'

// State
const loading = ref(false)
const tenants = ref<any[]>([])
const dialogVisible = ref(false)
const statsVisible = ref(false)
const isEdit = ref(false)
const editingId = ref<number | null>(null)
const submitting = ref(false)
const formRef = ref<FormInstance>()

const filters = reactive({ status: '', plan: '' })
const pagination = reactive({ page: 1, pageSize: 20, total: 0 })

const form = reactive({
  name: '',
  slug: '',
  plan: 'free',
  status: 'active',
  contact_name: '',
  contact_email: '',
  contact_phone: '',
})

const rules: FormRules = {
  name: [{ required: true, message: '请输入公司名称', trigger: 'blur' }],
}

const stats = ref<any>(null)

// Helpers
const statusType = (s: string) => ({ active: 'success', suspended: 'warning', cancelled: 'danger' }[s] || 'info')
const statusLabel = (s: string) => ({ active: '活跃', suspended: '暂停', cancelled: '已注销' }[s] || s)
const planType = (p: string) => ({ free: 'info', basic: '', pro: 'success', enterprise: 'warning' }[p] || 'info')
const planLabel = (p: string) => ({ free: '免费版', basic: '基础版', pro: '专业版', enterprise: '企业版' }[p] || p)
const formatTime = (t: string) => t ? new Date(t).toLocaleString('zh-CN') : '-'

// Actions
const fetchTenants = async () => {
  loading.value = true
  try {
    const skip = (pagination.page - 1) * pagination.pageSize
    const res: any = await listTenants({
      status: filters.status || undefined,
      plan: filters.plan || undefined,
      skip,
      limit: pagination.pageSize,
    })
    tenants.value = res.items || []
    pagination.total = res.total || 0
  } catch (e: any) {
    ElMessage.error(e.response?.data?.detail || '获取租户列表失败')
  } finally {
    loading.value = false
  }
}

const resetFilters = () => {
  filters.status = ''
  filters.plan = ''
  pagination.page = 1
  fetchTenants()
}

const openCreateDialog = () => {
  isEdit.value = false
  editingId.value = null
  Object.assign(form, { name: '', slug: '', plan: 'free', status: 'active', contact_name: '', contact_email: '', contact_phone: '' })
  dialogVisible.value = true
}

const openEditDialog = (row: any) => {
  isEdit.value = true
  editingId.value = row.id
  Object.assign(form, {
    name: row.name,
    slug: row.slug,
    plan: row.plan,
    status: row.status,
    contact_name: row.contact_name || '',
    contact_email: row.contact_email || '',
    contact_phone: row.contact_phone || '',
  })
  dialogVisible.value = true
}

const resetForm = () => {
  formRef.value?.resetFields()
}

const submitForm = async () => {
  if (!formRef.value) return
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    submitting.value = true
    try {
      const data = { ...form }
      if (isEdit.value && editingId.value) {
        await updateTenant(editingId.value, data)
        ElMessage.success('更新成功')
      } else {
        await createTenant(data)
        ElMessage.success('创建成功')
      }
      dialogVisible.value = false
      fetchTenants()
    } catch (e: any) {
      ElMessage.error(e.response?.data?.detail || '操作失败')
    } finally {
      submitting.value = false
    }
  })
}

const viewStats = async (row: any) => {
  try {
    const res: any = await getTenantStats(row.id)
    stats.value = res
    statsVisible.value = true
  } catch (e: any) {
    ElMessage.error('获取统计失败')
  }
}

const deleteTenant = async (id: number) => {
  // No delete API yet, show message
  ElMessage.warning('租户删除功能暂未开放，请联系系统管理员')
}

onMounted(() => {
  fetchTenants()
})
</script>

<style scoped>
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.filter-form {
  margin-bottom: 16px;
}
.pagination-wrapper {
  margin-top: 16px;
  display: flex;
  justify-content: flex-end;
}
</style>
