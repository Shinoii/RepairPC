import { VueQueryPlugin } from '@tanstack/vue-query'
import { createPinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { createApp } from 'vue'

import App from './App.vue'
import { russianLocale } from './app/locale'
import { queryClient } from './app/query'
import { router } from './app/router'
import { RepairPcPreset } from './app/theme'
import './styles/main.css'

const app = createApp(App)

app.use(createPinia())
app.use(router)
app.use(VueQueryPlugin, { queryClient })
app.use(PrimeVue, {
  locale: russianLocale,
  theme: {
    preset: RepairPcPreset,
    options: {
      darkModeSelector: '.app-dark',
    },
  },
})

app.mount('#app')
