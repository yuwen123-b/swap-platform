import request from './request'
import type { Item, PageResult } from '../types'

export interface ItemQuery {
  category_id?: number
  keyword?: string
  status?: number
  page?: number
  size?: number
  [key: string]: unknown
}

export interface Category {
  id: number
  name: string
  icon?: string
  [key: string]: unknown
}

export const getItems = (params?: ItemQuery, config: Record<string, unknown> = {}) =>
  request.get<PageResult<Item>>('/items', { params, ...config })

export const getItem = (id: number | string) => request.get<Item>(`/items/${id}`)

// 语义化别名：获取物品详情
export const getItemDetail = (id: number | string) => getItem(id)

export const getCategories = (config: Record<string, unknown> = {}) =>
  request.get<Category[]>('/categories', config)

// FormData（multipart）由 Axios 自动补 boundary；提交后物品进入待审核。
export const uploadItem = (formData: FormData) => request.post<Item>('/items', formData)
