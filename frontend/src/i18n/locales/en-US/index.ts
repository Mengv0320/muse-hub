import type { MessageKey } from '../zh-CN'
import common from './common'
import layout from './layout'
import chat from './chat'
import tasks from './tasks'
import vm from './vm'
import roles from './roles'
import agents from './agents'
import settings from './settings'

const enUS = {
  ...common,
  ...layout,
  ...chat,
  ...tasks,
  ...vm,
  ...roles,
  ...agents,
  ...settings,
} satisfies Record<MessageKey, string>

export default enUS
