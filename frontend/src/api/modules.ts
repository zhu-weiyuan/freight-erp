import api from './index'

// Auth
export const login = (data: { username: string; password: string }) =>
  api.post('/auth/login', data)

export const register = (data: any) =>
  api.post('/auth/register', data)

export const getMe = () =>
  api.get('/auth/me')

// Customers
export const listCustomers = (params: any) =>
  api.get('/customers/', { params })

export const getCustomer = (id: number) =>
  api.get(`/customers/${id}`)

export const createCustomer = (data: any) =>
  api.post('/customers/', data)

export const updateCustomer = (id: number, data: any) =>
  api.put(`/customers/${id}`, data)

export const deleteCustomer = (id: number) =>
  api.delete(`/customers/${id}`)

// Orders
export const listOrders = (params: any) =>
  api.get('/orders/', { params })

export const getOrder = (id: number) =>
  api.get(`/orders/${id}`)

export const createOrder = (data: any) =>
  api.post('/orders/', data)

export const updateOrder = (id: number, data: any) =>
  api.put(`/orders/${id}`, data)

export const updateOrderStatus = (id: number, status: string) =>
  api.post(`/orders/${id}/status`, { status })

// Invoices
export const listInvoices = (params: any) =>
  api.get('/invoices/', { params })

export const getInvoice = (id: number) =>
  api.get(`/invoices/${id}`)

export const createInvoice = (data: any) =>
  api.post('/invoices/', data)

// Dashboard
export const getDashboard = () =>
  api.get('/dashboard/')

// ─── Reports ──────────────────────────────────────────────

/** 客户收入分析（POST） */
export const postCustomerRevenue = (data: {
  start_date: string
  end_date: string
  min_order_count?: number
  sort_by?: string
  limit?: number
}) => api.post('/reports/customer-revenue', data)

/** 客户收入分析（GET 快捷查询） */
export const getCustomerRevenue = (params: {
  months?: number
  min_order_count?: number
  sort_by?: string
  limit?: number
}) => api.get('/reports/customer-revenue', { params })

/** 航线货量分析（POST） */
export const postRouteVolume = (data: {
  start_date: string
  end_date: string
  transport_mode?: string
  sort_by?: string
  limit?: number
}) => api.post('/reports/route-volume', data)

/** 航线货量分析（GET 快捷查询） */
export const getRouteVolume = (params: {
  months?: number
  transport_mode?: string
  sort_by?: string
  limit?: number
}) => api.get('/reports/route-volume', { params })

/** 利润分析（POST） */
export const postProfitAnalysis = (data: {
  start_date: string
  end_date: string
  dimension?: string
  currency?: string
}) => api.post('/reports/profit', data)

/** 利润分析（GET 快捷查询） */
export const getProfitAnalysis = (params: {
  months?: number
  dimension?: string
}) => api.get('/reports/profit', { params })

/** 月度业务汇总（POST） */
export const postMonthlySummary = (data: {
  start_date: string
  end_date: string
}) => api.post('/reports/monthly-summary', data)

/** 月度业务汇总（GET 快捷查询） */
export const getMonthlySummary = (params: {
  months?: number
}) => api.get('/reports/monthly-summary', { params })

/** Excel 导出 */
export const exportReportExcel = (
  reportType: string,
  params?: {
    start_date?: string
    end_date?: string
    min_order_count?: number
    sort_by?: string
    limit?: number
    transport_mode?: string
    dimension?: string
    currency?: string
  },
) =>
  api.get(`/reports/export/${reportType}`, {
    params,
    responseType: 'blob',
  })

// ─── Tenants (super_admin only) ──────────────────────────────

/** 租户列表 */
export const listTenants = (params: {
  skip?: number
  limit?: number
  status?: string
  plan?: string
}) => api.get('/tenants/', { params })

/** 租户详情 */
export const getTenant = (id: number) =>
  api.get(`/tenants/${id}`)

/** 创建租户 */
export const createTenant = (data: {
  name: string
  slug?: string
  plan?: string
  contact_name?: string
  contact_email?: string
  contact_phone?: string
}) => api.post('/tenants/', data)

/** 更新租户 */
export const updateTenant = (id: number, data: {
  name?: string
  status?: string
  plan?: string
  max_users?: number | null
  max_orders_per_month?: number | null
  contact_name?: string
  contact_email?: string
  contact_phone?: string
}) => api.put(`/tenants/${id}`, data)

/** 删除租户 */
export const deleteTenant = (id: number) =>
  api.delete(`/tenants/${id}`)

/** 租户统计 */
export const getTenantStats = (id: number) =>
  api.get(`/tenants/${id}/stats`)

/** 租户用户列表 */
export const listTenantUsers = (tenantId: number, params?: {
  skip?: number
  limit?: number
}) => api.get(`/tenants/${tenantId}/users`, { params })

// ─── Charge Templates ──────────────────────────────────────

/** 费用模板列表 */
export const listChargeTemplates = (params: {
  skip?: number
  limit?: number
  category?: string
  invoice_type?: string
  keyword?: string
}) => api.get('/charge-templates/', { params })

/** 费用分类选项 */
export const getChargeCategories = () =>
  api.get('/charge-templates/categories')

/** 创建费用模板 */
export const createChargeTemplate = (data: {
  name: string
  category: string
  invoice_type: string
  unit_price: number
  currency?: string
  unit?: string
  description?: string
}) => api.post('/charge-templates/', data)

/** 更新费用模板 */
export const updateChargeTemplate = (id: number, data: any) =>
  api.put(`/charge-templates/${id}`, data)

/** 删除费用模板 */
export const deleteChargeTemplate = (id: number) =>
  api.delete(`/charge-templates/${id}`)

/** 应用模板生成发票行 */
export const applyChargeTemplates = (data: {
  template_ids: number[]
  quantity?: number
}) => api.post('/charge-templates/apply', data)


