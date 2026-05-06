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
        <el-form-item label="分析维度">
          <el-radio-group v-model="filters.dimension" size="small">
            <el-radio-button value="customer">客户</el-radio-button>
            <el-radio-button value="route">航线</el-radio-button>
            <el-radio-button value="monthly">月度</el-radio-button>
          </el-radio-group>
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
        <el-card shadow="never" class="summary-card blue">
          <div class="summary-value">¥{{ money(data.total_receivable) }}</div>
          <div class="summary-label">应收总额</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="never" class="summary-card orange">
          <div class="summary-value">¥{{ money(data.total_payable) }}</div>
          <div class="summary-label">应付总额</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="never" class="summary-card green">
          <div class="summary-value">¥{{ money(data.total_profit) }}</div>
          <div class="summary-label">总毛利</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="never" class="summary-card purple">
          <div class="summary-value">{{ data.avg_margin_pct ?? 0 }}%</div>
          <div class="summary-label">平均利润率</div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 图表 -->
    <el-row :gutter="16" style="margin-bottom: 16px;">
      <el-col :span="16">
        <el-card shadow="never">
          <VChart :option="barOption" autoresize style="height: 340px;" />
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card shadow="never">
          <VChart :option="lineOption" autoresize style="height: 340px;" />
        </el-card>
      </el-col>
    </el-row>

    <!-- 数据表格 -->
    <el-card shadow="never">
      <el-table :data="data.items" stripe border v-loading="loading" style="width: 100%;">
        <el-table-column prop="dimension_label" label="维度" min-width="160" />
        <el-table-column prop="order_count" label="订单数" width="90" align="center" />
        <el-table-column prop="receivable" label="应收" width="130" align="right">
          <template #default="{ row }">¥{{ money(row.receivable) }}</template>
        </el-table-column>
        <el-table-column prop="payable" label="应付" width="130" align="right">
          <template #default="{ row }">¥{{ money(row.payable) }}</template>
        </el-table-column>
        <el-table-column prop="gross_profit" label="毛利" width="130" align="right">
          <template #default="{ row }">
            <span :style="{ color: row.gross_profit >= 0 ? '#67c23a' : '#f56c6c' }">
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
import { postProfitAnalysis, exportReportExcel } from '@/api/modules'

use([CanvasRenderer, BarChart, LineChart, TitleComponent, TooltipComponent, LegendComponent, GridComponent])

const route = useRoute()

const today = new Date()
const threeMonthsAgo = new Date()
threeMonthsAgo.setMonth(threeMonthsAgo.getMonth() - 3)

const dateRange = ref<[string, string]>([
  (route.query.start_date as string) || threeMonthsAgo.toISOString().split('T')[0],
  (route.query.end_date as string) || today.toISOString().split('T')[0],
])

const filters = ref({
  dimension: 'customer' as string,
})

const loading = ref(false)
const data = ref<any>({
  total_receivable: 0,
  total_payable: 0,
  total_profit: 0,
  avg_margin_pct: 0,
  items: [],
})

const money = (v: number) => (v ?? 0).toFixed(2)

// 柱状图：应收 vs 应付对比
const barOption = computed(() => {
  const top10 = data.value.items.slice(0, 10).reverse()
  return {
    title: { text: '应收 vs 应付 Top 10', left: 'center', textStyle: { fontSize: 14, color: '#606266' } },
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    legend: { top: 30 },
    grid: { left: 130, right: 30, top: 60, bottom: 30 },
    xAxis: {
      type: 'value',
      axisLabel: { formatter: (v: number) => `¥${(v / 10000).toFixed(0)}万` },
    },
    yAxis: {
      type: 'category',
      data: top10.map((i: any) => i.dimension_label),
      axisLabel: { fontSize: 11 },
    },
    series: [
      {
        name: '应收',
        type: 'bar',
        data: top10.map((i: any) => i.receivable),
        itemStyle: { color: '#409eff', borderRadius: [0, 3, 3, 0] },
      },
      {
        name: '应付',
        type: 'bar',
        data: top10.map((i: any) => i.payable),
        itemStyle: { color: '#e6a23c', borderRadius: [0, 3, 3, 0] },
      },
    ],
  }
})

// 折线图：利润率趋势
const lineOption = computed(() => ({
  title: { text: '利润率分布', left: 'center', textStyle: { fontSize: 14, color: '#606266' } },
  tooltip: { trigger: 'axis' },
  grid: { left: 60, right: 20, top: 50, bottom: 30 },
  xAxis: {
    type: 'category',
    data: data.value.items.slice(0, 15).map((i: any) => i.dimension_label),
    axisLabel: { fontSize: 9, rotate: 30 },
  },
  yAxis: {
    type: 'value',
    axisLabel: { formatter: '{value}%' },
  },
  series: [{
    name: '利润率',
    type: 'line',
    data: data.value.items.slice(0, 15).map((i: any) => i.margin_pct),
    smooth: true,
    symbol: 'circle',
    symbolSize: 6,
    lineStyle: { color: '#e6a23c', width: 2 },
    itemStyle: { color: '#e6a23c' },
    areaStyle: {
      color: {
        type: 'linear',
        x: 0, y: 0, x2: 0, y2: 1,
        colorStops: [
          { offset: 0, color: 'rgba(230,162,60,0.3)' },
          { offset: 1, color: 'rgba(230,162,60,0.05)' },
        ],
      },
    },
  }],
}))

const fetchData = async () => {
  loading.value = true
  try {
    const res = await postProfitAnalysis({
      start_date: dateRange.value?.[0] || '',
      end_date: dateRange.value?.[1] || '',
      dimension: filters.value.dimension,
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
    const res = await exportReportExcel('profit_analysis', {
      start_date: dateRange.value?.[0],
      end_date: dateRange.value?.[1],
      dimension: filters.value.dimension,
    })
    const url = window.URL.createObjectURL(new Blob([res.data]))
    const link = document.createElement('a')
    link.href = url
    link.setAttribute('download', `利润分析_${new Date().toISOString().split('T')[0]}.xlsx`)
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
.summary-card.purple .summary-value { color: #9c27b0; }
.summary-label { margin-top: 4px; color: #909399; font-size: 13px; }
</style>
