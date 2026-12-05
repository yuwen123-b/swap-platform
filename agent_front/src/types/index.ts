/**
 * 核心业务类型定义（TypeScript 化的单一事实来源）
 *
 * 设计原则：
 * 1. 只定义「跨 API 层与 Store 层共享」的核心实体，不把 40+ 页面里的临时
 *    表单对象全部搬进来（最小化改造，避免类型债务）。
 * 2. 后端字段可能随版本增加，因此业务实体保留可选字段与索引签名，
 *    既获得属性自动补全，又不会因后端新增字段而误报类型错误。
 * 3. 联合字面量（如 OrderStatus）用于约束状态流转，杜绝魔法数字。
 */

/* ============================================================
   通用响应与分页
   ============================================================ */

/** 后端统一响应包：request 拦截器已拆包，业务代码拿到的是 data 部分 */
export interface ApiResult<T> {
  code: number
  message?: string
  data: T
}

/** 列表查询通用参数 */
export interface PageParams {
  page?: number
  size?: number
  [key: string]: unknown
}

/** 后端分页列表返回体 */
export interface PageResult<T> {
  list: T[]
  total: number
  page?: number
  size?: number
}

/* ============================================================
   枚举型字面量
   ============================================================ */

/** 成色：权威口径来自后端 constants.py —— 5=全新，0=未填写 */
export type ConditionLevel = 0 | 1 | 2 | 3 | 4 | 5

/** 无障碍模式 */
export type AccessibilityMode = 'normal' | 'visually_impaired' | 'mobility_impaired'

/** 行动能力 */
export type MobilityLevel = 'free' | 'limited' | 'assisted'

/** 语言 */
export type LanguageCode = 'zh_CN' | 'en_US'

/** 订单状态：1 待确认 → 2 交换中 → 3 已完成 / 4 已取消 */
export type OrderStatus = 1 | 2 | 3 | 4

/** 物品状态 */
export type ItemStatus = 1 | 2 | 3 | 4

/* ============================================================
   核心业务实体
   ============================================================ */

/**
 * 用户（登录返回体与 /user/profile 的公共子集）
 * user_id 一律由后端从 JWT 解析，前端只读取不提交。
 */
export interface User {
  id: number
  username?: string
  email?: string
  phone?: string
  avatar?: string
  points?: number
  elderly_mode?: number | boolean
  accessibility_mode?: AccessibilityMode
  mobility_level?: MobilityLevel
  high_contrast?: number | boolean
  language?: LanguageCode
  created_at?: string
  [key: string]: unknown
}

/**
 * 物品（列表项与详情的公共结构）
 * 图片字段兼容后端多种命名（images / cover_url）。
 */
export interface Item {
  id: number
  title: string
  description?: string
  category_id?: number
  category_name?: string
  condition_level?: ConditionLevel
  price?: number
  original_price?: number
  images?: string[]
  cover_url?: string
  user_id?: number
  owner_name?: string
  status?: ItemStatus
  view_count?: number
  created_at?: string
  updated_at?: string
  [key: string]: unknown
}

/**
 * 交换订单
 * status 流转严格受 OrderStatus 约束，避免页面里出现魔法数字。
 */
export interface Order {
  id: number
  item_id: number
  item_title?: string
  item_image?: string
  buyer_id?: number
  seller_id?: number
  status: OrderStatus
  message?: string | null
  created_at?: string
  updated_at?: string
  timeline?: OrderTimelineEvent[]
  [key: string]: unknown
}

export interface OrderTimelineEvent {
  status: OrderStatus
  label: string
  time?: string
  [key: string]: unknown
}

/**
 * 积分/碳减排流水记录
 * 注意：积分与碳减排是两套独立口径，不可互相换算（与后端 AI 数值纪律一致）。
 */
export interface PointsRecord {
  id: number
  user_id?: number
  /** 积分变动（正为收入，负为支出） */
  points?: number
  /** 碳减排量（kg），与 points 独立 */
  carbon_saved?: number
  reason?: string
  type?: string
  balance?: number
  created_at?: string
  [key: string]: unknown
}

/* ============================================================
   派生 / 组合类型
   ============================================================ */

/** 登录/注册成功后写入会话的载荷 */
export interface SessionPayload {
  token: string
  user: User
}

/** 用户档案（/user/profile 返回体） */
export interface Profile {
  user_id?: number
  elderly_mode?: number | boolean
  accessibility_mode?: AccessibilityMode
  mobility_level?: MobilityLevel
  high_contrast?: number | boolean
  language?: LanguageCode
  points?: number
  [key: string]: unknown
}

/** 商家信息缓存（工作台守卫与页面共用） */
export interface MerchantInfo {
  id?: number
  name?: string
  category?: string
  address?: string
  contact?: string
  description?: string
  logo_url?: string
  status?: number
  product_count?: number
  [key: string]: unknown
}

export interface MerchantInfoResult {
  merchant: MerchantInfo | null
  enabled?: boolean
}

/** 估价页 → 发布弹窗的跨页草稿（含 File 引用，只存内存） */
export interface PublishDraft {
  imageFile?: File | null
  title?: string
  description?: string
  categoryName?: string
  conditionLevel?: ConditionLevel
  originalPrice?: number
  price?: number
  contact?: string
  [key: string]: unknown
}
