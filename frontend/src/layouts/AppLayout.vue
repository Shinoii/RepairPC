<script setup lang="ts">
import { useQueryClient } from '@tanstack/vue-query'
import {
  CircleAlert,
  LayoutDashboard,
  LogOut,
  Menu,
  Users,
  Wrench,
  X,
} from 'lucide-vue-next'
import Button from 'primevue/button'
import { computed, ref, watch } from 'vue'
import type { Component } from 'vue'
import { RouterLink, RouterView, useRoute, useRouter } from 'vue-router'

import { ApiError } from '@/shared/api/client'
import { getErrorMessage } from '@/shared/api/errors'
import { ROLE_LABELS, getUserDisplayName } from '@/shared/lib/users'
import { useAuthStore } from '@/stores/auth'

interface NavigationItem {
  name: 'home' | 'users'
  label: string
  icon: Component
}

const route = useRoute()
const router = useRouter()
const queryClient = useQueryClient()
const authStore = useAuthStore()

const isNavOpen = ref(false)
const isLoggingOut = ref(false)
const logoutError = ref<string | null>(null)

const pageTitle = computed(() => route.meta.title ?? 'Repair PC')

const navigation = computed<NavigationItem[]>(() => {
  const items: NavigationItem[] = [
    {
      name: 'home',
      label: 'Главная',
      icon: LayoutDashboard,
    },
  ]
  if (authStore.isAdmin) {
    items.push({
      name: 'users',
      label: 'Пользователи',
      icon: Users,
    })
  }
  return items
})

const displayName = computed(() =>
  authStore.user ? getUserDisplayName(authStore.user) : '',
)

const roleLabel = computed(() =>
  authStore.user ? ROLE_LABELS[authStore.user.role] : '',
)

const initials = computed(() => {
  const source = authStore.user?.full_name.trim() || authStore.user?.email || ''
  const parts = source.split(/[\s@._-]+/).filter(Boolean)
  return (
    parts
      .slice(0, 2)
      .map((part) => part.charAt(0))
      .join('')
      .toUpperCase() || 'PC'
  )
})

async function handleLogout(): Promise<void> {
  if (isLoggingOut.value) {
    return
  }
  logoutError.value = null
  isLoggingOut.value = true
  try {
    await authStore.logout()
    queryClient.clear()
    await router.replace({ name: 'login' })
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      authStore.clearSession()
      queryClient.clear()
      await router.replace({ name: 'login' })
      return
    }
    logoutError.value = getErrorMessage(
      error,
      'Не удалось выйти. Проверьте соединение и попробуйте снова.',
    )
  } finally {
    isLoggingOut.value = false
  }
}

watch(
  () => route.fullPath,
  () => {
    isNavOpen.value = false
  },
)
</script>

<template>
  <div class="app-shell">
    <aside class="sidebar" :class="{ 'sidebar--open': isNavOpen }" aria-label="Основная навигация">
      <div class="sidebar__brand">
        <span class="brand-mark" aria-hidden="true">
          <Wrench :size="18" :stroke-width="2.2" />
        </span>
        <span class="brand-name">Repair PC</span>
        <button
          class="icon-button sidebar__close"
          type="button"
          aria-label="Закрыть навигацию"
          @click="isNavOpen = false"
        >
          <X :size="20" aria-hidden="true" />
        </button>
      </div>

      <nav class="sidebar__nav" aria-label="Разделы приложения">
        <p class="sidebar__section-label">Рабочая область</p>
        <RouterLink
          v-for="item in navigation"
          :key="item.name"
          :to="{ name: item.name }"
          class="nav-link"
          active-class="nav-link--active"
        >
          <component :is="item.icon" :size="18" :stroke-width="2" aria-hidden="true" />
          <span>{{ item.label }}</span>
        </RouterLink>
      </nav>
    </aside>

    <div v-if="isNavOpen" class="sidebar-backdrop" aria-hidden="true" @click="isNavOpen = false"></div>

    <div class="app-main">
      <header class="topbar">
        <button
          class="icon-button topbar__menu"
          type="button"
          aria-label="Открыть навигацию"
          :aria-expanded="isNavOpen"
          @click="isNavOpen = true"
        >
          <Menu :size="20" aria-hidden="true" />
        </button>
        <h1 class="topbar__title">{{ pageTitle }}</h1>

        <div v-if="authStore.user" class="topbar__profile">
          <div class="user-summary">
            <span class="user-avatar" aria-hidden="true">{{ initials }}</span>
            <span class="user-summary__text">
              <span class="user-summary__name">{{ displayName }}</span>
              <span class="user-summary__role">{{ roleLabel }}</span>
            </span>
          </div>
          <Button
            class="logout-button"
            type="button"
            severity="secondary"
            text
            :loading="isLoggingOut"
            :disabled="isLoggingOut"
            aria-label="Выйти из аккаунта"
            @click="handleLogout"
          >
            <LogOut v-if="!isLoggingOut" :size="16" aria-hidden="true" />
            <span class="logout-button__label">Выйти</span>
          </Button>
        </div>
      </header>

      <p v-if="logoutError" class="topbar-alert alert alert--error" role="alert">
        <CircleAlert :size="18" aria-hidden="true" />
        <span>{{ logoutError }}</span>
      </p>

      <main class="content">
        <RouterView />
      </main>
    </div>
  </div>
</template>
