import type { AgentOut } from '@/types/muse'

export type SlashCommand = {
  cmd: string
  label: string
  desc: string
  action: 'discuss' | 'task' | 'secret' | 'clear' | 'mute'
}

export const SLASH_COMMANDS: SlashCommand[] = [
  { cmd: '/discuss', label: '多智能体协作讨论', desc: '让群里多个 Muse 接力讨论方案', action: 'discuss' },
  { cmd: '/task', label: '派发结构化任务', desc: '打开任务卡片并指派负责人', action: 'task' },
  { cmd: '/secret', label: '阅后即焚密文投递', desc: '定向发邮箱/密码/验证码，不落盘', action: 'secret' },
  { cmd: '/clear', label: '清空当前频道记录', desc: '清理测试聊天记录，保留长期规则', action: 'clear' },
  { cmd: '/mute', label: '切换频道静音', desc: '暂停或恢复本群自动发言', action: 'mute' },
]

export type MentionCandidate = {
  handle: string
  display_name: string
  roleLabel?: string
  statusLabel?: string
  dotClass?: string
  unavailable?: boolean
}

const STATUS_META: Record<string, { label: string; dotClass: string; rank: number; unavailable?: boolean }> = {
  idle: { label: '空闲', dotClass: 'bg-[#10B981]', rank: 0 },
  thinking: { label: '思考中', dotClass: 'bg-[#3370FF]', rank: 1 },
  working: { label: '执行中', dotClass: 'bg-[#3370FF]', rank: 2 },
  discussing: { label: '讨论中', dotClass: 'bg-[#3370FF]', rank: 2 },
  waiting_human: { label: '待确认', dotClass: 'bg-[#F59E0B]', rank: 3 },
  auth_expired: { label: '凭据失效', dotClass: 'bg-[#EF4444]', rank: 4, unavailable: true },
  offline: { label: '离线', dotClass: 'bg-[#A1A1AA]', rank: 5, unavailable: true },
  pending_handshake: { label: '待握手', dotClass: 'bg-[#A1A1AA]', rank: 5, unavailable: true },
}

export function agentRoleLabel(role?: string | null): string {
  const key = (role || '').trim().toLowerCase()
  if (key === 'coordinator') return '总管'
  if (key === 'worker' || !key) return '成员'
  return role!.trim()
}

export function agentStatusMeta(status?: string | null) {
  return STATUS_META[(status || '').trim()] ?? { label: status || '未知', dotClass: 'bg-[#A1A1AA]', rank: 4 }
}

export function sortAgentsForAssignment(agents: AgentOut[]): AgentOut[] {
  return [...agents].sort((a, b) => {
    const rankDiff = agentStatusMeta(a.status).rank - agentStatusMeta(b.status).rank
    if (rankDiff !== 0) return rankDiff
    const coordDiff = Number((b.role || '').toLowerCase() === 'coordinator') - Number((a.role || '').toLowerCase() === 'coordinator')
    if (coordDiff !== 0) return coordDiff
    return a.id - b.id
  })
}

export function formatAgentOption(agent: AgentOut): string {
  const role = agentRoleLabel(agent.role)
  const status = agentStatusMeta(agent.status).label
  return `@${agent.handle} (${agent.display_name} · ${role} · ${status})`
}

export function mentionQuery(value: string): string | null {
  const matched = value.match(/(?:^|\s)@([a-zA-Z0-9_-]*)$/)
  return matched ? matched[1].toLowerCase() : null
}

export function mentionCandidatesFor(members: AgentOut[], query: string | null): MentionCandidate[] {
  if (query === null) return []
  const sorted = sortAgentsForAssignment(members).map((agent) => {
    const meta = agentStatusMeta(agent.status)
    return {
      handle: agent.handle,
      display_name: agent.display_name,
      roleLabel: agentRoleLabel(agent.role),
      statusLabel: meta.label,
      dotClass: meta.dotClass,
      unavailable: Boolean(meta.unavailable),
    }
  })
  const allEntry: MentionCandidate = { handle: 'all', display_name: '所有人', roleLabel: '群发', dotClass: 'bg-[#18181B]' }
  return [allEntry, ...sorted]
    .filter((member) =>
      member.handle.toLowerCase().includes(query)
      || member.display_name.toLowerCase().includes(query)
      || (member.roleLabel || '').toLowerCase().includes(query),
    )
    .slice(0, 8)
}

export function slashQuery(value: string): string | null {
  const matched = value.match(/^\/([a-z]*)$/i)
  return matched ? matched[1].toLowerCase() : null
}

export function slashCandidatesFor(query: string | null): SlashCommand[] {
  const search = query ?? ''
  return SLASH_COMMANDS.filter((item) => item.cmd.slice(1).startsWith(search) || item.label.includes(search))
}
