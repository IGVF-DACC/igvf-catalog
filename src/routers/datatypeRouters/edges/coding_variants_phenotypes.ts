import { z } from 'zod/v4'
import { publicProcedure } from '../../../trpc'
import { getDBReturnStatements, getFilterStatements, paramsFormatType, withExpandedAssayTitles } from '../_helpers'
import { descriptions } from '../descriptions'
import { QUERY_LIMIT } from '../../../constants'
import { db } from '../../../database'
import { TRPCError } from '@trpc/server'
import { commonHumanEdgeParamsFormat } from '../params'
import { variantSimplifiedFormat } from '../nodes/variants'
import { getSchema, getCollectionEnumValuesOrThrow } from '../schema'

const MAX_PAGE_SIZE = 100
const METHODS = getCollectionEnumValuesOrThrow('edges', 'coding_variants_phenotypes', 'method')

const variantQueryFormat = z.object({
  variant_id: z.string().trim().optional(),
  coding_variant_id: z.string().trim().optional(),
  files_fileset: z.string().optional()
})

const geneQueryFormat = z.object({
  gene_id: z.string(),
  files_fileset: z.string().optional()
})

export const codingVariantsPhenotypeAggregationFormat = z.object({
  method: z.string(),
  count: z.number()
})

const fromCodingVariantsQueryFormat = z.object({
  coding_variant_name: z.string().optional(),
  hgvsp: z.string().optional(),
  uniprot_name: z.string().optional(),
  gene_name: z.string().optional(),
  amino_acid_position: z.number().optional(),
  transcript_id: z.string().optional(),
  method: z.enum(METHODS).optional(),
  files_fileset: z.string().optional()
})

export const scoreSummaryOutputFormat = z.object({
  variant_id: z.string().nullish(),
  hgvsp: z.string().nullish(),
  gene_name: z.string().nullish(),
  transcript_id: z.string().nullish(),
  dataType: z.string(),
  score: z.number().nullable(),
  portalLink: z.string().nullable()
})

const mutpred2PropertyScoreFormat = z.object({
  property: z.string(),
  posterior_probability: z.number(),
  p_value: z.number(),
  affected_position: z.string(),
  type: z.enum(['Loss', 'Gain', 'Altered'])
})

export const outputFormat = z.object({
  coding_variant: z.object({ _id: z.string(), aapos: z.number().nullish(), hgvsp: z.string().nullish(), protein_name: z.string().nullish(), gene_name: z.string().nullish(), ref: z.string().nullish(), alt: z.string().nullish() }).nullish(),
  phenotype: z.object({ phenotype_id: z.string(), phenotype_name: z.string() }).nullish(),
  // score field: pathogenicity_score (MutPred2) | esm_1v_score (ESM-1v) | score (VAMP-seq, SGE) | dualipa_abun_score (DUAL-IPA) | localization_score (Variant painting via fluorescence) | norm_dist_rms (Arrayed semi-qY2H)
  score: z.number().nullable(),
  // only populated for method == 'MutPred2' - the molecular mechanisms it predicts the substitution to disrupt
  property_scores: z.array(mutpred2PropertyScoreFormat).nullish(),
  method: z.string().nullish().optional(),
  class: z.string().nullish(),
  label: z.string().nullish().optional(),
  files_filesets: z.string().nullish().optional(),
  preferred_assay_titles: z.array(z.string()).nullish(),
  source: z.string(),
  source_url: z.string(),
  variant: variantSimplifiedFormat.nullish()
})

// coding_variants_phenotypes stores MutPred2's property_scores mostly with the
// raw column headers from its source file (e.g. "Posterior Probability").
// p_value is the catalog field from mixins. Remap the rest to snake_case for the API.
const PROPERTY_SCORES_AQL = `phenoEdges.property_scores == null ? null : (
        FOR p IN phenoEdges.property_scores
        RETURN {
          property: p.Property,
          posterior_probability: p['Posterior Probability'],
          p_value: p.p_value,
          affected_position: p['Affected Position'],
          type: p.Type
        }
      )`

