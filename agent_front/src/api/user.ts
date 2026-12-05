import request from './request'
import type { Item, PageParams, PageResult, PointsRecord, Profile, User } from '../types'

// 个人中心：基础信息 / 助老模式 / 无障碍模式 / 行动能力 / 高对比度 / 语言
// user_id 一律由后端从 JWT 解析，前端不再传参（避免越权读改他人资料）
export const getProfile = () => request.get<Profile>('/user/profile')
export const updateProfile = (data: Partial<Profile>) => request.put<Profile>('/user/profile', data)

// 头像上传：multipart，由 Axios 自动补充 boundary
export const uploadAvatar = (formData: FormData) => request.post<User>('/user/avatar', formData)

// ========== 账户安全 ==========
export const changePassword = (data: Record<string, unknown>) => request.put('/user/password', data)
export const sendPhoneCode = (data: Record<string, unknown>) => request.post('/user/phone/send-code', data)
export const rebindPhone = (data: Record<string, unknown>) => request.put('/user/phone', data)
export const sendEmailCode = (data: Record<string, unknown>) => request.post('/user/email/send-code', data)
export const rebindEmail = (data: Record<string, unknown>) => request.put('/user/email', data)

// ========== 通知设置 ==========
export const getNotifications = () => request.get<Record<string, unknown>>('/user/notifications')
export const updateNotifications = (data: Record<string, unknown>) => request.put('/user/notifications', data)

// ========== 意见反馈 ==========
export const submitFeedback = (data: Record<string, unknown>) => request.post('/user/feedback', data)

// ========== 地址解析（文本地址 → 坐标/小区/楼栋） ==========
export const searchAddress = (data: Record<string, unknown>, config: Record<string, unknown> = {}) =>
  request.post('/user/location/search-address', data, config)

// ========== 我的物品（第二区） ==========
export const getMyItems = (params: PageParams) => request.get<PageResult<Item>>('/user/items', { params })
export const removeMyItem = (itemId: number | string) => request.put(`/user/items/${itemId}/remove`)

// ========== 碳积分（第四区） ==========
export const getCarbonSummary = () => request.get<Record<string, unknown>>('/user/carbon/summary')
export const getCarbonLogs = (params: PageParams) => request.get<PointsRecord[]>('/user/carbon/logs', { params })
export const getCarbonRank = () => request.get<Record<string, unknown>[]>('/user/carbon/rank')

// ========== 我的收藏 ==========
export const getFavorites = (params: PageParams) => request.get<PageResult<Item>>('/user/favorites', { params })
export const addFavorite = (itemId: number | string) => request.post(`/user/favorites/${itemId}`)
export const removeFavorite = (itemId: number | string) => request.delete(`/user/favorites/${itemId}`)
export const checkFavorite = (itemId: number | string) => request.get<{ favorited: boolean }>(`/user/favorites/check/${itemId}`)

// ========== 我想要的（需求） ==========
export const getMyDemands = (params: PageParams) => request.get<PageResult<Record<string, unknown>>>('/user/demands', { params })
export const createDemand = (data: Record<string, unknown>) => request.post('/user/demands', data)
export const updateDemand = (id: number | string, data: Record<string, unknown>) => request.put(`/user/demands/${id}`, data)
export const cancelDemand = (id: number | string) => request.put(`/user/demands/${id}/cancel`)
export const completeDemand = (id: number | string) => request.put(`/user/demands/${id}/complete`)
