<template>
  <div class="search-page">
    <!-- 搜索栏 -->
    <div class="search-bar">
      <el-input
        v-model="keyword"
        placeholder="搜索客户、订单、货运、单证..."
        size="large"
        clearable
        @keyup.enter="doSearch"
        ref="inputRef"
      >
        <template #prefix>
          <el-icon><Search /></el-icon>
        </template>
        <template #append>
          <el-button :icon="Search" @click="doSearch">搜索</el-button>
        </template>
      </el-input>
    </div>

    <!-- 模块过滤标签 -->
    <div class="filter-tags" v-if="hasSearched">
      <el-tag
        v-for="mod in modules"
        :key="mod.type"
        :type="activeModule === mod.type ? '' : 'info'"
        effect="plain"
        size="large"
        class="module-tag"
        @click="switchModule(mod.type)"
        closable
        v-if="mod.items.length > 0"
      >
        {{ moduleName(mod.type) }} ({{ mod.total }})
      </el-tag>
    </div>

    <!-- 搜索结果 -->
    <div class="results" v-loading="loading">
      <!-- 空状态 -->
      <el-empty v-if="!hasSearched" description="请输入关键词开始搜索" :image-size="120" />

      <!-- 无结果 -->
      <el-empty
        v-else-if="hasSearched && totalResults === 0"
        :description="`没有找到与「${keyword}」相关的结果`"
        :image-size="120"
      />

      <!-- 有结果 -->
      <template v-else>
        <div
          v-for="mod in filteredModules"
          :key="mod.type"
          class="module-section"
        >
          <div class="section-header">
            <el-icon :size="18"><component :is="moduleIcon(mod.type)" /></el-icon>
            <span class="section-title">{{ moduleName(mod.type) }}</span>
            <el-tag size="small" type="info" round>{{ mod.total }} 条</el-tag>
          </div>

          <div class="result-list">
            <div
              v-for="item in mod.items"
              :key="item.id"
              class="result-item"
              @click="goTo(item.link)"
            >
              <div class="item-icon">
                <el-icon :size="20"><component :is="moduleIcon(mod.type)" /></el-icon>
              </div>
              <div class="item-content">
                <div class="item-title" v-html="highlightKeyword(item, mod.type)"></div>
                <div class="item-meta">
                  <span v-if="mod.type === 'customer'" class="meta-tag">{{ item.type }} · {{ item.city }} · {{ item.country }}</span>
                  <span v-else-if="mod.type === 'order'" class="meta-tag">
                    状态: <el-tag size="small" :type="orderStatusType(item.status)">{{ orderStatusLabel(item.status) }}</el-tag>
                    · {{ item.transport_mode }}
                    <span v-if="item.etd">· ETD: {{ formatDate(item.etd) }}</span>
                  </span>
                  <span v-else-if="mod.type === 'shipment'" class="meta-tag">
                    箱号: {{ item.container_no }} · 封条: {{ item.seal_no }}
                  </span>
                  <span v-else-if="mod.type === 'document'" class="meta-tag">
                    类型: {{ item.doc_type }} · {{ item.shipper_name }} → {{ item.consignee_name }}
                  </span>
                </div>
              </div>
              <div class="item-arrow">
                <el-icon><ArrowRight /></el-icon>
              </div>
            </div>
          </div>

          <!-- 分页 -->
          <div class="pagination-wrap" v-if="mod.total > pageSize">
            <el-pagination
              layout="prev, pager, next"
              :current-page="modPage(mod.type)"
              :page-size="pageSize"
              :total="mod.total"
              small
              @current-change="(p: number) => handlePageChange(mod.type, p)"
            />
          </div>
        </div>
      </template>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, nextTick } from 'vue'
import { useRouter } from 'vue-router'
import { Search, ArrowRight, User, List, Van, Files } from '@element-plus/icons-vue'
import api from '@/api'

const router = useRouter()
const keyword = ref('')
const loading = ref(false)
const hasSearched = ref(false)
const modules = ref<any[]>([])
const activeModule = ref<string | null>(null)
const inputRef = ref<any>(null)

const pageSize = 20

// 各模块分页状态: { customer: 1, order: 1, ... }
const modulePages = ref<Record<string, number>>({})

const totalResults = computed(() => modules.value.reduce((sum, m) => sum + m.total, 0))

const filteredModules = computed(() => {
  if (activeModule.value) {
    return modules.value.filter(m => m.type === activeModule.value)
  }
  return modules.value.filter(m => m.items.length > 0)
})

function moduleName(type: string): string {
  const map: Record<string, string> = {
    customer: '客户',
    order: '订单',
    shipment: '货运',
    document: '单证',
  }
  return map[type] || type
}

function moduleIcon(type: string) {
  const map: Record<string, string> = {
    customer: 'User',
    order: 'List',
    shipment: 'Van',
    document: 'Files',
  }
  // Return the actual icon component name for dynamic rendering
  return map[type] || 'Document'
}

