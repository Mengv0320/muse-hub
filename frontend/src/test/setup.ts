import { config } from '@vue/test-utils'
import { t } from '@/i18n'

config.global.mocks = {
  ...(config.global.mocks ?? {}),
  $t: t,
}
