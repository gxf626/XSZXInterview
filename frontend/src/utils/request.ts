import axios from 'axios'
import { ElMessage } from 'element-plus'
import router from '@/router'

const request = axios.create({
  baseURL: '/api/v1',
  timeout: 300000,
})

request.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

request.interceptors.response.use(
  (resp) => {
    const data = resp.data
    if (data && typeof data.code === 'number' && data.code !== 0) {
      if (data.code === 40302) {
        router.push('/change-password')
      }
      return Promise.reject(new Error(data.message || '请求失败'))
    }
    return data
  },
  (error) => {
    const data = error.response?.data
    const code = data?.code
    const message = data?.message || error.message || '网络错误'
    if (code === 40101 || code === 40102 || error.response?.status === 401) {
      localStorage.removeItem('access_token')
      localStorage.removeItem('refresh_token')
      localStorage.removeItem('user')
      router.push('/login')
    }
    if (code === 40302) {
      router.push('/change-password')
    }
    ElMessage.error(message)
    return Promise.reject(error)
  },
)

export default request
