import { t as i18nText } from '@/i18n'
export interface RolePreset {
  key: string
  label: string
  role: string
  defaultName: string
  tagline: string
  tags: string[]
  accent: string
  prompt: string
  workflow?: string[]
  custom?: boolean
  serverId?: number
}

export function getRolePresets(): RolePreset[] {
  const TEAM_RULES = [
    i18nText("roles.0001"),
    i18nText("roles.0002"),
  ].join('\n')

  const STORY_GUIDE = [
    i18nText("roles.0003"),
    i18nText("roles.0004"),
    i18nText("roles.0005"),
    i18nText("roles.0006"),
    i18nText("roles.0007"),
  ].join('\n')

  const OUTPUT_RULE = i18nText("roles.0008")

  function buildPrompt(identity: string, workflow: string[], output: string, label: string, tagline: string): string {
    return [
      i18nText("roles.0009", { "0": identity }),
      i18nText("roles.0010", { "0": label, "1": tagline }),
      STORY_GUIDE,
      i18nText("roles.0011"),
      ...workflow.map((step, index) => `${index + 1}. ${step}`),
      i18nText("roles.0012", { "0": output, "1": OUTPUT_RULE }),
      TEAM_RULES,
    ].join('\n')
  }

  function preset(p: Omit<RolePreset, 'prompt'> & { identity: string; output: string; workflow: string[] }): RolePreset {
    const { identity, output, ...rest } = p
    return { ...rest, prompt: buildPrompt(identity, p.workflow, output, p.label, p.tagline) }
  }

  return [
    preset({
      key: 'lead', label: i18nText("roles.0013"), role: 'coordinator', defaultName: i18nText("roles.0014"),
      tagline: i18nText("roles.0015"),
      tags: [i18nText("roles.0016"), i18nText("roles.0017"), i18nText("roles.0018")], accent: 'from-[#18181B] to-[#3F3F46]',
      identity: i18nText("roles.0019"),
      workflow: [
        i18nText("roles.0020"),
        i18nText("roles.0021"),
        i18nText("roles.0022"),
        i18nText("roles.0023"),
      ],
      output: i18nText("roles.0024"),
    }),
    preset({
      key: 'product', label: i18nText("roles.0025"), role: 'pm', defaultName: i18nText("roles.0026"),
      tagline: i18nText("roles.0027"),
      tags: [i18nText("roles.0028"), i18nText("tasks.0169"), i18nText("roles.0029")], accent: 'from-[#DB2777] to-[#EC4899]',
      identity: i18nText("roles.0030"),
      workflow: [
        i18nText("roles.0031"),
        i18nText("roles.0032"),
        i18nText("roles.0033"),
        i18nText("roles.0034"),
      ],
      output: i18nText("roles.0035"),
    }),
    preset({
      key: 'architect', label: i18nText("roles.0036"), role: 'architect', defaultName: i18nText("roles.0037"),
      tagline: i18nText("roles.0038"),
      tags: [i18nText("roles.0036"), i18nText("roles.0039"), i18nText("roles.0040")], accent: 'from-[#4338CA] to-[#6366F1]',
      identity: i18nText("roles.0041"),
      workflow: [
        i18nText("roles.0042"),
        i18nText("roles.0043"),
        i18nText("roles.0044"),
        i18nText("roles.0045"),
      ],
      output: i18nText("roles.0046"),
    }),
    preset({
      key: 'dev', label: i18nText("roles.0047"), role: 'developer', defaultName: i18nText("roles.0048"),
      tagline: i18nText("roles.0049"),
      tags: [i18nText("roles.0050"), i18nText("roles.0051"), i18nText("roles.0052")], accent: 'from-[#0EA5E9] to-[#2563EB]',
      identity: i18nText("roles.0053"),
      workflow: [
        i18nText("roles.0054"),
        i18nText("roles.0055"),
        i18nText("roles.0056"),
        i18nText("roles.0057"),
      ],
      output: i18nText("roles.0058"),
    }),
    preset({
      key: 'qa', label: i18nText("roles.0059"), role: 'auditor', defaultName: i18nText("roles.0060"),
      tagline: i18nText("roles.0061"),
      tags: [i18nText("roles.0059"), i18nText("agents.0453"), i18nText("roles.0062")], accent: 'from-[#EA580C] to-[#F59E0B]',
      identity: i18nText("roles.0063"),
      workflow: [
        i18nText("roles.0064"),
        i18nText("roles.0065"),
        i18nText("roles.0066"),
        i18nText("roles.0067"),
      ],
      output: i18nText("roles.0068"),
    }),
    preset({
      key: 'tester', label: i18nText("roles.0069"), role: 'qa', defaultName: i18nText("roles.0070"),
      tagline: i18nText("roles.0071"),
      tags: [i18nText("roles.0072"), i18nText("roles.0073"), i18nText("roles.0074")], accent: 'from-[#16A34A] to-[#22C55E]',
      identity: i18nText("roles.0075"),
      workflow: [
        i18nText("roles.0076"),
        i18nText("roles.0077"),
        i18nText("roles.0078"),
        i18nText("roles.0079"),
      ],
      output: i18nText("roles.0080"),
    }),
    preset({
      key: 'ops', label: i18nText("roles.0081"), role: 'ops', defaultName: i18nText("roles.0082"),
      tagline: i18nText("roles.0083"),
      tags: ['Linux/Docker', i18nText("roles.0084"), i18nText("roles.0085")], accent: 'from-[#0D9488] to-[#059669]',
      identity: i18nText("roles.0086"),
      workflow: [
        i18nText("roles.0087"),
        i18nText("roles.0088"),
        i18nText("roles.0089"),
        i18nText("roles.0090"),
      ],
      output: i18nText("roles.0091"),
    }),
    preset({
      key: 'research', label: i18nText("roles.0092"), role: 'researcher', defaultName: i18nText("roles.0093"),
      tagline: i18nText("roles.0094"),
      tags: [i18nText("roles.0095"), i18nText("roles.0096"), i18nText("roles.0097")], accent: 'from-[#7C3AED] to-[#A855F7]',
      identity: i18nText("roles.0098"),
      workflow: [
        i18nText("roles.0099"),
        i18nText("roles.0100"),
        i18nText("roles.0101"),
        i18nText("roles.0102"),
      ],
      output: i18nText("roles.0103"),
    }),
    preset({
      key: 'writer', label: i18nText("roles.0104"), role: 'writer', defaultName: i18nText("roles.0105"),
      tagline: i18nText("roles.0106"),
      tags: [i18nText("roles.0104"), i18nText("roles.0107"), i18nText("roles.0108")], accent: 'from-[#4F46E5] to-[#06B6D4]',
      identity: i18nText("roles.0109"),
      workflow: [
        i18nText("roles.0110"),
        i18nText("roles.0111"),
        i18nText("roles.0112"),
        i18nText("roles.0113"),
      ],
      output: i18nText("roles.0114"),
    }),
    preset({
      key: 'assistant', label: i18nText("roles.0115"), role: 'assistant', defaultName: i18nText("roles.0116"),
      tagline: i18nText("roles.0117"),
      tags: [i18nText("roles.0118"), i18nText("roles.0119"), i18nText("roles.0120")], accent: 'from-[#16A34A] to-[#22C55E]',
      identity: i18nText("roles.0121"),
      workflow: [
        i18nText("roles.0122"),
        i18nText("roles.0123"),
        i18nText("roles.0124"),
        i18nText("roles.0125"),
      ],
      output: i18nText("roles.0126"),
    }),
  ]
}

const CUSTOM_KEY = 'muse_custom_role_presets_v1'

export function loadCustomRolePresets(): RolePreset[] {
  try {
    const raw = localStorage.getItem(CUSTOM_KEY)
    const parsed = raw ? JSON.parse(raw) : []
    return Array.isArray(parsed) ? parsed : []
  } catch {
    return []
  }
}

export function saveCustomRolePresets(items: RolePreset[]): void {
  localStorage.setItem(CUSTOM_KEY, JSON.stringify(items))
}
