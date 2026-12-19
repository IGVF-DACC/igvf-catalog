import { distanceGeneVariant, withPmidPrefix } from '../../datatypeRouters/_helpers'

describe('withPmidPrefix', () => {
  it('prefixes a bare pmid', () => {
    expect(withPmidPrefix('32778093')).toBe('PMID:32778093')
    expect(withPmidPrefix(32778093)).toBe('PMID:32778093')
  })

  it('does not double-prefix a value already shaped like the API\'s own pmids output', () => {
    expect(withPmidPrefix('PMID:32778093')).toBe('PMID:32778093')
  })

  it('normalizes a lowercase or mixed-case pmid: prefix to the canonical PMID: form', () => {
    expect(withPmidPrefix('pmid:32778093')).toBe('PMID:32778093')
    expect(withPmidPrefix('Pmid:32778093')).toBe('PMID:32778093')
  })

  it('preserves an unassigned suffix', () => {
    expect(withPmidPrefix('PMID:unassigned123')).toBe('PMID:unassigned123')
  })
})

describe('distanceGeneVariant', () => {
  it('measures distance to the gene start for a + strand gene', () => {
    // chr15:81000922-81005788, + strand
    expect(distanceGeneVariant(81000922, 81005788, '+', 81099009)).toBe(98087)
  })

  it('measures distance to the gene end for a - strand gene', () => {
    // Same coordinates on the - strand
    expect(distanceGeneVariant(81000922, 81005788, '-', 81099009)).toBe(93221)
  })

  it('returns 0 when the position is exactly at the start site', () => {
    expect(distanceGeneVariant(1000, 2000, '+', 1000)).toBe(0)
    expect(distanceGeneVariant(1000, 2000, '-', 2000)).toBe(0)
  })
})
