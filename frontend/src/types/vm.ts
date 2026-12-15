export interface CloudLoginStatusOut {
  active: boolean
  agent_id: number
  status: 'idle' | 'starting' | 'waiting_login' | 'captured' | 'failed' | 'closed'
  message: string
  session_token: string | null
  vnc_url: string | null
  has_profile: boolean
}
export interface VmBrowserTaskItem {
  task_id: string
  owner_kind: string
  page_title: string
  current_url: string
  domain?: string
  control_owner: string
}
export interface VmScreenStatusOut {
  active: boolean
  agent_id: number
  task_id: string | null
  control_owner: string
  current_url: string
  page_title: string
  width: number
  height: number
  vnc_url: string | null
  session_token: string | null
  tasks?: VmBrowserTaskItem[]
}
export interface VmFileEntry {
  path: string
  name: string
  size: number
  kind: string
  is_dir: boolean
  modified_at?: string | number | null
}
