/* eslint-disable no-multi-str */
interface ExampleGroup {
  id: string
  label: string
  examples: Array<{
    label: string
    items: string[]
    note?: string
  }>
}

const FILES_FILESET_METHOD_NOTE = 'Each files_fileset maps to at most one method, so a <code>method</code> filter is usually not necessary.'

function examples (
  exampleGroups: ExampleGroup[],
  title = 'Examples by method',
  description = 'These examples are grouped by method; use the <code>method</code> filter to return data from a specific method.'
): string {
  const tabs = exampleGroups.map((example, index) => {
    const activeClass = index === 0 ? ' is-active' : ''
    return `<button class="method-example-tab${activeClass}" data-method-example-tab="${example.id}">${example.label}</button>`
  }).join(' ')

  const panels = exampleGroups.map((example, index) => {
    const activeClass = index === 0 ? ' is-active' : ''
    const exampleBlocks = example.examples.map((queryExample) => {
      const items = queryExample.items.map(item => `<li>${item}</li>`).join(' ')
      const note = queryExample.note ? `<p class="method-query-example-note">${queryExample.note}</p>` : ''
      return `<div class="method-query-example"> <strong>${queryExample.label}</strong> ${note} <ul> ${items} </ul> </div>`
    }).join(' ')
    return `<div class="method-example-panel${activeClass}" data-method-example-panel="${example.id}"> <strong>${example.label}:</strong> ${exampleBlocks} </div>`
  }).join(' ')

  return `<div class="method-examples"> <strong>${title}</strong> <p class="method-example-description">${description}</p> <div class="method-example-tabs"> ${tabs} </div> ${panels} </div>`
}

