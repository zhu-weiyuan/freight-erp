<template>
  <div class="page">
    <!-- 筛选栏 -->
    <el-card shadow="never" style="margin-bottom: 16px;">
      <el-form inline>
        <el-form-item label="日期范围">
          <el-date-picker
            v-model="dateRange"
            type="daterange"
            range-separator="至"
            start-placeholder="开始日期"
            end-placeholder="结束日期"
            value-format="YYYY-MM-DD"
            @change="onSearch"
          />
        </el-form-item>
        <el-form-item label="最少订单数">
          <el-input-number v-model="filters.min_order_count" :min="0" :step="1" size="small" />
        </el-form-item>
        <el-form-item label="排序">
          <el-select v-model="filters.sort_by" size="small" style="width: 140px;">
            <el-option label="按收入" value="revenue" />
            <el-option label="按订单数" value="order_count" />
            <el-option label="按利润" value="profit" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="onSearch" :loading="loading">查询</el-button>
          <el-button @click="exportExcel">导出 Excel</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 汇总卡片 -->
    <el-row :gutter="16" style="margin-bottom: 16px;">
      <el-col :span="6">
        <el-card shadow="never" class="summary-card">
          <div class="summary-value">{{ data.total_customers }}</div>
          <div class="summary-label">客户数</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="never" class="summary-card blue">
          <div class="summary-value">¥{{ money(data.total_receivable) }}</div>
          <div class="summary-label">应收总额</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="never" class="summary-card green">
          <div class="summary-value">¥{{ money(data.total_profit) }}</div>
          <div class="summary-label">总利润</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="never" class="summary-card orange">
          <div class="summary-value">¥{{ money(data.total_payable) }}</div>
          <div class="summary-label">应付总额</div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 图表 -->
    <el-card shadow="never" style="margin-bottom: 16px;">
      <VChart :option="chartOption" autoresize style="height: 360px;" />
    </el-card>

    <!-- 数据表格 -->
    <el-card shadow="never">
      <el-table :data="data.items" stripe border v-loading="loading" style="width: 100%;">
        <el-table-column prop="customer_name" label="客户名称" min-width="140" />
        <el-table-column prop="order_count" label="订单数" width="90" align="center" />
        <el-table-column prop="total_receivable" label="应收总额" width="120" align="right">
          <template #default="{ row }">¥{{ money(row.total_receivable) }}</template>
        </el-table-column>
        <el-table-column prop="total_paid" label="已收金额" width="120" align="right">
          <template #default="{ row }">¥{{ money(row.total_paid) }}</template>
        </el-table-column>
        <el-table-column prop="total_payable" label="应付成本" width="120" align="right">
          <template #default="{ row }">¥{{ money(row.total_payable) }}</template>
        </el-table-column>
        <el-table-column prop="profit" label="利润" width="120" align="right">
          <template #default="{ row }">
            <span :style="{ color: row.profit >= 0 ? '#67c23a' : '#f56c6c' }">
              ¥{{ money(row.profit) }}
            </span>
          </template>
        </el-table-column>
        <el-table-column prop="avg_order_value" label="平均订单价值" width="130" align="right">
          <template #default="{ row }">¥{{ money(row.avg_order_value) }}</template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import VChart from 'vue-echarts'
import { use } from 'echarts/core'
import { CanvasRenderer } from 'echarts/renderers'
import { BarChart } from 'echarts/charts'
import {
  TitleComponent, TooltipComponent, LegendComponent, GridComponent,
} from 'echarts/components'
import { postCustomerRevenue, exportReportExcel } from '@/api/modules'

use([CanvasRenderer, BarChart, TitleComponent, TooltipComponent, LegendComponent, GridComponent])

const route = useRoute()

const today = new Date()
const threeMonthsAgo = new Date()
threeMonthsAgo.setMonth(threeMonthsAgo.getMonth() - 3)

const dateRange = ref<[string, string]>([
  (route.query.start_date as string) || threeMonthsAgo.toISOString().split('T')[0],
  (route.query.end_date as string) || today.toISOString().split('T')[0],
])

const filters = ref({
  min_order_count: 0,
  sort_by: 'revenue' as string,
})

const loading = ref(false)
const data = ref<any>({
  total_customers: 0,
  total_receivable: 0,
  total_profit: 0,
  total_payable: 0,
  items: [],
})

const money = (v: number) => (v ?? 0).toFixed(2)

const chartOption = computed(() => ({
  title: {
    text: '客户收入 Top 15',
    left: 'center',
    textStyle: { fontSize: 14, color: '#606266' },
  },
  tooltip: {
    trigger: 'axis',
    axisPointer: { type: 'shadow' },
    formatter: (p: any[]) => {
      const d = p[0]?.data
      return `<b>${d.name}</b><br/>收入: ¥${money(d.value)}<br/>利润: ¥${money(d.profit)}`
    },
  },
  grid: { left: 120, right: 30, top: 50, bottom: 30 },
  xAxis: {
    type: 'value',
    axisLabel: { formatter: (v: number) => `¥${(v / 10000).toFixed(0)}万` },
  },
  yAxis: {
    type: 'category',
    data: data.value.items
      .slice(0, 15)
      .reverse()
      .map((i: any) => i.customer_name),
    axisLabel: { fontSize: 11 },
  },
  series: [
    {
      name: '应收',
      type: 'bar',
      data: data.value.items
        .slice(0, 15)
        .reverse()
        .map((i: any) => ({
          value: i.total_receivable,
          profit: i.profit,
          name: i.customer_name,
        })),
      itemStyle: { color: '#409eff', borderRadius: [0, 4, 4, 0] },
    },
  ],
}))

const fetchData = async () => {
  loading.value = true
  try {
    const res = await postCustomerRevenue({
      start_date: dateRange.value?.[0] || '',
      end_date: dateRange.value?.[1] || '',
      min_order_count: filters.value.min_order_count,
      sort_by: filters.value.sort_by,
      limit: 200,
    })
    data.value = res.data
  } catch (e: any) {
    ElMessage.error('查询失败：' + (e.message || '未知错误'))
  } finally {
    loading.value = false
  }
}

const onSearch = () => fetchData()

const exportExcel = async () => {
  try {
    const res = await exportReportExcel('customer_revenue', {
      start_date: dateRange.value?.[0],
      end_date: dateRange.value?.[1],
      min_order_count: filters.value.min_order_count,
      sort_by: filters.value.sort_by,
      limit: 500,
    })
    const url = window.URL.createObjectURL(new Blob([res.data]))
    const link = document.createElement('a')
    link.href = url
    link.setAttribute('download', `客户收入分析_${new Date().toISOString().split('T')[0]}.xlsx`)
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    window.URL.revokeObjectURL(url)
    ElMessage.success('导出成功')
  } catch (e: any) {
    ElMessage.error('导出失败：' + (e.message || '未知错误'))
  }
}

onMounted(() => fetchData())
</script>

<style scoped>
.summary-card { text-align: center; padding: 12px 0; }
.summary-value { font-size: 24px; font-weight: bold; color: #303133; }
.summary-card.blue .summary-value { color: #409eff; }
.summary-card.green .summary-value { color: #67c23a; }
.summary-card.orange .summary-value { color: #e6a23c; }
.summary-label { margin-top: 4px; color: #909399; font-size: 13px; }
</style>
