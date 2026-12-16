import { t as i18nText } from '@/i18n'
import type { Component } from 'vue'
import {
  BookOpen, Bug, CalendarClock, ClipboardList, Code2, FileText, FlaskConical, Gauge, GitPullRequest,
  Layers, Network, Rocket, Search, Server, ShieldCheck, UserRound, Wrench,
} from 'lucide-vue-next'

const PLAYBOOK_ICONS: Record<string, Component> = {
  rocket: Rocket, code: Code2, bug: Bug, review: GitPullRequest, gauge: Gauge,
  search: Search, wrench: Wrench, shield: ShieldCheck, layers: Layers, file: FileText, book: BookOpen,
}

export const PLAYBOOK_ICON_KEYS = Object.keys(PLAYBOOK_ICONS)

export function playbookIcon(key: string | null | undefined): Component {
  return PLAYBOOK_ICONS[String(key || '')] || BookOpen
}

interface RoleMeta { icon: Component; label: string; tone: string }

const ROLE_META: Record<string, RoleMeta> = {
  coordinator: { icon: Network, label: i18nText("roles.0013"), tone: 'bg-[#F4F4F6] text-[#18181B]' },
  pm: { icon: ClipboardList, label: i18nText("roles.0025"), tone: 'bg-[#FDECF4] text-[#C21D6B]' },
  architect: { icon: Layers, label: i18nText("roles.0036"), tone: 'bg-[#EEF2FF] text-[#4338CA]' },
  developer: { icon: Code2, label: i18nText("roles.0047"), tone: 'bg-[#E6F4FF] text-[#0958D9]' },
  auditor: { icon: ShieldCheck, label: i18nText("roles.0059"), tone: 'bg-[#FFF0DB] text-[#D46B08]' },
  qa: { icon: FlaskConical, label: i18nText("roles.0069"), tone: 'bg-[#E8F8E5] text-[#237804]' },
  ops: { icon: Server, label: i18nText("roles.0081"), tone: 'bg-[#E6FFFB] text-[#08979C]' },
  researcher: { icon: Search, label: i18nText("roles.0092"), tone: 'bg-[#F4EBFF] text-[#7B3FE4]' },
  writer: { icon: FileText, label: i18nText("roles.0104"), tone: 'bg-[#F2F3F5] text-[#4E5969]' },
  assistant: { icon: CalendarClock, label: i18nText("roles.0115"), tone: 'bg-[#E8F8E5] text-[#237804]' },
}

export const WORKFLOW_ROLES = ['pm', 'architect', 'developer', 'auditor', 'qa', 'ops', 'researcher', 'writer']

export function roleMeta(role: string | null | undefined): RoleMeta {
  return ROLE_META[String(role || '')] || { icon: UserRound, label: String(role || i18nText("roles.0127")), tone: 'bg-[#F2F3F5] text-[#4E5969]' }
}
