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
        <el-form-item label="运输方式">
          <el-select v-model="filters.transport_mode" clearable size="small" style="width: 120px;">
            <el-option label="海运" value="SEA" />
            <el-option label="空运" value="AIR" />
            <el-option label="陆运" value="LAND" />
          </el-select>
        </el-form-item>
        <el-form-item label="排序">
          <el-select v-model="filters.sort_by" size="small" style="width: 140px;">
            <el-option label="按货量" value="volume" />
            <el-option label="按收入" value="revenue" />
            <el-option label="按订单数" value="order_count" />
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
          <div class="summary-value">{{ data.total_routes }}</div>
          <div class="summary-label">航线数</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="never" class="summary-card blue">
          <div class="summary-value">{{ data.total_orders }}</div>
          <div class="summary-label">总订单</div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 图表：柱状图(收入) + 饼图(货量分布) -->
    <el-row :gutter="16" style="margin-bottom: 16px;">
      <el-col :span="14">
        <el-card shadow="never">
          <VChart :option="barOption" autoresize style="height: 320px;" />
        </el-card>
      </el-col>
      <el-col :span="10">
        <el-card shadow="never">
          <VChart :option="pieOption" autoresize style="height: 320px;" />
        </el-card>
      </el-col>
    </el-row>

    <!-- 数据表格 -->
    <el-card shadow="never">
      <el-table :data="data.items" stripe border v-loading="loading" style="width: 100%;">
        <el-table-column label="航线" min-width="180">
          <template #default="{ row }">
            {{ row.port_of_loading }} → {{ row.port_of_discharge }}
          </template>
        </el-table-column>
        <el-table-column prop="transport_mode" label="方式" width="70" align="center" />
        <el-table-column prop="order_count" label="订单数" width="80" align="center" />
        <el-table-column prop="total_containers" label="集装箱" width="90" align="center" />
        <el-table-column prop="total_weight" label="总重量(kg)" width="120" align="right">
          <template #default="{ row }">{{ number(row.total_weight) }}</template>
        </el-table-column>
        <el-table-column prop="total_volume" label="总体积(m³)" width="120" align="right">
          <template #default="{ row }">{{ number(row.total_volume) }}</template>
        </el-table-column>
        <el-table-column prop="total_revenue" label="总收入" width="130" align="right">
          <template #default="{ row }">¥{{ money(row.total_revenue) }}</template>
        </el-table-column>
        <el-table-column prop="avg_transit_days" label="平均航程(天)" width="120" align="right">
          <template #default="{ row }">{{ row.avg_transit_days ?? '-' }}</template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import VChart from 'vue-echarts'
import { use } from 'echarts/core'
import { CanvasRenderer } from 'echarts/renderers'
import { BarChart, PieChart } from 'echarts/charts'
import {
  TitleComponent, TooltipComponent, LegendComponent, GridComponent,
} from 'echarts/components'
import { postRouteVolume, exportReportExcel } from '@/api/modules'

use([CanvasRenderer, BarChart, PieChart, TitleComponent, TooltipComponent, LegendComponent, GridComponent])

const route = useRoute()

const today = new Date()
const threeMonthsAgo = new Date()
threeMonthsAgo.setMonth(threeMonthsAgo.getMonth() - 3)

const dateRange = ref<[string, string]>([
  (route.query.start_date as string) || threeMonthsAgo.toISOString().split('T')[0],
  (route.query.end_date as string) || today.toISOString().split('T')[0],
])

const filters = ref({
  transport_mode: '',
  sort_by: 'volume' as string,
})

const loading = ref(false)
const data = ref<any>({
  total_routes: 0,
  total_orders: 0,
  items: [],
})

const money = (v: number) => (v ?? 0).toFixed(2)
const number = (v: number) => (v ?? 0).toLocaleString('zh-CN', { maximumFractionDigits: 1 })

const barOption = computed(() => ({
  title: { text: '航线收入 Top 10', left: 'center', textStyle: { fontSize: 14, color: '#606266' } },
  tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
  grid: { left: 130, right: 30, top: 50, bottom: 30 },
  xAxis: {
    type: 'value',
    axisLabel: { formatter: (v: number) => `¥${(v / 10000).toFixed(0)}万` },
  },
  yAxis: {
    type: 'category',
    data: data.value.items.slice(0, 10).reverse().map((i: any) => `${i.port_of_loading}→${i.port_of_discharge}`),
    axisLabel: { fontSize: 11 },
  },
  series: [{
    name: '收入',
    type: 'bar',
    data: data.value.items.slice(0, 10).reverse().map((i: any) => i.total_revenue),
    itemStyle: { color: '#67c23a', borderRadius: [0, 4, 4, 0] },
  }],
}))

const pieOption = computed(() => ({
  title: { text: '货量分布', left: 'center', textStyle: { fontSize: 14, color: '#606266' } },
  tooltip: { trigger: 'item', formatter: '{b}: {c} m³ ({d}%)' },
  legend: { bottom: 0, itemWidth: 10, itemHeight: 10, textStyle: { fontSize: 10 } },
  series: [{
    type: 'pie',
    radius: ['40%', '70%'],
    center: ['50%', '45%'],
    avoidLabelOverlap: false,
    itemStyle: { borderRadius: 6, borderColor: '#fff', borderWidth: 2 },
    label: { show: false },
    emphasis: { label: { show: true, fontSize: 12, fontWeight: 'bold' } },
    data: data.value.items.slice(0, 8).map((i: any) => ({
      name: `${i.port_of_loading}→${i.port_of_discharge}`,
      value: i.total_volume,
    })),
  }],
}))

const fetchData = async () => {
  loading.value = true
  try {
    const res = await postRouteVolume({
      start_date: dateRange.value?.[0] || '',
      end_date: dateRange.value?.[1] || '',
      transport_mode: filters.value.transport_mode || undefined,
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
    const res = await exportReportExcel('route_volume', {
      start_date: dateRange.value?.[0],
      end_date: dateRange.value?.[1],
      transport_mode: filters.value.transport_mode || undefined,
      sort_by: filters.value.sort_by,
      limit: 500,
    })
    const url = window.URL.createObjectURL(new Blob([res.data]))
    const link = document.createElement('a')
    link.href = url
    link.setAttribute('download', `航线货量分析_${new Date().toISOString().split('T')[0]}.xlsx`)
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
.summary-label { margin-top: 4px; color: #909399; font-size: 13px; }
</style>
