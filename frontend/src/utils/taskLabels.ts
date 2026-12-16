export type PriorityMeta = { label: string; badgeClass: string }

const PRIORITY_META: Record<string, PriorityMeta> = {
  urgent: { label: '紧急', badgeClass: 'bg-[#FEF3F2] text-[#B42318]' },
  high: { label: '高', badgeClass: 'bg-[#FEF3C7] text-[#92400E]' },
  normal: { label: '普通', badgeClass: 'bg-[#F4F4F5] text-[#52525B]' },
  low: { label: '低', badgeClass: 'bg-[#F4F4F5] text-[#8A8A93]' },
}

const RUN_STATUS_LABELS: Record<string, string> = {
  queued: '排队中', running: '执行中', waiting_approval: '待审批',
  done: '已完成', failed: '已失败', cancelled: '已取消',
}

const STEP_KIND_LABELS: Record<string, string> = {
  claim: '接单', progress: '进度', tool: '工具调用', reply: '回复', error: '异常',
}

export function priorityMeta(priority?: string | null): PriorityMeta {
  return PRIORITY_META[priority || ''] ?? PRIORITY_META.normal
}

export function runStatusLabel(status?: string | null): string {
  return RUN_STATUS_LABELS[status || ''] ?? (status || '')
}

export function stepKindLabel(kind?: string | null): string {
  return STEP_KIND_LABELS[kind || ''] ?? (kind || '')
}
