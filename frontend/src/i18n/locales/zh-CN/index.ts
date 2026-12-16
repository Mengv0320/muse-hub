import common from './common'
import layout from './layout'
import chat from './chat'
import tasks from './tasks'
import vm from './vm'
import roles from './roles'
import agents from './agents'
import settings from './settings'

const zhCN = {
  ...common,
  ...layout,
  ...chat,
  ...tasks,
  ...vm,
  ...roles,
  ...agents,
  ...settings
} as const

export default zhCN
export type MessageKey = keyof typeof zhCN