function orderStatusLabel(status: string): string {
  const map: Record<string, string> = {
    pending: '待处理',
    confirmed: '已确认',
    in_transit: '运输中',
    completed: '已完成',
    cancelled: '已取消',
  }
  return map[status] || status
}

function orderStatusType(status: string): string {
  const map: Record<string, string> = {
    pending: 'warning',
    confirmed: '',
    in_transit: 'primary',
    completed: 'success',
    cancelled: 'danger',
  }
  return map[status] || 'info'
}

function formatDate(iso: string): string {
  if (!iso) return ''
  return iso.split('T')[0]
}

function highlightKeyword(item: any, type: string): string {
  const k = keyword.value.trim()
  if (!k) return ''

  let text = ''
  if (type === 'customer') text = item.name || ''
  else if (type === 'order') text = item.order_no || ''
  else if (type === 'shipment') text = item.shipment_no || ''
  else if (type === 'document') text = `${item.doc_no || ''} ${item.title || ''}`

  if (!text) return ''
  const regex = new RegExp(`(${escapeRegex(k)})`, 'gi')
  return text.replace(regex, '<mark>$1</mark>')
}

function escapeRegex(s: string): string {
  return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
}

async function doSearch() {
  const q = keyword.value.trim()
  if (!q) return

  loading.value = true
  hasSearched.value = true
  activeModule.value = null
  // Reset all module pages
  modulePages.value = {}

  try {
    const resp = await api.get('/search', {
      params: { q, page_size: pageSize },
    })
    modules.value = resp.data.modules || []
  } catch (e: any) {
    console.error('搜索失败:', e)
    modules.value = []
  } finally {
    loading.value = false
  }
}

async function switchModule(type: string) {
  activeModule.value = type
  await searchModule(type, 1)
}

function modPage(type: string): number {
  return modulePages.value[type] || 1
}

async function handlePageChange(type: string, page: number) {
  modulePages.value[type] = page
  await searchModule(type, page)
}

async function searchModule(type: string, page: number) {
  loading.value = true
  try {
    const resp = await api.get('/search', {
      params: { q: keyword.value.trim(), module: type, page, page_size: pageSize },
    })
    const results = resp.data.modules || []
    if (results.length > 0) {
      // Update the matching module in place
      const idx = modules.value.findIndex(m => m.type === type)
      if (idx >= 0) {
        modules.value[idx] = results[0]
      } else {
        modules.value.push(results[0])
      }
    }
  } catch (e: any) {
    console.error('模块搜索失败:', e)
  } finally {
    loading.value = false
  }
}

function goTo(link: string) {
  if (link) router.push(link)
}

onMounted(() => {
  nextTick(() => {
    inputRef.value?.focus()
  })
})
</script>

<style scoped>
.search-page {
  max-width: 900px;
  margin: 0 auto;
  padding: 24px 16px;
}

.search-bar {
  margin-bottom: 20px;
}

.search-bar :deep(.el-input__wrapper) {
  border-radius: 8px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.08);
}

.filter-tags {
  display: flex;
  gap: 10px;
  margin-bottom: 20px;
  flex-wrap: wrap;
}

.module-tag {
  cursor: pointer;
  transition: all 0.2s;
}

.module-tag:hover {
  transform: translateY(-1px);
}

.results {
  min-height: 300px;
}

.module-section {
  margin-bottom: 28px;
}

.section-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 0;
  margin-bottom: 12px;
  border-bottom: 2px solid #409eff;
}

.section-title {
  font-size: 16px;
  font-weight: 600;
  color: #303133;
}

.result-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.result-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 16px;
  background: #fff;
  border-radius: 8px;
  border: 1px solid #ebeef5;
  cursor: pointer;
  transition: all 0.2s;
}

.result-item:hover {
  border-color: #409eff;
  box-shadow: 0 2px 12px rgba(64, 158, 255, 0.12);
  transform: translateX(4px);
}

.item-icon {
  flex-shrink: 0;
  width: 36px;
  height: 36px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 8px;
  background: #ecf5ff;
  color: #409eff;
}

.item-content {
  flex: 1;
  min-width: 0;
}

.item-title {
  font-size: 15px;
  font-weight: 500;
  color: #303133;
  margin-bottom: 4px;
}

.item-title mark {
  background: #ffe58f;
  color: inherit;
  padding: 0 2px;
  border-radius: 2px;
}

.item-meta {
  font-size: 13px;
  color: #909399;
}

.meta-tag {
  display: inline;
}

.item-arrow {
  flex-shrink: 0;
  color: #c0c4cc;
  transition: color 0.2s;
}

.result-item:hover .item-arrow {
  color: #409eff;
}

.pagination-wrap {
  display: flex;
  justify-content: center;
  margin-top: 16px;
}

/* 响应式 */
@media (max-width: 768px) {
  .search-page {
    padding: 12px 8px;
  }

  .result-item {
    padding: 10px 12px;
  }

  .item-icon {
    width: 30px;
    height: 30px;
  }
}
</style>