const codingVariantToPhenotypeCollectionName = 'coding_variants_phenotypes'
const codingVariantSchema = getSchema('data/schemas/nodes/coding_variants.DbNSFP.json')
const codingVariantCollectionName = codingVariantSchema.db_collection_name as string
const variantSchema = getSchema('data/schemas/nodes/variants.Favor.json')
const geneCollectionName = 'genes'

function variantQueryValidation (input: paramsFormatType): void {
  const validKeys = ['coding_variant_name', 'hgvsp', 'uniprot_name', 'gene_name', 'transcript_id', 'method', 'files_fileset'] as const

  // Count how many keys are defined in input
  const definedKeysCount = validKeys.filter(key => key in input && input[key] !== undefined).length

  if (definedKeysCount < 1) {
    throw new TRPCError({
      code: 'BAD_REQUEST',
      message: 'At least one of the following properties is required: coding_variant_name, hgvsp, uniprot_name, gene_name, transcript_id, method, files_fileset.'
    })
  }
}

function phenotypeQueryValidation (input: paramsFormatType): void {
  const validKeys = ['phenotype_id', 'phenotype_name', 'method', 'files_fileset'] as const

  // Count how many keys are defined in input
  const definedKeysCount = validKeys.filter(key => key in input && input[key] !== undefined).length

  if (definedKeysCount < 1) {
    throw new TRPCError({
      code: 'BAD_REQUEST',
      message: 'At least one of the following properties is required: phenotype_id, phenotype_name, method, files_fileset.'
    })
  }
}

async function findCodingVariantsFromPhenotypesSearch (input: paramsFormatType): Promise<any[]> {
  phenotypeQueryValidation(input)
  delete input.organism
  let limit = QUERY_LIMIT
  if (input.limit !== undefined) {
    limit = (input.limit as number <= MAX_PAGE_SIZE) ? input.limit as number : MAX_PAGE_SIZE
    delete input.limit
  }

  let filesetFilter = ''
  if (input.files_fileset !== undefined) {
    filesetFilter = ` AND phenoEdges.files_filesets == 'files_filesets/${input.files_fileset as string}'`
    delete input.files_fileset
  }

  let methodFilter = ''
  if (input.method !== undefined) {
    methodFilter = ` AND phenoEdges.method == "${input.method as string}"`
    delete input.method
  }

  let phenotypeQuery = ''
  let phenotypeIds = '[]'
  if (input.phenotype_id !== undefined) {
    phenotypeIds = `['ontology_terms/${input.phenotype_id as string}']`
  } else if (input.phenotype_name !== undefined) {
    phenotypeQuery = `
      FOR record IN ontology_terms
      FILTER record.name == @phenotypeName
      RETURN record._id
    `
    const phenotypes = await (await db.query(phenotypeQuery, { phenotypeName: input.phenotype_name as string })).all()
    if (phenotypes.length !== 0) {
      phenotypeIds = `${JSON.stringify(phenotypes)}`
    } else {
      phenotypeQuery = `
        FOR record IN ontology_terms_text_en_no_stem_inverted_search_alias
        SEARCH TOKENS(@phenotypeName, "text_en_no_stem") ALL in record.name
        SORT BM25(record) DESC
        RETURN record._id
      `
      const phenotypes = await (await db.query(phenotypeQuery, { phenotypeName: input.phenotype_name as string })).all()
      phenotypeIds = `${JSON.stringify(phenotypes)}`
    }
  }

  const empty = phenotypeIds === '[]'
  if (empty) {
    methodFilter = methodFilter.replace('AND', '')
    if (methodFilter.trim() === '') {
      filesetFilter = filesetFilter.replace('AND', '')
    }
  }

  const query = `
    ${empty ? '' : `LET phenotypes = ${phenotypeIds}`}

    FOR phenoEdges IN coding_variants_phenotypes
      FILTER ${empty ? '' : 'phenoEdges._to IN phenotypes'} ${methodFilter} ${filesetFilter}
      SORT phenoEdges._key
      LIMIT ${input.page as number * limit}, ${limit}

      LET cv = DOCUMENT(phenoEdges._from)
      LET phenotype = DOCUMENT(phenoEdges._to)
      LET variant = DOCUMENT(FIRST(
        FOR v IN variants_coding_variants
        FILTER v._to == phenoEdges._from
        RETURN v._from
      ))
      RETURN {
        'coding_variant': {
            _id: cv._key,
            aapos: cv.aapos,
            hgvsp: cv.hgvsp,
            protein_name: cv.protein_name,
            gene_name: cv.gene_name,
            ref: cv.ref,
            alt: cv.alt
        },
        'phenotype': {
          phenotype_id: phenotype._key,
          phenotype_name: phenotype.name
        },
        'variant': {
          ${getDBReturnStatements(variantSchema, true).replaceAll('record', 'variant')}
        },
        'score': phenoEdges.pathogenicity_score OR phenoEdges.esm_1v_score OR phenoEdges.score OR phenoEdges.dualipa_abun_score OR phenoEdges.localization_score OR phenoEdges.norm_dist_rms,
        'property_scores': ${PROPERTY_SCORES_AQL},
        'method': phenoEdges.method,
        'class': phenoEdges.class,
        'label': phenoEdges.label,
        'source': phenoEdges.source,
        'source_url': phenoEdges.source_url,
        'files_filesets': phenoEdges.files_filesets,
        'preferred_assay_titles': DOCUMENT(phenoEdges.files_filesets).preferred_assay_titles
      }
  `

  return await ((await db.query(query)).all())
}

