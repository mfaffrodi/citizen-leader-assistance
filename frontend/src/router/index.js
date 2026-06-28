import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const routes = [
  { path: '/', redirect: '/dashboard' },
  { path: '/login', component: () => import('@/views/LoginView.vue'), meta: { guest: true } },
  { path: '/setup', component: () => import('@/views/SetupView.vue'), meta: { guest: true } },
  { path: '/dashboard', component: () => import('@/views/DashboardView.vue'), meta: { auth: true } },
  { path: '/kk', component: () => import('@/views/KKListView.vue'), meta: { auth: true } },
  { path: '/kk/new', component: () => import('@/views/KKFormView.vue'), meta: { auth: true } },
  { path: '/kk/:id', component: () => import('@/views/KKFormView.vue'), meta: { auth: true } },
  { path: '/import', component: () => import('@/views/ImportView.vue'), meta: { auth: true } },
  { path: '/map', component: () => import('@/views/MapView.vue'), meta: { auth: true } },
  { path: '/wilayah', redirect: '/admin/wilayah' },
  { path: '/users', redirect: '/admin/users' },
  { path: '/settings', redirect: '/admin/settings' },
  { path: '/admin/wilayah', component: () => import('@/views/WilayahView.vue'), meta: { auth: true, admin: true } },
  { path: '/admin/users', component: () => import('@/views/admin/AdminUsersView.vue'), meta: { auth: true, admin: true } },
  { path: '/admin/ocr-calibration', component: () => import('@/views/admin/OcrCalibrationView.vue'), meta: { auth: true, adminConfig: true } },
  { path: '/admin/settings', component: () => import('@/views/SettingsView.vue'), meta: { auth: true, adminConfig: true } },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

const adminRoles = new Set(['super_admin', 'camat', 'lurah'])
const configRoles = new Set(['super_admin', 'camat'])

router.beforeEach(async (to, _from, next) => {
  const auth = useAuthStore()
  if (auth.token && !auth.user) await auth.fetchMe().catch(() => auth.logout())

  if (to.meta.auth && !auth.isLoggedIn) return next('/login')
  if (to.meta.guest && auth.isLoggedIn && to.path === '/login') return next('/dashboard')

  const role = auth.user?.role
  if (to.meta.admin && !adminRoles.has(role)) return next('/dashboard')
  if (to.meta.adminConfig && !configRoles.has(role)) return next('/dashboard')

  next()
})

export default router
