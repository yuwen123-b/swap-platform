import axios from 'axios'
import type { AxiosRequestConfig, AxiosResponse, InternalAxiosRequestConfig } from 'axios'
import { ElMessage } from 'element-plus'

/** 扩展 axios 配置：调用方可声明「本请求不要统一弹错提示」 */
export interface RequestConfig extends AxiosRequestConfig {
  skipErrorToast?: boolean
}

/**
 * 类型化请求实例。
 * 后端统一包 {code,message,data}，响应拦截器已拆包返回 data，
 * 因此这里把每个方法的返回类型直接声明为 T（而不是 AxiosResponse<T>），
 * 让业务层拿到「这就是 Item / Order」的准确补全。
 */
interface TypedRequest {
  <T = unknown>(config: RequestConfig): Promise<T>
  get<T = unknown>(url: string, config?: RequestConfig): Promise<T>
  delete<T = unknown>(url: string, config?: RequestConfig): Promise<T>
  head<T = unknown>(url: string, config?: RequestConfig): Promise<T>
  options<T = unknown>(url: string, config?: RequestConfig): Promise<T>
  post<T = unknown>(url: string, data?: unknown, config?: RequestConfig): Promise<T>
  put<T = unknown>(url: string, data?: unknown, config?: RequestConfig): Promise<T>
  patch<T = unknown>(url: string, data?: unknown, config?: RequestConfig): Promise<T>
}

const instance = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL,
  timeout: 30000,
})

instance.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const token = localStorage.getItem('token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  // ngrok 免费版会对「像浏览器」的请求返回 200+HTML 拦截页（无 CORS 头），
  // XHR 拿到它就会报 No 'Access-Control-Allow-Origin' + ERR_FAILED，此头强制放行
  config.headers['ngrok-skip-browser-warning'] = 'true'
  return config
})

instance.interceptors.response.use(
  (response: AxiosResponse) => {
    const body = response.data
    if (body.code === 0) return body.data
    if (body.code === 501) ElMessage.info('功能开发中')
    return Promise.reject(new Error(body.message || '请求失败'))
  },
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('token')
      // 防重入：/login 页自身触发的 401 不再硬跳转，避免死循环
      if (!window.location.pathname.startsWith('/login')) {
        window.location.href = `/login?redirect=${encodeURIComponent(window.location.pathname)}`
      }
    }
    if (!error.config?.skipErrorToast) {
      ElMessage.error(error.response?.data?.message || error.message || '请求失败')
    }
    return Promise.reject(error)
  },
)

// 拦截器已拆包，断言为类型化实例（运行时行为完全不变）
const request = instance as unknown as TypedRequest
export default request
