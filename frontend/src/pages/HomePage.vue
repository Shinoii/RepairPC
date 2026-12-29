<script setup lang="ts">
import { useQuery } from '@tanstack/vue-query'
import { CircleAlert, CircleCheck, RefreshCw } from 'lucide-vue-next'
import Button from 'primevue/button'
import { computed } from 'vue'

import { ApiError } from '@/shared/api/client'
import { fetchHealth } from '@/shared/api/health'

type StatusTone = 'pending' | 'success' | 'error'

const healthQuery = useQuery({
  queryKey: ['health'],
  queryFn: ({ signal }) => fetchHealth(signal),
  retry: false,
  refetchOnWindowFocus: false,
})

const isHealthy = computed(
  () => healthQuery.isSuccess.value && healthQuery.data.value?.data.status === 'ok',
)
const isFetching = computed(() => healthQuery.isFetching.value)

const statusTone = computed<StatusTone>(() => {
  if (healthQuery.isPending.value) {
    return 'pending'
  }
  return isHealthy.value ? 'success' : 'error'
})

const statusLabel = computed(() => {
  if (statusTone.value === 'pending') {
    return 'Проверка'
  }
  return statusTone.value === 'success' ? 'Доступен' : 'Недоступен'
})

const statusDescription = computed(() => {
  if (healthQuery.isPending.value) {
    return 'Проверяем соединение с API…'
  }
  if (isHealthy.value) {
    return 'Backend и база данных доступны.'
  }
  const error = healthQuery.error.value
  if (error instanceof ApiError) {
    return error.message
  }
  return 'Не удалось получить ответ от API. Попробуйте проверить соединение ещё раз.'
})

function refresh(): void {
  void healthQuery.refetch()
}
</script>

<template>
  <section class="page-stack">
    <header class="page-intro">
      <p class="eyebrow">Обзор</p>
      <h2 class="page-heading">Состояние системы</h2>
      <p class="page-description">
        Базовая проверка доступности API. Состояние обновляется по запросу.
      </p>
    </header>

    <article class="surface-card health-card" aria-live="polite">
      <div class="health-card__body">
        <span class="status-icon" :class="`status-icon--${statusTone}`" aria-hidden="true">
          <CircleCheck v-if="statusTone === 'success'" :size="22" />
          <CircleAlert v-else-if="statusTone === 'error'" :size="22" />
          <RefreshCw v-else :size="22" class="spin" />
        </span>

        <div class="health-card__text">
          <div class="health-card__heading">
            <h3>API Repair PC</h3>
            <span class="status-badge" :class="`status-badge--${statusTone}`">
              {{ statusLabel }}
            </span>
          </div>
          <p>{{ statusDescription }}</p>
        </div>
      </div>

      <Button class="refresh-button" :loading="isFetching" @click="refresh">
        <RefreshCw v-if="!isFetching" :size="16" aria-hidden="true" />
        <span>Проверить снова</span>
      </Button>
    </article>
  </section>
</template>
