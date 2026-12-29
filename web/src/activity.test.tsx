import { describe, expect, it } from 'vitest'
import { days, query } from './screens/Activity'

describe('the activity log', () => {
  it('asks for whole days of the reader', () => {
    const q = query({ who: 'REV001', action: '', text: ' BR-1 ', from: '2026-12-29', to: '2026-12-29' })
    expect([q.get('who'), q.get('text'), q.has('action')]).toEqual(['REV001', 'BR-1', false])
    expect(+new Date(q.get('until')!) - +new Date(q.get('since')!)).toBe(24 * 3600 * 1000)
  })
  it('groups lines by day', () => {
    const line = (seq: number, at: string) => ({ seq, at, who: 'REV001', action: 'x', place: '', details: '', outcome: 'Done' })
    expect(days([line(3, '2026-12-29T12:00:00+00:00'), line(2, '2026-12-29T11:00:00+00:00'), line(1, '2026-12-20T11:00:00+00:00')]).map((d) => d.rows.length)).toEqual([2, 1])
  })
})
