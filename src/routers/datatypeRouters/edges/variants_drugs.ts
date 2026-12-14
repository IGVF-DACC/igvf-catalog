import { z } from 'zod/v4'
import { db } from '../../../database'
import { QUERY_LIMIT } from '../../../constants'
import { publicProcedure } from '../../../trpc'
import { variantFormat, variantIDSearch } from '../nodes/variants'
import { drugFormat } from '../nodes/drugs'
import { getDBReturnStatements, getFilterStatements, paramsFormatType, withExpandedAssayTitles, withPmidPrefix } from '../_helpers'
import { TRPCError } from '@trpc/server'
import { descriptions } from '../descriptions'
import { commonDrugsQueryFormat, commonHumanEdgeParamsFormat, variantsCommonQueryFormat } from '../params'
import { getSchema, getCollectionEnumValuesOrThrow } from '../schema'

const MAX_PAGE_SIZE = 100

const variantToDrugSchemaObj = getSchema('data/schemas/edges/variants_drugs.PharmGKB.json')
const variantToDrugCollectionName = variantToDrugSchemaObj.db_collection_name as string
const drugSchemaObj = getSchema('data/schemas/nodes/drugs.PharmGKB.json')
const drugCollectionName = drugSchemaObj.db_collection_name as string
const humanVariantSchema = getSchema('data/schemas/nodes/variants.Favor.json')
const humanVariantCollectionName = humanVariantSchema.db_collection_name as string

const PHENOTYPE_CATEGORIES = getCollectionEnumValuesOrThrow('edges', 'variants_drugs', 'phenotype_categories')

const variantsDrugsQueryFormat = z.object({
  phenotype_categories: z.enum(PHENOTYPE_CATEGORIES).optional(),
  pmid: z.string().trim().optional()
})

const studyParametersDict = z.object({
  study_parameter_id: z.string(),
  study_type: z.string().optional(),
  study_cases: z.string().optional(),
  study_controls: z.string().optional(),
  p_value: z.string().nullish(),
  biogeographical_groups: z.string().optional()
})

const variantsToDrugsEdgeFields = z.object({
  drug: z.string().or(drugFormat).optional(),
  _from: z.string(),
  gene_names: z.array(z.string()).optional(),
  pmids: z.array(z.string()).optional(),
  study_parameters: z.array(studyParametersDict).optional(),
  phenotype_categories: z.array(z.string()).optional(),
  source: z.string(),
  source_url: z.string(),
  name: z.string(),
  class: z.string().nullish(),
  method: z.string().nullish(),
  files_filesets: z.string().nullish(),
  preferred_assay_titles: z.array(z.string()).nullish()
})

// zod-openapi's JSON Schema generator can't infer an output type from a bare .transform()
// (it could return anything), so the post-transform shape - what the resolver actually
// returns, and what consumers of this schema should validate against - is declared
// explicitly here (derived from the same pre-transform object, via .omit()/.extend(), so
// it can't drift out of sync with it) and wired in via .pipe() rather than left for zod to infer.
export const variantsToDrugsOutputFormat = variantsToDrugsEdgeFields
  .omit({ _from: true })
  .extend({ sequence_variant: z.string() })

export const variantsToDrugsFormat = variantsToDrugsEdgeFields
  .transform(({ _from, ...rest }) => ({ sequence_variant: _from, ...rest }))
  .pipe(variantsToDrugsOutputFormat)

const drugsToVariantsEdgeFields = z.object({
  sequence_variant: z.string().or(variantFormat).optional(),
  _to: z.string(),
  gene_names: z.array(z.string()).optional(),
  pmids: z.array(z.string()).optional(),
  study_parameters: z.array(studyParametersDict).optional(),
  phenotype_categories: z.array(z.string()).optional(),
  source: z.string(),
  source_url: z.string(),
  name: z.string(),
  class: z.string().nullish(),
  method: z.string().nullish(),
  files_filesets: z.string().nullish(),
  preferred_assay_titles: z.array(z.string()).nullish()
})

export const drugsToVariantsOutputFormat = drugsToVariantsEdgeFields
  .omit({ _to: true })
  .extend({ drug: z.string() })

export const drugsToVariantsFormat = drugsToVariantsEdgeFields
  .transform(({ _to, ...rest }) => ({ drug: _to, ...rest }))
  .pipe(drugsToVariantsOutputFormat)

// Over REST, trpc-to-openapi pads every optional schema field onto `input` with an
// explicit `undefined` value (rather than omitting absent keys) - so Object.keys(input)
// always includes every possible param regardless of what the caller actually passed,
// and a plain key-presence check here would never fire. Checking for a defined,
// non-empty value instead makes this work the same whether input was built from a real
// HTTP request or constructed directly (as in a raw tRPC/test call).
function validateInput (input: paramsFormatType): void {
  const hasIdentifyingProperty = Object.entries(input).some(([key, value]) =>
    !['limit', 'page', 'verbose', 'organism'].includes(key) && value !== undefined && value !== '')
  if (!hasIdentifyingProperty) {
    throw new TRPCError({
      code: 'BAD_REQUEST',
      message: 'At least one node property for variant / drug must be defined.'
    })
  }
}

function getCustomFilters (input: paramsFormatType): string {
  const query = []

  if (input.pmid !== undefined && input.pmid !== '') {
    query.push(`'${withPmidPrefix(input.pmid as string)}' IN record.pmids`)
    delete input.pmid
  }

  if (input.phenotype_categories !== undefined && input.phenotype_categories !== '') {
    query.push(`'${input.phenotype_categories as string}' IN record.phenotype_categories`)
    delete input.phenotype_categories
  }
  return query.join(' and ')
}

