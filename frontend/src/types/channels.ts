export interface ChannelMemberOut {
  id: number
  agent_id: number
  handle: string
  display_name: string
  auto_reply: boolean
  joined_at: string
}
export interface ChannelOut {
  id: number
  slug: string
  name: string
  topic: string
  channel_type: 'group' | 'dm'
  dm_agent_id: number | null
  is_muted: boolean
  max_hops: number
  created_at: string
  members: ChannelMemberOut[]
}
