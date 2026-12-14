import { z } from 'zod/v4'
import { db } from '../../../database'
import { QUERY_LIMIT } from '../../../constants'
import { publicProcedure } from '../../../trpc'
import { descriptions } from '../descriptions'
import { getDBReturnStatements, getFilterStatements, paramsFormatType, withPmidPrefix } from '../_helpers'
import { getSchema } from '../schema'
import { pageParam } from '../params'

const schemaObj = getSchema('data/schemas/nodes/studies.GWAS.json')
const studyCollectionName = schemaObj.db_collection_name as string

const studyQueryFormat = z.object({
  study_id: z.string().trim().optional(),
  pmid: z.string().trim().optional(),
  files_fileset: z.string().trim().optional(),
  page: pageParam
})

export const studyFormat = z.object({
  _id: z.string(),
  name: z.string(),
  // ancestry_initial, ancestry_replication, trait_efos should actually be loaded as arrays not strings
  // if only show in output, then doesn't matter so much
  ancestry_initial: z.string().nullable(),
  ancestry_replication: z.string().nullable(),
  n_cases: z.string().nullable(),
  n_initial: z.string().nullable(),
  n_replication: z.string().nullable(),
  pmids: z.array(z.string()).nullable(),
  pub_author: z.string().nullable(),
  pub_date: z.string().nullable(),
  pub_journal: z.string().nullable(),
  pub_title: z.string().nullable(),
  has_sumstats: z.string().nullable(),
  num_assoc_loci: z.string().nullable(),
  study_source: z.string().nullable(),
  trait_reported: z.string().nullable(),
  trait_efos: z.string().nullable(),
  trait_category: z.string().nullable(),
  source: z.string().optional(),
  study_type: z.string().nullable(),
  version: z.string().nullable(),
  files_filesets: z.string().nullish()
})

async function studiesSearch (input: paramsFormatType): Promise<any[]> {
  if (input.study_id !== undefined) {
    input._key = `${input.study_id as string}`
    delete input.study_id
  }

  if (input.pmid !== undefined) {
    input.pmids = withPmidPrefix(input.pmid as string)
    delete input.pmid
  }

  if (input.files_fileset !== undefined) {
    input.files_filesets = `files_filesets/${input.files_fileset as string}`
    delete input.files_fileset
  }

  const query = `
    FOR record IN ${studyCollectionName}
    FILTER ${getFilterStatements(schemaObj, input)}
    SORT record._key
    LIMIT ${input.page as number * QUERY_LIMIT}, ${QUERY_LIMIT}
    RETURN { ${getDBReturnStatements(schemaObj)} }
  `
  return await (await db.query(query)).all()
}

const studies = publicProcedure
  .meta({ openapi: { method: 'GET', path: '/studies', description: descriptions.studies } })
  .input(studyQueryFormat)
  .output(z.array(studyFormat))
  .query(async ({ input }) => await studiesSearch(input))

export const studiesRouters = {
  studies
}
