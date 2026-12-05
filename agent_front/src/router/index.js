import { createRouter, createWebHistory } from 'vue-router'
import { useMerchantStore } from '../store/merchant'

// ============================================================
// 路由级懒加载：所有页面组件改为动态 import，构建时自动按路由拆成独立 chunk。
// 首屏只加载 Home 所在 chunk，其余页面进入时才请求，显著降低首屏 bundle。
// 守卫所需的 merchant store 保持静态引入（体积极小，且守卫同步依赖）。
// ============================================================
const Home = () => import('../views/Home.vue')
const Login = () => import('../views/Login.vue')
const Register = () => import('../views/Register.vue')
const ItemList = () => import('../views/ItemList.vue')
const ItemDetail = () => import('../views/ItemDetail.vue')
const Review = () => import('../views/Review.vue')
const Pricing = () => import('../views/Pricing.vue')
const Recognition = () => import('../views/Recognition.vue')
const Assistant = () => import('../views/Assistant.vue')
const Message = () => import('../views/Message.vue')
const About = () => import('../views/About.vue')
const Convention = () => import('../views/Convention.vue')
const Help = () => import('../views/Help.vue')
const Contact = () => import('../views/Contact.vue')
const ElderlyMode = () => import('../views/ElderlyMode.vue')
const AccessibleMode = () => import('../views/AccessibleMode.vue')
const Profile = () => import('../views/Profile.vue')
const AccountView = () => import('../views/profile/AccountView.vue')
const LocationView = () => import('../views/profile/LocationView.vue')
const NotificationsView = () => import('../views/profile/NotificationsView.vue')
const AccessibilityView = () => import('../views/profile/AccessibilityView.vue')
const FeedbackView = () => import('../views/profile/FeedbackView.vue')
const ItemsView = () => import('../views/profile/ItemsView.vue')
const CarbonView = () => import('../views/profile/CarbonView.vue')
const FavoritesView = () => import('../views/profile/FavoritesView.vue')
const DemandsView = () => import('../views/profile/DemandsView.vue')
const ExchangesView = () => import('../views/profile/ExchangesView.vue')
const RedemptionsView = () => import('../views/profile/RedemptionsView.vue')
const RecycleView = () => import('../views/profile/RecycleView.vue')
const DemandWall = () => import('../views/DemandWall.vue')
const MerchantList = () => import('../views/MerchantList.vue')
const MerchantDetail = () => import('../views/MerchantDetail.vue')
// 商家工作台（阶段三）：独立布局 + 5 个页面 + 入驻页
const MerchantApply = () => import('../views/merchant/Apply.vue')
const MerchantDashboard = () => import('../views/merchant/Dashboard.vue')
const MerchantProducts = () => import('../views/merchant/Products.vue')
const MerchantVerify = () => import('../views/merchant/Verify.vue')
const MerchantSettings = () => import('../views/merchant/Settings.vue')

