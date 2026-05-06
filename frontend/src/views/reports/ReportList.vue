<template>
  <div class="report-list">
    <h2 style="margin-bottom: 24px;">数据分析报表</h2>

    <!-- 日期范围筛选 -->
    <el-card shadow="never" style="margin-bottom: 24px;">
      <el-form inline>
        <el-form-item label="日期范围">
          <el-date-picker
            v-model="dateRange"
            type="daterange"
            range-separator="至"
            start-placeholder="开始日期"
            end-placeholder="结束日期"
            value-format="YYYY-MM-DD"
            @change="onDateChange"
          />
        </el-form-item>
        <el-form-item>
          <el-button @click="resetDate">重置（最近3个月）</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 报表类型选择卡片 -->
    <el-row :gutter="20">
      <el-col :xs="24" :sm="12" :lg="6" v-for="report in reports" :key="report.path">
        <el-card
          shadow="hover"
          class="report-card"
          @click="goTo(report.path)"
          style="cursor: pointer; margin-bottom: 16px;"
        >
          <div class="report-card-icon">
            <el-icon :size="40" :color="report.color">
              <component :is="report.icon" />
            </el-icon>
          </div>
          <h3>{{ report.title }}</h3>
          <p class="report-desc">{{ report.desc }}</p>
          <div class="report-actions">
            <el-button type="primary" size="small" @click.stop="goTo(report.path)">
              查看报表
            </el-button>
            <el-button
              size="small"
              @click.stop="downloadExcel(report.type)"
              :loading="exporting === report.type"
            >
              Excel 导出
            </el-button>
          </div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  DataAnalysis, TrendCharts, Money, Notebook,
} from '@element-plus/icons-vue'
import { exportReportExcel } from '@/api/modules'

const router = useRouter()

const reports = [
  {
    path: '/reports/customer-revenue',
    type: 'customer_revenue',
    title: '客户收入分析',
    desc: '按客户维度统计订单数、应收总额、已收金额、应付成本、利润',
    icon: 'DataAnalysis',
    color: '#409eff',
  },
  {
    path: '/reports/route-volume',
    type: 'route_volume',
    title: '航线货量分析',
    desc: '按航线维度统计订单数、集装箱数、总重量、总体积、总收入',
    icon: 'TrendCharts',
    color: '#67c23a',
  },
  {
    path: '/reports/profit-analysis',
    type: 'profit_analysis',
    title: '利润分析',
    desc: '多维度利润分析：客户/航线/订单/月度，计算应收、应付、毛利、利润率',
    icon: 'Money',
    color: '#e6a23c',
  },
  {
    path: '/reports/monthly-summary',
    type: 'monthly_summary',
    title: '月度业务汇总',
    desc: '按月统计订单数、应收、应付、利润、利润率趋势',
    icon: 'Notebook',
    color: '#909399',
  },
]

const today = new Date()
const threeMonthsAgo = new Date()
threeMonthsAgo.setMonth(threeMonthsAgo.getMonth() - 3)

const dateRange = ref<[string, string]>([
  threeMonthsAgo.toISOString().split('T')[0],
  today.toISOString().split('T')[0],
])

const exporting = ref<string | null>(null)

const onDateChange = () => {
  // Just update the range, no action needed here
}

const resetDate = () => {
  const end = new Date()
  const start = new Date()
  start.setMonth(start.getMonth() - 3)
  dateRange.value = [
    start.toISOString().split('T')[0],
    end.toISOString().split('T')[0],
  ]
}

const goTo = (path: string) => {
  const params = new URLSearchParams()
  if (dateRange.value?.[0]) params.set('start_date', dateRange.value[0])
  if (dateRange.value?.[1]) params.set('end_date', dateRange.value[1])
  router.push({ path, query: Object.fromEntries(params) })
}

const downloadExcel = async (reportType: string) => {
  exporting.value = reportType
  try {
    const params: Record<string, any> = {}
    if (dateRange.value?.[0]) params.start_date = dateRange.value[0]
    if (dateRange.value?.[1]) params.end_date = dateRange.value[1]

    const res = await exportReportExcel(reportType, params)
    // Create download link from blob
    const url = window.URL.createObjectURL(new Blob([res.data]))
    const link = document.createElement('a')
    link.href = url
    const todayStr = new Date().toISOString().split('T')[0]
    const names: Record<string, string> = {
      customer_revenue: '客户收入分析',
      route_volume: '航线货量分析',
      profit_analysis: '利润分析',
      monthly_summary: '月度业务汇总',
    }
    link.setAttribute('download', `${names[reportType] || reportType}_${todayStr}.xlsx`)
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    window.URL.revokeObjectURL(url)
    ElMessage.success('导出成功')
  } catch (e: any) {
    console.error('Export failed:', e)
    ElMessage.error('导出失败：' + (e.message || '未知错误'))
  } finally {
    exporting.value = null
  }
}
</script>

<style scoped>
.report-card {
  text-align: center;
  padding: 24px 16px;
  transition: transform 0.2s, box-shadow 0.2s;
}
.report-card:hover {
  transform: translateY(-4px);
}
.report-card-icon {
  margin-bottom: 12px;
}
h3 {
  margin: 8px 0;
  font-size: 16px;
  color: #303133;
}
.report-desc {
  color: #909399;
  font-size: 13px;
  line-height: 1.5;
  margin: 8px 0 16px;
  min-height: 40px;
}
.report-actions {
  display: flex;
  gap: 8px;
  justify-content: center;
}
</style>
