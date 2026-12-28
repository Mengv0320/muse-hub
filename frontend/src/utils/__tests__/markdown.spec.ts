import { describe, expect, it } from 'vitest'
import { parseMarkdownBlocks } from '../markdown'

const html = (raw: string) => parseMarkdownBlocks(raw)[0]?.html ?? ''

describe('parseMarkdownBlocks XSS hardening', () => {
  it('escapes raw HTML', () => {
    expect(html('<img src=x onerror=alert(1)>')).not.toContain('<img')
    expect(html('**<svg onload=alert(1)>**')).not.toContain('<svg')
  })
  it('escapes single quotes', () => {
    expect(html("it's")).toContain('&#39;')
  })
  it('cannot forge inline-code placeholders', () => {
    const out = html('`code` \u0000CODE0\u0000')
    expect(out.match(/<code/g)).toHaveLength(1)
  })
  it('still renders normal markdown', () => {
    expect(html('**bold** [a](https://example.com)')).toContain('<strong')
    expect(html('**bold** [a](https://example.com)')).toContain('href="https://example.com"')
  })
})