async function findPhenotypesFromCodingVariantSearch (input: paramsFormatType): Promise<any[]> {
  variantQueryValidation(input)
  delete input.organism

  if (input.amino_acid_position !== undefined) {
    input.aapos = input.amino_acid_position
    delete input.amino_acid_position
  }
  if (input.coding_variant_name !== undefined) {
    // all name properties are copies of the _key property
    input._key = input.coding_variant_name as string
    delete input.coding_variant_name
  }
  if (input.uniprot_name !== undefined) {
    // in collection coding_variants, protein uniprot name is stored in protein_name field, not uniprot_name
    input.protein_name = input.uniprot_name
    delete input.uniprot_name
  }

  let limit = QUERY_LIMIT
  if (input.limit !== undefined) {
    limit = (input.limit as number <= MAX_PAGE_SIZE) ? input.limit as number : MAX_PAGE_SIZE
    delete input.limit
  }

  const page = input.page as number
  delete input.page

  let filesetFilter = ''
  if (input.files_fileset !== undefined) {
    filesetFilter = ` AND record.files_filesets == 'files_filesets/${input.files_fileset as string}'`
    delete input.files_fileset
  }

  let methodFilter = ''
  if (input.method !== undefined) {
    methodFilter = ` AND phenoEdges.method == "${input.method as string}"`
    delete input.method
  }

  let codingVariantFilters = getFilterStatements(codingVariantSchema, input)
  if (codingVariantFilters !== '') {
    codingVariantFilters = `FILTER ${codingVariantFilters}`
  }

  const emptyCodingVariantsParams = Object.keys(input).length === 0

  if (emptyCodingVariantsParams) {
    methodFilter = methodFilter.replace('AND', '')
    if (methodFilter.trim() === '') {
      filesetFilter = filesetFilter.replace('AND', '')
    }
  }

  const query = `
    ${emptyCodingVariantsParams
      ? ''
      : `FOR cv in coding_variants
          ${codingVariantFilters.replaceAll('record', 'cv')}`
      }

    FOR phenoEdges IN coding_variants_phenotypes
    FILTER ${emptyCodingVariantsParams ? '' : 'phenoEdges._from == cv._id'} ${methodFilter} ${filesetFilter.replace('record.', 'phenoEdges.')}
    ${emptyCodingVariantsParams ? 'LET cv = DOCUMENT(phenoEdges._from)' : ''}
    SORT phenoEdges._key
    LIMIT ${page * limit}, ${limit}

    LET variant = DOCUMENT(FIRST(
      FOR v IN variants_coding_variants
      FILTER v._to == phenoEdges._from
      RETURN v._from
    ))
    LET phenotype = DOCUMENT(phenoEdges._to)

    RETURN {
      'coding_variant': {
        _id: cv._key,
        aapos: cv.aapos,
        hgvsp: cv.hgvsp,
        protein_name: cv.protein_name,
        gene_name: cv.gene_name,
        ref: cv.ref,
        alt: cv.alt
      },
      'variant': {
        ${getDBReturnStatements(variantSchema, true).replaceAll('record', 'variant')}
      },
      'phenotype': {
        phenotype_id: phenotype._key,
        phenotype_name: phenotype.name
      },
      'source': phenoEdges.source,
      'method': phenoEdges.method,
      'class': phenoEdges.class,
      'label': phenoEdges.label,
      'files_filesets': phenoEdges.files_filesets,
      'preferred_assay_titles': DOCUMENT(phenoEdges.files_filesets).preferred_assay_titles,
      'score': phenoEdges.pathogenicity_score OR phenoEdges.esm_1v_score OR phenoEdges.score OR phenoEdges.dualipa_abun_score OR phenoEdges.localization_score OR phenoEdges.norm_dist_rms,
      'property_scores': ${PROPERTY_SCORES_AQL},
      'source_url': phenoEdges.source_url
    }
  `

  return await ((await db.query(query)).all())
}

