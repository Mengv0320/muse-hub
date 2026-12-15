import { apiRequest } from './client'

export type SoulTargetFile = 'SOUL.md' | 'AGENTS.md'
export type SoulProposalStatus = 'pending' | 'approved' | 'rejected'

export interface SoulProposalOut {
  id: number
  agent_id: number
  channel_id: number | null
  target_file: SoulTargetFile
  title: string
  reason: string
  proposed_content: string
  diff_preview: string
  status: SoulProposalStatus
  reviewed_by: string | null
  review_note: string
  created_at: string
  reviewed_at: string | null
  agent_handle: string
  agent_name: string
}

export interface SoulProposalReviewInput {
  action: 'approve' | 'reject'
  note?: string
}

export const soulProposalApi = {
  list: (status?: SoulProposalStatus) =>
    apiRequest<SoulProposalOut[]>(`/api/soul-proposals${status ? `?status=${status}` : ''}`),
  review: (proposalId: number, body: SoulProposalReviewInput) =>
    apiRequest<SoulProposalOut>(`/api/soul-proposals/${proposalId}/review`, {
      method: 'POST',
      body: JSON.stringify(body),
    }),
}
