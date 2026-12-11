"""Shared logic for the VarScore and Cherimoya variant-effect-on-accessibility adapters.

Both methods predict the effect of a variant on chromatin accessibility, genome-wide,
per ENCODE DNase/ATAC-seq "experiment" (one row per (variant, experiment) pair). Anshul
wants only the *intersection* of the two methods' own significance criteria loaded: a
(variant, experiment) pair is only loaded if it is significant per VarScore AND per
Cherimoya for that same pair. Both files for a chromosome are ~billions of rows, so each
adapter run streams the *other* method's same-chromosome file once to build a set of that
method's significant (variant_id, experiment_id) pairs, then streams its own file and
keeps only rows that are significant AND present in that set.

Significance criteria (given by Anshul; Cherimoya has no active_allele_quantile column):
  VarScore:   abs(logfc) >= 0.25 AND active_allele_quantile >= 0.05 AND
              (in_peak OR (NOT in_peak AND logfc > 0))
  Cherimoya:  abs(logfc) >= 0.25 AND (in_peak OR (NOT in_peak AND logfc > 0))

Both files' `variant_id` column is already a short-form SPDI (e.g.
"NC_000011.10:61477:G:A") matching the `variants` collection's `_key`/`spdi` - no need to
rebuild it with build_variant_id(). The ±500bp genomic_element window around a variant is
derived purely from that SPDI, so it is identical regardless of which method computes it.

Both adapters support label=genomic_element, each checking ArangoDB first and only
emitting windows not already loaded (bulk_check_genomic_elements_in_arangodb, mirroring
write_missing_variants's "skip if already there" behaviour elsewhere in this codebase).
Either method's node-creation pass can therefore run first for a given variant - whichever
does "wins" and attributes the node to itself; the other backs off once it's loaded. There
is no run-order dependency between the two methods for node creation.
"""
import csv
import gzip
import sys

from adapters.helpers import build_regulatory_region_id, split_spdi

LOGFC_THRESHOLD = 0.25
ACTIVE_ALLELE_QUANTILE_THRESHOLD = 0.05
WINDOW = 500
ELEMENT_CLASS_NAME = 'variant_window'
ELEMENT_TYPE = 'accessible dna elements'

VARSCORE_COLUMNS = ['variant_id', 'chr', 'pos', 'ref', 'alt',
                    'experiment_id', 'logfc', 'jsd', 'active_allele_quantile', 'in_peak']
CHERIMOYA_COLUMNS = ['variant_id', 'chr', 'pos', 'ref', 'alt',
                     'experiment_id', 'logfc', 'reference_pred_log_counts', 'in_peak']


def open_text_file(filepath):
    filepath = str(filepath)
    return gzip.open(filepath, 'rt') if filepath.endswith('.gz') else open(filepath, 'r')


def read_header(filepath):
    with open_text_file(filepath) as f:
        return f.readline().rstrip('\n').split('\t')


def parse_bool(value):
    return value.strip().lower() == 'true'


def is_varscore_significant(logfc, active_allele_quantile, in_peak):
    return (
        abs(logfc) >= LOGFC_THRESHOLD
        and active_allele_quantile >= ACTIVE_ALLELE_QUANTILE_THRESHOLD
        and (in_peak or (not in_peak and logfc > 0))
    )


def is_cherimoya_significant(logfc, in_peak):
    return abs(logfc) >= LOGFC_THRESHOLD and (in_peak or (not in_peak and logfc > 0))


def collect_significant_pairs(filepath):
    """Stream a VarScore or Cherimoya chromosome score file end to end and return the
    set of (variant_id, experiment_id) pairs that pass *that file's own* significance
    criterion (auto-detected from its header shape).

    Used by each adapter only to index the *other* method's same-chromosome file for
    the mutual-significance intersection - never to emit documents directly, so this
    never validates against either method's schema.
    """
    header = read_header(filepath)
    if header == VARSCORE_COLUMNS:
        kind = 'varscore'
    elif header == CHERIMOYA_COLUMNS:
        kind = 'cherimoya'
    else:
        raise ValueError(
            f'{filepath}: unrecognized variant-effect file header: {header}')

    pairs = set()
    with open_text_file(filepath) as f:
        reader = csv.reader(f, delimiter='\t')
        next(reader)
        for row in reader:
            logfc = float(row[6])
            in_peak = parse_bool(row[-1])
            significant = (
                is_varscore_significant(logfc, float(row[8]), in_peak) if kind == 'varscore'
                else is_cherimoya_significant(logfc, in_peak)
            )
            if significant:
                # Intern: the same variant_id/experiment_id string recurs across many
                # rows (one per experiment, one per variant respectively) - interning
                # collapses those repeats to one string object instead of N copies.
                pairs.add((sys.intern(row[0]), sys.intern(row[5])))
    return pairs, kind


def load_experiment_metadata(metadata_filepath):
    """Map experiment_id -> {term_id, summary} from either method's metadata TSV.

    Both methods' metadata files share this column schema (experiment_id, genome, assay,
    term_id, summary, cell_slims, organ_slims, system_slims, sex, life_stages, ...);
    term_id is a bare ontology curie (e.g. "EFO:0001086"), not the "CODE (name)" format
    used in the slim columns.
    """
    metadata = {}
    with open_text_file(metadata_filepath) as f:
        reader = csv.DictReader(f, delimiter='\t')
        for row in reader:
            metadata[row['experiment_id']] = {
                'term_id': row['term_id'].replace(':', '_'),
                'summary': row['summary'],
            }
    return metadata


def variant_window_region(variant_id, assembly='GRCh38'):
    """Return (region_key, chr, start, end) for the ±500bp window around a variant.

    region_key is a pure function of variant_id (the SPDI), so VarScore and Cherimoya
    compute byte-identical genomic_element keys for the same variant without needing to
    coordinate, regardless of which adapter's genomic_element pass actually creates it.
    """
    parsed = split_spdi(variant_id, assembly=assembly)
    if parsed is None:
        return None
    chrom, pos_start, ref, _alt = parsed
    start = max(0, pos_start - WINDOW)
    end = pos_start + max(len(ref), 1) + WINDOW
    region_key = build_regulatory_region_id(
        chrom, start, end, class_name=ELEMENT_CLASS_NAME, assembly=assembly)
    return region_key, chrom, start, end


def build_genomic_element_doc(region, method, source, source_url, file_accession):
    """Build the genomic_element node doc for a ±500bp variant window.

    Shared by both adapters' genomic_element label so the field shape can never drift
    between them - only the method/source/source_url/file_accession attribution differs,
    reflecting whichever adapter's run actually created this particular node.
    """
    region_key, chrom, start, end = region
    return {
        '_key': region_key,
        'name': region_key,
        'chr': chrom,
        'start': start,
        'end': end,
        'type': ELEMENT_TYPE,
        'method': method,
        'source': source,
        'source_url': source_url,
        'files_filesets': f'files_filesets/{file_accession}',
    }