async function variantsFromDrugSearch (input: paramsFormatType): Promise<any[]> {
  validateInput(input)
  delete input.organism
  if (input.drug_id !== undefined) {
    input._id = `drugs/${input.drug_id as string}`
    delete input.drug_id
  }
  if (input.drug_name !== undefined) {
    input.name = input.drug_name
    delete input.drug_name
  }

  let limit = QUERY_LIMIT
  if (input.limit !== undefined) {
    limit = (input.limit as number <= MAX_PAGE_SIZE) ? input.limit as number : MAX_PAGE_SIZE
    delete input.limit
  }

  // A drug-identifying property (drug_id/drug_name, mapped above to _id/name) is optional -
  // pmid or phenotype_categories alone should also work. Only build the drugs subquery (and
  // its _to IN drugs filter) when one was actually given, so a pmid-only search isn't forced
  // through an always-empty drug list.
  const hasDrugFilter = input._id !== undefined || input.name !== undefined
  const customFilter = getCustomFilters(input)

  const verbose = input.verbose === 'true'

  const variantVerboseQuery = `
    FOR otherRecord IN ${humanVariantCollectionName}
    FILTER otherRecord._key == PARSE_IDENTIFIER(record._from).key
    RETURN {${getDBReturnStatements(humanVariantSchema).replaceAll('record', 'otherRecord')}}
  `

  const drugsSubquery = hasDrugFilter
    ? `LET drugs = (
        FOR record IN ${drugCollectionName}
        FILTER ${getFilterStatements(drugSchemaObj, input)}
        RETURN record._id
      )`
    : ''

  const edgeFilters = [hasDrugFilter ? 'record._to IN drugs' : '', customFilter].filter(Boolean).join(' and ')

  const query = `
    ${drugsSubquery}

    FOR record IN ${variantToDrugCollectionName}
      FILTER ${edgeFilters}
      SORT record._key
      LIMIT ${input.page as number * limit}, ${limit}
      RETURN {
        ${getDBReturnStatements(variantToDrugSchemaObj)},
        'sequence_variant': ${verbose ? `(${variantVerboseQuery})[0]` : 'record._from'},
        'name': record.inverse_name, // endpoint is opposite to ArangoDB collection name
        'preferred_assay_titles': DOCUMENT(record.files_filesets).preferred_assay_titles
      }
  `
  return await (await db.query(query)).all()
}

async function drugsFromVariantSearch (input: paramsFormatType): Promise<any []> {
  validateInput(input)
  delete input.organism

  // eslint-disable-next-line @typescript-eslint/naming-convention
  const variantInput: paramsFormatType = (({ variant_id, spdi, hgvs, ca_id, rsid, region }) => ({ variant_id, spdi, hgvs, ca_id, rsid, region }))(input)
  delete input.variant_id
  delete input.spdi
  delete input.hgvs
  delete input.rsid
  delete input.region
  delete input.ca_id
  // A variant-identifying property is optional - pmid or phenotype_categories alone should
  // also work. Only run variantIDSearch (and filter by _from) when one was actually given,
  // so a pmid-only search isn't forced through an always-empty variant ID list.
  const hasVariantFilter = Object.values(variantInput).some(value => value !== undefined && value !== '')
  const variantIDs = hasVariantFilter ? await variantIDSearch(variantInput) : []

  let limit = QUERY_LIMIT
  if (input.limit !== undefined) {
    limit = (input.limit as number <= MAX_PAGE_SIZE) ? input.limit as number : MAX_PAGE_SIZE
    delete input.limit
  }

  const customFilter = getCustomFilters(input)

  const verbose = input.verbose === 'true'

  const drugVerboseQuery = `
    FOR otherRecord IN ${drugCollectionName}
    FILTER otherRecord._key == PARSE_IDENTIFIER(record._to).key
    RETURN {${getDBReturnStatements(drugSchemaObj).replaceAll('record', 'otherRecord')}}
  `

  const edgeFilters = [
    hasVariantFilter ? `record._from IN ['${variantIDs.join('\', \'')}']` : '',
    customFilter
  ].filter(Boolean).join(' and ')

  const query = `

    FOR record IN ${variantToDrugCollectionName}
      FILTER ${edgeFilters}
      SORT record._key
      LIMIT ${input.page as number * limit}, ${limit}
      RETURN {
        ${getDBReturnStatements(variantToDrugSchemaObj)},
        'drug': ${verbose ? `(${drugVerboseQuery})[0]` : 'record._to'},
        'name': record.name,
        'preferred_assay_titles': DOCUMENT(record.files_filesets).preferred_assay_titles
      }
  `
  return await (await db.query(query)).all()
}

const variantsFromDrugs = publicProcedure
  .meta({ openapi: { method: 'GET', path: '/drugs/variants', description: descriptions.drugs_variants } })
  .input(commonDrugsQueryFormat.merge(variantsDrugsQueryFormat).merge(commonHumanEdgeParamsFormat))
  .output(z.array(drugsToVariantsFormat))
  .query(async ({ input }) => withExpandedAssayTitles(await variantsFromDrugSearch(input)))

const drugsFromVariants = publicProcedure
  .meta({ openapi: { method: 'GET', path: '/variants/drugs', description: descriptions.variants_drugs } })
  .input(variantsCommonQueryFormat.merge(variantsDrugsQueryFormat).merge(commonHumanEdgeParamsFormat))
  .output(z.array(variantsToDrugsFormat))
  .query(async ({ input }) => withExpandedAssayTitles(await drugsFromVariantSearch(input)))

export const variantsDrugsRouters = {
  variantsFromDrugs,
  drugsFromVariants
}
