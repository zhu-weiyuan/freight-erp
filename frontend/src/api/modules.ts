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
