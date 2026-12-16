import { t as i18nText } from '@/i18n'
import { ApiError, apiRequest, getStoredToken } from './client'

export type SuggestionDecision = 'accept' | 'dismiss' | 'reject'

export interface IdeaCard {
  id: string
  section_title: string
  title: string
  summary: string
  prompt: string
  layout: string
  agent_id?: number
  handle?: string
  display_name?: string
}

export interface FleetIdeaCards {
  items: IdeaCard[]
  failed: Array<{ agent_id: number; handle: string; error: string }>
  count: number
}

export interface IdeaCardDetail {
  agent_id: number
  id: string
  card: Record<string, unknown>
}

export interface IdeaCardExecution {
  agent_id: number
  id: string
  result: Record<string, unknown>
}

export interface SpaceDebug {
  agent_id: number
  slug: string
  summary: Record<string, unknown>
  log: Record<string, unknown>
  invocations: Array<Record<string, unknown>>
}

export interface SpaceSideChat {
  agent_id: number
  space_id: string
  side_chat: Record<string, unknown>
}

export interface GoalSnapshot {
  agent_id: number
  id: string
  goal: Record<string, unknown>
}

export interface GoalActionStream {
  agent_id: number
  goal_id: string
  items: Array<Record<string, unknown>>
}

export interface GoalPatch {
  title?: string
  status?: string
  description?: string
  paused?: boolean
}

export interface SuggestionOutcome {
  agent_id: number
  goal_id: string
  suggestion_id: string
  decision: SuggestionDecision
  result: Record<string, unknown>
}

const base = (agentId: number) => `/api/agents/${agentId}`

/** Mirrors the backend proxy CSP so a srcdoc document enforces it as well. */
export const SPACE_IFRAME_CSP =
  "default-src 'none'; script-src 'unsafe-inline' 'unsafe-eval' 'self'; " +
  "style-src 'unsafe-inline' 'self'; img-src data: blob: 'self'; connect-src 'none'"

/** Prepends the sandbox CSP meta tag, because srcdoc documents do not inherit proxy headers. */
export function withSandboxCsp(html: string): string {
  const meta = `<meta http-equiv="Content-Security-Policy" content="${SPACE_IFRAME_CSP}">`
  const head = /<head(\s[^>]*)?>/i
  if (head.test(html)) return html.replace(head, (match) => `${match}${meta}`)
  return `${meta}${html}`
}

export function spacePreviewPath(agentId: number, slug: string): string {
  return `${base(agentId)}/spaces/${encodeURIComponent(slug)}/render`
}

export function spaceAssetPath(agentId: number, slug: string, path: string): string {
  const clean = path.split('/').filter(Boolean).map(encodeURIComponent).join('/')
  return `${base(agentId)}/spaces/${encodeURIComponent(slug)}/assets/${clean}`
}

/** Renders return HTML, so the bearer token is attached manually instead of via apiRequest. */
export async function fetchSpaceHtml(agentId: number, slug: string): Promise<string> {
  const res = await fetch(spacePreviewPath(agentId, slug), {
    headers: { Authorization: `Bearer ${getStoredToken()}` },
    cache: 'no-store',
  })
  if (!res.ok) throw new ApiError(i18nText("settings.0080", { "0": res.status }), res.status)
  return await res.text()
}

export const spacesIdeasApi = {
  fetchSpaceHtml,
  spaceAssetPath,
  debug: (agentId: number, slug: string) =>
    apiRequest<SpaceDebug>(`${base(agentId)}/spaces/${encodeURIComponent(slug)}/debug`),
  getSideChat: (agentId: number, spaceId: string) =>
    apiRequest<SpaceSideChat>(`${base(agentId)}/spaces/${encodeURIComponent(spaceId)}/side-chat`),
  saveSideChat: (agentId: number, spaceId: string, sideChat: Record<string, unknown>) =>
    apiRequest<SpaceSideChat>(`${base(agentId)}/spaces/${encodeURIComponent(spaceId)}/side-chat`, {
      method: 'PUT',
      body: JSON.stringify({ side_chat: sideChat }),
    }),
  listFleetIdeaCards: (agentId?: number) =>
    apiRequest<FleetIdeaCards>(
      `/api/fleet/idea-cards${agentId ? `?agent_id=${agentId}` : ''}`,
    ),
  ideaCard: (agentId: number, cardId: string) =>
    apiRequest<IdeaCardDetail>(`${base(agentId)}/idea-cards/${encodeURIComponent(cardId)}`),
  executeIdeaCard: (agentId: number, cardId: string) =>
    apiRequest<IdeaCardExecution>(
      `${base(agentId)}/idea-cards/${encodeURIComponent(cardId)}/execute`,
      { method: 'POST' },
    ),
  goal: (agentId: number, goalId: string) =>
    apiRequest<GoalSnapshot>(`${base(agentId)}/goals/${encodeURIComponent(goalId)}`),
  updateGoal: (agentId: number, goalId: string, patch: GoalPatch) =>
    apiRequest<GoalSnapshot>(`${base(agentId)}/goals/${encodeURIComponent(goalId)}`, {
      method: 'PATCH',
      body: JSON.stringify(patch),
    }),
  decideSuggestion: (
    agentId: number,
    goalId: string,
    suggestionId: string,
    decision: SuggestionDecision,
  ) =>
    apiRequest<SuggestionOutcome>(
      `${base(agentId)}/goals/${encodeURIComponent(goalId)}/suggestions/${encodeURIComponent(suggestionId)}/decision`,
      { method: 'POST', body: JSON.stringify({ decision }) },
    ),
  goalActions: (agentId: number, goalId: string) =>
    apiRequest<GoalActionStream>(`${base(agentId)}/goals/${encodeURIComponent(goalId)}/actions`),
}
