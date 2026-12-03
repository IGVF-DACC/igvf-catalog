"""VarScore: ChromBPNet-based variant effects on chromatin accessibility.

See the accessibility_variant_effect_shared module docstring for the shared
significance/intersection design this adapter and CherimoyaAdapter both follow.

Source: https://data.igvf.org/prediction-sets/IGVFDS2374RHEK/ - one TSV per
chromosome (one row per (variant, ENCODE DNase/ATAC experiment) pair), plus one
metadata TSV mapping experiment_id -> cell type.

Example row (variant_id, chr, pos, ref, alt, experiment_id, logfc, jsd,
active_allele_quantile, in_peak):
NC_000011.10:61477:G:A	chr11	61478	G	A	ENCSR000ELW	-0.0308	0.0282	0.053	false

Example metadata row (experiment_id, genome, assay, term_id, summary, ...):
ENCSR000ELW	hg38	OBI:0001853 (DNase-seq)	EFO:0001086	Homo sapiens A549	...

This adapter is the sole emitter of the ±500bp genomic_element window nodes for the
mutually-significant variant set (see variant_window_region in the shared module) -
CherimoyaAdapter only ever emits edges referencing those same nodes, so the two
methods never emit conflicting copies of the same node.
"""
import csv
import json
from typing import Optional

from adapters.archive_utils import get_file_accession
from adapters.base import BaseAdapter
from adapters.helpers import (
    bulk_check_genomic_elements_in_arangodb,
    bulk_check_variants_in_arangodb,
    get_file_fileset_by_accession_in_arangodb,
    load_variant,
)
from adapters.writer import Writer
from adapters.accessibility_variant_effect_shared import (
    VARSCORE_COLUMNS,
    collect_significant_pairs,
    is_varscore_significant,
    load_experiment_metadata,
    open_text_file,
    parse_bool,
    variant_window_region,
    ELEMENT_TYPE,
)


