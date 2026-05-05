<template>
  <div v-loading="loading">
    <el-card>
      <template #header>
        <div class="card-header">
          <span>客户详情 - {{ customer?.name }}</span>
          <el-button @click="$router.back()">返回</el-button>
        </div>
      </template>

      <el-descriptions :column="2" border v-if="customer">
        <el-descriptions-item label="公司名称">{{ customer.name }}</el-descriptions-item>
        <el-descriptions-item label="类型">{{ customer.customer_type }}</el-descriptions-item>
        <el-descriptions-item label="行业">{{ customer.industry || '-' }}</el-descriptions-item>
        <el-descriptions-item label="国家">{{ customer.country || '-' }}</el-descriptions-item>
        <el-descriptions-item label="城市">{{ customer.city || '-' }}</el-descriptions-item>
        <el-descriptions-item label="状态">
          <el-tag :type="customer.status === 'active' ? 'success' : 'info'">{{ customer.status }}</el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="地址" :span="2">{{ customer.address || '-' }}</el-descriptions-item>
        <el-descriptions-item label="税号">{{ customer.tax_number || '-' }}</el-descriptions-item>
        <el-descriptions-item label="信用额度">{{ customer.credit_limit }}</el-descriptions-item>
        <el-descriptions-item label="余额">{{ customer.balance }}</el-descriptions-item>
        <el-descriptions-item label="备注" :span="2">{{ customer.notes || '-' }}</el-descriptions-item>
      </el-descriptions>
    </el-card>

    <el-card style="margin-top: 20px">
      <template #header>联系人</template>
      <el-table :data="customer?.contacts || []" size="small">
        <el-table-column prop="name" label="姓名" />
        <el-table-column prop="title" label="职位" />
        <el-table-column prop="phone" label="电话" />
        <el-table-column prop="mobile" label="手机" />
        <el-table-column prop="email" label="邮箱" />
        <el-table-column prop="wechat" label="微信" />
      </el-table>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { getCustomer } from '@/api/modules'

const route = useRoute()
const customer = ref<any>(null)
const loading = ref(false)

onMounted(async () => {
  loading.value = true
  try {
    const res = await getCustomer(Number(route.params.id))
    customer.value = res.data
  } catch (e) {
    console.error('Failed to load customer:', e)
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
</style>
