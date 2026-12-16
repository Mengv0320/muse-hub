import { t as i18nText } from '@/i18n'
import { computed, ref } from 'vue'

export type ThemeMode = 'light' | 'dark' | 'system'
const KEY = 'muse-theme'
const media = typeof window !== 'undefined' ? window.matchMedia('(prefers-color-scheme: dark)') : null

function read(): ThemeMode {
  try {
    const value = localStorage.getItem(KEY)
    if (value === 'light' || value === 'dark' || value === 'system') return value
  } catch { /* ignore */ }
  return 'system'
}

const theme = ref<ThemeMode>(read())
const systemDark = ref(!!media?.matches)
const resolved = computed(() => theme.value === 'system' ? (systemDark.value ? 'dark' : 'light') : theme.value)

function apply(): void {
  if (typeof document === 'undefined') return
  document.documentElement.dataset.theme = resolved.value
  document.documentElement.style.colorScheme = resolved.value
}

export function setTheme(next: ThemeMode): void {
  theme.value = next
  try { localStorage.setItem(KEY, next) } catch { /* ignore */ }
  apply()
}

export function cycleTheme(): void {
  setTheme(theme.value === 'light' ? 'dark' : theme.value === 'dark' ? 'system' : 'light')
}

export function themeLabel(mode: ThemeMode): string {
  return mode === 'light' ? i18nText("common.0036") : mode === 'dark' ? i18nText("common.0037") : i18nText("common.0038")
}

function watchSystem(): void {
  if (!media) return
  media.addEventListener('change', (event) => {
    systemDark.value = event.matches
    if (theme.value === 'system') apply()
  })
}

export function useTheme() {
  return { theme, resolved, setTheme, cycleTheme }
}

watchSystem()
apply()
