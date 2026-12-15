import { apiRequest } from './client'
import type { VmFileEntry } from '@/types/muse'

export interface VmTextFilePayload {
  agent_id: number
  path: string
  size: number
  is_binary: boolean
  content: string
  truncated: boolean
}

export interface VmWriteResult {
  agent_id: number
  path: string
  size: number
  saved: boolean
}

export interface VmMkdirResult {
  agent_id: number
  path: string
  created: boolean
}

export interface VmRenameResult {
  agent_id: number
  src_path: string
  dst_path: string
  renamed: boolean
}

export interface HubctlStatus {
  agent_id: number
  installed: boolean
  hubctl_size: number
  hubctl_updated_at: string | null
  agents_md_exists: boolean
  agents_md_has_hubctl: boolean
}

export interface HubctlRepairResult {
  agent_id: number
  installed: boolean
  hubctl_path: string | null
  public_hub: boolean | null
  agents_md_updated: boolean
  health: HubctlStatus
}

export type VmFileKind = 'folder' | 'image' | 'video' | 'code' | 'text' | 'pdf' | 'archive' | 'other'

export interface VmDiffLine {
  type: 'same' | 'add' | 'del'
  text: string
  left: number | null
  right: number | null
}

const IMAGE_EXTENSIONS = ['png', 'jpg', 'jpeg', 'gif', 'webp', 'bmp', 'svg', 'ico', 'avif']
const VIDEO_EXTENSIONS = ['mp4', 'webm', 'mov', 'm4v', 'ogv', 'mkv']
const CODE_EXTENSIONS = [
  'ts', 'tsx', 'js', 'jsx', 'vue', 'py', 'json', 'sh', 'bash', 'css', 'scss',
  'html', 'yml', 'yaml', 'toml', 'sql', 'go', 'rs', 'java', 'c', 'cpp', 'h', 'xml', 'ini',
]
const ARCHIVE_EXTENSIONS = ['zip', 'tar', 'gz', 'tgz', 'rar', '7z', 'bz2', 'xz']

export function fileExtension(name: string): string {
  const clean = String(name || '').split('/').pop() || ''
  const index = clean.lastIndexOf('.')
  return index > 0 ? clean.slice(index + 1).toLowerCase() : ''
}

export function classifyVmFile(entry: Pick<VmFileEntry, 'name' | 'is_dir' | 'kind'>): VmFileKind {
  if (entry.is_dir) return 'folder'
  const ext = fileExtension(entry.name)
  if (IMAGE_EXTENSIONS.includes(ext)) return 'image'
  if (VIDEO_EXTENSIONS.includes(ext)) return 'video'
  if (CODE_EXTENSIONS.includes(ext)) return 'code'
  if (ext === 'pdf') return 'pdf'
  if (ARCHIVE_EXTENSIONS.includes(ext)) return 'archive'
  if (['md', 'markdown', 'txt', 'log', 'csv', 'rst'].includes(ext)) return 'text'
  return String(entry.kind || '').toLowerCase() === 'text' ? 'text' : 'other'
}

export function isPreviewableText(kind: VmFileKind): boolean {
  return kind === 'text' || kind === 'code'
}

