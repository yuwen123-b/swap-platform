import request from './request'
import type { MerchantInfoResult, PageParams, PageResult } from '../types'

// ============================================================
// 积分商城（用户端） + 商家工作台：/api/v1/merchant
// 商家身份由后端从 JWT 反查，前端不传 merchant_id。
// 所有「错误要在页面内分叉展示」的接口都带 skipErrorToast，避免双弹。
// ============================================================

export interface MerchantShop {
  id: number
  name: string
  category?: string
  address?: string
  contact?: string
  description?: string
  logo_url?: string
  product_count?: number
  [key: string]: unknown
}

export interface MerchantProduct {
  id: number
  title: string
  description?: string
  image_url?: string
  points_cost?: number
  stock?: number
  status?: number
  [key: string]: unknown
}

export interface Redemption {
  order_id?: number
  order_no?: string
  code?: string
  points_cost?: number
  product_title?: string
  merchant_name?: string
  expires_at?: string
  points_balance?: number
  status?: number
  [key: string]: unknown
}

/* ---------------- 用户侧 ---------------- */

export const getMerchantList = (params: PageParams, config: Record<string, unknown> = {}) =>
  request.get<PageResult<MerchantShop>>('/merchant/shops', { params, ...config })

export const getShopProducts = (id: number | string, config: Record<string, unknown> = {}) =>
  request.get<{ merchant: MerchantInfoResult; list: MerchantProduct[] }>(`/merchant/shops/${id}/products`, config)

export const getMerchantDetail = (id: number | string, config: Record<string, unknown> = {}) =>
  getShopProducts(id, config)

export const redeemProduct = (productId: number | string) =>
  request.post<Redemption>('/merchant/redeem', { product_id: productId }, { skipErrorToast: true })

export const getMyRedemptions = (params: PageParams, config: Record<string, unknown> = {}) =>
  request.get<PageResult<Redemption>>('/merchant/my-redemptions', { params, ...config })

/* ---------------- 商家工作台 ---------------- */

export const applyMerchant = (data: Record<string, unknown>) =>
  request.post('/merchant/apply', data, { skipErrorToast: true })

/** 未入驻时返回 { merchant: null, enabled: true } —— 不是 404 */
export const getMerchantInfo = (config: Record<string, unknown> = {}) =>
  request.get<MerchantInfoResult>('/merchant/info', config)

export const updateMerchantInfo = (data: Record<string, unknown>) =>
  request.put('/merchant/info', data, { skipErrorToast: true })

export const getMerchantProducts = (config: Record<string, unknown> = {}) =>
  request.get<{ merchant_id?: number; merchant_status?: number; list: MerchantProduct[] }>('/merchant/products', config)

export const createMerchantProduct = (data: Record<string, unknown>) =>
  request.post('/merchant/products', data, { skipErrorToast: true })

export const updateMerchantProduct = (id: number | string, data: Record<string, unknown>) =>
  request.put(`/merchant/products/${id}`, data, { skipErrorToast: true })

export const offlineMerchantProduct = (id: number | string) =>
  request.put(`/merchant/products/${id}/offline`, {}, { skipErrorToast: true })

export const onlineMerchantProduct = (id: number | string) =>
  request.put(`/merchant/products/${id}/online`, {}, { skipErrorToast: true })

export const getMerchantRedemptions = (params: PageParams, config: Record<string, unknown> = {}) =>
  request.get<PageResult<Redemption>>('/merchant/redemptions', { params, ...config })

/** 核销码全程按字符串传：后端码可能以 0 开头（如 "012345"） */
export const verifyRedemption = (code: string | number) =>
  request.post('/merchant/redemptions/verify', { code: String(code) }, { skipErrorToast: true })

export const getMerchantDashboard = (config: Record<string, unknown> = {}) =>
  request.get<Record<string, unknown>>('/merchant/dashboard', config)

export const getSettlementSummary = (config: Record<string, unknown> = {}) =>
  request.get<Record<string, unknown>>('/merchant/settlement/summary', config)
