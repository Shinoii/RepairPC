import { createRouter, createWebHistory } from 'vue-router'
import type { RouterHistory } from 'vue-router'

import AccessDeniedPage from '@/pages/AccessDeniedPage.vue'
import HomePage from '@/pages/HomePage.vue'
import LoginPage from '@/pages/LoginPage.vue'
import UsersPage from '@/pages/UsersPage.vue'
import AppLayout from '@/layouts/AppLayout.vue'
import { resolveSafeRedirect } from '@/shared/lib/navigation'
import { useAuthStore } from '@/stores/auth'

declare module 'vue-router' {
  interface RouteMeta {
    title: string
    requiresAuth?: boolean
    requiresAdmin?: boolean
  }
}

export function createAppRouter(
  history: RouterHistory = createWebHistory(import.meta.env.BASE_URL),
) {
  const appRouter = createRouter({
    history,
    routes: [
      {
        path: '/login',
        name: 'login',
        component: LoginPage,
        meta: { title: 'Вход' },
      },
      {
        path: '/',
        component: AppLayout,
        meta: { title: 'Repair PC', requiresAuth: true },
        children: [
          {
            path: '',
            name: 'home',
            component: HomePage,
            meta: { title: 'Главная' },
          },
          {
            path: 'users',
            name: 'users',
            component: UsersPage,
            meta: { title: 'Пользователи', requiresAdmin: true },
          },
          {
            path: 'forbidden',
            name: 'forbidden',
            component: AccessDeniedPage,
            meta: { title: 'Нет доступа' },
          },
        ],
      },
      {
        path: '/:pathMatch(.*)*',
        redirect: { name: 'home' },
      },
    ],
  })

  appRouter.beforeEach(async (to) => {
    const authStore = useAuthStore()

    if (!authStore.sessionChecked) {
      await authStore.restoreSession()
    }

    if (to.name === 'login') {
      if (authStore.isAuthenticated) {
        return resolveSafeRedirect(to.query.redirect) ?? { name: 'home' }
      }
      return true
    }

    if (to.matched.some((record) => record.meta.requiresAuth) && !authStore.isAuthenticated) {
      const redirect = to.fullPath === '/' ? undefined : to.fullPath
      return {
        name: 'login',
        query: redirect ? { redirect } : {},
      }
    }

    if (to.matched.some((record) => record.meta.requiresAdmin) && !authStore.isAdmin) {
      return { name: 'forbidden' }
    }

    return true
  })

  return appRouter
}

export const router = createAppRouter()