export function formatBytes(size: number): string {
  const value = Number(size || 0)
  if (!value) return '-'
  if (value < 1024) return `${value} B`
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(1)} KB`
  return `${(value / (1024 * 1024)).toFixed(1)} MB`
}

export function buildLineDiff(before: string, after: string, maxLines = 400): VmDiffLine[] {
  const left = String(before || '').replace(/\r\n/g, '\n').split('\n').slice(0, maxLines)
  const right = String(after || '').replace(/\r\n/g, '\n').split('\n').slice(0, maxLines)
  const rows = Array.from({ length: left.length + 1 }, () => new Array<number>(right.length + 1).fill(0))
  for (let i = left.length - 1; i >= 0; i -= 1) {
    for (let j = right.length - 1; j >= 0; j -= 1) {
      rows[i][j] = left[i] === right[j] ? rows[i + 1][j + 1] + 1 : Math.max(rows[i + 1][j], rows[i][j + 1])
    }
  }
  const result: VmDiffLine[] = []
  let i = 0
  let j = 0
  let leftNo = 1
  let rightNo = 1
  while (i < left.length && j < right.length) {
    if (left[i] === right[j]) {
      result.push({ type: 'same', text: left[i], left: leftNo++, right: rightNo++ })
      i += 1
      j += 1
    } else if (rows[i + 1][j] >= rows[i][j + 1]) {
      result.push({ type: 'del', text: left[i], left: leftNo++, right: null })
      i += 1
    } else {
      result.push({ type: 'add', text: right[j], left: null, right: rightNo++ })
      j += 1
    }
  }
  while (i < left.length) result.push({ type: 'del', text: left[i], left: leftNo++, right: null })
  while (j < right.length) result.push({ type: 'add', text: right[j], left: null, right: rightNo++ })
  return result
}

function escapeHtml(value: string): string {
  return value.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;')
}

function renderInline(value: string): string {
  return value
    .replace(/`([^`]+)`/g, '<code class="vm-md-inline">$1</code>')
    .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
    .replace(/\*([^*]+)\*/g, '<em>$1</em>')
}

export function renderMarkdownLite(source: string): string {
  const lines = String(source || '').replace(/\r\n/g, '\n').split('\n')
  const out: string[] = []
  let inCode = false
  let inList = false
  const closeList = () => {
    if (inList) {
      out.push('</ul>')
      inList = false
    }
  }
  for (const raw of lines) {
    if (raw.trim().startsWith('```')) {
      closeList()
      out.push(inCode ? '</code></pre>' : '<pre class="vm-md-code"><code>')
      inCode = !inCode
      continue
    }
    if (inCode) {
      out.push(escapeHtml(raw))
      continue
    }
    if (!raw.trim()) {
      closeList()
      continue
    }
    const heading = /^(#{1,6})\s+(.*)$/.exec(raw)
    if (heading) {
      closeList()
      const level = heading[1].length
      out.push(`<h${level} class="vm-md-h">${renderInline(escapeHtml(heading[2]))}</h${level}>`)
      continue
    }
    const item = /^\s*[-*]\s+(.*)$/.exec(raw)
    if (item) {
      if (!inList) {
        out.push('<ul class="vm-md-list">')
        inList = true
      }
      out.push(`<li>${renderInline(escapeHtml(item[1]))}</li>`)
      continue
    }
    closeList()
    out.push(`<p class="vm-md-p">${renderInline(escapeHtml(raw))}</p>`)
  }
  closeList()
  if (inCode) out.push('</code></pre>')
  return out.join('\n')
}

export const workspaceExtApi = {
  readFile: (agentId: number, path: string) =>
    apiRequest<VmTextFilePayload>(
      `/api/agents/${agentId}/vm-files/read?path=${encodeURIComponent(path)}`,
    ),
  writeFile: (agentId: number, path: string, content: string) =>
    apiRequest<VmWriteResult>(`/api/agents/${agentId}/vm-files/write`, {
      method: 'PUT',
      body: JSON.stringify({ path, content }),
    }),
  mkdir: (agentId: number, path: string) =>
    apiRequest<VmMkdirResult>(`/api/agents/${agentId}/vm-files/mkdir`, {
      method: 'POST',
      body: JSON.stringify({ path }),
    }),
  rename: (agentId: number, srcPath: string, dstPath: string) =>
    apiRequest<VmRenameResult>(`/api/agents/${agentId}/vm-files/rename`, {
      method: 'POST',
      body: JSON.stringify({ src_path: srcPath, dst_path: dstPath }),
    }),
  hubctlStatus: (agentId: number) =>
    apiRequest<HubctlStatus>(`/api/agents/${agentId}/hubctl-status`),
  repairHubctl: (agentId: number) =>
    apiRequest<HubctlRepairResult>(`/api/agents/${agentId}/hubctl-repair`, { method: 'POST' }),
}
