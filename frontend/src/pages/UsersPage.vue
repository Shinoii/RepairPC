<script setup lang="ts">
import { useQuery, useQueryClient } from '@tanstack/vue-query'
import {
  CircleAlert,
  Copy,
  Pencil,
  RefreshCw,
  RotateCcw,
  Search,
  Send,
  Unlink,
  UserPlus,
  Users,
  X,
} from 'lucide-vue-next'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import type { DataTablePageEvent, DataTableSortEvent } from 'primevue/datatable'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Select from 'primevue/select'
import ToggleSwitch from 'primevue/toggleswitch'
import { computed, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import type { User, UserRole } from '@/shared/api/auth'
import { ApiError } from '@/shared/api/client'
import { getErrorMessage, getFieldErrors } from '@/shared/api/errors'
import {
  createTelegramInvite,
  createUser,
  fetchUsers,
  unlinkTelegram,
  updateUser,
} from '@/shared/api/users'
import type {
  TelegramInvite,
  UserCreatePayload,
  UserListParams,
  UserUpdatePayload,
} from '@/shared/api/users'
import type { ApiPagination } from '@/shared/api/types'
import { formatCompanyDateTime } from '@/shared/lib/datetime'
import { ROLE_LABELS, ROLE_OPTIONS, getUserDisplayName } from '@/shared/lib/users'
import { useAuthStore } from '@/stores/auth'

type StatusFilter = 'all' | 'active' | 'inactive'

interface Feedback {
  tone: 'success' | 'error'
  message: string
}

interface UserFormState {
  email: string
  full_name: string
  role: UserRole
  password: string
  password_confirm: string
  is_active: boolean
}

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

const route = useRoute()
const router = useRouter()
const queryClient = useQueryClient()
const authStore = useAuthStore()

const searchInput = ref('')
const appliedSearch = ref('')
const roleFilter = ref<UserRole | ''>('')
const statusFilter = ref<StatusFilter>('all')
const page = ref(1)
const pageSize = ref(20)
const sortField = ref('email')
const sortOrder = ref<1 | -1>(1)

const roleFilterOptions: Array<{ value: UserRole | ''; label: string }> = [
  { value: '', label: 'Все роли' },
  ...ROLE_OPTIONS,
]
const statusFilterOptions: Array<{ value: StatusFilter; label: string }> = [
  { value: 'all', label: 'Все статусы' },
  { value: 'active', label: 'Активные' },
  { value: 'inactive', label: 'Заблокированные' },
]

const listParams = computed<UserListParams>(() => ({
  page: page.value,
  pageSize: pageSize.value,
  search: appliedSearch.value || undefined,
  role: roleFilter.value || undefined,
  isActive: statusFilter.value === 'all' ? undefined : statusFilter.value === 'active',
  ordering: sortOrder.value === -1 ? `-${sortField.value}` : sortField.value,
}))

const usersQuery = useQuery({
  queryKey: computed(() => ['users', listParams.value]),
  queryFn: ({ signal }) => fetchUsers(listParams.value, signal),
  retry: false,
  refetchOnWindowFocus: false,
})

const users = computed<User[]>(() => usersQuery.data.value?.data ?? [])
const pagination = computed<ApiPagination>(
  () =>
    usersQuery.data.value?.meta.pagination ?? {
      page: page.value,
      page_size: pageSize.value,
      total_items: 0,
      total_pages: 0,
    },
)
const listError = computed(() =>
  usersQuery.error.value
    ? getErrorMessage(usersQuery.error.value, 'Не удалось загрузить пользователей.')
    : null,
)
const hasActiveFilters = computed(
  () =>
    Boolean(appliedSearch.value) ||
    roleFilter.value !== '' ||
    (statusFilter.value !== 'all' && statusFilter.value !== undefined),
)

const feedback = ref<Feedback | null>(null)
const invitePendingId = ref<number | null>(null)

const userDialogVisible = ref(false)
const editingUser = ref<User | null>(null)
const form = reactive<UserFormState>({
  email: '',
  full_name: '',
  role: 'executor',
  password: '',
  password_confirm: '',
  is_active: true,
})
const fieldErrors = ref<Record<string, string>>({})
const formError = ref<string | null>(null)
const isSaving = ref(false)

const inviteDialogVisible = ref(false)
const inviteTarget = ref<User | null>(null)
const inviteData = ref<TelegramInvite | null>(null)
const copyStatus = ref<string | null>(null)
const copyError = ref<string | null>(null)

const unlinkDialogVisible = ref(false)
const unlinkTarget = ref<User | null>(null)
const unlinkError = ref<string | null>(null)
const isUnlinking = ref(false)

let isRedirecting = false

const isEditMode = computed(() => editingUser.value !== null)
const dialogTitle = computed(() =>
  isEditMode.value ? 'Редактирование пользователя' : 'Новый пользователь',
)

function showFeedback(tone: Feedback['tone'], message: string): void {
  feedback.value = { tone, message }
}

function clearFeedback(): void {
  feedback.value = null
}

async function redirectToLogin(): Promise<void> {
  if (isRedirecting) {
    return
  }
  isRedirecting = true
  authStore.clearSession()
  queryClient.clear()
  const redirect = route.fullPath === '/' ? undefined : route.fullPath
  await router.replace({
    name: 'login',
    query: redirect ? { redirect } : {},
  })
}

async function handleActionError(error: unknown, fallback: string): Promise<string> {
  if (error instanceof ApiError && error.status === 401) {
    await redirectToLogin()
    return 'Сессия истекла. Войдите снова.'
  }
  if (error instanceof ApiError && error.status === 403) {
    return 'Недостаточно прав для выполнения операции.'
  }
  return getErrorMessage(error, fallback)
}

function applySearch(): void {
  appliedSearch.value = searchInput.value.trim()
  page.value = 1
  clearFeedback()
}

function handleFilterChange(): void {
  page.value = 1
  clearFeedback()
}

function resetFilters(): void {
  searchInput.value = ''
  appliedSearch.value = ''
  roleFilter.value = ''
  statusFilter.value = 'all'
  sortField.value = 'email'
  sortOrder.value = 1
  page.value = 1
  clearFeedback()
}

function onPage(event: DataTablePageEvent): void {
  page.value = event.page + 1
  pageSize.value = event.rows
}

function onSort(event: DataTableSortEvent): void {
  if (typeof event.sortField === 'string' && event.sortField) {
    sortField.value = event.sortField
  } else {
    sortField.value = 'email'
  }
  sortOrder.value = event.sortOrder === -1 ? -1 : 1
  page.value = 1
}

function retryUsers(): void {
  void usersQuery.refetch()
}

function roleLabel(role: UserRole): string {
  return ROLE_LABELS[role]
}

function onInviteLinkFocus(event: FocusEvent): void {
  if (event.target instanceof HTMLInputElement) {
    event.target.select()
  }
}

function validateUserForm(): boolean {
  const errors: Record<string, string> = {}

  if (!isEditMode.value) {
    const email = form.email.trim()
    if (!email) {
      errors.email = 'Укажите email.'
    } else if (!EMAIL_PATTERN.test(email)) {
      errors.email = 'Введите корректный email.'
    }

    if (!form.password) {
      errors.password = 'Укажите пароль.'
    } else if (form.password.length < 8) {
      errors.password = 'Пароль должен содержать минимум 8 символов.'
    }

    if (!form.password_confirm) {
      errors.password_confirm = 'Повторите пароль.'
    } else if (form.password !== form.password_confirm) {
      errors.password_confirm = 'Пароли не совпадают.'
    }
  }

  if (form.full_name.trim().length > 255) {
    errors.full_name = 'ФИО не должно превышать 255 символов.'
  }

  fieldErrors.value = errors
  return Object.keys(errors).length === 0
}

function openCreateDialog(): void {
  editingUser.value = null
  Object.assign(form, {
    email: '',
    full_name: '',
    role: 'executor',
    password: '',
    password_confirm: '',
    is_active: true,
  })
  fieldErrors.value = {}
  formError.value = null
  userDialogVisible.value = true
}

function openEditDialog(user: User): void {
  editingUser.value = user
  Object.assign(form, {
    email: user.email,
    full_name: user.full_name,
    role: user.role,
    password: '',
    password_confirm: '',
    is_active: user.is_active,
  })
  fieldErrors.value = {}
  formError.value = null
  userDialogVisible.value = true
}

function closeUserDialog(): void {
  if (!isSaving.value) {
    userDialogVisible.value = false
  }
}

async function refreshSessionAfterSelfUpdate(updatedUser: User): Promise<void> {
  if (authStore.user?.id !== updatedUser.id) {
    return
  }
  await authStore.restoreSession({ force: true })
  if (!authStore.isAuthenticated) {
    await redirectToLogin()
    return
  }
  if (!authStore.isAdmin) {
    await router.replace({ name: 'forbidden' })
  }
}

async function saveUser(): Promise<void> {
  if (isSaving.value) {
    return
  }
  formError.value = null
  fieldErrors.value = {}
  if (!validateUserForm()) {
    return
  }

  isSaving.value = true
  try {
    if (editingUser.value) {
      const target = editingUser.value
      const payload: UserUpdatePayload = {
        full_name: form.full_name.trim(),
        role: form.role,
        is_active: form.is_active,
      }
      const response = await updateUser(target.id, payload)
      userDialogVisible.value = false
      showFeedback('success', 'Изменения сохранены.')
      await queryClient.invalidateQueries({ queryKey: ['users'] })
      await refreshSessionAfterSelfUpdate(response.data)
    } else {
      const payload: UserCreatePayload = {
        email: form.email.trim(),
        full_name: form.full_name.trim(),
        role: form.role,
        password: form.password,
      }
      const response = await createUser(payload)
      userDialogVisible.value = false
      showFeedback('success', `Пользователь ${response.data.email} создан.`)
      await queryClient.invalidateQueries({ queryKey: ['users'] })
    }
  } catch (error) {
    const serverErrors = getFieldErrors(error)
    const nonFieldError = serverErrors.non_field_errors ?? serverErrors.detail
    const mappedErrors = Object.fromEntries(
      Object.entries(serverErrors).filter(
        ([field]) => field !== 'non_field_errors' && field !== 'detail',
      ),
    )
    if (Object.keys(mappedErrors).length > 0) {
      fieldErrors.value = mappedErrors
    }
    if (nonFieldError) {
      formError.value = nonFieldError
    } else if (Object.keys(mappedErrors).length === 0) {
      formError.value = await handleActionError(error, 'Не удалось сохранить пользователя.')
    }
  } finally {
    isSaving.value = false
  }
}

async function generateInvite(user: User): Promise<void> {
  if (invitePendingId.value !== null) {
    return
  }
  clearFeedback()
  invitePendingId.value = user.id
  try {
    const response = await createTelegramInvite(user.id)
    inviteTarget.value = user
    inviteData.value = response.data
    copyStatus.value = null
    copyError.value = null
    inviteDialogVisible.value = true
    await queryClient.invalidateQueries({ queryKey: ['users'] })
  } catch (error) {
    showFeedback(
      'error',
      await handleActionError(error, 'Не удалось создать приглашение в Telegram.'),
    )
  } finally {
    invitePendingId.value = null
  }
}

async function copyInviteLink(): Promise<void> {
  if (!inviteData.value) {
    return
  }
  copyStatus.value = null
  copyError.value = null
  try {
    if (!navigator.clipboard?.writeText) {
      throw new Error('Clipboard API is unavailable.')
    }
    await navigator.clipboard.writeText(inviteData.value.invite_url)
    copyStatus.value = 'Ссылка скопирована в буфер обмена.'
  } catch {
    copyError.value =
      'Не удалось скопировать автоматически. Выделите ссылку и скопируйте её вручную.'
  }
}

function openUnlinkDialog(user: User): void {
  unlinkTarget.value = user
  unlinkError.value = null
  unlinkDialogVisible.value = true
}

function closeUnlinkDialog(): void {
  if (!isUnlinking.value) {
    unlinkDialogVisible.value = false
  }
}

async function confirmUnlink(): Promise<void> {
  const target = unlinkTarget.value
  if (!target || isUnlinking.value) {
    return
  }
  unlinkError.value = null
  isUnlinking.value = true
  try {
    await unlinkTelegram(target.id)
    unlinkDialogVisible.value = false
    showFeedback('success', `Telegram отвязан от пользователя ${getUserDisplayName(target)}.`)
    await queryClient.invalidateQueries({ queryKey: ['users'] })
  } catch (error) {
    unlinkError.value = await handleActionError(error, 'Не удалось отвязать Telegram.')
  } finally {
    isUnlinking.value = false
  }
}

watch(
  () => usersQuery.error.value,
  (error) => {
    if (error instanceof ApiError && error.status === 401) {
      void redirectToLogin()
    }
  },
)
</script>

<template>
  <section class="page-stack">
    <header class="page-header">
      <div class="page-intro">
        <p class="eyebrow">Администрирование</p>
        <h2 class="page-heading">Управление пользователями</h2>
        <p class="page-description">
          Сотрудники компании, их роли, статус доступа и привязка Telegram.
        </p>
      </div>
      <Button type="button" class="primary-action" @click="openCreateDialog">
        <UserPlus :size="16" aria-hidden="true" />
        <span>Создать пользователя</span>
      </Button>
    </header>

    <p
      v-if="feedback"
      class="alert"
      :class="feedback.tone === 'success' ? 'alert--success' : 'alert--error'"
      :role="feedback.tone === 'success' ? 'status' : 'alert'"
    >
      <CircleAlert v-if="feedback.tone === 'error'" :size="18" aria-hidden="true" />
      <span class="alert__text">{{ feedback.message }}</span>
      <button type="button" class="alert__close" aria-label="Скрыть уведомление" @click="clearFeedback">
        <X :size="16" aria-hidden="true" />
      </button>
    </p>

    <form class="surface-card filter-bar" role="search" @submit.prevent="applySearch">
      <div class="form-field filter-bar__search">
        <label for="users-search" class="filter-label">Поиск</label>
        <span class="input-with-icon">
          <Search :size="16" aria-hidden="true" />
          <InputText
            id="users-search"
            v-model="searchInput"
            type="search"
            placeholder="Имя или email"
            autocomplete="off"
          />
        </span>
      </div>

      <div class="form-field">
        <label for="users-role-filter" class="filter-label">Роль</label>
        <Select
          v-model="roleFilter"
          input-id="users-role-filter"
          :options="roleFilterOptions"
          option-label="label"
          option-value="value"
          aria-label="Фильтр по роли"
          @update:model-value="handleFilterChange"
        />
      </div>

      <div class="form-field">
        <label for="users-status-filter" class="filter-label">Статус</label>
        <Select
          v-model="statusFilter"
          input-id="users-status-filter"
          :options="statusFilterOptions"
          option-label="label"
          option-value="value"
          aria-label="Фильтр по статусу"
          @update:model-value="handleFilterChange"
        />
      </div>

      <div class="filter-bar__actions">
        <Button type="submit" class="filter-button">
          <Search :size="16" aria-hidden="true" />
          <span>Найти</span>
        </Button>
        <Button type="button" severity="secondary" text class="filter-button" @click="resetFilters">
          <RotateCcw :size="16" aria-hidden="true" />
          <span>Сбросить</span>
        </Button>
      </div>
    </form>

    <section class="surface-card table-card" aria-label="Список пользователей">
      <div v-if="usersQuery.isError.value" class="table-error" role="alert">
        <span class="status-icon status-icon--error" aria-hidden="true">
          <CircleAlert :size="22" />
        </span>
        <div class="table-error__text">
          <p class="table-error__title">Не удалось загрузить пользователей</p>
          <p>{{ listError }}</p>
        </div>
        <Button type="button" severity="secondary" @click="retryUsers">
          <RefreshCw :size="16" aria-hidden="true" />
          <span>Повторить</span>
        </Button>
      </div>

      <DataTable
        v-else
        :value="users"
        data-key="id"
        lazy
        paginator
        :rows="pageSize"
        :first="(page - 1) * pageSize"
        :total-records="pagination.total_items"
        :rows-per-page-options="[10, 20, 50]"
        :sort-field="sortField"
        :sort-order="sortOrder"
        :removable-sort="false"
        :loading="usersQuery.isFetching.value"
        responsive-layout="scroll"
        paginator-template="FirstPageLink PrevPageLink PageLinks NextPageLink LastPageLink RowsPerPageDropdown CurrentPageReport"
        current-page-report-template="Страница {currentPage} из {totalPages} · всего {totalRecords}"
        class="users-table"
        @page="onPage"
        @sort="onSort"
      >
        <Column field="email" header="Пользователь" sortable>
          <template #body="{ data }">
            <div class="user-cell">
              <span class="user-cell__name">{{ getUserDisplayName(data) }}</span>
              <span class="user-cell__email">{{ data.email }}</span>
            </div>
          </template>
        </Column>

        <Column field="role" header="Роль" sortable>
          <template #body="{ data }">
            <span class="role-badge" :class="`role-badge--${data.role}`">
              {{ roleLabel(data.role) }}
            </span>
          </template>
        </Column>

        <Column field="is_active" header="Статус" sortable>
          <template #body="{ data }">
            <span
              class="status-badge"
              :class="data.is_active ? 'status-badge--success' : 'status-badge--error'"
            >
              {{ data.is_active ? 'Активен' : 'Заблокирован' }}
            </span>
          </template>
        </Column>

        <Column header="Telegram">
          <template #body="{ data }">
            <div class="telegram-cell">
              <span
                class="status-badge"
                :class="data.telegram_linked ? 'status-badge--success' : 'status-badge--muted'"
              >
                {{ data.telegram_linked ? 'Привязан' : 'Не привязан' }}
              </span>
              <span v-if="data.telegram_linked && data.telegram_id" class="telegram-cell__id">
                ID {{ data.telegram_id }}
              </span>
            </div>
          </template>
        </Column>

        <Column header="Действия" class="actions-column">
          <template #body="{ data }">
            <div class="row-actions">
              <Button
                type="button"
                text
                rounded
                size="small"
                :aria-label="`Редактировать ${getUserDisplayName(data)}`"
                title="Редактировать"
                @click="openEditDialog(data)"
              >
                <Pencil :size="16" aria-hidden="true" />
              </Button>

              <Button
                v-if="data.telegram_linked"
                type="button"
                severity="danger"
                text
                rounded
                size="small"
                :aria-label="`Отвязать Telegram от ${getUserDisplayName(data)}`"
                title="Отвязать Telegram"
                @click="openUnlinkDialog(data)"
              >
                <Unlink :size="16" aria-hidden="true" />
              </Button>

              <Button
                v-else
                type="button"
                text
                rounded
                size="small"
                :loading="invitePendingId === data.id"
                :disabled="invitePendingId !== null && invitePendingId !== data.id"
                :aria-label="`Пригласить ${getUserDisplayName(data)} в Telegram`"
                title="Пригласить в Telegram"
                @click="generateInvite(data)"
              >
                <Send v-if="invitePendingId !== data.id" :size="16" aria-hidden="true" />
              </Button>
            </div>
          </template>
        </Column>

        <template #empty>
          <div class="table-empty">
            <Users :size="28" aria-hidden="true" />
            <p class="table-empty__title">
              {{ hasActiveFilters ? 'Пользователи не найдены' : 'Пользователей пока нет' }}
            </p>
            <p>
              {{
                hasActiveFilters
                  ? 'Попробуйте изменить условия поиска или сбросить фильтры.'
                  : 'Создайте первого сотрудника, чтобы он мог войти в систему.'
              }}
            </p>
          </div>
        </template>
      </DataTable>
    </section>

    <Dialog
      v-model:visible="userDialogVisible"
      modal
      :header="dialogTitle"
      :closable="!isSaving"
      :close-on-escape="!isSaving"
      :dismissable-mask="!isSaving"
      :style="{ width: 'min(560px, 94vw)' }"
    >
      <form class="dialog-form" novalidate @submit.prevent="saveUser">
        <p v-if="formError" class="alert alert--error" role="alert">
          <CircleAlert :size="18" aria-hidden="true" />
          <span>{{ formError }}</span>
        </p>

        <div class="form-field">
          <label for="user-email">
            Email
            <span v-if="!isEditMode" class="required-mark" aria-hidden="true">*</span>
          </label>
          <InputText
            id="user-email"
            v-model="form.email"
            type="email"
            name="email"
            autocomplete="off"
            :disabled="isEditMode"
            :invalid="Boolean(fieldErrors.email)"
            :aria-invalid="Boolean(fieldErrors.email)"
            :aria-describedby="fieldErrors.email ? 'user-email-error' : undefined"
          />
          <small v-if="fieldErrors.email" id="user-email-error" class="field-error">
            {{ fieldErrors.email }}
          </small>
        </div>

        <div class="form-field">
          <label for="user-full-name">
            ФИО
            <span class="field-optional">необязательно</span>
          </label>
          <InputText
            id="user-full-name"
            v-model="form.full_name"
            type="text"
            name="full_name"
            autocomplete="off"
            placeholder="Например, Иван Петров"
            :invalid="Boolean(fieldErrors.full_name)"
            :aria-invalid="Boolean(fieldErrors.full_name)"
            :aria-describedby="fieldErrors.full_name ? 'user-full-name-error' : undefined"
          />
          <small v-if="fieldErrors.full_name" id="user-full-name-error" class="field-error">
            {{ fieldErrors.full_name }}
          </small>
        </div>

        <div class="form-field">
          <label for="user-role">
            Роль
            <span class="required-mark" aria-hidden="true">*</span>
          </label>
          <Select
            v-model="form.role"
            input-id="user-role"
            :options="ROLE_OPTIONS"
            option-label="label"
            option-value="value"
            :disabled="isSaving"
            :invalid="Boolean(fieldErrors.role)"
            :aria-invalid="Boolean(fieldErrors.role)"
            :aria-describedby="fieldErrors.role ? 'user-role-error' : undefined"
          />
          <small v-if="fieldErrors.role" id="user-role-error" class="field-error">
            {{ fieldErrors.role }}
          </small>
        </div>

        <template v-if="!isEditMode">
          <div class="form-field">
            <label for="user-password">
              Пароль
              <span class="required-mark" aria-hidden="true">*</span>
            </label>
            <InputText
              id="user-password"
              v-model="form.password"
              type="password"
              name="new-password"
              autocomplete="new-password"
              placeholder="Минимум 8 символов"
              :invalid="Boolean(fieldErrors.password)"
              :aria-invalid="Boolean(fieldErrors.password)"
              :aria-describedby="fieldErrors.password ? 'user-password-error' : undefined"
            />
            <small v-if="fieldErrors.password" id="user-password-error" class="field-error">
              {{ fieldErrors.password }}
            </small>
          </div>

          <div class="form-field">
            <label for="user-password-confirm">
              Повтор пароля
              <span class="required-mark" aria-hidden="true">*</span>
            </label>
            <InputText
              id="user-password-confirm"
              v-model="form.password_confirm"
              type="password"
              name="password-confirm"
              autocomplete="new-password"
              placeholder="Повторите пароль"
              :invalid="Boolean(fieldErrors.password_confirm)"
              :aria-invalid="Boolean(fieldErrors.password_confirm)"
              :aria-describedby="
                fieldErrors.password_confirm ? 'user-password-confirm-error' : undefined
              "
            />
            <small
              v-if="fieldErrors.password_confirm"
              id="user-password-confirm-error"
              class="field-error"
            >
              {{ fieldErrors.password_confirm }}
            </small>
          </div>

          <p class="form-hint">
            <span class="required-mark" aria-hidden="true">*</span> — обязательные поля
          </p>
        </template>

        <div v-else class="form-field">
          <label for="user-active">Доступ</label>
          <div class="switch-row">
            <ToggleSwitch
              v-model="form.is_active"
              input-id="user-active"
              :disabled="isSaving"
            />
            <span>
              {{ form.is_active ? 'Пользователь активен и может входить' : 'Вход для пользователя заблокирован' }}
            </span>
          </div>
          <small v-if="fieldErrors.is_active" class="field-error">{{ fieldErrors.is_active }}</small>
        </div>

        <div class="dialog-footer">
          <Button type="button" severity="secondary" text :disabled="isSaving" @click="closeUserDialog">
            Отмена
          </Button>
          <Button type="submit" :loading="isSaving" :disabled="isSaving">
            <span>{{ isEditMode ? 'Сохранить изменения' : 'Создать пользователя' }}</span>
          </Button>
        </div>
      </form>
    </Dialog>

    <Dialog
      v-model:visible="inviteDialogVisible"
      modal
      header="Приглашение в Telegram"
      :style="{ width: 'min(560px, 94vw)' }"
    >
      <div v-if="inviteData && inviteTarget" class="dialog-form">
        <p class="dialog-text">
          Отправьте ссылку пользователю <strong>{{ getUserDisplayName(inviteTarget) }}</strong>.
          Ссылка действует до
          <strong>{{ formatCompanyDateTime(inviteData.expires_at) }}</strong> по времени компании и
          может быть использована только один раз.
        </p>

        <div class="form-field">
          <label for="invite-link">Ссылка для Telegram</label>
          <InputText
            id="invite-link"
            :model-value="inviteData.invite_url"
            readonly
            class="invite-link-input"
            @focus="onInviteLinkFocus"
          />
        </div>

        <p class="form-hint">
          При создании новой ссылки предыдущая активная ссылка перестанет действовать.
        </p>

        <p v-if="copyStatus" class="alert alert--success" role="status">
          <span>{{ copyStatus }}</span>
        </p>
        <p v-if="copyError" class="alert alert--error" role="alert">
          <CircleAlert :size="18" aria-hidden="true" />
          <span>{{ copyError }}</span>
        </p>
      </div>

      <template #footer>
        <div class="dialog-footer">
          <Button type="button" severity="secondary" text @click="inviteDialogVisible = false">
            Закрыть
          </Button>
          <Button type="button" @click="copyInviteLink">
            <Copy :size="16" aria-hidden="true" />
            <span>Скопировать ссылку</span>
          </Button>
        </div>
      </template>
    </Dialog>

    <Dialog
      v-model:visible="unlinkDialogVisible"
      modal
      header="Отвязать Telegram?"
      :closable="!isUnlinking"
      :close-on-escape="!isUnlinking"
      :dismissable-mask="!isUnlinking"
      :style="{ width: 'min(480px, 94vw)' }"
    >
      <div v-if="unlinkTarget" class="dialog-form">
        <p class="dialog-text">
          Отвязать Telegram от пользователя
          <strong>{{ getUserDisplayName(unlinkTarget) }}</strong>?
        </p>
        <p class="form-hint">
          Telegram ID будет удалён с аккаунта. Чтобы привязать Telegram снова, потребуется создать
          новое приглашение.
        </p>
        <p v-if="unlinkError" class="alert alert--error" role="alert">
          <CircleAlert :size="18" aria-hidden="true" />
          <span>{{ unlinkError }}</span>
        </p>
      </div>

      <template #footer>
        <div class="dialog-footer">
          <Button type="button" severity="secondary" text :disabled="isUnlinking" @click="closeUnlinkDialog">
            Отмена
          </Button>
          <Button type="button" severity="danger" :loading="isUnlinking" :disabled="isUnlinking" @click="confirmUnlink">
            <Unlink v-if="!isUnlinking" :size="16" aria-hidden="true" />
            <span>Отвязать Telegram</span>
          </Button>
        </div>
      </template>
    </Dialog>
  </section>
</template>
