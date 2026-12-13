import { z } from 'zod/v4'
import { publicProcedure } from '../../../trpc'
import { studyFormat } from '../nodes/studies'
import { getDBReturnStatements, getFilterStatements, paramsFormatType, withExpandedAssayTitles } from '../_helpers'
import { descriptions } from '../descriptions'
import { QUERY_LIMIT } from '../../../constants'
import { db } from '../../../database'
import { TRPCError } from '@trpc/server'
import { variantIDSearch, variantSimplifiedFormat } from '../nodes/variants'
import { commonHumanEdgeParamsFormat, variantsCommonQueryFormat } from '../params'
import { getSchema, getCollectionEnumValuesOrThrow } from '../schema'

const MAX_PAGE_SIZE = 100
const METHODS = getCollectionEnumValuesOrThrow('edges', 'variants_phenotypes', 'method')
const LABELS = getCollectionEnumValuesOrThrow('edges', 'variants_phenotypes', 'label')
const CLASS = getCollectionEnumValuesOrThrow('edges', 'variants_phenotypes', 'class')
const SOURCES = getCollectionEnumValuesOrThrow('edges', 'variants_phenotypes', 'source')

const variantsPhenotypesQueryFormat = z.object({
  phenotype_id: z.string().trim().optional(),
  neg_log10_pvalue: z.string().trim().optional(),
  method: z.enum(METHODS).optional(),
  label: z.enum(LABELS).optional(),
  class: z.enum(CLASS).optional()
})

const phenotypesVariantsInputFormat = z.object({
  phenotype_id: z.string().trim().optional(),
  phenotype_name: z.string().trim().optional(),
  neg_log10_pvalue: z.string().trim().optional(),
  method: z.enum(METHODS).optional(),
  label: z.enum(LABELS).optional(),
  class: z.enum(CLASS).optional(),
  files_fileset: z.string().optional(),
  source: z.enum(SOURCES).optional()
}).merge(commonHumanEdgeParamsFormat)

const gwasVariantPhenotypeFormat = z.object({
  rsid: z.array(z.string()).nullish(),
  phenotype_id: z.string().nullable(),
  phenotype_term: z.string().nullable(),
  study: z.string().or(studyFormat).optional(),
  neg_log10_pvalue: z.number().nullish(),
  p_value: z.number().nullable(),
  beta: z.number().nullable(),
  beta_ci_lower: z.number().nullable(),
  beta_ci_upper: z.number().nullable(),
  oddsr_ci_lower: z.number().nullable(),
  oddsr_ci_upper: z.number().nullable(),
  lead_chrom: z.string().nullable(),
  lead_pos: z.number().nullable(),
  lead_ref: z.string().nullable(),
  lead_alt: z.string().nullable(),
  direction: z.string().nullable(),
  source: z.literal('OpenTargets'),
  source_url: z.string().nullish(),
  class: z.string().nullish(),
  method: z.string().nullish(),
  label: z.string().nullish(),
  version: z.string().default('October 2022 (22.10)'),
  name: z.string(),
  variant: z.string().or(variantSimplifiedFormat),
  files_filesets: z.string().nullish(),
  preferred_assay_titles: z.array(z.string()).nullish()
})

const igvfVariantPhenotypeFormat = z.object({
  name: z.string(),
  biological_context: z.string().nullish(),
  source: z.string(),
  source_url: z.string(),
  score: z.number().nullish(),
  effect_size: z.number().nullish(),
  z_score: z.number().nullish(),
  p_value: z.number().nullish(),
  neg_log10_pvalue: z.number().nullish(),
  significant: z.boolean().nullish(),
  num_guides: z.number().nullish(),
  edit_rate_mean: z.number().nullish(),
  effect_size_ci95_lower: z.number().nullish(),
  effect_size_ci95_upper: z.number().nullish(),
  p_value_adj: z.number().nullish(),
  neg_log10_pvalue_adj: z.number().nullish(),
  perturbation: z.string().nullish(),
  // SGE-specific
  protein_id: z.string().nullish(),
  exon: z.string().nullish(),
  target: z.string().nullish(),
  consequence: z.string().nullish(),
  standard_error: z.number().nullish(),
  '95_ci_upper': z.number().nullish(),
  '95_ci_lower': z.number().nullish(),
  amino_acid_change: z.string().nullish(),
  hgvsp: z.string().nullish(),
  hgvsc: z.string().nullish(),
  hgvsg: z.string().nullish(),
  CDS_position: z.string().nullish(),
  cDNA_position: z.string().nullish(),
  functional_consequence: z.string().nullish(),
  gmm_density_abnormal: z.number().nullish(),
  gmm_density_normal: z.number().nullish(),
  variant_qc_flag: z.string().nullish(),
  RNA_score: z.number().nullish(),
  method: z.string().nullable(),
  class: z.string().nullish(),
  label: z.string().nullish(),
  files_filesets: z.string().nullable(),
  preferred_assay_titles: z.array(z.string()).nullish(),
  biosample_term: z.string().nullish(),
  phenotype_term: z.string().nullable(),
  variant: z.string().or(variantSimplifiedFormat),
  phenotype_id: z.string().nullable()
})

