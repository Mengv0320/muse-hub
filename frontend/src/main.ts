import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import './style.css'
import '@/composables/useTheme'
import { t } from '@/i18n'

const app = createApp(App)
app.use(createPinia())
app.config.globalProperties.$t = t
app.mount('#app')