// base 传入 import.meta.env.BASE_URL：与 vite.config.js 的 base 保持一致。
// 部署在站点根时 BASE_URL='/'，行为与改造前完全相同；
// 部署到子目录（VITE_BASE=/h5/）时路由前缀才不会丢。
const router = createRouter({ history: createWebHistory(import.meta.env.BASE_URL), routes: [
  { path: '/', component: Home }, { path: '/login', component: Login }, { path: '/register', component: Register },
  { path: '/items', component: ItemList }, { path: '/items/:id', component: ItemDetail },
  // 积分商城：商家列表与店铺商品都免登录可浏览，只有兑换那一步要求登录
  { path: '/merchant', component: MerchantList },
  { path: '/merchant/:id', component: MerchantDetail },
  // 商家工作台：meta.layout='merchant' → App.vue 换成 MerchantLayout（无 AppNav）；
  // merchantOnly → 守卫校验「已通过审核」，否则一律送 /merchant/apply。
  // ⚠ /merchant/apply 刻意**不挂** merchantOnly：否则未入驻用户会被自己重定向成死循环；
  //   它也留在 MainLayout（未入驻用户看到的是一个普通表单页）。
  // ⚠ 静态段与 /merchant/:id 通配段不冲突：vue-router 4 按 score 排序，与声明顺序无关。
  { path: '/merchant/apply', component: MerchantApply, meta: { requiresAuth: true } },
  { path: '/merchant/dashboard', component: MerchantDashboard, meta: { requiresAuth: true, layout: 'merchant', merchantOnly: true } },
  { path: '/merchant/products', component: MerchantProducts, meta: { requiresAuth: true, layout: 'merchant', merchantOnly: true } },
  { path: '/merchant/verify', component: MerchantVerify, meta: { requiresAuth: true, layout: 'merchant', merchantOnly: true } },
  { path: '/merchant/settings', component: MerchantSettings, meta: { requiresAuth: true, layout: 'merchant', merchantOnly: true } },
  { path: '/reviews', component: Review, meta: { requiresAuth: true } }, { path: '/pricing', component: Pricing, meta: { requiresAuth: true } },
  { path: '/recognition', component: Recognition, meta: { requiresAuth: true } },
  { path: '/assistant', component: Assistant, meta: { requiresAuth: true } },
  { path: '/messages', component: Message, meta: { requiresAuth: true } },
  { path: '/profile', component: Profile, meta: { requiresAuth: true } },
  // 个人中心子页面：平铺路由，各子页内部以 ProfileSubLayout 为模板根
  { path: '/profile/account', component: AccountView, meta: { requiresAuth: true } },
  { path: '/profile/location', component: LocationView, meta: { requiresAuth: true } },
  { path: '/profile/notifications', component: NotificationsView, meta: { requiresAuth: true } },
  { path: '/profile/accessibility', component: AccessibilityView, meta: { requiresAuth: true } },
  { path: '/profile/feedback', component: FeedbackView, meta: { requiresAuth: true } },
  // 第二 / 四区：我的物品、碳积分明细
  { path: '/profile/items', component: ItemsView, meta: { requiresAuth: true } },
  { path: '/profile/carbon', component: CarbonView, meta: { requiresAuth: true } },
  // 我的收藏：详情页右上角收藏按钮的目的地列表
  { path: '/profile/favorites', component: FavoritesView, meta: { requiresAuth: true } },
  // 我想要的：个人需求管理（发布 / 编辑 / 撤销 / 完成）
  { path: '/profile/demands', component: DemandsView, meta: { requiresAuth: true } },
  // 我的交换：订单列表（筛选 / 分页 / 确认 / 完成 / 取消 / 详情）
  { path: '/profile/exchanges', component: ExchangesView, meta: { requiresAuth: true } },
  // 我的兑换：积分商城兑换记录（4 个状态 Tab + 核销码放大展示）
  { path: '/profile/redemptions', component: RedemptionsView, meta: { requiresAuth: true } },
  // 我的回收单：平台回收记录（4 个状态 Tab + 待取件可取消退分）
  { path: '/profile/recycle', component: RecycleView, meta: { requiresAuth: true } },
  // 公开需求墙：不要求登录（未登录可浏览，点私信时才引导登录）
  { path: '/demands', component: DemandWall },
  // 兼容旧入口：/orders 曾是占位页，现统一收敛到 /profile/exchanges
  { path: '/orders', redirect: '/profile/exchanges' },
  { path: '/about', component: About }, { path: '/convention', component: Convention },
  { path: '/help', component: Help }, { path: '/contact', component: Contact },
  { path: '/elderly', component: ElderlyMode },
  { path: '/accessible', component: AccessibleMode },
] })
router.beforeEach(async (to) => {
  // 未登录优先判：直接回登录页并带上 redirect，**不发请求**
  if (to.meta.requiresAuth && !localStorage.getItem('token')) {
    return { path: '/login', query: { redirect: to.fullPath } }
  }
  // 商家工作台：只有「已通过审核」（status=1）能进，其余状态一律送回入驻页
  if (to.meta.merchantOnly) {
    const merchantStore = useMerchantStore()
    try {
      const data = await merchantStore.fetchInfo()
      if (Number(data?.merchant?.status) !== 1) return { path: '/merchant/apply' }
    } catch {
      // 身份校验失败（网络抖动 / 500）不当作「不是商家」：放行进页面由页面自己提示。
    }
  }
  return true
})
export default router
