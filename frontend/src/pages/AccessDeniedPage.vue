<script setup lang="ts">
import { ArrowLeft, ShieldAlert } from 'lucide-vue-next'
import Button from 'primevue/button'
import { useRouter } from 'vue-router'

const router = useRouter()

function goHome(): void {
  void router.push({ name: 'home' })
}
</script>

<template>
  <section class="page-stack">
    <article class="surface-card access-denied">
      <span class="status-icon status-icon--error" aria-hidden="true">
        <ShieldAlert :size="24" />
      </span>
      <div class="access-denied__text">
        <h2 class="page-heading">Нет доступа</h2>
        <p class="page-description">
          Этот раздел доступен только администраторам. Если доступ нужен для работы, обратитесь к
          администратору системы.
        </p>
      </div>
      <Button type="button" severity="secondary" @click="goHome">
        <ArrowLeft :size="16" aria-hidden="true" />
        <span>На главную</span>
      </Button>
    </article>
  </section>
</template>