class VarScore(BaseAdapter):
    ALLOWED_LABELS = ['genomic_element', 'variant_genomic_element', 'variants']
    CHUNK_SIZE = 6500
    SOURCE = 'IGVF'
    LABEL = 'predicted variant effect on chromatin accessibility'

    def __init__(
        self,
        filepath,
        label,
        writer: Optional[Writer] = None,
        metadata_filepath=None,
        comparing_method_filepath=None,
        validate=False,
        **kwargs,
    ):
        self.file_accession = get_file_accession(filepath)
        self.source_url = f'https://data.igvf.org/tabular-files/{self.file_accession}'
        self.metadata_filepath = metadata_filepath
        self.comparing_method_filepath = comparing_method_filepath
        self.written_variant_keys = set()
        super().__init__(filepath, label, writer, validate)

    def _get_schema_type(self):
        return 'nodes' if self.label == 'genomic_element' else 'edges'

    def _get_collection_name(self):
        if self.label == 'genomic_element':
            return 'genomic_elements'
        if self.label == 'variants':
            return 'variants'
        return 'variants_genomic_elements'

    def parse(self):
        if self.metadata_filepath is None:
            raise ValueError(
                'metadata_filepath is required (the VarScore experiment metadata TSV).')
        if self.comparing_method_filepath is None:
            raise ValueError(
                'comparing_method_filepath is required (Cherimoya\'s score file for the '
                'same chromosome) - Anshul wants only the mutually-significant '
                'intersection of the two methods loaded.')

        with open_text_file(self.filepath) as f:
            header = f.readline().rstrip('\n').split('\t')
        if header != VARSCORE_COLUMNS:
            raise ValueError(
                f'{self.filepath}: expected VarScore header {VARSCORE_COLUMNS}, got {header}')

        self.file_fileset = get_file_fileset_by_accession_in_arangodb(
            self.file_accession)
        self.method = self.file_fileset['method']
        self.collection_class = self.file_fileset['class']
        self.writer.add_tag('portal_accessions', self.file_accession)
        file_set_accession = self.file_fileset.get('file_set_id')
        if file_set_accession:
            self.writer.add_tag('portal_accessions', file_set_accession)

        self.experiment_metadata = load_experiment_metadata(
            self.metadata_filepath)

        self.logger.info(
            f'{self.file_accession}: indexing Cherimoya significance from '
            f'{self.comparing_method_filepath}...')
        other_significant_pairs, other_kind = collect_significant_pairs(
            self.comparing_method_filepath)
        if other_kind != 'cherimoya':
            raise ValueError(
                f'{self.comparing_method_filepath}: expected a Cherimoya score file, '
                f'detected {other_kind} column layout.')
        self.logger.info(
            f'{self.file_accession}: {len(other_significant_pairs)} Cherimoya-significant '
            'pairs indexed; scanning VarScore file for the intersection.')

        self.seen_elements = set()
        total_rows = 0
        own_significant_rows = 0
        intersected_rows = 0
        chunk = []
        with open_text_file(self.filepath) as f:
            reader = csv.reader(f, delimiter='\t')
            next(reader)
            for row in reader:
                total_rows += 1
                logfc = float(row[6])
                active_allele_quantile = float(row[8])
                in_peak = parse_bool(row[9])
                if not is_varscore_significant(logfc, active_allele_quantile, in_peak):
                    continue
                own_significant_rows += 1
                variant_id, experiment_id = row[0], row[5]
                if (variant_id, experiment_id) not in other_significant_pairs:
                    continue
                intersected_rows += 1
                chunk.append(row)
                if len(chunk) >= self.CHUNK_SIZE:
                    self.process_chunk(chunk)
                    chunk = []
            if chunk:
                self.process_chunk(chunk)

        self.logger.info(
            f'{self.file_accession}: {total_rows} rows scanned, '
            f'{own_significant_rows} VarScore-significant '
            f'({100 * own_significant_rows / total_rows:.4f}%), '
            f'{intersected_rows} in the mutually-significant intersection '
            f'({100 * intersected_rows / total_rows:.4f}%).')

    def process_chunk(self, chunk):
        if self.label == 'genomic_element':
            self.write_genomic_elements(chunk)
            return

        rows_by_variant_id = [(row[0], row) for row in chunk]
        loaded_variants = bulk_check_variants_in_arangodb(
            list({variant_id for variant_id, _ in rows_by_variant_id}),
            check_by='_key',
        )

        if self.label == 'variants':
            self.write_missing_variants(rows_by_variant_id, loaded_variants)
            return

        region_key_by_variant = {}
        skipped_unparseable_region = 0
        checked_variants = set()
        for variant_id, _row in rows_by_variant_id:
            if variant_id in checked_variants:
                continue
            checked_variants.add(variant_id)
            region = variant_window_region(variant_id)
            if region is None:
                skipped_unparseable_region += 1
                continue
            region_key_by_variant[variant_id] = region[0]
        loaded_elements = bulk_check_genomic_elements_in_arangodb(
            list(set(region_key_by_variant.values())))

        skipped_missing_variant = 0
        skipped_missing_element = 0
        for variant_id, row in rows_by_variant_id:
            if variant_id not in loaded_variants:
                skipped_missing_variant += 1
                continue
            region_key = region_key_by_variant.get(variant_id)
            if region_key is None:
                continue
            if region_key not in loaded_elements:
                skipped_missing_element += 1
                continue
            self.write_edge(variant_id, row, region_key)
        if skipped_missing_variant:
            self.logger.warning(
                f'Skipped {skipped_missing_variant} row(s) - variant not found in variants collection')
        if skipped_missing_element:
            self.logger.warning(
                f'Skipped {skipped_missing_element} row(s) - genomic_element window not found in '
                'genomic_elements collection; run and load VarScore label=genomic_element first')
        if skipped_unparseable_region:
            self.logger.warning(
                f'Skipped {skipped_unparseable_region} variant(s) - unable to derive a window region')

    def write_genomic_elements(self, chunk):
        """Autogenerate window nodes not already in ArangoDB - mirrors
        write_missing_variants's 'only emit if not already loaded' behaviour, so
        re-running this label (e.g. after adding more chromosomes) doesn't re-emit
        every element seen so far, only the new ones.
        """
        regions_by_key = {}
        for row in chunk:
            variant_id = row[0]
            region = variant_window_region(variant_id)
            if region is None:
                self.logger.warning(
                    f'Skipping row - unable to derive a window region for {variant_id}')
                continue
            region_key = region[0]
            if region_key in self.seen_elements or region_key in regions_by_key:
                continue
            regions_by_key[region_key] = region
        if not regions_by_key:
            return

        loaded_elements = bulk_check_genomic_elements_in_arangodb(
            list(regions_by_key.keys()))

        for region_key, (_region_key, chrom, start, end) in regions_by_key.items():
            self.seen_elements.add(region_key)
            if region_key in loaded_elements:
                continue
            props = {
                '_key': region_key,
                'name': region_key,
                'chr': chrom,
                'start': start,
                'end': end,
                'type': ELEMENT_TYPE,
                'method': self.method,
                'source': VarScore.SOURCE,
                'source_url': self.source_url,
                'files_filesets': f'files_filesets/{self.file_accession}',
            }
            if self.validate:
                self.validate_doc(props)
            self.writer.write(json.dumps(props) + '\n')

    def write_edge(self, variant_id, row, region_key):
        _chr, _pos, _ref, _alt, experiment_id, logfc, jsd, active_allele_quantile, in_peak = row[
            1:]
        experiment = self.experiment_metadata.get(experiment_id)
        if experiment is None:
            self.logger.warning(
                f'Skipping edge - unknown experiment_id {experiment_id!r} '
                f'(not present in {self.metadata_filepath})')
            return

        _key = '_'.join(
            [variant_id, region_key, experiment_id, self.file_accession])
        props = {
            '_key': _key,
            '_from': f'variants/{variant_id}',
            '_to': f'genomic_elements/{region_key}',
            'label': VarScore.LABEL,
            'method': self.method,
            'class': self.collection_class,
            'source': VarScore.SOURCE,
            'source_url': self.source_url,
            'files_filesets': f'files_filesets/{self.file_accession}',
            'biological_context': experiment['summary'],
            'biosample_term': f"ontology_terms/{experiment['term_id']}",
            'name': 'modulates accessibility of',
            'inverse_name': 'accessibility modulated by',
            'logfc': float(logfc),
            'jsd': float(jsd),
            'active_allele_quantile': float(active_allele_quantile),
            'in_peak': parse_bool(in_peak),
        }
        if self.validate:
            self.validate_doc(props)
        self.writer.write(json.dumps(props) + '\n')

    def write_missing_variants(self, rows_by_variant_id, loaded_variants):
        for variant_id, _row in rows_by_variant_id:
            if variant_id in loaded_variants or variant_id in self.written_variant_keys:
                continue
            self.written_variant_keys.add(variant_id)
            variant_props, skipped = load_variant(variant_id)
            if variant_props:
                variant_props.update({
                    'source': VarScore.SOURCE,
                    'source_url': self.source_url,
                    'files_filesets': f'files_filesets/{self.file_accession}',
                })
                if self.validate:
                    self.validate_doc(variant_props)
                self.writer.write(json.dumps(variant_props) + '\n')
            elif skipped:
                self.logger.warning(
                    f"Invalid variant: {skipped['variant_id']} - {skipped['reason']}")