export const variantPhenotypeFormat = gwasVariantPhenotypeFormat.or(igvfVariantPhenotypeFormat)

const variantVerboseFields = '{_id: variant._key, chr: variant.chr, pos: variant.pos, alt: variant.alt, ref: variant.ref, rsid: variant.rsid, spdi: variant.spdi, hgvs: variant.hgvs, ca_id: variant.ca_id}'

const variantToPhenotypeCollectionName = 'variants_phenotypes'
const studySchema = getSchema('data/schemas/nodes/studies.GWAS.json')
const studyCollectionName = studySchema.db_collection_name as string
const variantPhenotypeGwasSchema = getSchema('data/schemas/edges/variants_phenotypes.GWAS.json')
const variantsPhenotypeNonGwasSchema = getSchema('data/schemas/edges/variants_phenotypes.cV2F.json')
const variantsPhenotypeCrisprSchema = getSchema('data/schemas/edges/variants_phenotypes.CRISPRVariantPhenotype.json')
const variantsPhenotypeSgeSchema = getSchema('data/schemas/edges/variants_phenotypes.SGE.json')

function valueValidation (input: paramsFormatType): void {
  if (input.neg_log10_pvalue !== undefined) {
    if (isNaN(Number(input.neg_log10_pvalue)) && !(input.neg_log10_pvalue as string).includes(':')) {
      throw new TRPCError({
        code: 'BAD_REQUEST',
        message: 'neg_log10_pvalue must be a number or a string in the format of "operator:value", where operator can be one of "gt", "gte", "lt" or "lte".'
      })
    }
  }
}

export function variantQueryValidation (input: paramsFormatType): void {
  const isInvalidFilter = Object.keys(input).every(item => !['variant_id', 'spdi', 'hgvs', 'rsid', 'ca_id', 'region', 'files_fileset', 'method'].includes(item))

  if (isInvalidFilter) {
    throw new TRPCError({
      code: 'BAD_REQUEST',
      message: 'At least one variant property, or method, or files_filesets must be defined.'
    })
  }

  valueValidation(input)
}

function phenotypeQueryValidation (input: paramsFormatType): void {
  const validKeys = ['phenotype_id', 'phenotype_name', 'method', 'files_fileset'] as const
  const definedKeysCount = validKeys.filter(key => key in input && input[key] !== undefined).length
  if (definedKeysCount < 1) {
    throw new TRPCError({
      code: 'BAD_REQUEST',
      message: 'At least one phenotype property, or method, or files_filesets must be defined.'
    })
  }

  valueValidation(input)
}

function buildCombinedFilter (phenotypeFilter: string, nonGWASFilter: string, GWASFilter: string): string {
  return [phenotypeFilter, nonGWASFilter, GWASFilter].filter((filter) => filter !== '').join(' AND ') || 'true'
}