async function cachedCountCodingVariantsFromGene (input: paramsFormatType): Promise<any[] | undefined> {
  const query = `
    FOR doc IN genes_coding_variants_phenotypes_counts
      FILTER doc._key == "${input.gene_id as string}"
      RETURN doc.counts
  `

  const obj = await ((await db.query(query)).all())

  if (Array.isArray(obj) && obj.length > 0) {
    return obj[0]
  }
  return undefined
}

async function countCodingVariantsFromGene (input: paramsFormatType): Promise<any[]> {
  if (input.gene_id === undefined) {
    throw new TRPCError({
      code: 'BAD_REQUEST',
      message: 'gene_id is required'
    })
  }

  let filesetFilter = ''
  if (input.files_fileset !== undefined) {
    filesetFilter = ` AND v.files_filesets == 'files_filesets/${input.files_fileset as string}'`
  } else {
    const cachedValues = await cachedCountCodingVariantsFromGene(input)
    if (cachedValues !== undefined) {
      return cachedValues
    }
  }

  const query = `
    LET gene_name = DOCUMENT('${geneCollectionName}/${input.gene_id as string}').name

    LET codingVariants = (
      FOR record IN ${codingVariantCollectionName}
      FILTER record.gene_name == gene_name
      RETURN DISTINCT record._id
    )

    FOR phenoEdges IN ${codingVariantToPhenotypeCollectionName}
      FILTER phenoEdges._from IN codingVariants ${filesetFilter.replace('v.', 'phenoEdges.')}
      COLLECT src = phenoEdges.method WITH COUNT INTO count
      RETURN { method: src, count: count }
  `

  return await ((await db.query(query)).all())
}

