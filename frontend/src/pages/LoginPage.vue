<script setup lang="ts">
import { useQueryClient } from '@tanstack/vue-query'
import { CircleAlert, Lock, LogIn, Mail, Wrench } from 'lucide-vue-next'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { ApiError } from '@/shared/api/client'
import { getErrorMessage, getFieldErrors } from '@/shared/api/errors'
import { resolveSafeRedirect } from '@/shared/lib/navigation'
import { useAuthStore } from '@/stores/auth'

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

const authStore = useAuthStore()
const route = useRoute()
const router = useRouter()
const queryClient = useQueryClient()

const form = reactive({
  email: '',
  password: '',
})
const fieldErrors = ref<Record<string, string>>({})
const formError = ref<string | null>(null)
const isSubmitting = ref(false)

function validate(): boolean {
  const errors: Record<string, string> = {}
  const email = form.email.trim()
  if (!email) {
    errors.email = 'Укажите email.'
  } else if (!EMAIL_PATTERN.test(email)) {
    errors.email = 'Введите корректный email.'
  }
  if (!form.password) {
    errors.password = 'Укажите пароль.'
  }
  fieldErrors.value = errors
  return Object.keys(errors).length === 0
}

async function submit(): Promise<void> {
  formError.value = null
  if (!validate() || isSubmitting.value) {
    return
  }

  isSubmitting.value = true
  try {
    await authStore.login({
      email: form.email.trim(),
      password: form.password,
    })
    queryClient.clear()
    const redirect = resolveSafeRedirect(route.query.redirect)
    if (redirect) {
      await router.replace(redirect)
    } else {
      await router.replace({ name: 'home' })
    }
  } catch (error) {
    const serverErrors = getFieldErrors(error)
    const knownErrors: Record<string, string> = {}
    if (serverErrors.email) {
      knownErrors.email = serverErrors.email
    }
    if (serverErrors.password) {
      knownErrors.password = serverErrors.password
    }

    if (Object.keys(knownErrors).length > 0) {
      fieldErrors.value = knownErrors
    } else if (error instanceof ApiError && error.status === 401) {
      formError.value = 'Неверный email или пароль. Проверьте данные и попробуйте снова.'
    } else if (error instanceof ApiError && error.status === 403) {
      formError.value = 'Не удалось подтвердить сессию. Обновите страницу и попробуйте снова.'
    } else {
      formError.value = getErrorMessage(error, 'Не удалось войти. Попробуйте ещё раз.')
    }
  } finally {
    isSubmitting.value = false
  }
}
</script>

<template>
  <main class="auth-page">
    <section class="auth-card" aria-labelledby="login-heading">
      <div class="auth-card__brand">
        <span class="brand-mark" aria-hidden="true">
          <Wrench :size="18" :stroke-width="2.2" />
        </span>
        <span class="brand-name">Repair PC</span>
      </div>

      <div class="auth-card__intro">
        <p class="eyebrow">Вход в систему</p>
        <h1 id="login-heading" class="auth-card__title">Вход для сотрудников</h1>
        <p class="auth-card__description">
          Используйте рабочий email и пароль, выданный администратором.
        </p>
      </div>

      <p v-if="authStore.restoreError" class="alert alert--error" role="alert">
        <CircleAlert :size="18" aria-hidden="true" />
        <span>{{ authStore.restoreError }}</span>
      </p>

      <p v-if="formError" class="alert alert--error" role="alert">
        <CircleAlert :size="18" aria-hidden="true" />
        <span>{{ formError }}</span>
      </p>

      <form class="auth-form" novalidate @submit.prevent="submit">
        <div class="form-field">
          <label for="login-email">Email</label>
          <span class="input-with-icon">
            <Mail :size="16" aria-hidden="true" />
            <InputText
              id="login-email"
              v-model="form.email"
              type="email"
              name="email"
              autocomplete="username"
              placeholder="name@company.ru"
              :invalid="Boolean(fieldErrors.email)"
              :aria-invalid="Boolean(fieldErrors.email)"
              :aria-describedby="fieldErrors.email ? 'login-email-error' : undefined"
            />
          </span>
          <small v-if="fieldErrors.email" id="login-email-error" class="field-error">
            {{ fieldErrors.email }}
          </small>
        </div>

        <div class="form-field">
          <label for="login-password">Пароль</label>
          <span class="input-with-icon">
            <Lock :size="16" aria-hidden="true" />
            <InputText
              id="login-password"
              v-model="form.password"
              type="password"
              name="password"
              autocomplete="current-password"
              placeholder="Введите пароль"
              :invalid="Boolean(fieldErrors.password)"
              :aria-invalid="Boolean(fieldErrors.password)"
              :aria-describedby="fieldErrors.password ? 'login-password-error' : undefined"
            />
          </span>
          <small v-if="fieldErrors.password" id="login-password-error" class="field-error">
            {{ fieldErrors.password }}
          </small>
        </div>

        <Button type="submit" class="auth-submit" :loading="isSubmitting" :disabled="isSubmitting">
          <LogIn v-if="!isSubmitting" :size="16" aria-hidden="true" />
          <span>{{ isSubmitting ? 'Входим…' : 'Войти' }}</span>
        </Button>
      </form>
    </section>
  </main>
</template>
