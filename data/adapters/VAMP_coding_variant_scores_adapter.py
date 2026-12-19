import csv
import json
import gzip
import re
from typing import Optional

from adapters.archive_utils import get_file_accession
from adapters.base import BaseAdapter
from adapters.helpers import bulk_query_coding_variants_in_arangodb, bulk_query_coding_variants_from_hgvsc_in_arangodb, get_file_fileset_by_accession_in_arangodb
from adapters.ontology_term_validator import OntologyTermValidator
from adapters.writer import Writer

# Example line from file from CYP2C19 VAMP-seq (IGVFFI0629IIQU.tsv.gz):
# variant	score	standard_error	rep1_score	rep2_score	rep3_score
# ENSP00000360372.3:p.Ala103Cys	0.902654998066618	0.0551255935523091	0.79741948771822	0.983743944202336	0.926801562279298

# Example line from file from F9 VAMP-seq(MultiSTEP) (IGVFFI8987JRZH.tsv.gz)
# variant	score	standard_error	rep1_tile1_score	rep1_tile2_score	rep1_tile3_score	rep2_tile1_score	rep2_tile2_score	rep2_tile3_score	rep3_tile1_score	rep3_tile2_score	rep3_tile3_score
# ENSP00000218099.2:p.Ile334Val	1.0288110839938078	0.07662282613325597			0.9213742806403278			0.9878924294091088			1.1771665419319868

# Example line from TSC2 VAMP-seq (IGVFFI9747KART.tsv.gz) - replicate columns unsuffixed
# ("rep1"/"rep2"/"rep3" instead of "rep1_score"/etc.) and a "functional_class" column, both
# normalized on load via FIELD_NAME_OVERRIDES / STRING_FIELDS below.
# variant	score	standard_error	rep1	rep2	rep3	functional_class
# ENSP00000219476.3:p.Ala1617Cys	1.09621339645038	0.0421330748780489	1.09689940106517	1.13799928027744	1.05374150800851	functionally_normal

# Note: parsing phenotype term from input arg for now, possible to query it from funcional_assay_mechanisms
# An extra set of coding variants for VAMP-seq (e.g. aa changes to Ter requiring multiple bases & synonymous variants) are loaded from data/data_loading_support_files/map_VAMP_synonmous_variants.py