async function findVariantsFromPhenotypesSearch (input: paramsFormatType): Promise<any[]> {
  phenotypeQueryValidation(input)
  delete input.organism
  let limit = QUERY_LIMIT
  if (input.limit !== undefined) {
    limit = (input.limit as number <= MAX_PAGE_SIZE) ? input.limit as number : MAX_PAGE_SIZE
    delete input.limit
  }

  if (input.files_fileset !== undefined) {
    input.files_filesets = `files_filesets/${input.files_fileset as string}`
    delete input.files_fileset
  }

  const nonGwasFilterInput: paramsFormatType = { method: input.method, class: input.class, label: input.label, files_filesets: input.files_filesets, source: input.source }
  const nonGWASFilter = getFilterStatements(variantsPhenotypeNonGwasSchema, nonGwasFilterInput)
  let GWASFilter = ''
  if (input.neg_log10_pvalue !== undefined) {
    const pvalueFilter = getFilterStatements(variantPhenotypeGwasSchema, { neg_log10_pvalue: input.neg_log10_pvalue })
    // neg_log10_pvalue only exists on GWAS (OpenTargets) edges. ANDing it in directly would
    // exclude every CRISPR/SGE/cV2F edge, which has no comparable p-value field.
    GWASFilter = `(record.source != 'OpenTargets' OR (${pvalueFilter}))`
  }

  const studyVerboseQuery = `
    FOR targetRecord IN ${studyCollectionName}
      FILTER targetRecord._id == record.study
      RETURN {${getDBReturnStatements(studySchema).replaceAll('record', 'targetRecord')}}
  `

  let phenotypeIds = []
  if (input.phenotype_id !== undefined || input.phenotype_name !== undefined) {
    if (input.phenotype_id !== undefined) {
      phenotypeIds.push(`ontology_terms/${input.phenotype_id as string}`)
    } else {
      const phenotypeQuery = `
        FOR record IN ontology_terms
        FILTER record.name == @phenotypeName
        RETURN record._id
      `
      phenotypeIds = await (await db.query(phenotypeQuery, { phenotypeName: input.phenotype_name as string })).all()
    }
  }
  const phenotypeFilter = phenotypeIds.length > 0 ? 'record._to IN @phenotypeIds' : ''

  const query = `
  FOR record IN ${variantToPhenotypeCollectionName}
    FILTER ${buildCombinedFilter(phenotypeFilter, nonGWASFilter, GWASFilter)}
    SORT record._key
    LIMIT ${input.page as number * limit}, ${limit}

    ${input.verbose === 'true' ? 'LET variant = DOCUMENT(record._from)' : ''}
    RETURN MERGE(
      {
        variant: ${input.verbose === 'true' ? variantVerboseFields : 'record._from'},
        phenotype_id: record._to,
        preferred_assay_titles: DOCUMENT(record.files_filesets).preferred_assay_titles,
      },
      (record.source == 'OpenTargets' ? {
        study: ${input.verbose === 'true' ? `(${studyVerboseQuery})[0]` : 'record.study'},
        ${getDBReturnStatements(variantPhenotypeGwasSchema, false, '', ['study'])}
      } : (record.method == 'CRISPR screen' ? {
        ${getDBReturnStatements(variantsPhenotypeCrisprSchema)},
        phenotype_term: DOCUMENT(record._to).name
      } : (record.method == 'SGE' ? {
        ${getDBReturnStatements(variantsPhenotypeSgeSchema)},
        phenotype_term: DOCUMENT(record._to).name
      } : {
        ${getDBReturnStatements(variantsPhenotypeNonGwasSchema)},
        phenotype_term: DOCUMENT(record._to).name
      })))
    )
  `

  let result = []
  if (phenotypeIds.length > 0) {
    result = await ((await db.query(query, { phenotypeIds })).all())
  } else {
    result = await ((await db.query(query)).all())
  }
  return result
}

