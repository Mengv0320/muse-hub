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
  coordinator: { icon: Network, label: '技术负责人', tone: 'bg-[#F4F4F6] text-[#18181B]' },
  pm: { icon: ClipboardList, label: '需求分析', tone: 'bg-[#FDECF4] text-[#C21D6B]' },
  architect: { icon: Layers, label: '架构设计', tone: 'bg-[#EEF2FF] text-[#4338CA]' },
  developer: { icon: Code2, label: '研发实现', tone: 'bg-[#E6F4FF] text-[#0958D9]' },
  auditor: { icon: ShieldCheck, label: '代码审查', tone: 'bg-[#FFF0DB] text-[#D46B08]' },
  qa: { icon: FlaskConical, label: '测试验证', tone: 'bg-[#E8F8E5] text-[#237804]' },
  ops: { icon: Server, label: '运维发布', tone: 'bg-[#E6FFFB] text-[#08979C]' },
  researcher: { icon: Search, label: '技术调研', tone: 'bg-[#F4EBFF] text-[#7B3FE4]' },
  writer: { icon: FileText, label: '技术文档', tone: 'bg-[#F2F3F5] text-[#4E5969]' },
  assistant: { icon: CalendarClock, label: '日程管家', tone: 'bg-[#E8F8E5] text-[#237804]' },
}

export const WORKFLOW_ROLES = ['pm', 'architect', 'developer', 'auditor', 'qa', 'ops', 'researcher', 'writer']

export function roleMeta(role: string | null | undefined): RoleMeta {
  return ROLE_META[String(role || '')] || { icon: UserRound, label: String(role || '通用'), tone: 'bg-[#F2F3F5] text-[#4E5969]' }
}
