import { createRouter, createWebHistory } from 'vue-router'

import Login from '../views/Login.vue'
import Register from '../views/Register.vue'
import Train from '../views/Train.vue'
import Detect from '../views/Detect.vue'
import Stat from '../views/Stat.vue'
import UserInfo from '../views/UserInfo.vue'

const routes = [
  { path: '/', redirect: '/detect' },
  { path: '/login', component: Login, meta: { guestOnly: true } },
  { path: '/register', component: Register, meta: { guestOnly: true } },

  { path: '/train', component: Train, meta: { requiresAuth: true } },
  { path: '/detect', component: Detect, meta: { requiresAuth: true } },
  { path: '/stat', component: Stat, meta: { requiresAuth: true } },
  { path: '/user', component: UserInfo, meta: { requiresAuth: true } },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

// 登录拦截：
router.beforeEach((to, _from, next) => {
  const token = localStorage.getItem('token')

  if (to.meta.requiresAuth && !token) return next('/login')
  if (to.meta.guestOnly && token) return next('/detect')

  next()
})

export default router