async function phenotypeScoresFromVariant (input: paramsFormatType): Promise<any[]> {
  let codingVariants = ''
  if (input.coding_variant_id !== undefined) {
    codingVariants = `[DOCUMENT('coding_variants/${input.coding_variant_id as string}')]`
  } else if (input.variant_id !== undefined) {
    codingVariants = `(
      FOR record IN variants_coding_variants
      FILTER record._from == 'variants/${input.variant_id as string}'
      RETURN DOCUMENT(record._to)
    )`
  } else {
    throw new TRPCError({
      code: 'BAD_REQUEST',
      message: 'variant_id or coding_variant_id is required'
    })
  }

  let filesetFilter = ''
  if (input.files_fileset !== undefined) {
    filesetFilter = ` AND v.files_filesets == 'files_filesets/${input.files_fileset as string}'`
  }

  const query = `
    LET codingVariants = ${codingVariants}

    FOR cv in codingVariants
      FOR p IN ${codingVariantToPhenotypeCollectionName}
      FILTER p._from == cv._id ${filesetFilter.replace('v.', 'p.')}
      RETURN {
        variant_id: FIRST(FOR v IN variants_coding_variants FILTER v._to == cv._id RETURN v._from),
        hgvsp: cv.hgvsp,
        gene_name: cv.gene_name,
        transcript_id: cv.transcript_id,
        dataType: p.method,
        score: p.pathogenicity_score OR p.esm_1v_score OR p.score OR p.dualipa_abun_score OR p.localization_score OR p.norm_dist_rms,
        portalLink: p.source_url
      }
  `

  return await ((await db.query(query)).all())
}

const phenotypesCodingVariantsInput = z.object({
  phenotype_id: z.string().trim().optional(),
  phenotype_name: z.string().trim().optional(),
  method: z.enum(METHODS).optional(),

  files_fileset: z.string().optional()
})

const codingVariantsFromPhenotypes = publicProcedure
  .meta({ openapi: { method: 'GET', path: '/phenotypes/coding-variants', description: descriptions.phenotypes_coding_variants } })
  .input(phenotypesCodingVariantsInput.merge(commonHumanEdgeParamsFormat).omit({ verbose: true, organism: true }))
  .output(z.array(outputFormat))
  .query(async ({ input }) => withExpandedAssayTitles(await findCodingVariantsFromPhenotypesSearch(input)))

const phenotypesFromCodingVariants = publicProcedure
  .meta({ openapi: { method: 'GET', path: '/coding-variants/phenotypes', description: descriptions.coding_variants_phenotypes } })
  .input(fromCodingVariantsQueryFormat.merge(commonHumanEdgeParamsFormat).omit({ verbose: true, organism: true }))
  .output(z.array(outputFormat))
  .query(async ({ input }) => withExpandedAssayTitles(await findPhenotypesFromCodingVariantSearch(input)))

const codingVariantsCountFromGene = publicProcedure
  .meta({ openapi: { method: 'GET', path: '/coding-variants/phenotypes-count', description: descriptions.coding_variants_phenotypes_count } })
  .input(geneQueryFormat)
  .output(z.array(codingVariantsPhenotypeAggregationFormat))
  .query(async ({ input }) => await countCodingVariantsFromGene(input))

// deprecated -> copied over to codingVariantsSummary
const deprecatedCodingVariantsSummary = publicProcedure
  .meta({ openapi: { method: 'GET', path: '/variants/phenotypes/score-summary', description: descriptions.variants_phenotypes_summary_deprecated } })
  .input(variantQueryFormat)
  .output(z.array(scoreSummaryOutputFormat))
  .query(async ({ input }) => await phenotypeScoresFromVariant(input))

const codingVariantsSummary = publicProcedure
  .meta({ openapi: { method: 'GET', path: '/coding-variants/phenotypes/score-summary', description: descriptions.variants_phenotypes_summary } })
  .input(variantQueryFormat)
  .output(z.array(scoreSummaryOutputFormat))
  .query(async ({ input }) => await phenotypeScoresFromVariant(input))

export const codingVariantsPhenotypesRouters = {
  codingVariantsFromPhenotypes,
  phenotypesFromCodingVariants,
  codingVariantsCountFromGene,
  codingVariantsSummary,
  deprecatedCodingVariantsSummary
}
