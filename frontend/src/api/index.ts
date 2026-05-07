import axios from 'axios'
import { ElMessage } from 'element-plus'

const api = axios.create({
  baseURL: '/api/v1',
  timeout: 15000,
})

// Request interceptor: add auth token
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// Response interceptor: unified error handling
api.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = error.response?.status
    const detail = error.response?.data?.detail

    if (status === 401) {
      localStorage.removeItem('token')
      window.location.href = '/login'
    } else if (status === 403) {
      ElMessage.error(detail || '无权限访问此资源')
    } else if (status === 404) {
      ElMessage.warning(detail || '请求的资源不存在')
    } else if (status && status >= 500) {
      ElMessage.error('服务器错误，请稍后重试')
    } else if (status === 422) {
      // Pydantic validation error — show field-level messages
      const errs = error.response?.data?.detail
      if (Array.isArray(errs)) {
        const msgs = errs.map((e: any) => `${e.loc?.join('.')}: ${e.msg}`).join('; ')
        ElMessage.error(msgs || '请求参数错误')
      } else {
        ElMessage.error(detail || '请求参数错误')
      }
    } else if (error.code === 'ECONNABORTED') {
      ElMessage.warning('请求超时，请检查网络连接')
    } else if (!error.response) {
      ElMessage.error('网络连接失败，请检查服务是否可用')
    }

    return Promise.reject(error)
  }
)

export default api

// Audit logs
export function getAuditLogs(params: any) {
  return api.get('/audit/', { params }).then(r => r.data)
}
