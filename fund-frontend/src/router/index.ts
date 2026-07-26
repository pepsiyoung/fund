import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'

export const routes: RouteRecordRaw[] = [
  {
    path: '/',
    name: 'dashboard',
    component: () => import('@/views/DashboardView.vue'),
    meta: { title: '基金主升趋势研究' },
  },
  {
    path: '/candidates',
    name: 'candidates',
    component: () => import('@/views/CandidatesView.vue'),
    meta: { title: '主升候选池' },
  },
  {
    path: '/funds',
    name: 'funds',
    component: () => import('@/views/PlannedView.vue'),
    meta: { title: '基金研究' },
  },
  {
    path: '/funds/:fundCode',
    name: 'fund-detail',
    component: () => import('@/views/FundDetailView.vue'),
    meta: { title: '基金详情' },
  },
  {
    path: '/episodes',
    name: 'episodes',
    component: () => import('@/views/PlannedView.vue'),
    meta: { title: '历史案例库' },
  },
  {
    path: '/models',
    name: 'models',
    component: () => import('@/views/ModelCenterView.vue'),
    meta: { title: '模型中心' },
  },
  {
    path: '/backtest',
    name: 'backtest',
    component: () => import('@/views/PlannedView.vue'),
    meta: { title: '回测中心' },
  },
  {
    path: '/watchlist',
    name: 'watchlist',
    component: () => import('@/views/PlannedView.vue'),
    meta: { title: '自选观察' },
  },
  { path: '/:pathMatch(.*)*', redirect: '/' },
]

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes,
  scrollBehavior: (_to, _from, savedPosition) => savedPosition || { top: 0 },
})

export default router
