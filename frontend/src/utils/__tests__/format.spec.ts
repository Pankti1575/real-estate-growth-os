import { describe, expect, it } from 'vitest'

import { formatDate, formatINR, humanize } from '../format'

describe('formatDate', () => {
  it('shows a bare date without shifting the day in IST', () => {
    expect(formatDate('2026-12-07')).toBe('07 Dec 2026')
  })

  it('converts a UTC timestamp to the IST calendar day', () => {
    expect(formatDate('2026-12-07T20:00:00Z')).toBe('08 Dec 2026')
  })

  it('shows a dash for empty values', () => {
    expect(formatDate(null)).toBe('—')
    expect(formatDate('not a date')).toBe('—')
  })
})

describe('formatINR', () => {
  it('uses Indian digit grouping', () => {
    expect(formatINR(4500000)).toBe('₹45,00,000')
    expect(formatINR('1250000.00')).toBe('₹12,50,000')
  })
})

describe('humanize', () => {
  it('turns API values into labels', () => {
    expect(humanize('UNDER_CONSTRUCTION')).toBe('Under construction')
    expect(humanize('under_construction')).toBe('Under construction')
  })
})
