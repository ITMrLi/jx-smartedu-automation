import axios from 'axios'
import { ElMessage } from 'element-plus'

const http = axios.create({
  baseURL: '/api',
  timeout: 30000,
})

// 请求拦截器 — 自动加 Token
http.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('jx_token')
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    return config
  },
  (error) => Promise.reject(error)
)

// 响应拦截器 — 统一错误处理
http.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response) {
      const { status, data } = error.response
      if (status === 401) {
        localStorage.removeItem('jx_token')
        window.location.href = '/login'
        ElMessage.error('登录已过期，请重新登录')
      } else {
        ElMessage.error(data?.detail || data?.message || '请求失败')
      }
    } else {
      ElMessage.error('网络连接失败，请检查后端服务')
    }
    return Promise.reject(error)
  }
)

export default http

// ── API 方法 ──
export const authApi = {
  login: (username, password) =>
    http.post('/login', { username, password }),
  status: () => http.get('/status'),
}

export const ordersApi = {
  verifyAccount: (account) =>
    http.post('/orders/verify-account', { account }, { timeout: 180000 }),
  queryCourses: (account) =>
    http.post('/orders/query-courses', { account }, { timeout: 180000 }),
  queryProgress: (account, courses) =>
    http.post('/orders/query-progress', { account, courses }),
  submit: (account, courses, config) =>
    http.post('/orders/submit', {
      account,
      courses,
      task_type: config.task_type,
      enable_quiz: config.enable_quiz,
      video_speed: config.video_speed,
      use_proxy: config.use_proxy,
    }),
  list: (params) =>
    http.get('/orders/list', { params }),
  detail: (id) =>
    http.get(`/orders/${id}`),
  cancel: (id) =>
    http.post(`/orders/${id}/cancel`),
  retry: (id) =>
    http.post(`/orders/${id}/retry`),
  logs: (id, limit = 100) =>
    http.get(`/orders/${id}/logs`, { params: { limit } }),
  clearLogs: (id) =>
    http.delete(`/orders/${id}/logs`),
  remove: (id) =>
    http.delete(`/orders/${id}`),
}
