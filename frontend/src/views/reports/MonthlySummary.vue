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
          <div class="summary-value">{{ data.total_months }}</div>
          <div class="summary-label">统计月数</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="never" class="summary-card blue">
          <div class="summary-value">{{ data.total_orders }}</div>
          <div class="summary-label">总订单</div>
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
          <div class="summary-value">{{ data.avg_margin_pct ?? 0 }}%</div>
          <div class="summary-label">平均利润率</div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 趋势图 -->
    <el-card shadow="never" style="margin-bottom: 16px;">
      <VChart :option="trendOption" autoresize style="height: 380px;" />
    </el-card>

    <!-- 数据表格 -->
    <el-card shadow="never">
      <el-table :data="data.items" stripe border v-loading="loading" style="width: 100%;">
        <el-table-column prop="month" label="月份" width="100" align="center" />
        <el-table-column prop="order_count" label="订单数" width="90" align="center" />
        <el-table-column prop="receivable" label="应收" width="140" align="right">
          <template #default="{ row }">¥{{ money(row.receivable) }}</template>
        </el-table-column>
        <el-table-column prop="payable" label="应付" width="140" align="right">
          <template #default="{ row }">¥{{ money(row.payable) }}</template>
        </el-table-column>
        <el-table-column prop="gross_profit" label="毛利" width="140" align="right">
          <template #default="{ row }">
            <span :style="{ color: row.gross_profit >= 0 ? '#67c23a' : '#f56c6c', fontWeight: 'bold' }">
              ¥{{ money(row.gross_profit) }}
            </span>
          </template>
        </el-table-column>
        <el-table-column prop="margin_pct" label="利润率" width="100" align="right">
          <template #default="{ row }">
            <el-tag
              :type="row.margin_pct >= 20 ? 'success' : row.margin_pct >= 0 ? 'warning' : 'danger'"
              size="small"
            >
              {{ row.margin_pct }}%
            </el-tag>
          </template>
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
import { BarChart, LineChart } from 'echarts/charts'
import {
  TitleComponent, TooltipComponent, LegendComponent, GridComponent,
} from 'echarts/components'
import { postMonthlySummary, exportReportExcel } from '@/api/modules'

use([CanvasRenderer, BarChart, LineChart, TitleComponent, TooltipComponent, LegendComponent, GridComponent])

const route = useRoute()

const today = new Date()
const sixMonthsAgo = new Date()
sixMonthsAgo.setMonth(sixMonthsAgo.getMonth() - 6)

const dateRange = ref<[string, string]>([
  (route.query.start_date as string) || sixMonthsAgo.toISOString().split('T')[0],
  (route.query.end_date as string) || today.toISOString().split('T')[0],
])

const loading = ref(false)
const data = ref<any>({
  total_months: 0,
  total_orders: 0,
  total_profit: 0,
  avg_margin_pct: 0,
  items: [],
})

const money = (v: number) => (v ?? 0).toFixed(2)

// 趋势图：订单数(柱状) + 利润率(折线) + 应收/应付(面积)
const trendOption = computed(() => ({
  title: {
    text: '月度业务趋势',
    left: 'center',
    textStyle: { fontSize: 14, color: '#606266' },
  },
  tooltip: {
    trigger: 'axis',
    axisPointer: { type: 'cross' },
  },
  legend: {
    top: 30,
    data: ['订单数', '应收', '应付', '利润', '利润率'],
  },
  grid: { left: 60, right: 60, top: 70, bottom: 40 },
  xAxis: {
    type: 'category',
    data: data.value.items.map((i: any) => i.month),
    axisLabel: { fontSize: 11 },
  },
  yAxis: [
    {
      type: 'value',
      name: '金额 (¥)',
      axisLabel: {
        formatter: (v: number) => `¥${(v / 10000).toFixed(0)}万`,
      },
    },
    {
      type: 'value',
      name: '利润率 (%)',
      axisLabel: { formatter: '{value}%' },
      splitLine: { show: false },
    },
  ],
  series: [
    {
      name: '订单数',
      type: 'bar',
      data: data.value.items.map((i: any) => i.order_count),
      itemStyle: { color: 'rgba(64,158,255,0.3)', borderRadius: [4, 4, 0, 0] },
      barMaxWidth: 30,
    },
    {
      name: '应收',
      type: 'line',
      data: data.value.items.map((i: any) => i.receivable),
      smooth: true,
      symbol: 'circle',
      symbolSize: 5,
      lineStyle: { width: 2, color: '#409eff' },
      itemStyle: { color: '#409eff' },
    },
    {
      name: '应付',
      type: 'line',
      data: data.value.items.map((i: any) => i.payable),
      smooth: true,
      symbol: 'circle',
      symbolSize: 5,
      lineStyle: { width: 2, color: '#e6a23c' },
      itemStyle: { color: '#e6a23c' },
    },
    {
      name: '利润',
      type: 'bar',
      data: data.value.items.map((i: any) => i.gross_profit),
      itemStyle: {
        color: (p: any) => (p.value >= 0 ? '#67c23a' : '#f56c6c'),
        borderRadius: [4, 4, 0, 0],
      },
      barMaxWidth: 30,
    },
    {
      name: '利润率',
      type: 'line',
      yAxisIndex: 1,
      data: data.value.items.map((i: any) => i.margin_pct),
      smooth: true,
      symbol: 'diamond',
      symbolSize: 6,
      lineStyle: { width: 2, color: '#9c27b0', type: 'dashed' },
      itemStyle: { color: '#9c27b0' },
    },
  ],
}))

const fetchData = async () => {
  loading.value = true
  try {
    const res = await postMonthlySummary({
      start_date: dateRange.value?.[0] || '',
      end_date: dateRange.value?.[1] || '',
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
    const res = await exportReportExcel('monthly_summary', {
      start_date: dateRange.value?.[0],
      end_date: dateRange.value?.[1],
    })
    const url = window.URL.createObjectURL(new Blob([res.data]))
    const link = document.createElement('a')
    link.href = url
    link.setAttribute('download', `月度业务汇总_${new Date().toISOString().split('T')[0]}.xlsx`)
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