export const descriptions = {
  gene_programs:
    'Retrieve gene program definitions. Program identifiers are local to the defining file; catalog IDs include that file accession. Pagination is 0-based, with at most 100 results per page.<br><br>' + examples([
      {
        id: 'gene-programs-perturb-seq',
        label: 'Perturb-seq',
        examples: [
          {
            label: 'Program definition',
            items: [
              'id = IGVFFI9532OEFJ_GP_1'
            ]
          },
          {
            label: 'File-local program identifier',
            items: [
              'program_id = GP_1',
              'files_fileset = IGVFFI9532OEFJ'
            ]
          }
        ]
      }
    ], 'Examples by method', 'Perturb-seq examples from the HCASMC-hTERT gene-program dataset. Membership uses the definition file; regulation and correlation use their respective result files.'),

  genes_gene_programs:
    'Retrieve gene program membership weights and regulator effects for a gene. Identify the gene by gene_id, hgnc_id, gene_name, or synonym. <br> \
    Two different, unrelated location filters are available - set at most one: region matches by the gene\'s own genomic location (chr:start-end, overlap-based). perturbed_region instead matches by the location of the perturbed genomic element behind a "gene program regulation" result (same coordinates as genes/genes\'s perturbed_region) - it is unrelated to any gene\'s own location and only ever matches regulation rows, never membership rows.<br> \
    Filter label to distinguish membership from regulation. Numeric filters accept gt:, gte:, lt:, lte:. Pagination is 0-based; maximum page size is 100.<br><br>' + examples([
      {
        id: 'genes-gene-programs-perturb-seq',
        label: 'Perturb-seq',
        examples: [
          {
            label: 'Programs containing ACTB',
            items: [
              'gene_id = ENSG00000075624',
              'label = gene program membership',
              'files_fileset = IGVFFI9532OEFJ'
            ]
          },
          {
            label: 'Programs regulated by AAGAB',
            items: [
              'gene_id = ENSG00000103591',
              'label = gene program regulation',
              'files_fileset = IGVFFI7611VVSS'
            ]
          },
          {
            label: 'Same regulation result, found by the targeted element\'s region instead of gene_id',
            items: [
              'perturbed_region = chr15:67254569-67254657',
              'files_fileset = IGVFFI7611VVSS'
            ]
          }
        ]
      }
    ], 'Examples by method', 'Perturb-seq examples from the HCASMC-hTERT gene-program dataset. Membership uses the definition file; regulation and correlation use their respective result files.'),

  gene_programs_genes:
    'Retrieve member genes or regulators for a catalog gene_program_id. Optionally narrow by gene_id, hgnc_id, gene_name, or synonym. <br> \
    Two different, unrelated location filters are available - set at most one: region matches by the gene\'s own genomic location (chr:start-end, overlap-based). perturbed_region instead matches by the location of the perturbed genomic element behind a "gene program regulation" result (same coordinates as genes/genes\'s perturbed_region) - it is unrelated to any gene\'s own location and only ever matches regulation rows, never membership rows.<br> \
    Filter label to distinguish membership from regulation. Numeric filters accept gt:, gte:, lt:, lte:. Pagination is 0-based; maximum page size is 100.<br><br>' + examples([
      {
        id: 'gene-programs-genes-perturb-seq',
        label: 'Perturb-seq',
        examples: [
          {
            label: 'Members of GP_1',
            items: [
              'gene_program_id = IGVFFI9532OEFJ_GP_1',
              'label = gene program membership',
              'files_fileset = IGVFFI9532OEFJ'
            ]
          },
          {
            label: 'Regulators of GP_1',
            items: [
              'gene_program_id = IGVFFI9532OEFJ_GP_1',
              'label = gene program regulation',
              'files_fileset = IGVFFI7611VVSS'
            ]
          },
          {
            label: 'Regulators of GP_1, found by the targeted element\'s region instead of gene_program_id',
            items: [
              'perturbed_region = chr15:67254569-67254657',
              'files_fileset = IGVFFI7611VVSS'
            ]
          }
        ]
      }
    ], 'Examples by method', 'Perturb-seq examples from the HCASMC-hTERT gene-program dataset. Membership uses the definition file; regulation and correlation use their respective result files.'),

  gene_programs_gene_programs:
    'Retrieve program-program correlations in perturbation log2FC. Matches either endpoint; optional associated_gene_program_id restricts the pair. Pearson filters accept gt:, gte:, lt:, lte: and exclude missing coefficients. Pagination is 0-based; maximum page size is 100.<br><br>' + examples([
      {
        id: 'gene-programs-gene-programs-perturb-seq',
        label: 'Perturb-seq',
        examples: [
          {
            label: 'Correlations for GP_1',
            items: [
              'gene_program_id = IGVFFI9532OEFJ_GP_1',
              'files_fileset = IGVFFI9407YNQA'
            ]
          },
          {
            label: 'Correlation between GP_1 and GP_2',
            items: [
              'gene_program_id = IGVFFI9532OEFJ_GP_1',
              'associated_gene_program_id = IGVFFI9532OEFJ_GP_2',
              'files_fileset = IGVFFI9407YNQA',
              'pearson_correlation = lt:0'
            ]
          }
        ]
      }
    ], 'Examples by method', 'Perturb-seq examples from the HCASMC-hTERT gene-program dataset. Membership uses the definition file; regulation and correlation use their respective result files.'),

  genomic_elements: 'Retrieve genomic elements.<br> \
  Example: region = chr1:1157520-1158189, <br> \
  source_annotation = dELS: distal Enhancer-like signal, <br> \
  type = candidate cis regulatory element, <br> \
  files_fileset = IGVFFI5749WPVK, <br> \
  source = ENCODE. <br> \
  The limit parameter controls the page size and can not exceed 1000. <br> \
  Pagination is 0-based.',

  enhancer_gene_predictions:
    'Retrieve genomic elements and gene pairs by querying genomic elements.<br> \
    Set verbose = true to retrieve full info on the genes, genomic element and biosamples.<br> \
    method can be either ENCODE-rE2G or scE2G; if not provided, both methods are searched. <br> \
    The limit parameter controls the page size and can not exceed 500. <br> \
    Pagination is 0-based. <br> \
    ' + examples([
      {
        id: 'encode-re2g',
        label: 'ENCODE-rE2G',
        examples: [
          {
            label: 'query by gene identifier',
            items: [
              'gene_id = ENSG00000055950',
              'method = ENCODE-rE2G'
            ]
          }
        ]
      },
      {
        id: 'sce2g',
        label: 'scE2G',
        examples: [
          {
            label: 'query by gene identifier',
            items: [
              'gene_id = ENSG00000055950',
              'method = scE2G'
            ]
          }
        ]
      }
    ]),

  genes: 'Retrieve genes.<br> \
  Example: organism = Homo sapiens, <br> \
  name = SAMD1, <br> \
  region = chr1:212565300-212620800, <br> \
  synonym = CKLF, <br> \
  collection = ACMG73, <br> \
  study_set = MorPhiC, <br> \
  gene_id = ENSG00000187642 (Ensembl ids), <br> \
  gene_type = protein_coding, <br> \
  hgnc_id = HGNC:28208, <br> \
  entrez = ENTREZ:84808. <br> \
  The limit parameter controls the page size and can not exceed 500. <br> \
  Pagination is 0-based.',

  genes_structure: 'Retrieve genes structure.<br> \
  you can filter by one of the four categories: gene, transcript, protein or region. <br> \
  Example: organism = Homo sapiens, <br> \
  region = chr1:212565300-212620800, <br> \
  gene_id = ENSG00000187642 (Ensembl ids), <br> \
  gene_name = ATF3, <br> \
  transcript_id = ENST00000443707 (Ensembl ids), <br> \
  type = exon, <br> \
  protein_id = ENSP00000305769, <br> \
  protein_name = SMAD1. <br> \
  The limit parameter controls the page size and can not exceed 500. <br> \
  Pagination is 0-based.',

  transcripts: 'Retrieve transcripts. <br> \
  Example: region = chr20:9537369-9839076, <br> \
  transcript_type = protein_coding, <br> \
  transcript_id = ENST00000443707 (Ensembl ids), <br> \
  refseq_transcript_id = NM_177990.4, <br> \
  organism = Homo sapiens. <br> \
  The limit parameter controls the page size and can not exceed 500. <br> \
  Pagination is 0-based.',

  proteins: 'Retrieve proteins.<br> \
  Protein IDs support the following formats: ENSP00000384707.1 or ENSP00000384707 (Ensembl IDs) or P49711-2 (Uniprot ids)<br> \
  Example: protein_id = ENSP00000384707, <br> \
  name = CTCF, <br> \
  uniprot_name = CTCF_HUMAN, <br> \
  uniprot_full_name = Transcriptional repressor CTCF, <br> \
  dbxrefs = P49711, <br> \
  organism = Homo sapiens. <br> \
  The limit parameter controls the page size and can not exceed 50. <br> \
  Pagination is 0-based.',

  genes_transcripts: 'Retrieve transcripts from genes.<br> \
    Set verbose = true to retrieve full info on the transcripts.<br> \
    At least one of these fields is required: gene_id, hgnc_id, gene_name, synonym, region. <br> \
    Example: gene_name = ATF3, <br> \
    hgnc_id = HGNC:28208, <br> \
    synonym = CKLF, <br> \
    region = chr3:193593143-193697811, <br> \
    organism = Homo sapiens, <br> \
    gene_id = ENSG00000187642 (Ensembl ids). <br> \
    The limit parameter controls the page size and can not exceed 100. <br> \
    Pagination is 0-based.',

  transcripts_genes: 'Retrieve genes from transcripts.<br> \
    Set verbose = true to retrieve full info on the genes.<br> \
    At least one of these fields is required: transcript_id, region or transcript_type. <br> \
    Example: transcript_id = ENST00000440782, <br> \
    region = chr1:711800-740000, <br> \
    transcript_type = protein_coding,<br> \
    organism = Homo sapiens, <br> \
    transcript_id = ENST00000443707 (Ensembl ID). <br> \
    The limit parameter controls the page size and can not exceed 100. <br> \
    Pagination is 0-based.',

  genes_proteins: 'Retrieve proteins from genes.<br> \
  Set verbose = true to retrieve full info on the proteins. <br> \
  At least one of these fields is required: gene_id, hgnc_id, gene_name, synonym, region. <br> \
  Example: gene_name = ATF3, <br> \
  synonym = CKLF, <br> \
  region = chr3:193593143-193697811, <br> \
  gene_id = ENSG00000170558 (Ensembl ID), <br> \
  hgnc_id = HGNC:13723. <br> \
  The limit parameter controls the page size and can not exceed 100. <br> \
  Pagination is 0-based.',

  proteins_genes: 'Retrieve genes from proteins.<br> \
  Set verbose = true to retrieve full info on the genes.<br> \
  Protein IDs support the following formats: ENSP00000384707.1 or ENSP00000384707 (Ensembl IDs) or P49711-2 (Uniprot ids)<br> \
  Example: protein_id = ENSP00000384707, <br> \
  protein_name = CTCF, <br> \
  uniprot_name = CTCF_HUMAN, <br> \
  uniprot_full_name = Transcriptional repressor CTCF, <br> \
  dbxrefs = P49711, <br> \
  organism = Homo sapiens. <br> \
  The limit parameter controls the page size and can not exceed 100. <br> \
  Pagination is 0-based.',

  transcripts_proteins: 'Retrieve proteins from transcripts.<br> \
    Set verbose = true to retrieve full info on the proteins.<br> \
    At least one of these fields is required: transcript_id, region or transcript_type. <br> \
    Example: transcript_id = ENST00000264010, <br> \
    region = chr16:67562500-67640000, <br> \
    transcript_type = protein_coding, <br> \
    organism = Homo sapiens, <br> \
    transcript_id = ENST00000401394 (Ensembl ID). <br> \
    The limit parameter controls the page size and can not exceed 100. <br> \
    Pagination is 0-based.',

  variants_variants_summary: 'Retrieve a summary of genetic variants in linkage disequilibrium (LD).<br> \
    Example: variant_id = NC_000001.11:954257:G:C,<br> \
    hgvs = NC_000011.10:g.9090011A>G,<br> \
    spdi = NC_000011.10:9090010:A:G,<br> \
    ca_id = CA10655063<br> \
    The limit parameter controls the page size and can not exceed 100. <br> \
    Pagination is 0-based.',

  genes_variants_score_summary:
    'Observed min/max and counts for a score field across every IGVF CRISPR screen ' +
    'variant-to-gene edge for one gene - without paginating through the edges themselves. Always ' +
    'restricted to method = "CRISPR screen" and label = "variant effect on gene expression", so ' +
    'QTL records sharing the variants_genes collection (AFGR eQTL/spliceQTL, EBI eQTL Catalog) ' +
    'are excluded.<br> \
    Optional filters are \
    combined with and matched exactly. Perturbation filters the stored perturbation field.<br> \
    Results are grouped by every distinct combination of those fields, so measurements from \
    incompatible sources are never pooled. \
    Groups with no numeric scores are omitted, and total_edge_count only counts edges with a \
    numeric score.<br> \
    Default page size is 25, maximum 500; pagination is \
    0-based.<br><br>' + examples([
      {
        id: 'prime-editing',
        label: 'Prime editing',
        examples: [
          {
            label: 'Effect size distribution for a prime-edited gene',
            items: [
              'gene_id = ENSG00000108179',
              'score_field = effect_size',
              'perturbation = CRISPR prime editing'
            ]
          }
        ]
      },
      {
        id: 'base-editing',
        label: 'Base editing',
        examples: [
          {
            label: 'Effect size distribution for a base-edited gene',
            items: [
              'gene_id = ENSG00000177455',
              'score_field = effect_size',
              'perturbation = CRISPR base editing'
            ]
          }
        ]
      }
    ], 'Examples by perturbation', 'These examples are grouped by CRISPR perturbation type; use the <code>perturbation</code> filter to return data from a specific modality.'),

  variants_genes_summary: 'Retrieve a summary of associated genes from GTEx eQTLs & splice QTLs by internal variant ids.<br> \
    Example: <br> \
    variant_id = NC_000001.11:40242002:G:A,<br> \
    spdi = NC_000001.11:40242002:G:A,<br> \
    hgvs = NC_000001.11:g.40242003G>A,<br> \
    ca_id = CA16051554,<br> \
    files_fileset = IGVFFI9602ILPC.',

  proteins_transcripts: 'Retrieve transcripts from proteins.<br> \
    Set verbose = true to retrieve full info on the transcripts.<br> \
    Protein IDs support the following formats: ENSP00000384707.1 or ENSP00000384707 (Ensembl IDs) or P49711-2 (Uniprot ids)<br> \
    Example: protein_name = CTCF, <br> \
    uniprot_name = CTCF_HUMAN, <br> \
    uniprot_full_name = Transcriptional repressor CTCF, <br> \
    dbxrefs = P49711, <br> \
    protein_id = ENSP00000384707, <br> \
    organism = Homo sapiens. <br> \
    The limit parameter controls the page size and can not exceed 100. <br> \
    Pagination is 0-based.',

  genes_transcripts_genomic_elements: 'Retrieve gene overexpression effects on chromatin accessibility through the source gene–transcript relationship.<br> Source gene_id and transcript_id identify the overexpressed construct; genomic_element_id or accessible_region identifies the readout peaks. Filter by a source gene, transcript, peak, region, files_fileset, or method. Set verbose=true to expand gene, transcript, and genomic element nodes. Pagination is 0-based; maximum page size is 500.<br><br>' + examples([
    {
      id: 'overexpression-atac',
      label: 'ATAC-seq',
      examples: [
        {
          label: 'BATF3 transcript overexpression effects on accessibility',
          items: ['gene_id = ENSG00000123685', 'transcript_id = ENST00000243440', 'files_fileset = IGVFFI0911IUZS', 'significant = true']
        },
        {
          label: 'Differential accessibility in the second BATF3 analysis',
          items: ['files_fileset = IGVFFI2320OTYL', 'p_value_adj = lt:0.05', 'verbose = true']
        }
      ]
    }
  ]),

  genes_transcripts_genes: 'Retrieve MORF gene overexpression effects through the source gene–transcript relationship.<br> Source gene_id and transcript_id identify the overexpressed construct; readout_gene_id identifies the readout gene. Filter by a source gene, transcript, readout gene, morf_id, files_fileset, or method. Set verbose=true to expand gene and transcript nodes. Pagination is 0-based; maximum page size is 500.<br><br>' + examples([
    {
      id: 'morf-screen',
      label: 'MORF screen',
      examples: [
        {
          label: 'AATF transcript overexpression effect on TOX',
          items: [
            'gene_id = ENSG00000275700',
            'transcript_id = ENST00000619387',
            'readout_gene_id = ENSG00000198846',
            'files_fileset = IGVFFI6734IWRB'
          ]
        },
        {
          label: 'All MORF effects on TOX',
          items: [
            'readout_gene_id = ENSG00000198846',
            'method = MORF screen'
          ]
        }
      ]
    }
  ]),

  genes_genes:
    'Retrieve coexpressed gene pairs from CoXPresdb, genetic interactions from BioGRID, and IGVF regulator-regulator correlations across gene programs. Filter label and files_fileset to select a relationship and experiment. pearson_correlation accepts gt:, gte:, lt:, lte: and excludes missing coefficients. <br> \
    The following parameters can be used to set thresholds on z_score: gt (>), gte (>=), lt (<), lte (<=). z_score only exists on CoXPresdb edges; BioGRID edges do not have this field at all.<br> \
    At least one of these fields is required: gene_id, hgnc_id, gene_name, synonym, perturbed_region. Note there is no plain "region" filter here (unlike on genes/gene-programs) - perturbed_region is the only location filter, and it does not match by either gene\'s own location. It instead matches the CRISPR-targeted genomic element(s) behind a regulator-regulator correlation pair and only ever matches those rows; it must not span more than 10,000 bases.<br> \
    The limit parameter controls the page size and can not exceed 100. <br> \
    Pagination is 0-based. <br> <br> \
    ' + examples([
      {
        id: 'igvf-perturb-seq',
        label: 'Perturb-seq',
        examples: [
          {
            label: 'Single regulator pair in IL-1 beta-treated TeloHAEC cells',
            items: [
              'gene_id = ENSG00000000003',
              'associated_gene_id = ENSG00000000005',
              'label = regulator-regulator correlation',
              'files_fileset = IGVFFI6502THLB'
            ]
          },
          {
            label: 'Same pair, found by the targeted element\'s region instead of gene_id',
            items: [
              'perturbed_region = chrX:100636450-100636801',
              'files_fileset = IGVFFI6502THLB'
            ]
          }
        ]
      },
      {
        id: 'biogrid',
        label: 'BioGRID',
        examples: [
          {
            label: 'Single result',
            items: [
              'gene_id = ENSG00000112592',
              'associated_gene_id = ENSG00000163132',
              'source = BioGRID',
              'files_fileset = IGVFFI4317VDGK'
            ]
          },
          {
            label: 'Group results',
            items: [
              'gene_id = ENSG00000112592',
              'source = BioGRID'
            ]
          }
        ]
      },
      {
        id: 'coxpresdb',
        label: 'COXPRESdb',
        examples: [
          {
            label: 'Single result',
            items: [
              'gene_id = ENSG00000153048',
              'associated_gene_id = ENSG00000233369',
              'source = COXPRESdb'
            ]
          },
          {
            label: 'Group results',
            items: [
              'gene_id = ENSG00000153048',
              'source = COXPRESdb'
            ]
          }
        ]
      }
    ],
    'Examples by source',
    'These examples are grouped by source; use the <code>source</code> filter to return data from a specific source.'
    ) + examples([
      {
        id: 'perturb-seq-by-method',
        label: 'Perturb-seq',
        examples: [
          {
            label: 'Single regulator pair in IL-1 beta-treated TeloHAEC cells',
            items: [
              'gene_id = ENSG00000000003',
              'associated_gene_id = ENSG00000000005',
              'method = Perturb-seq',
              'files_fileset = IGVFFI6502THLB'
            ]
          }
        ]
      },
      {
        id: 'biogrid-by-method',
        label: 'BioGRID',
        examples: [
          {
            label: 'Single result',
            items: [
              'gene_id = ENSG00000112592',
              'associated_gene_id = ENSG00000163132',
              'method = phenotypic suppression (sensu BioGRID)',
              'files_fileset = IGVFFI4317VDGK'
            ]
          }
        ]
      },
      {
        id: 'coxpresdb-by-method',
        label: 'COXPRESdb',
        examples: [
          {
            label: 'Single result',
            items: [
              'gene_id = ENSG00000153048',
              'associated_gene_id = ENSG00000233369',
              'method = COXPRESdb'
            ]
          }
        ]
      }
    ]),

  variants: 'Retrieve genetic variants.<br> \
  Example: organism = Homo sapiens or Mus musculus.<br> \
  mouse_strain = CAST_EiJ (only for mouse variants). <br> \
  The examples below are specific to Homo sapiens: <br> \
  region = chr1:1157520-1158189 (maximum length: 10kb), <br> \
  GENCODE_category = coding or noncoding (only for human variants), <br> \
  rsid = rs58658771,  <br> \
  spdi = NC_000020.11:3658947:A:G, <br> \
  hgvs = NC_000020.11:g.3658948A>G, <br> \
  ca_id = CA739473472, <br> \
  variant_id = NC_000020.11:3658947:A:G. <br> \
  The limit parameter controls the page size and can not exceed 500. <br> \
  Pagination is 0-based.',

  variants_summary: 'Retrieve genetic variants summary.<br> \
   Example: variant_id = NC_000020.11:3658947:A:G, <br> \
   spdi = NC_000020.11:3658947:A:G, <br> \
   hgvs = NC_000020.11:g.3658948A>G. <br> \
   ca_id = CA739473472. <br> \
   The response includes an "annotations" field summarizing everything known about the variant across genes, drugs, proteins, diseases, phenotypes, biosamples and genomic elements: for each data type, a total edge count and a breakdown of counts by method and biological context (when available). <br> \
   Set igvf_only = true to restrict the "annotations" counts to records sourced from IGVF only.',

  variants_alleles: 'Retrieve GNOMAD alleles for variants in a given region.<br> \
   Example: region = chr1:1157520-1158520 (maximum length: 10kb).<br> \
   Region limit: 1kb pairs.',

  variants_by_freq: 'Retrieve genetic variants within a genomic region by frequencies.<br> \
  Source is required. <br> \
   Example: region = chr3:186741137-186742238 (maximum length: 10kb), <br> \
   source = bravo_af, <br> \
   GENCODE_category = coding (or noncoding), <br> \
   spdi = NC_000003.12:186741142:G:A, <br> \
   hgvs = NC_000003.12:g.186741143G>A, <br> \
   rsid = rs1720801112, <br> \
   ca_id = CA739473472, <br> \
   minimum_af: 0, <br> \
   maximum_af:0.8. <br> \
   Pagination is 0-based.',

  variants_variants: 'Retrieve genetic variants in linkage disequilibrium (LD).<br> \
   The following parameters can be used to set thresholds on r2 and d_prime: gt (>), gte (>=), lt (<), lte (<=).<br> \
    Set verbose = true to retrieve full info on the variants.<br>  \
    At least one of these fields is required: variant_id, spdi, hgvs, rsid, ca_id, or region.<br> \
    Example: variant_id = NC_000011.10:9083634:A:T,<br> \
    spdi = NC_000011.10:9083634:A:T, <br> \
    hgvs = NC_000011.10:g.9083635A>T, <br> \
    rsid = rs60960132, <br> \
    ca_id = CA217534780, <br> \
    region = chr17:7166090-7166095 (maximum length: 10kb), <br> \
    r2 = gte:0.8, <br> \
    d_prime = gt:0.9, <br> \
    ancestry = EUR. <br> \
    The limit parameter controls the page size and can not exceed 500. <br> \
    Pagination is 0-based.',

  variants_genes:
    'Retrieve variant-gene pairs including eQTLs & splice QTLs from AFGR and eQTL Catalogue, and CRISPR screens from IGVF, by variants.<br> \
    The following parameters can be used to set thresholds on -log10 p_value: gt (>), gte (>=), lt (<), lte (<=).<br> \
    posterior_inclusion_probability and log2FC also accept plain numbers (exact match) or the same gt/gte/lt/lte range syntax. significant only accepts true (omit the parameter to not filter on it).<br> \
    Set verbose = true to retrieve full info on the corresponding variants and genes.<br> \
    At least one of these properties must be defined: spdi, hgvs, rsid, ca_id, variant_id, region, method, or files_filesets. <br> \
    The limit parameter controls the page size and can not exceed 500. <br> \
    Pagination is 0-based. <br> <br> \
    ' + examples([
      {
        id: 'eqtl',
        label: 'eQTL',
        examples: [
          {
            label: 'Single result',
            items: [
              'spdi = NC_000001.11:40241653:TGAA:TGAAATTGAA',
              'effect_size = gte:0.3',
              'method = eQTL'
            ]
          },
          {
            label: 'Group results',
            items: [
              'region = chr1:40241650-40241759 (maximum length: 10kb)',
              'method = eQTL'
            ]
          }
        ]
      },
      {
        id: 'spliceqtl',
        label: 'spliceQTL',
        examples: [
          {
            label: 'Single result',
            items: [
              'spdi = NC_000001.11:898757:AAAAAA:AAAAAAA',
              'effect_size = gte:0.3',
              'method = spliceQTL'
            ]
          },
          {
            label: 'Group results',
            items: [
              'region = chr1:898750-898759 (maximum length: 10kb)',
              'method = spliceQTL'
            ]
          }
        ]
      },
      {
        id: 'variant-effects',
        label: 'Variant-EFFECTS',
        examples: [
          {
            label: 'Single result',
            items: [
              'spdi = NC_000010.11:79347741:AGGT:TCAG',
              'effect_size = lt:-0.6',
              'method = CRISPR screen'
            ]
          },
          {
            label: 'Group results',
            items: [
              'region = chr10:79347740-79347749 (maximum length: 10kb)',
              'method = CRISPR screen'
            ]
          }
        ]
      },
      {
        id: 'crispr-screen',
        label: 'CRISPR screen',
        examples: [
          {
            label: 'query by variant identifier',
            items: [
              'spdi = NC_000016.10:28930710:G:A',
              'method = CRISPR screen'
            ]
          },
          {
            label: 'query by region',
            items: [
              'region = chr16:28930700-28930800 (maximum length: 10kb)',
              'method = CRISPR screen'
            ]
          },
          {
            label: 'query by significance thresholds',
            items: [
              'region = chr16:28930700-28930800 (maximum length: 10kb)',
              'posterior_inclusion_probability = gte:0.1',
              'log2FC = lt:-0.5',
              'significant = true',
              'method = CRISPR screen'
            ]
          }
        ]
      }
    ]),

  genes_variants:
    'Retrieve variant-gene pairs including eQTLs & splice QTLs from AFGR and eQTL Catalogue, and CRISPR screens from IGVF, by Ensembl gene ids.<br> \
    The following parameters can be used to set thresholds on -log10 p_value: gt (>), gte (>=), lt (<), lte (<=).<br> \
    Set verbose = true to retrieve full info on the corresponding variants and genes.<br> \
    At least one of these properties must be defined: gene_id, hgnc_id, gene_name, region, synonym, method, or files_fileset. <br> \
    The limit parameter controls the page size and can not exceed 500. <br> \
    Pagination is 0-based. <br> <br> \
    ' + examples([
      {
        id: 'eqtl',
        label: 'eQTL',
        examples: [
          {
            label: 'Single result',
            items: [
              'gene_id = ENSG00000187642',
              'neg_log10_pvalue = gte:24.5',
              'method = eQTL'
            ]
          },
          {
            label: 'Group results',
            items: [
              'synonym = PERM1',
              'method = eQTL'
            ]
          }
        ]
      },
      {
        id: 'spliceqtl',
        label: 'spliceQTL',
        examples: [
          {
            label: 'Single result',
            items: [
              'gene_id = ENSG00000188976',
              'neg_log10_pvalue = gt:45',
              'effect_size = gt:0.5',
              'method = spliceQTL'

            ]
          },
          {
            label: 'Group results',
            items: [
              'synonym = NOC2L',
              'method = spliceQTL'
            ]
          }
        ]
      },
      {
        id: 'variant-effects',
        label: 'Variant-EFFECTS',
        examples: [
          {
            label: 'Single result',
            items: [
              'gene_id = ENSG00000108179',
              'neg_log10_pvalue = gt:13.1',
              'method = CRISPR screen'
            ]
          },
          {
            label: 'Group results',
            items: [
              'synonym = PPIF',
              'method = CRISPR screen'
            ]
          }
        ]
      },
      {
        id: 'crispr-screen',
        label: 'CRISPR screen',
        examples: [
          {
            label: 'query by gene identifier',
            items: [
              'gene_id = ENSG00000177455',
              'method = CRISPR screen'
            ]
          },
          {
            label: 'query by gene name',
            items: [
              'gene_name = CD19',
              'method = CRISPR screen'
            ]
          }
        ]
      }
    ]),

  variants_region_summary: 'Retrieve a summary count of all methods reporting variants in a given region.<br> \
    Example: region = chr1:1157520-1158520 (maximum length: 10kb).',

  coding_variants_variants: 'Retrieve variants associated with a coding variant.<br> \
    alt_amino_acid filters by the alternate amino acid at the given position (single-letter code, use * for stop codon). <br> \
    Example: coding_variant_name = SAMD7_ENST00000335556_p.Gly253Asp_c.758_759delinsAC, <br> \
    hgvsp = p.Gly253Asp, <br> \
    gene_name = SAMD7, <br> \
    protein_id = ENSP00000334668, <br> \
    uniprot_name = SAMD7_HUMAN, <br> \
    transcript_id = ENST00000335556, <br> \
    amino_acid_position = 253, <br> \
    alt_amino_acid = D, <br> \
    The limit parameter controls the page size and can not exceed 500. <br> \
    Pagination is 0-based.',

  variants_coding_variants: 'Retrieve coding variants from dbSNFP associated with a variant.<br> \
    Example: variant_id = NC_000001.11:65564:A:T, <br> \
    spdi = NC_000001.11:65564:A:T, <br> \
    hgvs = NC_000001.11:g.65565A>T, <br> \
    ca_id = CA337806511, <br> \
    The limit parameter controls the page size and can not exceed 500.',

  coding_variants_phenotypes_count: 'Retrieve counts of coding variants associated with phenotypes.<br> \
    Example: gene_id = ENSG00000165841, <br> \
    files_fileset = IGVFFI6893ZOAA.',

  variants_phenotypes_summary_deprecated: 'DEPRECATED. Please use coding-variants/phenotypes/summary.<br> \
    Retrieve scores of variants associated with phenotypes. Via coding variants edges.<br> \
    Either variant_id or coding_variant_name are required. <br> \
    Example: variant_id = NC_000018.10:31546002:CA:GT, <br> \
    coding_variant_name = DSG2_ENST00000261590_p.Gln873Val_c.2617_2618delinsGT, <br> \
    files_fileset = IGVFFI6893ZOAA.',

  variants_phenotypes_summary: 'Retrieve scores of variants or coding_variants associated with phenotypes. Via coding variants edges.<br> \
    Either variant_id or coding_variant_name are required. <br> \
    Example: variant_id = NC_000018.10:31546002:CA:GT, <br> \
    coding_variant_name = DSG2_ENST00000261590_p.Gln873Val_c.2617_2618delinsGT, <br> \
    files_fileset = IGVFFI6893ZOAA.',

  motifs:
    'Retrieve transcription factor binding motifs from HOCOMOCO and SEMpl.<br> \
    method can be either HOCOMOCO or SEMpl; if not provided, both methods are searched. <br> \
    The limit parameter controls the page size and can not exceed 500. <br> \
    Pagination is 0-based. <br> \
    ' + examples([
      {
        id: 'hocomoco',
        label: 'HOCOMOCO',
        examples: [
          {
            label: 'query by tf_name',
            items: [
              'tf_name = STAT3_HUMAN',
              'source = HOCOMOCOv11',
              'method = HOCOMOCO'
            ]
          },
          {
            label: 'query by files_fileset',
            note: FILES_FILESET_METHOD_NOTE,
            items: [
              'files_fileset = IGVFFI1626MMBD',
              'method = HOCOMOCO'
            ]
          }
        ]
      },
      {
        id: 'sempl',
        label: 'SEMpl',
        examples: [
          {
            label: 'query by tf_name',
            items: [
              'tf_name = AHR',
              'method = SEMpl'
            ]
          },
          {
            label: 'query by files_fileset',
            note: FILES_FILESET_METHOD_NOTE,
            items: [
              'files_fileset = IGVFFI5279OTVZ',
              'method = SEMpl'
            ]
          }
        ]
      }
    ]),

  motifs_proteins:
    'Retrieve proteins and complexes for motifs.<br> \
    Set verbose = true to retrieve full info on the proteins and complexes.<br> \
    method can be either HOCOMOCO or SEMpl; if not provided, both methods are searched. <br> \
    The limit parameter controls the page size and can not exceed 1000. <br> \
    Pagination is 0-based. <br> \
    ' + examples([
      {
        id: 'hocomoco',
        label: 'HOCOMOCO',
        examples: [
          {
            label: 'query by tf_name',
            items: [
              'tf_name = ATF1_HUMAN',
              'source = HOCOMOCOv11',
              'method = HOCOMOCO'
            ]
          },
          {
            label: 'query by files_fileset',
            note: FILES_FILESET_METHOD_NOTE,
            items: [
              'files_fileset = IGVFFI1626MMBD',
              'method = HOCOMOCO'
            ]
          }
        ]
      },
      {
        id: 'sempl',
        label: 'SEMpl',
        examples: [
          {
            label: 'query by tf_name',
            items: [
              'tf_name = AHR',
              'method = SEMpl'
            ]
          },
          {
            label: 'query by files_fileset',
            note: FILES_FILESET_METHOD_NOTE,
            items: [
              'files_fileset = IGVFFI5279OTVZ',
              'method = SEMpl'
            ]
          }
        ]
      }
    ]),

  proteins_motifs:
    'Retrieve motifs for proteins.<br> \
    Set verbose = true to retrieve full info on the motifs.<br> \
    Protein IDs support the following formats: ENSP00000384707.1 or ENSP00000384707 (Ensembl IDs) or P49711-2 (Uniprot ids)<br> \
    method can be either HOCOMOCO or SEMpl; if not provided, both methods are searched. <br> \
    The limit parameter controls the page size and can not exceed 1000. <br> \
    Pagination is 0-based. <br> \
    ' + examples([
      {
        id: 'hocomoco',
        label: 'HOCOMOCO',
        examples: [
          {
            label: 'query by protein identifier',
            items: [
              'protein_id = ENSP00000384707',
              'method = HOCOMOCO'
            ]
          },
          {
            label: 'query by files_fileset',
            note: FILES_FILESET_METHOD_NOTE,
            items: [
              'files_fileset = IGVFFI1626MMBD',
              'method = HOCOMOCO'
            ]
          }
        ]
      },
      {
        id: 'sempl',
        label: 'SEMpl',
        examples: [
          {
            label: 'query by protein identifier',
            items: [
              'protein_id = ENSP00000384707',
              'method = SEMpl'
            ]
          },
          {
            label: 'query by files_fileset',
            note: FILES_FILESET_METHOD_NOTE,
            items: [
              'files_fileset = IGVFFI5279OTVZ',
              'method = SEMpl'
            ]
          }
        ]
      }
    ]),

  phenotypes_variants:
    'Retrieve variant-trait pairs from GWAS, SGE, cV2F, and CRISPR screens by phenotypes.<br> \
    The following parameters can be used to set thresholds on -log10 p_value: gt (>), gte (>=), lt (<), lte (<=). neg_log10_pvalue is only populated for GWAS records; it does not filter out SGE, cV2F, or CRISPR screen edges, which have no p-value field.<br> \
    Set verbose = true to retrieve full info on the studies.<br> \
    At least one of these fields is required: phenotype_id, phenotype_name, method, or files_fileset. <br> \
    The limit parameter controls the page size and can not exceed 100. <br> \
    Pagination is 0-based. <br> <br> \
    ' + examples([
      {
        id: 'gwas',
        label: 'GWAS',
        examples: [
          {
            label: 'Single result',
            items: [
              'phenotype_id = EFO_0010325',
              'method = GWAS'
            ]
          },
          {
            label: 'Group results',
            items: [
              'neg_log10_pvalue = gte:5',
              'method = GWAS'
            ]
          }
        ]
      },
      {
        id: 'sge',
        label: 'SGE',
        examples: [
          {
            label: 'Query by phenotype identifier',
            items: [
              'phenotype_id = NCIT_C16407',
              'method = SGE'
            ]
          },
          {
            label: 'Query by files_fileset',
            note: FILES_FILESET_METHOD_NOTE,
            items: [
              'files_fileset = IGVFFI3125FMNW',
              'method = SGE'
            ]
          }
        ]
      },
      {
        id: 'cv2f',
        label: 'cV2F',
        examples: [
          {
            label: 'query by phenotype identifier',
            items: [
              'phenotype_id = GO_0003674',
              'method = cV2F'
            ]
          },
          {
            label: 'query by files_fileset',
            note: FILES_FILESET_METHOD_NOTE,
            items: [
              'files_fileset = IGVFFI3063JRLI',
              'method = cV2F'
            ]
          }
        ]
      },
      {
        id: 'crispr-screen',
        label: 'CRISPR screen',
        examples: [
          {
            label: 'Query by phenotype identifier',
            items: [
              'phenotype_id = NTR_0001118',
              'method = CRISPR screen'
            ]
          },
          {
            label: 'Query by files_fileset',
            note: FILES_FILESET_METHOD_NOTE,
            items: [
              'files_fileset = IGVFFI2014OOZP',
              'method = CRISPR screen'
            ]
          }
        ]
      }
    ]),

  variants_phenotypes:
    'Retrieve variant-trait pairs from GWAS, SGE, cV2F, and CRISPR screens by variants.<br> \
    Filters on phenotype ontology id can be used together.<br> \
    The following parameters can be used to set thresholds on -log10 p_value: gt (>), gte (>=), lt (<), lte (<=). neg_log10_pvalue is only populated for GWAS records; it does not filter out SGE, cV2F, or CRISPR screen edges, which have no p-value field.<br> \
    Set verbose = true to retrieve full info on the studies.<br> \
    At least one of these fields is required: variant_id, spdi, hgvs, rsid, ca_id, region, method, or files_fileset. <br> \
    The limit parameter controls the page size and can not exceed 100. <br> \
    Pagination is 0-based. <br> <br> \
    ' + examples([
      {
        id: 'gwas',
        label: 'GWAS',
        examples: [
          {
            label: 'query by variant identifier',
            items: [
              'spdi = NC_000001.11:5277210:G:A',
              'neg_log10_pvalue = gte:5',
              'method = GWAS'
            ]
          },
          {
            label: 'query by region',
            items: [
              'region = chr1:5270008-5277214',
              'method = GWAS'
            ]
          }
        ]
      },
      {
        id: 'sge',
        label: 'SGE',
        examples: [
          {
            label: 'query by variant identifier',
            items: [
              'spdi = NC_000007.14:152660654:T:A',
              'method = SGE'
            ]
          },
          {
            label: 'query by region',
            items: [
              'region = chr7:152655654-152664654',
              'method = SGE'
            ]
          }
        ]
      },
      {
        id: 'cv2f',
        label: 'cV2F',
        examples: [
          {
            label: 'query by variant identifier',
            items: [
              'spdi = NC_000001.11:91420:T:C',
              'method = cV2F'
            ]
          },
          {
            label: 'query by region',
            items: [
              'region = chr1:91418-91424',
              'method = cV2F'
            ]
          }
        ]
      },
      {
        id: 'crispr-screen',
        label: 'CRISPR screen',
        examples: [
          {
            label: 'query by variant identifier',
            items: [
              'spdi = NC_000019.10:11105332:TGC:CGG',
              'method = CRISPR screen'
            ]
          },
          {
            label: 'query by region',
            items: [
              'region = chr19:11105000-11106000',
              'method = CRISPR screen'
            ]
          },
          {
            label: 'query by files_fileset',
            note: FILES_FILESET_METHOD_NOTE,
            items: [
              'files_fileset = IGVFFI2014OOZP',
              'method = CRISPR screen'
            ]
          }
        ]
      }
    ]),

  diseases_genes: 'Retrieve disease-gene pairs from Orphanet and GenCC by diseases.<br> \
    Set verbose = true to retrieve full info on the genes and diseases. <br> \
    Example: disease_name = fibrosis, <br> \
    disease_id = Orphanet_586, <br> \
    source = Orphanet. <br> \
    Either disease_name or disease_id are required. <br> \
    The limit parameter controls the page size and can not exceed 100. <br> \
    Pagination is 0-based.',

  genes_diseases: 'Retrieve disease-gene pairs from Orphanet, GenCC and ClinGen by genes.<br> \
    Set verbose = true to retrieve full info on the disease terms, and the variants associated with the disease from ClinGen. <br> \
    At least one of these fields is required: gene_id, hgnc_id, gene_name, synonym. <br> \
    Example: gene_id = ENSG00000171759, <br> \
    gene_name = PAH, <br> \
    synonym = PKU1, <br> \
    source = ClinGen, <br> \
    hgnc_id = HGNC:8582. <br> \
    The limit parameter controls the page size and can not exceed 25. <br> \
    Pagination is 0-based.',

  ontology_terms: 'Retrieve ontology terms.<br> \
  Example: term_id = Orphanet_101435, <br> \
  name = Rare genetic eye disease, <br> \
  synonyms = WTC11, <br> \
  source = EFO, <br> \
  subontology = molecular_function, <br> \
  files_fileset = IGVFFI7407XTPX. <br> \
  The limit parameter controls the page size and can not exceed 1000. <br> \
  Pagination is 0-based.',

  ontology_terms_children: 'Retrieve all child nodes of an ontology term.<br> \
  Example: ontology_term_id = CHEBI_20857. <br> \
  The limit parameter controls the page size and can not exceed 500. <br> \
  Pagination is 0-based.',

  ontology_terms_parents: 'Retrieve all parent nodes of an ontology term.<br> \
  Example: ontology_term_id = CHEBI_100001. <br> \
  The limit parameter controls the page size and can not exceed 500. <br> \
  Pagination is 0-based.',

  ontology_terms_transitive_closure: 'Retrieve all paths between two ontology terms (i.e. transitive closure).<br> \
  Example: ontology_term_id_start = UBERON_0003663, <br> \
  ontology_term_id_end = UBERON_0014892',

  variants_proteins:
    'Retrieve allele-specific transcription factor binding events from ADASTRA in cell type-specific context, <br> \
    allele-specific transcription factor binding events from GVATdb, pQTL from UKB by querying variants, and predicted allele specific binding from SEMpl.<br> \
    Set verbose = true to retrieve full info on the variant-transcription factor pairs, and ontology terms of the cell types.<br> \
    At least one of these fields is required: variant_id, spdi, hgvs, rsid, ca_id, region, method, or files_fileset. <br> \
    The limit parameter controls the page size and can not exceed 100. <br> \
    Pagination is 0-based. <br> <br> \
    ' + examples([
      {
        id: 'adastra',
        label: 'ADASTRA',
        examples: [
          {
            label: 'query by variant identifier',
            items: [
              'variant_id = NC_000005.10:59317579:G:T',
              'method = ADASTRA'
            ]
          },
          {
            label: 'query by region',
            items: [
              'region = chr5:150575301-150575304',
              'method = ADASTRA'
            ]
          }
        ]
      },
      {
        id: 'gvatdb',
        label: 'GVATdb',
        examples: [
          {
            label: 'query by variant identifier',
            items: [
              'variant_id = NC_000010.11:112626979:C:T',
              'method = GVATdb'
            ]
          },
          {
            label: 'query by region',
            items: [
              'region = chr10:112626978-112626982',
              'method = GVATdb'
            ]
          }
        ]
      },
      {
        id: 'semvar',
        label: 'SEMVAR',
        examples: [
          {
            label: 'query by variant identifier',
            items: [
              'spdi = NC_000001.11:100091094:A:C',
              'method = SEMVAR'
            ]
          },
          {
            label: 'query by region',
            items: [
              'region = chr1:100091093-100091097',
              'method = SEMVAR'
            ]
          }
        ]
      },
      {
        id: 'pqtl',
        label: 'pQTL',
        examples: [
          {
            label: 'query by variant identifier',
            items: [
              'spdi = NC_000002.12:27508072:T:C',
              'method = pQTL'
            ]
          },
          {
            label: 'query by region',
            items: [
              'region = chr2:27508070-27508074',
              'method = pQTL'
            ]
          }
        ]
      }
    ]),

  proteins_variants:
    'Retrieve allele-specific transcription factor binding events from ADASTRA in cell type-specific context, <br> \
    allele-specific transcription factor binding events from GVATdb, pQTL from UKB by querying proteins, and predicted allele specific binding from SEMpl.<br> \
    Protein IDs support the following formats: ENSP00000384707.1 or ENSP00000384707 (Ensembl IDs) or P49711-2 (Uniprot ids).<br> \
    Set verbose = true to retrieve full info on the variant-transcription factor pairs, and the ontology terms of the cell types.<br> \
    At least one of these fields is required: protein_id, protein_name, uniprot_name, uniprot_full_name, dbxrefs, method, or files_fileset. <br> \
    The limit parameter controls the page size and can not exceed 100. <br> \
    Pagination is 0-based. <br> <br> \
    ' + examples([
      {
        id: 'adastra',
        label: 'ADASTRA',
        examples: [
          {
            label: 'query by protein identifier',
            items: [
              'protein_id = ENSP00000281043',
              'method = ADASTRA'
            ]
          }
        ]
      },
      {
        id: 'gvatdb',
        label: 'GVATdb',
        examples: [
          {
            label: 'query by protein identifier',
            items: [
              'protein_id = ENSP00000315417',
              'method = GVATdb'
            ]
          }
        ]
      },
      {
        id: 'semvar',
        label: 'SEMVAR',
        examples: [
          {
            label: 'query by protein identifier',
            items: [
              'protein_id = ENSP00000351458',
              'method = SEMVAR'
            ]
          },
          {
            label: 'query by files_fileset',
            note: FILES_FILESET_METHOD_NOTE,
            items: [
              'files_fileset = IGVFFI0005WRQP',
              'method = SEMVAR'
            ]
          }
        ]
      },
      {
        id: 'pqtl',
        label: 'pQTL',
        examples: [
          {
            label: 'query by protein identifier',
            items: [
              'protein_id = ENSP00000263100',
              'method = pQTL'
            ]
          }
        ]
      }
    ]),

  autocomplete: 'Autocomplete names for genes and proteins based on prefix search.<br> \
  Example: term = TP53, <br> \
  Pagination is 0-based.',

  collection_endpoints: 'Look up which API endpoint(s) serve a given ArangoDB node/edge collection name ' +
    '(for example the names listed in a files_fileset\'s <code>collections</code> property, such as ' +
    '<code>genomic_elements_genes</code>). Useful for scripts/notebooks that need to turn a raw collection ' +
    'name into a matching API call instead of connecting to the database directly.<br><br>' +
    'With no parameters, returns the entire mapping (every known node and edge collection). Filter by ' +
    '<code>collection</code> (exact collection name) and/or <code>type</code> (<code>node</code> or ' +
    '<code>edge</code>). A collection with an empty <code>endpoints</code> array currently has no dedicated ' +
    'API endpoint.',

  complex: 'Retrieve complexes.<br> \
  Example: complex_id = CPX-11, <br> \
  name = SMAD2, <br> \
  description = phosphorylation. <br> \
  Pagination is 0-based.',

  complexes_proteins: 'Retrieve protein participants for complexes. Each record includes complex and protein.<br> \
  Set verbose = true to retrieve full info on the complex and protein.<br> \
  Example: complex_id = CPX-9, <br> \
  complex_name = SMAD2, <br> \
  description = phosphorylation.<br> \
  The limit parameter controls the page size and can not exceed 50. <br> \
  Pagination is 0-based.',

  proteins_complexes: 'Retrieve complexes by querying from protein participants. Each record includes protein and complex.<br> \
  Set verbose = true to retrieve full info on the complexes.<br> \
  Protein IDs support the following formats: ENSP00000411322.1 or ENSP00000411322 (Ensembl IDs) or P67870 (Uniprot ids)<br> \
  Example: protein_id = ENSP00000411322.1, <br> \
  protein_name = CSNK2B, <br> \
  uniprot_name = CSK2B_HUMAN, <br> \
  uniprot_full_name = Casein kinase II subunit beta, <br> \
  dbxrefs = P67870. <br> \
  Pagination is 0-based.',

  drugs: 'Retrieve drugs (chemicals). <br> \
  Example: drug_id = PA448497 (chemical ids from pharmGKB), <br> \
  name = aspirin.<br> \
  The limit parameter controls the page size and can not exceed 1000. <br> \
  Pagination is 0-based.',

  drugs_variants: 'Retrieve variants associated with the query drugs from pharmGKB.<br> \
  Set verbose = true to retrieve full info on the variants. <br> \
  Either drug_id or drug_name is required. <br> \
  Example: drug_id = PA448497, <br> \
  drug_name = aspirin, <br> \
  pmid = 20824505, <br> \
  phenotype_categories = Toxicity. <br> \
  The limit parameter controls the page size and can not exceed 100. <br> \
  Pagination is 0-based.',

  variants_drugs: 'Retrieve drugs associated with the query variants from pharmGKB.<br> \
  Set verbose = true to retrieve full info on the drugs.<br> \
  At least one of these fields is required: variant_id, spdi, hgvs, rsid, ca_id, or region. <br> \
  Example: variant_id = NC_000001.11:230714139:T:G, <br> \
  spdi = NC_000001.11:230714139:T:G, <br> \
  hgvs = NC_000001.11:g.230714140T>G, <br> \
  rsid = rs5050 (at least one of the variant fields needs to be specified), <br> \
  ca_id = CA10610220, <br> \
  region = chr3:186741137-186742238 (maximum length: 10kb), <br> \
  the following filters on variants-drugs association can be combined for query: <br> \
  pmid = 20824505, <br> \
  phenotype_categories = Toxicity. <br> \
  The limit parameter controls the page size and can not exceed 100. <br> \
  Pagination is 0-based.',

  studies: 'Retrieve studies from GWAS. <br> \
  Example: study_id = GCST007798, <br> \
  pmid = 30929738, <br> \
  files_fileset = IGVFFI1309WDQG. <br> \
  Pagination is 0-based.',

  variants_genomic_elements: 'Retrieve element gene predictions associated with a given variant.<br> \
  At least one of these fields is required: variant_id, spdi, hgvs, rsid, ca_id, or files_filesets. <br> \
  Example: variant_id = NC_000001.11:976214:A:G, <br> \
  hgvs = NC_000001.11:g.976215A>G,<br> \
  spdi = NC_000001.11:976214:A:G, <br> \
  rsid = rs7417106, <br> \
  ca_id = CA507079, <br> \
  files_filesets = ENCFF103XRK. <br> \
  The limit parameter controls the page size and can not exceed 300. <br> \
  Pagination is 0-based.',

  variants_genomic_elements_edge: 'Retrieve genomic elements associated with a given variant.<br> \
  Example: variant_id = NC_000001.11:976214:A:G, <br> \
  hgvs = NC_000001.11:g.976215A>G,<br> \
  spdi = NC_000001.11:976214:A:G, <br> \
  rsid = rs7417106, <br> \
  ca_id = CA507079, <br> \
  region = chr1:766254-766554, <br> \
  biosample_term = EFO_0002067, <br> \
  biological_context = K562, <br> \
  method = caQTL, <br> \
  files_fileset = ENCFF103XRK, <br> \
  The limit parameter controls the page size and can not exceed 300. <br> \
  Pagination is 0-based.',

  genomic_elements_variants_edge: 'Retrieve variants associated with genomic elements.<br> \
  Example: region = chr1:976210-976314, <br> \
  region_type = accessible dna elements, <br> \
  biosample_term = EFO_0002067, <br> \
  biological_context = K562, <br> \
  method = caQTL. <br> \
  The limit parameter controls the page size and can not exceed 300. <br> \
  Pagination is 0-based.',

  variants_genomic_elements_count: 'Retrieve counts of element gene predictions and cell types associated with a given variant.<br> \
  At least one of these fields is required: variant_id, spdi, hgvs, rsid, ca_id, or files_filesets. <br> \
  Example: variant_id = NC_000001.11:1628997:GGG:GG,<br> \
  hgvs = NC_000001.11:g.1629000del,<br> \
  spdi = NC_000001.11:1628997:GGG:GG,<br> \
  ca_id = CA1522823495,<br> \
  files_fileset = ENCFF705MLV.',

  variants_genomic_elements_genes:
    'Retrieve genes whose expression is modulated by perturbing genomic elements that overlap a variant.<br> \
    The query starts from a variant, finds overlapping Perturb-seq genomic elements, then returns element-gene associations.<br> \
    By default (nearby_genes = true), only nearby genes on the same chromosome as the variant are returned, and the overlapping genomic element must be within 2 Mb of the gene TSS; distance_to_tss is included in the response.<br> \
    Set nearby_genes = false to return all genes linked to the overlapping elements regardless of chromosome or distance.<br> \
    At least one variant identifier is required: variant_id, spdi, hgvs, or ca_id.<br> \
    Example: variant_id = NC_000001.11:109426297:G:C,<br> \
    spdi = NC_000001.11:109426297:G:C,<br> \
    nearby_genes = true,<br> \
    files_fileset = IGVFFI0206LUDV,<br> \
    biological_context = HCASMC-hTERT,<br> \
    biosample_term = EFO_0022614.<br> \
    The limit parameter controls the page size and can not exceed 100.<br> \
    Pagination is 0-based.',

  proteins_proteins: 'Retrieve protein-protein interactions.<br> \
  Set verbose = true to retrieve full info on the proteins. <br> \
  Protein IDs support the following formats: ENSP00000384707.1 or ENSP00000384707 (Ensembl IDs) or P49711-2 (Uniprot ids)<br> \
  Example: protein_id = ENSP00000384707.1, <br> \
  protein_name = CTCF, <br> \
  uniprot_name = CTCF_HUMAN, <br> \
  uniprot_full_name = Transcriptional repressor CTCF, <br> \
  dbxrefs = P49711, <br> \
  detection_method = affinity chromatography technology, <br> \
  interaction_type = physical association, <br> \
  pmid = 28514442, <br> \
  associated_protein_id = ENSP00000428899, <br> \
  associated_protein_name = TNPO1, <br> \
  associated_uniprot_name = TNPO1_HUMAN, <br> \
  associated_uniprot_full_name = Transportin-1, <br> \
  associated_dbxrefs = DIP-29335N, <br> \
  label = affinity chromatography technology, <br> \
  method = physical association, <br> \
  source = BioGRID, <br> \
  files_fileset = IGVFFI4317VDGK, <br> \
  organism = Homo sapiens. <br> \
  The limit parameter controls the page size and can not exceed 250. <br> \
  Pagination is 0-based.',

  genes_proteins_variants: 'Retrieve variants associated with genes or proteins that match a query. <br> \
  Example: query = ATF1.<br> \
  The limit parameter controls the page size and can not exceed 100. <br> \
  Pagination is 0-based.',

  variants_genes_proteins: 'Retrieve genes and proteins associated with a variant matched by ID. <br> \
  Example: variant_id = NC_000001.11:630556:T:C<br> \
  The limit parameter controls the page size and can not exceed 100. <br> \
  Pagination is 0-based.',

  genes_proteins_genes_proteins: 'Retrieve genes or proteins associated with either genes or proteins that match a query. <br> \
  Example: query = ATF1.<br> \
  The limit parameter controls the page size of related items and can not exceed 100. <br> \
  Pagination is 0-based.',

  genomic_elements_biosamples:
    'Retrieve MPRA experiments by querying positions of genomic elements. Set organism = Mus musculus for mouse MPRA sequences (GRCm39); the default is Homo sapiens (GRCh38). <br> \
    Set verbose = true to retrieve full info on the cell ontology terms. <br> \
    The limit parameter controls the page size and can not exceed 50. <br> \
    Pagination is 0-based. <br> <br> \
    ' + examples([
      {
        id: 'mpra',
        label: 'MPRA',
        examples: [
          {
            label: 'human IGVF MPRA by region (cardiac muscle cells)',
            items: [
              'organism = Homo sapiens',
              'region = chr1:1000216-1000485',
              'files_fileset = IGVFFI0625ESRH',
              'method = MPRA',
              'source = IGVF',
              'verbose = true'
            ]
          },
          {
            label: 'mouse IGVF MPRA by region (PYS-2 cells)',
            items: [
              'organism = Mus musculus',
              'region = chr11:55319627-55319927',
              'files_fileset = IGVFFI0975AQKF',
              'method = MPRA',
              'source = IGVF',
              'verbose = true'
            ]
          }
        ]
      }
    ]),

  biosamples_genomic_elements: 'Retrieve MPRA experiments by querying cell ontology terms. Set organism = Mus musculus for mouse MPRA sequences (GRCm39); the default is Homo sapiens (GRCh38). <br> \
  Set verbose = true to retrieve full info on the tested genomic elements. <br> \
  Human MPRA example: organism = Homo sapiens, <br> \
  biosample_name = hepg2, <br> \
  method = MPRA, <br> \
  source = IGVF, <br> \
  files_fileset = ENCFF475FKV. <br> \
  Mouse MPRA example: organism = Mus musculus, <br> \
  files_fileset = IGVFFI0975AQKF (mouse PYS-2 biosample), <br> \
  method = MPRA, verbose = true. <br> \
  The limit parameter controls the page size and can not exceed 50. <br> \
  Pagination is 0-based.',

  cell_gene_genomic_elements: 'Retrieve predicted associated genes and cell types for a given variant. <br> \
  Example: variant_id = NC_000012.12:69248967:C:T,<br> \
  spdi = NC_000012.12:69248967:C:T, <br> \
  hgvs = NC_000012.12:g.69248968C>T,<br> \
  rsid = rs544450198,<br> \
  ca_id = CA10655063,<br> \
  region = chr1:1157520-1158189 (maximum length: 10kb).',

  annotations_go_terms: 'Retrieve GO terms from either proteins or transcripts. <br> \
  Example: query = ENSP00000384707, <br> \
  name = involved in<br> \
  The limit parameter controls the page size and can not exceed 100. <br> \
  Pagination is 0-based.',

  go_terms_annotations: 'Retrieve annotations associated with a GO term. <br> \
  Example: go_term_id = GO_1990590, <br> \
  name = has component<br> \
  The limit parameter controls the page size and can not exceed 100. <br> \
  Pagination is 0-based.',

  coding_variants: 'Retrieve coding variants annotations. <br> \
  At least one of these fields is required: id, name, hgvsp, protein_id, uniprot_name, gene_name, transcript_id. <br> \
  alt_amino_acid filters by the alternate amino acid at the given position (single-letter code, use * for stop codon). <br> \
  Example: name = SAMD7_ENST00000335556_p.Gly253Asp_c.758_759delinsAC <br> \
  id = SAMD7_ENST00000335556_p.Gly253Asp_c.758_759delinsAC, <br> \
  hgvsp = p.Gly253Asp, <br> \
  gene_name = SAMD7, <br> \
  protein_id = ENSP00000334668, <br> \
  uniprot_name = SAMD7_HUMAN, <br> \
  amino_acid_position = 253 (range values are also available, e.g: range:0-2), <br> \
  alt_amino_acid = D, <br> \
  transcript_id = ENST00000335556.<br> \
  The limit parameter controls the page size and can not exceed 25. <br> \
  Pagination is 0-based.',

  nearest_genes: 'Retrieve a list of human genes if region is in a coding variant. Otherwise, it returns the single nearest human gene. <br> \
  Example: region = chr1:1157520-1158189 (maximum length: 10kb).',

  nearest_genes_deprecated: 'DEPRECATED. Please use /nearest-genes. <br> \
  Retrieve a list of human genes if region is in a coding variant. Otherwise, it returns the single nearest human gene. <br> \
  Example: region = chr1:1157520-1158189 (maximum length: 10kb).',

  variants_diseases: 'Retrieve diseases and genes associated with the query variant from ClinGen. <br> \
  At least one of these fields is required: variant_id, spdi, hgvs, rsid, ca_id, or region. <br> \
  Example: variant_id = NC_000012.12:102917129:T:C <br> \
  spdi = NC_000012.12:102917129:T:C, <br> \
  hgvs = NC_000012.12:g.102917130T>C, <br> \
  rsid = rs62514891, <br> \
  ca_id = CA114360, <br> \
  chr = chr12, <br> \
  region = chr12:102866500-102866700 (maximum length: 10kb), <br> \
  assertion = Pathogenic, <br> \
  pmid = 2574002. <br> \
  The limit parameter controls the page size and can not exceed 100. <br> \
  Pagination is 0-based.',

  diseases_variants: 'Retrieve variants and genes associated with the query disease from ClinGen. <br> \
  Either disease_id or disease_name is required. <br> \
  Example: disease_id = MONDO_0009861, <br> \
  disease_name = phenylketonuria, <br> \
  assertion = Pathogenic, <br> \
  pmid = 2574002. <br> \
  The limit parameter controls the page size and can not exceed 100. <br> \
  Pagination is 0-based.',

  pathways: 'Retrieve pathways from Reactome.<br> \
  Example: id = R-HSA-164843, <br> \
  name = 2-LTR circle formation, <br> \
  is_in_disease = true. <br> \
  name_aliases = 2-LTR circle formation, <br> \
  is_top_level_pathway = true. <br> \
  disease_ontology_terms = DOID_526, <br> \
  biological_process = GO_0006015. <br> \
  The limit parameter controls the page size and can not exceed 500. <br> \
  Pagination is 0-based.',

  genes_pathways: 'Retrieve pathways from genes.<br> \
  Set verbose = true to retrieve full info on the pathways and genes. <br> \
  At least one of these fields is required: gene_id, hgnc_id, gene_name, synonym, region. <br> \
  Example: gene_id = ENSG00000183840, <br> \
  hgnc_id = HGNC:4496, <br> \
  gene_name = GPR39, <br> \
  synonym = ZnR, <br> \
  region = chr16:30114104-30123506. <br> \
  The limit parameter controls the page size and can not exceed 500. <br> \
  Pagination is 0-based.',

  pathways_genes: 'Retrieve genes from pathways.<br> \
  Set verbose = true to retrieve full info on the genes. <br> \
  At least one of these fields is required: pathway_id, pathway_name, or name_aliases <br> \
  Example: pathway_id = R-HSA-164843, <br> \
  pathway_name = 2-LTR circle formation, <br> \
  name_aliases = 2-LTR circle formation, <br> \
  disease_ontology_terms = DOID_526, <br> \
  biological_process = GO_0006015. <br> \
  The limit parameter controls the page size and can not exceed 500. <br> \
  Pagination is 0-based.',

  pathways_pathways: 'Retrieve related pathway pairs from Reactome. <br> \
  Set verbose = true to retrieve full info on the pathway pairs. <br> \
  At least one of these fields is required: pathway_id, pathway_name, or name_aliases. <br> \
  Example: pathway_id = R-HSA-164843, <br> \
  pathway_name = 2-LTR circle formation, <br> \
  name_aliases = 2-LTR circle formation, <br> \
  disease_ontology_terms = DOID_526, <br> \
  biological_process = GO_0006015. <br> \
  The limit parameter controls the page size and can not exceed 500. <br> \
  Pagination is 0-based.',

  phenotypes_coding_variants:
    'Retrieve coding variants associated with the query phenotype.<br> \
    For MutPred2 results, the molecular mechanisms it predicts the substitution to disrupt are returned in property_scores. <br> \
    The limit parameter controls the page size and can not exceed 100. <br> \
    Pagination is 0-based. <br> <br> \
    ' + examples([
      {
        id: 'dual-ipa',
        label: 'DUAL-IPA',
        examples: [
          {
            label: 'query by phenotype identifier',
            items: [
              'phenotype_id = BAO_0040014',
              'method = DUAL-IPA'
            ]
          },
          {
            label: 'query by files_fileset',
            note: FILES_FILESET_METHOD_NOTE,
            items: [
              'files_fileset = IGVFFI6224HZMG',
              'method = DUAL-IPA'
            ]
          }
        ]
      },
      {
        id: 'esm-1v',
        label: 'ESM-1v',
        examples: [
          {
            label: 'query by phenotype identifier',
            items: [
              'phenotype_id = GO_0003674',
              'method = ESM-1v'
            ]
          },
          {
            label: 'query by files_fileset',
            note: FILES_FILESET_METHOD_NOTE,
            items: [
              'files_fileset = IGVFFI8105TNNO',
              'method = ESM-1v'
            ]
          }
        ]
      },
      {
        id: 'mutpred2',
        label: 'MutPred2',
        examples: [
          {
            label: 'query by phenotype identifier',
            items: [
              'phenotype_id = GO_0003674',
              'method = MutPred2'
            ]
          },
          {
            label: 'query by files_fileset',
            note: FILES_FILESET_METHOD_NOTE,
            items: [
              'files_fileset = IGVFFI6893ZOAA',
              'method = MutPred2'
            ]
          }
        ]
      },
      {
        id: 'sge',
        label: 'SGE',
        examples: [
          {
            label: 'query by phenotype identifier',
            items: [
              'phenotype_id = NCIT_C16407',
              'method = SGE'
            ]
          },
          {
            label: 'query by files_fileset',
            note: FILES_FILESET_METHOD_NOTE,
            items: [
              'files_fileset = IGVFFI2810SLAX',
              'method = SGE'
            ]
          }
        ]
      },
      {
        id: 'vamp-seq',
        label: 'VAMP-seq',
        examples: [
          {
            label: 'query by phenotype identifier',
            items: [
              'phenotype_id = OBA_0000128',
              'method = VAMP-seq'
            ]
          },
          {
            label: 'query by files_fileset',
            note: FILES_FILESET_METHOD_NOTE,
            items: [
              'files_fileset = IGVFFI0629IIQU',
              'method = VAMP-seq'
            ]
          }
        ]
      },
      {
        id: 'variant-painting',
        label: 'Variant painting via fluorescence',
        examples: [
          {
            label: 'query by phenotype identifier',
            items: [
              'phenotype_id = GO_0008104',
              'method = Variant painting via fluorescence'
            ]
          },
          {
            label: 'query by files_fileset',
            note: FILES_FILESET_METHOD_NOTE,
            items: [
              'files_fileset = IGVFFI9499PJFU',
              'method = Variant painting via fluorescence'
            ]
          }
        ]
      }
    ]),

  coding_variants_phenotypes:
    'Retrieve phenotypes associated with the query coding variant.<br> \
    At least one of these fields is required: coding_variant_name, hgvsp, uniprot_name, gene_name, amino_acid_position, transcript_id, method, files_fileset. <br> \
    For MutPred2 results, the molecular mechanisms it predicts the substitution to disrupt are returned in property_scores. <br> \
    The limit parameter controls the page size and can not exceed 100. <br> \
    Pagination is 0-based. <br> <br> \
    ' + examples([
      {
        id: 'semi-qy2h',
        label: 'Arrayed semi-qY2H',
        examples: [
          {
            label: 'Single result',
            items: [
              'coding_variant_name = ACSF3_ENST00000317447_p.Arg10Trp_c.28C-T',
              'method = Arrayed semi-qY2H'
            ]
          },
          {
            label: 'Group results',
            items: [
              'gene_name = ACSF3',
              'method = Arrayed semi-qY2H'
            ]
          }
        ]
      },
      {
        id: 'dual-ipa',
        label: 'DUAL-IPA',
        examples: [
          {
            label: 'Single result',
            items: [
              'coding_variant_name = ACSF3_ENST00000317447_p.Ala17Pro_c.49G-C',
              'method = DUAL-IPA'
            ]
          },
          {
            label: 'Group results',
            items: [
              'gene_name = ACSF3',
              'method = DUAL-IPA'
            ]
          }
        ]
      },
      {
        id: 'esm-1v',
        label: 'ESM-1v',
        examples: [
          {
            label: 'Single result',
            items: [
              'coding_variant_name = A1BG_ENST00000263100_p.Ala118Asn_c.352_353delinsAA',
              'method = ESM-1v'
            ]
          },
          {
            label: 'Group results',
            items: [
              'gene_name = A1BG',
              'method = ESM-1v'
            ]
          }
        ]
      },
      {
        id: 'mutpred2',
        label: 'MutPred2',
        examples: [
          {
            label: 'Single result',
            items: [
              'coding_variant_name = A1BG_ENST00000263100_p.Ala118Arg_c.352_353delinsCG',
              'method = MutPred2'
            ]
          },
          {
            label: 'Group results',
            items: [
              'gene_name = A1BG',
              'method = MutPred2'
            ]
          }
        ]
      },
      {
        id: 'sge',
        label: 'SGE',
        examples: [
          {
            label: 'Single result',
            items: [
              'coding_variant_name = BRCA2_ENST00000380152__NC_000013.11:g.32319075A-C_splicing',
              'method = SGE'
            ]
          },
          {
            label: 'Group results',
            items: [
              'gene_name = BRCA2',
              'method = SGE'
            ]
          }
        ]
      },
      {
        id: 'vamp-seq',
        label: 'VAMP-seq',
        examples: [
          {
            label: 'Single result',
            items: [
              'coding_variant_name = CYP2C19_ENST00000371321_p.Ala103=_c.309T-G',
              'method = VAMP-seq'
            ]
          },
          {
            label: 'Group results',
            items: [
              'gene_name = CYP2C19',
              'method = VAMP-seq'
            ]
          }
        ]
      },
      {
        id: 'variant-painting',
        label: 'Variant painting via fluorescence',
        examples: [
          {
            label: 'Single result',
            items: [
              'coding_variant_name = LITAF_ENST00000622633_p.Pro135Thr_c.403C-A',
              'method = Variant painting via fluorescence'
            ]
          },
          {
            label: 'Group results',
            items: [
              'gene_name = LITAF',
              'method = Variant painting via fluorescence'
            ]
          }
        ]
      }
    ]),

  coding_variants_proteins_proteins:
    'Retrieve protein-protein interactions (PPI) tested against a coding variant, from Vidal-lab arrayed semi-qY2H assays. consensus_score/wt_consensus_score are arrayed semi-qY2H interaction scores for the variant and reference PPI; log2FC is their log2 fold change.<br> \
    At least one of these fields is required: coding_variant_name, hgvsp, protein_id, uniprot_name, gene_name, amino_acid_position, alt_amino_acid, transcript_id. Optionally narrow to a specific interaction partner with associated_protein_id, associated_protein_name, associated_uniprot_name, or associated_dbxrefs. consensus_score, wt_consensus_score, and log2FC accept gt:, gte:, lt:, lte:.<br> \
    The limit parameter controls the page size and can not exceed 100. <br> \
    Pagination is 0-based. <br> <br> \
    ' + examples([
      {
        id: 'semi-qy2h',
        label: 'Arrayed semi-qY2H',
        examples: [
          {
            label: 'Single result',
            items: [
              'coding_variant_name = ACSF3_ENST00000317447_p.Pro243Leu_c.728C-T',
              'method = Arrayed semi-qY2H'
            ]
          },
          {
            label: 'Narrowed to a specific interaction partner',
            items: [
              'coding_variant_name = ACSF3_ENST00000317447_p.Pro243Leu_c.728C-T',
              'associated_protein_name = KRT40'
            ]
          },
          {
            label: 'Group results',
            items: [
              'gene_name = ACSF3',
              'method = Arrayed semi-qY2H'
            ]
          }
        ]
      }
    ]),

  proteins_proteins_coding_variants:
    'Retrieve coding variants tested against a protein-protein interaction (PPI), from Vidal-lab arrayed semi-qY2H assays. consensus_score/wt_consensus_score are arrayed semi-qY2H interaction scores for the variant and reference PPI; log2FC is their log2 fold change.<br> \
    At least one of these fields is required (either protein in the pair): protein_id, protein_name, uniprot_name, uniprot_full_name, dbxrefs, associated_protein_id, associated_protein_name, associated_uniprot_name, associated_uniprot_full_name, associated_dbxrefs. consensus_score, wt_consensus_score, and log2FC accept gt:, gte:, lt:, lte:.<br> \
    The limit parameter controls the page size and can not exceed 100. <br> \
    Pagination is 0-based. <br> <br> \
    ' + examples([
      {
        id: 'semi-qy2h',
        label: 'Arrayed semi-qY2H',
        examples: [
          {
            label: 'Single interaction pair',
            items: [
              'protein_name = ACSF3',
              'associated_protein_name = KRT40'
            ]
          },
          {
            label: 'Group results',
            items: [
              'protein_name = ACSF3',
              'method = Arrayed semi-qY2H'
            ]
          }
        ]
      }
    ]),

  llm_query: 'Ask a question that interests you. This API is password protected.<br> \
  Set verbose = true to retrieve AQL and AQL results.<br> \
  Example: query = Tell me about the gene SAMD11.',

  files_fileset: 'Retrieve data about a specific dataset.<br> \
  Example: file_fileset_id = ENCFF004PFU,<br>\
  fileset_id = ENCSR359DFW,<br>\
  lab = jesse-engreitz,<br>\
  preferred_assay_title = DNase-seq,<br>\
  method = MPRA,<br>\
  donor_id = ENCDO000AAK,<br>\
  sample_term = EFO_0002784,<br>\
  sample_summary = GM12878,<br>\
  software = Distal regulation ENCODE-rE2G,<br>\
  cell_annotation = mesodermal cell, <br>\
  cell_annotation_term = CL_0000352, <br>\
  class = prediction,<br>\
  source = ENCODE.<br>\
  The limit parameter controls the page size and can not exceed 500. <br> \
  Pagination is 0-based.',

  genes_coding_variants:
    'Retrieve scores and predictions of associated coding variants for one specific gene.<br> \
    At least one of these fields is required: gene_id, hgnc_id, gene_name, synonym. <br> \
    The limit parameter controls the page size and can not exceed 500. <br> \
    Pagination is 0-based. <br> <br> \
    ' + examples([
      {
        id: 'dual-ipa',
        label: 'DUAL-IPA',
        examples: [
          {
            label: 'query by gene identifier',
            items: [
              'gene_name = ACSF3',
              'method = DUAL-IPA'
            ]
          }
        ]
      },
      {
        id: 'esm-1v',
        label: 'ESM-1v',
        examples: [
          {
            label: 'query by gene identifier',
            items: [
              'gene_id = ENSG00000121410',
              'method = ESM-1v'
            ]
          }
        ]
      },
      {
        id: 'mutpred2',
        label: 'MutPred2',
        examples: [
          {
            label: 'query by gene identifier',
            items: [
              'gene_id = ENSG00000196584',
              'method = MutPred2'
            ]
          }
        ]
      },
      {
        id: 'sge',
        label: 'SGE',
        examples: [
          {
            label: 'query by gene identifier',
            items: [
              'gene_id = ENSG00000139618',
              'method = SGE'
            ]
          }
        ]
      },
      {
        id: 'vamp-seq',
        label: 'VAMP-seq',
        examples: [
          {
            label: 'query by gene identifier',
            items: [
              'gene_id = ENSG00000165841',
              'method = VAMP-seq'
            ]
          }
        ]
      },
      {
        id: 'painting',
        label: 'Variant painting with fluorescence',
        examples: [
          {
            label: 'query by gene identifier',
            items: [
              'gene_id = ENSG00000133703',
              'method = Variant painting with fluorescence'
            ]
          }
        ]
      }

    ]),

  genes_coding_variants_all_scores: 'Retrieve a list of all numeric scores of associated coding variants for a gene and a dataset.<br> \
  Example: gene_id = ENSG00000165841, <br> \
  dataset = VAMP-seq',

  variants_biosamples:
    'Retrieve data from STARR-seq, BlueSTARR, MPRA, and ColocBoost for a given variant. Set organism = Mus musculus for mouse MPRA sequences (GRCm39); the default is Homo sapiens (GRCh38).<br> \
    At least one of these fields is required: variant_id, spdi, hgvs, rsid, ca_id, region, method, or files_fileset. <br> \
    The limit parameter controls the page size and can not exceed 100. <br> \
    Pagination is 0-based. <br> <br> \
    ' + examples([
      {
        id: 'mpra',
        label: 'MPRA',
        examples: [
          {
            label: 'human MPRA by variant identifier',
            items: [
              'organism = Homo sapiens',
              'spdi = NC_000001.11:1000161:C:A',
              'method = MPRA'
            ]
          },
          {
            label: 'human MPRA by region',
            items: [
              'organism = Homo sapiens',
              'region = chr1:1000160-1000163 (maximum length: 10kb)',
              'method = MPRA'
            ]
          },
          {
            label: 'mouse MPRA by variant identifier',
            items: [
              'organism = Mus musculus',
              'spdi = NC_000077.7:55319687:T:C',
              'files_fileset = IGVFFI5939ZOZQ',
              'method = MPRA',
              'verbose = true'
            ]
          }
        ]
      },
      {
        id: 'starr-seq',
        label: 'STARR-seq',
        examples: [
          {
            label: 'query by variant identifier',
            items: [
              'spdi = NC_000001.11:14772:C:T',
              'method = STARR-seq'
            ]
          },
          {
            label: 'query by region',
            items: [
              'region = chr1:14771-14775 (maximum length: 10kb)',
              'method = STARR-seq'
            ]
          }
        ]
      },
      {
        id: 'bluestarr',
        label: 'BlueSTARR',
        examples: [
          {
            label: 'query by variant identifier',
            items: [
              'spdi = NC_000001.11:100003415:C:A',
              'method = BlueSTARR'
            ]
          },
          {
            label: 'query by region',
            items: [
              'region = chr1:100003414-100003418 (maximum length: 10kb)',
              'method = BlueSTARR'
            ]
          }
        ]
      },
      {
        id: 'colocboost',
        label: 'ColocBoost',
        examples: [
          {
            label: 'query by variant identifier',
            items: [
              'spdi = NC_000001.11:155904168:A:G',
              'method = ColocBoost'
            ]
          },
          {
            label: 'query by variant identifier and gene (gene_name also accepted, e.g. gene_name = RIT1)',
            items: [
              'spdi = NC_000001.11:155904168:A:G',
              'method = ColocBoost',
              'gene_id = ENSG00000143622'
            ]
          },
          {
            label: 'query by variant identifier and phenotype (phenotype_name also accepted, e.g. phenotype_name = type 2 diabetes nephropathy)',
            items: [
              'spdi = NC_000001.11:155904168:A:G',
              'method = ColocBoost',
              'phenotype_id = EFO_0004997'
            ]
          }
        ]
      }
    ]),

  biosamples_variants:
    'Retrieve data from STARR-seq, BlueSTARR, MPRA, and ColocBoost for a given biosample. Set organism = Mus musculus for mouse MPRA sequences (GRCm39); the default is Homo sapiens (GRCh38).<br> \
    At least one of these fields is required: biosample_id or biosample_name. <br> \
    The limit parameter controls the page size and can not exceed 100. <br> \
    Pagination is 0-based. <br> <br> \
    ' + examples([
      {
        id: 'mpra',
        label: 'MPRA',
        examples: [
          {
            label: 'human MPRA by biosample identifier',
            items: [
              'organism = Homo sapiens',
              'biosample_id = EFO_0001182',
              'method = MPRA',
              'element_id = MPRA_chr1_1000079_1000279_GRCh38_plus_IGVFFI7321WGMD',
              'significant = true'
            ]
          },
          {
            label: 'mouse MPRA by biosample identifier',
            items: [
              'organism = Mus musculus',
              'biosample_id = CLO_0008675',
              'files_fileset = IGVFFI5939ZOZQ',
              'method = MPRA',
              'verbose = true'
            ]
          }
        ]
      },
      {
        id: 'starr-seq',
        label: 'STARR-seq',
        examples: [
          {
            label: 'query by biosample identifier',
            items: [
              'biosample_id = EFO_0002067',
              'method = STARR-seq'
            ]
          }
        ]
      },
      {
        id: 'bluestarr',
        label: 'BlueSTARR',
        examples: [
          {
            label: 'query by biosample identifier',
            items: [
              'biosample_id = EFO_0002067',
              'method = BlueSTARR'
            ]
          }
        ]
      },
      {
        id: 'colocboost',
        label: 'ColocBoost',
        examples: [
          {
            label: 'query by biosample identifier',
            items: [
              'biosample_id = UBERON_0001225',
              'method = ColocBoost'
            ]
          },
          {
            label: 'query by biosample identifier and gene (gene_name also accepted, e.g. gene_name = UBIAD1)',
            items: [
              'biosample_id = UBERON_0001225',
              'method = ColocBoost',
              'gene_id = ENSG00000120942'
            ]
          },
          {
            label: 'query by biosample identifier and phenotype (phenotype_name also accepted, e.g. phenotype_name = c-reactive protein measurement)',
            items: [
              'biosample_id = UBERON_0001225',
              'method = ColocBoost',
              'phenotype_id = EFO_0004458'
            ]
          }
        ]
      }
    ]),

  grn:
    'Retrieve regulatory or response genes for a given regulatory gene. The network is modeled as: (regulators) -> (responses).<br> \
    Set organism = Mus musculus for mouse data; the default is Homo sapiens.<br> \
    files_fileset filters results to a single files_fileset accession (e.g. files_fileset = IGVFFI3069QCRA). significant only accepts true (omit the parameter to not filter on it).<br> \
    perturbation accepts CRISPR interference, CRISPR activation, CRISPR knockout, CRISPR cutting, CRISPR base editing, CRISPR prime editing, or ORF overexpression.<br> \
    MORF screen results return regulator_gene and the specific transcript from genes_transcripts; genomic_element is null. Set verbose = true to expand transcript into an object including its name; otherwise transcript is an ID.<br> \
    The limit parameter controls the page size and can not exceed 100. <br> \
    Pagination is 0-based. <br> <br> \
    ' + examples([
      {
        id: 'crispr-screen',
        label: 'CRISPR screen',
        examples: [
          {
            label: 'Single result',
            items: [
              'regulator_gene_id = ENSG00000143190',
              'p_value = gte:0.9',
              'method = CRISPR screen',
              'perturbation = CRISPR interference',
              'files_fileset = IGVFFI1336XWXJ'
            ]
          },
          {
            label: 'Group results',
            items: [
              'regulator_gene_name = POU2F1',
              'method = CRISPR screen'
            ]
          }
        ]
      },
      {
        id: 'perturb-seq',
        label: 'Perturb-seq',
        examples: [
          {
            label: 'Query by regulator gene',
            items: [
              'regulator_gene_id = ENSG00000143190',
              'method = Perturb-seq'
            ]
          },
          {
            label: 'Query by response gene',
            items: [
              'response_gene_name = TSPAN6',
              'method = Perturb-seq'
            ]
          }
        ]
      },
      {
        id: 'morf-screen',
        label: 'MORF screen',
        examples: [
          {
            label: 'AATF overexpression effect on TOX',
            items: [
              'regulator_gene_id = ENSG00000275700',
              'response_gene_id = ENSG00000198846',
              'method = MORF screen',
              'perturbation = ORF overexpression',
              'files_fileset = IGVFFI6734IWRB'
            ]
          },
          {
            label: 'All MORF effects on TOX',
            items: [
              'response_gene_name = TOX',
              'method = MORF screen'
            ]
          }
        ]
      }
    ]),

  genes_genomic_elements_score_summary:
    'Observed min/max and counts for a score field across every genomic-element-to-gene edge for ' +
    'one gene - without paginating through the edges themselves.<br> \
    Optional filters are combined with and matched exactly.<br> \
    Results are grouped by every distinct combination of those fields plus perturbation, so \
    measurements from incompatible sources are never pooled. Groups with no numeric scores are omitted, and total_edge_count \
    only counts edges with a numeric score.<br> \
    Default page size is 25, maximum 500; pagination is \
    0-based.<br><br>' + examples([
      {
        id: 'crispr-screen',
        label: 'CRISPR screen',
        examples: [
          {
            label: 'Element effect sizes on a CRISPR screen target gene',
            items: [
              'gene_id = ENSG00000102145',
              'score_field = effect_size',
              'method = CRISPR screen'
            ]
          }
        ]
      },
      {
        id: 'perturb-seq',
        label: 'Perturb-seq',
        examples: [
          {
            label: 'Perturb-seq significance distribution for a gene',
            items: [
              'gene_id = ENSG00000108179',
              'score_field = neg_log10_pvalue',
              'method = Perturb-seq'
            ]
          }
        ]
      },
      {
        id: 'encode-re2g',
        label: 'ENCODE-rE2G',
        examples: [
          {
            label: 'ENCODE-rE2G prediction scores for a gene',
            items: [
              'gene_id = ENSG00000108179',
              'score_field = score',
              'method = ENCODE-rE2G'
            ]
          }
        ]
      },
      {
        id: 'sce2g',
        label: 'scE2G',
        examples: [
          {
            label: 'scE2G prediction scores for a gene',
            items: [
              'gene_id = ENSG00000108179',
              'score_field = score',
              'method = scE2G'
            ]
          }
        ]
      }
    ]),

  genes_genomic_elements:
    'Retrieve genomic elements and gene pairs by querying genes.<br> \
    Set organism = Mus musculus for mouse data; the default is Homo sapiens.<br> \
    One of these fields is required: gene_id, hgnc_id, gene_name, synonym, method, or files_fileset. <br> \
    Set verbose = true to retrieve full info on the genes and genomic element.<br> \
    The limit parameter controls the page size and can not exceed 500. <br> \
    Pagination is 0-based. <br> <br> \
    ' + examples([
      {
        id: 'crispr-screen',
        label: 'CRISPR screen',
        examples: [
          {
            label: 'Single result',
            items: [
              'gene_id = ENSG00000116198',
              'method = CRISPR screen'
            ]
          },
          {
            label: 'Group results',
            items: [
              'method = CRISPR screen',
              'files_fileset = ENCFF968BZL'
            ]
          }
        ]
      },
      {
        id: 'encode-re2g',
        label: 'ENCODE-rE2G',
        examples: [
          {
            label: 'query by gene identifier',
            items: [
              'gene_id = ENSG00000225880',
              'biosample_term = EFO_0002330',
              'method = ENCODE-rE2G'
            ]
          },
          {
            label: 'query by files_fileset',
            note: FILES_FILESET_METHOD_NOTE,
            items: [
              'files_fileset = ENCFF425TLX',
              'method = ENCODE-rE2G'
            ]
          }
        ]
      },
      {
        id: 'perturb-seq',
        label: 'Perturb-seq',
        examples: [
          {
            label: 'query by gene identifier',
            items: [
              'gene_id = ENSG00000123685',
              'method = Perturb-seq'
            ]
          },
          {
            label: 'query by files_fileset',
            note: FILES_FILESET_METHOD_NOTE,
            items: [
              'files_fileset = IGVFFI3069QCRA',
              'method = Perturb-seq'
            ]
          }
        ]
      },
      {
        id: 'sce2g',
        label: 'scE2G',
        examples: [
          {
            label: 'query by gene identifier',
            items: [
              'gene_id = ENSG00000156875',
              'method = scE2G'
            ]
          },
          {
            label: 'query by files_fileset',
            note: FILES_FILESET_METHOD_NOTE,
            items: [
              'files_fileset = IGVFFI4235YTNW',
              'method = scE2G'
            ]
          }
        ]
      }
    ]),

  genomic_elements_phenotypes:
    'Retrieve phenotype associations for perturbed genomic elements.<br> \
    At least one filter is required: region (chr:start-end; maximum length: 10kb), files_fileset, phenotype_id, phenotype_name, or method. \
    Set significant=true to return only significant associations. \
    Set verbose=true to expand both the genomic element and phenotype records. \
    Pagination is 0-based; maximum page size is 500.<br><br>' + examples([
      {
        id: 'crispr-screen',
        label: 'CRISPR screen',
        examples: [
          {
            label: 'Query by genomic element region',
            items: [
              'region = chr1:101174581-101175330',
              'method = CRISPR screen'
            ]
          },
          {
            label: 'Cell migration screen',
            items: [
              'phenotype_name = cell migration',
              'files_fileset = IGVFFI5135QZCS'
            ]
          },
          {
            label: 'K562 proliferation screen',
            items: [
              'phenotype_name = cell population proliferation',
              'files_fileset = IGVFFI4336LSYJ'
            ]
          },
          {
            label: 'Significant proliferation associations',
            items: [
              'phenotype_id = GO_0008283',
              'significant = true',
              'verbose = true'
            ]
          }
        ]
      }
    ]),

  phenotypes_genomic_elements:
    'Retrieve genomic elements associated with cell migration or cell population proliferation.<br> \
    At least one filter is required: phenotype_id, phenotype_name, files_fileset, or method. \
    Set significant=true to return only significant associations. \
    Set verbose=true to expand both the genomic element and phenotype records. \
    Pagination is 0-based; maximum page size is 500.<br><br>' + examples([
      {
        id: 'crispr-screen',
        label: 'CRISPR screen',
        examples: [
          {
            label: 'Query by phenotype identifier',
            items: [
              'phenotype_id = GO_0008283',
              'method = CRISPR screen'
            ]
          },
          {
            label: 'Cell migration screen',
            items: [
              'phenotype_name = cell migration',
              'files_fileset = IGVFFI5135QZCS'
            ]
          },
          {
            label: 'K562 proliferation screen',
            items: [
              'phenotype_name = cell population proliferation',
              'files_fileset = IGVFFI4336LSYJ'
            ]
          },
          {
            label: 'Significant proliferation associations',
            items: [
              'phenotype_id = GO_0008283',
              'significant = true',
              'verbose = true'
            ]
          }
        ]
      }
    ]),

  genomic_elements_genomic_elements:
    'Retrieve promoter perturbation effects on chromatin accessibility at target peaks.<br> \
    Source elements identify perturbed promoters; target elements identify readout peaks. \
    Filter by perturbed_region (promoter) or accessible_region (readout peak), using chr:start-end, promoter_gene_name or promoter_gene_id, files_fileset, or method. \
    Set verbose=true to expand both genomic elements and the linked promoter gene record. \
    Pagination is 0-based; maximum page size is 500.<br><br>' + examples([
      {
        id: 'perturb-seq',
        label: 'Multiome Perturb-seq',
        examples: [
          {
            label: 'Query by perturbed gene',
            items: [
              'promoter_gene_name = YY1',
              'method = Multiome Perturb-seq',
              'files_fileset = IGVFFI2419ZSGC'
            ]
          },
          {
            label: 'Query by readout peak region',
            items: [
              'accessible_region = chr1:3586345-3586846',
              'method = Multiome Perturb-seq'
            ]
          },
          {
            label: 'Accessibility decreases with adjusted p-value below 0.1',
            items: [
              'method = Multiome Perturb-seq',
              'log2FC = lt:0',
              'p_value_adj = lt:0.1'
            ]
          }
        ]
      }
    ]),

  genomic_elements_genes:
    'Retrieve genomic elements and gene pairs by querying genomic elements.<br> \
    Set organism = Mus musculus for mouse data; the default is Homo sapiens.<br> \
    At least one of these properties must be defined: region, files_fileset, or method. <br> \
    Set verbose = true to retrieve full info on the genes and genomic element.<br> \
    The limit parameter controls the page size and can not exceed 500. <br> \
    Pagination is 0-based. <br> <br> \
    ' + examples([
      {
        id: 'crispr-screen',
        label: 'CRISPR screen',
        examples: [
          {
            label: 'Single result',
            items: [
              'region = chr1:4126791-4126792 (maximum length: 10kb)',
              'method = CRISPR screen'
            ]
          },
          {
            label: 'Group results',
            items: [
              'files_fileset = ENCFF968BZL',
              'method = CRISPR screen'
            ]
          }
        ]
      },
      {
        id: 'encode-re2g',
        label: 'ENCODE-rE2G',
        examples: [
          {
            label: 'Single result',
            items: [
              'region = chr1:920016-920017 (maximum length: 10kb)',
              'method = ENCODE-rE2G',
              'files_fileset = ENCFF666WIM'
            ]
          },
          {
            label: 'Group results',
            items: [
              'files_fileset = ENCFF666WIM',
              'method = ENCODE-rE2G'
            ]
          }
        ]
      },
      {
        id: 'perturb-seq',
        label: 'Perturb-seq',
        examples: [
          {
            label: 'Query by region',
            items: [
              'region = chr1:212699339-212700840 (maximum length: 10kb)',
              'method = Perturb-seq'
            ]
          },
          {
            label: 'Query by files_fileset',
            note: FILES_FILESET_METHOD_NOTE,
            items: [
              'files_fileset = IGVFFI3069QCRA',
              'method = Perturb-seq'
            ]
          }
        ]
      },
      {
        id: 'sce2g',
        label: 'scE2G',
        examples: [
          {
            label: 'Query by region',
            items: [
              'region = chr1:169893055-169894554 (maximum length: 10kb)',
              'method = scE2G'
            ]
          },
          {
            label: 'Query by files_fileset',
            note: FILES_FILESET_METHOD_NOTE,
            items: [
              'files_fileset = IGVFFI4235YTNW',
              'method = scE2G'
            ]
          }
        ]
      }
    ]),

  qtls:
    'Retrieve QTLs from gene, variant, or region.<br> \
    Define exactly one query type: gene (gene_id or gene_name), variant (variant_id, spdi, rsid, or ca_id), or region.<br> \
    The limit parameter controls the page size and can not exceed 100. <br> \
    Pagination is 0-based. <br> <br> \
    ' + examples([
      {
        id: 'eqtl',
        label: 'eQTL',
        examples: [
          {
            label: 'Single result',
            items: [
              'spdi = NC_000001.11:40241653:TGAA:TGAAATTGAA',
              'method = eQTL'
            ]
          },
          {
            label: 'Group results',
            items: [
              'gene_id = ENSG00000259943',
              'method = eQTL'
            ]
          }
        ]
      },
      {
        id: 'spliceqtl',
        label: 'spliceQTL',
        examples: [
          {
            label: 'query by variant identifier',
            items: [
              'variant_id = NC_000001.11:898757:AAAAAA:AAAAAAA',
              'method = spliceQTL'
            ]
          },
          {
            label: 'query by gene identifier',
            items: [
              'gene_id = ENSG00000131236',
              'method = spliceQTL'
            ]
          }
        ]
      },
      {
        id: 'pqtl',
        label: 'pQTL',
        examples: [
          {
            label: 'query by variant identifier',
            items: [
              'variant_id = NC_000002.12:27508072:T:C',
              'method = pQTL'
            ]
          },
          {
            label: 'query by gene identifier',
            items: [
              'gene_id = ENSG00000084734',
              'method = pQTL'
            ]
          }
        ]
      },
      {
        id: 'caqtl',
        label: 'caQTL',
        examples: [
          {
            label: 'Single result',
            items: [
              'variant_id = NC_000001.11:40241653:TGAA:TGAAATTGAA',
              'method = caQTL'
            ]
          },
          {
            label: 'Group results',
            items: [
              'region = chr1:40232650-40241654',
              'method = caQTL'
            ]
          }
        ]
      }
    ])
}