class VAMPAdapter(BaseAdapter):
    ALLOWED_LABELS = ['coding_variants_phenotypes']
    SOURCE = 'IGVF'
    LABEL = 'protein variant effect'
    PHENOTYPE_EDGE_NAME = 'mutational effect'
    PHENOTYPE_EDGE_INVERSE_NAME = 'altered due to mutation'
    CHUNK_SIZE = 1000
    # some VAMP-seq files spell replicate columns without the "_score" suffix - normalize to
    # match every other VAMP-seq file's column naming.
    FIELD_NAME_OVERRIDES = {'rep1': 'rep1_score',
                            'rep2': 'rep2_score', 'rep3': 'rep3_score'}
    # functional_class (functionally_normal / functionally_abnormal / indeterminate) is a
    # categorical call, not a score - every other column loaded here is numeric.
    STRING_FIELDS = ['functional_class']

    def __init__(self, filepath, label='coding_variants_phenotypes', phenotype_term=None, writer: Optional[Writer] = None, validate=False, **kwargs):
        self.file_accession = get_file_accession(filepath)
        self.source_url = 'https://data.igvf.org/tabular-files/' + self.file_accession
        self.phenotype_term = phenotype_term
        self.ontology_term_validator = OntologyTermValidator()

        super().__init__(filepath, label, writer, validate)

    def _get_schema_type(self):
        """Return schema type."""
        return 'edges'

    def _get_collection_name(self):
        """Get collection name."""
        return 'coding_variants_phenotypes'

    def process_coding_variant_phenotype_chunk(self, chunk, type='hgvsp'):
        skipped_coding_variants = []
        if type in ['hgvsp', 'Met1']:
            mapped_coding_variants = bulk_query_coding_variants_in_arangodb(
                [(row[0].split(':')[0].split('.')[0], row[0].split(':')[1].strip()) for row in chunk])
        elif type == 'hgvsc':  # query from hgvsc at transcript level
            mapped_coding_variants = bulk_query_coding_variants_from_hgvsc_in_arangodb(
                [(row[0].split(':')[0].split('.')[0], row[0].split(':')[1].strip()) for row in chunk])
        else:
            self.logger.error('Invalid type in bulk coding variants query.')
            return

        for row in chunk:
            query_pair = (row[0].split(':')[0].split('.')[
                0], row[0].split(':')[1].strip())
            if query_pair not in mapped_coding_variants:
                self.logger.error(
                    f'ERROR: {row[0]} not found in coding variants collection')
                skipped_coding_variants.append(row[0])
            else:
                coding_variant_ids = mapped_coding_variants[query_pair]
                for coding_variant_id in coding_variant_ids:
                    edge_key = coding_variant_id + '_' + \
                        self.phenotype_term + '_' + self.file_accession
                    _props = {
                        '_key': edge_key,
                        '_from': 'coding_variants/' + coding_variant_id,
                        '_to': 'ontology_terms/' + self.phenotype_term,
                        'source': self.SOURCE,
                        'source_url': self.source_url,
                        'name': self.PHENOTYPE_EDGE_NAME,
                        'inverse_name': self.PHENOTYPE_EDGE_INVERSE_NAME,
                        'files_filesets': 'files_filesets/' + self.file_accession,
                        'method': self.file_fileset['method'],
                        'class': self.file_fileset['class'],
                        'label': VAMPAdapter.LABEL,
                        'biological_context': self.file_fileset['simple_sample_summaries'][0],
                        'biosample_term': self.file_fileset['samples'][0]
                    }
                    for i, value in enumerate(row[1:], 1):
                        prop = {}
                        field = self.FIELD_NAME_OVERRIDES.get(
                            self.header[i], self.header[i])
                        if field in self.STRING_FIELDS:
                            prop[field] = value if value != '' else None
                        else:
                            prop[field] = float(value) if value != '' else None
                        _props.update(prop)

                    if self.validate:
                        self.validate_doc(_props)

                    self.writer.write(json.dumps(_props))
                    self.writer.write('\n')

        if skipped_coding_variants:
            with open(f'./skipped_coding_variants_{self.file_accession}.txt', 'a') as skipped_list:
                for skipped in skipped_coding_variants:
                    skipped_list.write(skipped + '\n')

    def parse(self):
        # process those rows all together at the end (arango query is different from hgvsp rows)
        hgvsc_rows = []
        met1_rows = []
        pattern_Met1 = re.compile(r'p\.Met1[A-Za-z]{3}')
        self.file_fileset = get_file_fileset_by_accession_in_arangodb(
            self.file_accession)

        if not self.ontology_term_validator.ensure(self.phenotype_term):
            self.ontology_term_validator.log()
            return

        with gzip.open(self.filepath, 'rt') as vamp_file:
            vamp_csv = csv.reader(vamp_file, delimiter='\t')
            self.header = next(vamp_csv)
            chunk = []

            self.writer.add_tag('portal_accessions', self.file_accession)
            file_set_accession = self.file_fileset.get('file_set_id')
            if file_set_accession:
                self.writer.add_tag('portal_accessions', file_set_accession)
            for i, row in enumerate(vamp_csv, 1):
                # transcript level scores e.g. ENST00000371321.9:c.948C>T
                if row[0].startswith('ENST'):
                    hgvsc_rows.append(row)
                # special query for Met1 case (aa alt not in _keys)
                elif pattern_Met1.search(row[0]):
                    met1_rows.append(row)
                else:
                    chunk.append(row)
                if len(chunk) % self.CHUNK_SIZE == 0:
                    if self.label == 'coding_variants_phenotypes':
                        self.process_coding_variant_phenotype_chunk(chunk)
                    chunk = []

            if chunk != []:
                if self.label == 'coding_variants_phenotypes':
                    self.process_coding_variant_phenotype_chunk(chunk)

            self.process_coding_variant_phenotype_chunk(
                hgvsc_rows, type='hgvsc')

            self.process_coding_variant_phenotype_chunk(met1_rows, type='Met1')
