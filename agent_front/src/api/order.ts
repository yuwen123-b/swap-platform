import request from './request'
import type { Order, OrderStatus } from '../types'

export interface OrderQuery {
  role?: 'buyer' | 'seller' | 'all'
  status?: OrderStatus
  page?: number
  size?: number
  [key: string]: unknown
}

// skipErrorToast：调用方自己按错误类型给中文提示，避免拦截器与页面弹两次。
// 只有列表查询（getOrders）交给拦截器统一提示。

export const createOrder = (itemId: number | string, message?: string | null) =>
  request.post<Order>('/orders', { item_id: itemId, message: message || null }, { skipErrorToast: true })

export const getOrders = (params: OrderQuery) => request.get<Order[]>('/orders', { params })

export const getOrderDetail = (orderId: number | string) =>
  request.get<Order>(`/orders/${orderId}`, { skipErrorToast: true })

export const confirmOrder = (orderId: number | string) =>
  request.put<Order>(`/orders/${orderId}/confirm`, null, { skipErrorToast: true })

export const completeOrder = (orderId: number | string) =>
  request.put<Order>(`/orders/${orderId}/complete`, null, { skipErrorToast: true })

export const cancelOrder = (orderId: number | string) =>
  request.put<Order>(`/orders/${orderId}/cancel`, null, { skipErrorToast: true })