async function findPhenotypesFromVariantSearch (input: paramsFormatType): Promise<any[]> {
  let limit = QUERY_LIMIT
  if (input.limit !== undefined) {
    limit = (input.limit as number <= MAX_PAGE_SIZE) ? input.limit as number : MAX_PAGE_SIZE
    delete input.limit
  }

  variantQueryValidation(input)
  delete input.organism

  if (input.files_fileset !== undefined) {
    input.files_filesets = `files_filesets/${input.files_fileset as string}`
    delete input.files_fileset
  }

  if (input.phenotype_id !== undefined) {
    input.phenotype_id = `ontology_terms/${input.phenotype_id as string}`
  }
  const nonGwasFilterInput: paramsFormatType = { method: input.method, class: input.class, label: input.label, files_filesets: input.files_filesets, source: input.source, _to: input.phenotype_id }
  const nonGWASFilter = getFilterStatements(variantsPhenotypeNonGwasSchema, nonGwasFilterInput)
  let GWASFilter = ''
  if (input.neg_log10_pvalue !== undefined) {
    const pvalueFilter = getFilterStatements(variantPhenotypeGwasSchema, { neg_log10_pvalue: input.neg_log10_pvalue })
    // neg_log10_pvalue only exists on GWAS (OpenTargets) edges. ANDing it in directly would
    // exclude every CRISPR/SGE/cV2F edge, which has no comparable p-value field.
    GWASFilter = `(record.source != 'OpenTargets' OR (${pvalueFilter}))`
  }

  const studyVerboseQuery = `
    FOR targetRecord IN ${studyCollectionName}
      FILTER targetRecord._id == record.study
      RETURN {${getDBReturnStatements(studySchema).replaceAll('record', 'targetRecord')}}
  `
  let variantIDs = []
  const hasVariantQuery = Object.keys(input).some(item => ['variant_id', 'spdi', 'hgvs', 'rsid', 'ca_id', 'region'].includes(item))
  if (hasVariantQuery) {
    // eslint-disable-next-line @typescript-eslint/naming-convention
    const variantInput: paramsFormatType = (({ variant_id, spdi, hgvs, ca_id, rsid, region }) => ({ variant_id, spdi, hgvs, ca_id, rsid, region }))(input)
    delete input.variant_id
    delete input.spdi
    delete input.hgvs
    delete input.rsid
    delete input.region
    delete input.ca_id
    variantIDs = await variantIDSearch(variantInput)
  }
  const variantFilter = hasVariantQuery ? 'record._from IN @variantIDs' : ''
  const combinedFilter = buildCombinedFilter(variantFilter, nonGWASFilter, GWASFilter)
  const query = `
    FOR record IN ${variantToPhenotypeCollectionName}
    FILTER ${combinedFilter}
    SORT record._key
    LIMIT ${input.page as number * limit}, ${limit}
    ${input.verbose === 'true' ? 'LET variant = DOCUMENT(record._from)' : ''}
    RETURN MERGE(
      {
        variant: ${input.verbose === 'true' ? variantVerboseFields : 'record._from'},
        phenotype_id: record._to,
        preferred_assay_titles: DOCUMENT(record.files_filesets).preferred_assay_titles,
      },

        (record.source == 'OpenTargets' ? {
          study: ${input.verbose === 'true' ? `(${studyVerboseQuery})[0]` : 'record.study'},
          ${getDBReturnStatements(variantPhenotypeGwasSchema, false, '', ['study'])}
        } : (record.method == 'CRISPR screen' ? {
          ${getDBReturnStatements(variantsPhenotypeCrisprSchema)},
          phenotype_term: DOCUMENT(record._to).name
        } : (record.method == 'SGE' ? {
          ${getDBReturnStatements(variantsPhenotypeSgeSchema)},
          phenotype_term: DOCUMENT(record._to).name
        } : {
          ${getDBReturnStatements(variantsPhenotypeNonGwasSchema)},
          phenotype_term: DOCUMENT(record._to).name
        })))
    )
  `

  let result = []
  if (hasVariantQuery) {
    result = await ((await db.query(query, { variantIDs })).all())
  } else {
    result = await ((await db.query(query)).all())
  }
  return result
}

const variantsFromPhenotypes = publicProcedure
  .meta({ openapi: { method: 'GET', path: '/phenotypes/variants', description: descriptions.phenotypes_variants } })
  .input(phenotypesVariantsInputFormat)
  .output(z.array(variantPhenotypeFormat))
  .query(async ({ input }) => withExpandedAssayTitles(await findVariantsFromPhenotypesSearch(input)))

const phenotypesFromVariants = publicProcedure
  .meta({ openapi: { method: 'GET', path: '/variants/phenotypes', description: descriptions.variants_phenotypes } })
  .input(variantsCommonQueryFormat.merge(variantsPhenotypesQueryFormat).merge(commonHumanEdgeParamsFormat).merge(z.object({ files_fileset: z.string().optional() })))
  .output(z.array(variantPhenotypeFormat))
  .query(async ({ input }) => withExpandedAssayTitles(await findPhenotypesFromVariantSearch(input)))

export const variantsPhenotypesRouters = {
  variantsFromPhenotypes,
  phenotypesFromVariants
}
