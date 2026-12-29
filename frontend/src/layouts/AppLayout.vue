<script setup lang="ts">
import { LayoutDashboard, Menu, Wrench, X } from 'lucide-vue-next'
import { computed, ref, watch } from 'vue'
import { RouterLink, RouterView, useRoute } from 'vue-router'

const route = useRoute()
const isNavOpen = ref(false)

const pageTitle = computed(() => route.meta.title ?? 'Repair PC')

const navigation = [
  {
    name: 'home',
    label: 'Главная',
    icon: LayoutDashboard,
  },
]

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
      </header>

      <main class="content">
        <RouterView />
      </main>
    </div>
  </div>
</template>
