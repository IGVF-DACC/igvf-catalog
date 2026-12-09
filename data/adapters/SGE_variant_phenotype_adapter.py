import collections
import csv
import re
import json
import gzip
import requests
from typing import Optional

from adapters.archive_utils import get_file_accession
from adapters.base import BaseAdapter
from adapters.helpers import (
    bulk_check_variants_in_arangodb, build_variant_coding_variant_key, load_variant,
    get_file_fileset_by_accession_in_arangodb, get_protein_name_by_protein_id_in_arangodb, split_spdi
)
from adapters.ontology_term_validator import OntologyTermValidator
from adapters.writer import Writer

# Example rows from SGE file (IGVFFI4965DIZV.tsv.gz)
# chrom	pos	ref	alt	exon	target	consequence	score	standard_error	95_ci_upper	95_ci_lower	amino_acid_change	hgvs_p	hgvs_c	hgvs_g	CDS_position	cDNA_position	functional_consequence	gmm_density_abnormal	gmm_density_normal	variant_qc_flag	RNA_score
# chr16	23603463	G	A	PALB2_X13	PALB2_X13B	missense_variant	0.0053805	0.0234829	0.0514069	-0.0406459	S1186L	ENSP00000261584.4:p.Ser1186Leu	ENST00000261584.9:c.3557C>T	NC_000016.10:g.23603463G>A	3557	3710	functionally_normal	0.00942213	0.990578	PASS	-0.0790115
# chr16	23603460	TATG	T	PALB2_X13	PALB2_X13B	inframe_indel	0.0138517	0.0226727	0.0582902	-0.0305869	S1186-1187/	ENSP00000261584.4:p.Ser1186del	ENST00000261584.9:c.3557_3559del	NC_000016.10:g.23603462_23603464del	3557-3559	3710-3712	functionally_normal	0.0106379	0.989362	PASS
#
# Besides SNVs, the files contain deletions in left-anchored VCF style (e.g. TATG>T above),
# which are validated and normalized to SPDI with helpers.load_variant before loading.
#
# SNV coding variants are already in the catalog (enumerated from dbNSFP), and coding_variants_phenotypes edges are
# linked to them. Coding variants for deletions are not, so the coding_variants and variants_coding_variants labels
# create them from the deletion rows, keyed in the same style as dbNSFP coding variants, e.g.
#   BRCA2_ENST00000380152_p.Leu24del_c.70_72del
#   BRCA2_ENST00000380152__NC_000013.11:g.32319076_32319078del_splicing (splice site deletion without hgvs_p)


class SGE(BaseAdapter):
    ALLOWED_LABELS = ['variants', 'variants_phenotypes', 'coding_variants',
                      'variants_coding_variants', 'coding_variants_phenotypes']
    SOURCE = 'IGVF'
    PHENOTYPE_TERM = 'NCIT_C16407'
    # genomic coordinates are captured in the variant id, no need to load them as edge properties
    VARIANT_FIELDS = ['chrom', 'pos', 'ref', 'alt']
    FLOAT_FIELDS = ['score', 'standard_error', '95_ci_upper', '95_ci_lower',
                    'gmm_density_abnormal', 'gmm_density_normal', 'RNA_score']
    # '---' is used for empty amino_acid_change, '-' for empty CDS_position / cDNA_position
    NULL_VALUES = ('', '---', '-')
    VARIANTS_PHENOTYPES_COLLECTION_NAME = 'mutational effect'
    VARIANTS_PHENOTYPES_COLLECTION_INVERSE_NAME = 'altered due to mutation'
    CODING_VARIANTS_PHENOTYPES_COLLECTION_NAME = 'mutational effect'
    CODING_VARIANTS_PHENOTYPES_COLLECTION_INVERSE_NAME = 'altered due to mutation'
    COLLECTION_LABEL = 'protein variant effect'
    # the source file's header spells these columns "hgvs_p" / "hgvs_c" / "hgvs_g", but every other
    # coding-variant collection (DbNSFP, ESM-1v, MutPred2) uses "hgvsp" / "hgvsc" - rename on load so the KG is consistent.
    FIELD_NAME_OVERRIDES = {'hgvs_p': 'hgvsp',
                            'hgvs_c': 'hgvsc', 'hgvs_g': 'hgvsg'}

    def __init__(self, filepath, label='variants_phenotypes', writer: Optional[Writer] = None, validate=False, **kwargs):
        self.ontology_term_validator = OntologyTermValidator()
        self.file_accession = get_file_accession(filepath)
        self.source_url = 'https://data.igvf.org/tabular-files/' + self.file_accession
        super().__init__(filepath, label, writer, validate)
        # None if the files_filesets record is not loaded yet
        self.file_fileset = get_file_fileset_by_accession_in_arangodb(
            self.file_accession) or {}

    def _get_schema_type(self):
        """Return schema type based on label."""
        if self.label in ['variants', 'coding_variants']:
            return 'nodes'
        else:
            return 'edges'

    def _get_collection_name(self):
        """Get collection based on label."""
        # every label is named after the collection it loads
        return self.label

    def read_rows(self):
        # each SGE file has 800 ~ 13,000 variants in total -> feasible to keep them all in memory
        with gzip.open(self.filepath, 'rt') as sge_file:
            reader = csv.DictReader(sge_file, delimiter='\t')
            return list(reader)

    @staticmethod
    def is_snv(row):
        return len(row['ref']) == 1 and len(row['alt']) == 1

    def build_variant(self, row):
        # load_variant takes vcf style ids, e.g. chr16-23603460-TATG-T -> NC_000016.10:23603460:ATG:
        # returns the variant doc, or None if the ref allele doesn't match the reference genome
        variant_id = '-'.join([row['chrom'], row['pos'],
                              row['ref'], row['alt']])
        variant_props, skipped = load_variant(variant_id)
        if skipped:
            self.logger.warning(
                f"Invalid variant: {skipped['variant_id']} - {skipped['reason']}")
            return None
        return variant_props

    def validate_variants(self, spdis):
        self.logger.info(
            f'Validating all variants in {self.file_accession}...')
        # dict.fromkeys: dedupe while keeping file order
        valid_spdis = list(dict.fromkeys(
            spdi for spdi in spdis if spdi is not None))
        skipped_spdis = []

        loaded_spdis = set(bulk_check_variants_in_arangodb(valid_spdis))
        for i, spdi in enumerate(valid_spdis):
            if spdi not in loaded_spdis:
                self.logger.warning(f'Skipping {spdi} in row {str(i)}')
                skipped_spdis.append(spdi)
        self.logger.info(
            f'{len(loaded_spdis)} out of {len(valid_spdis)} variants are already loaded.')
        return skipped_spdis

    def validate_coding_variant(self, hgvs_p, spdi, protein_id=None, splice=False):
        query_url = f'https://catalog-api-dev.demo.igvf.org/api/variants/coding-variants?spdi={spdi}'
        coding_variant_key = []
        responses = None
        try:
            responses = requests.get(query_url).json()
            if not splice:
                ENSP_id, hgvsp = hgvs_p.split(':')
                ENSP_id = ENSP_id.split('.')[0]
                for r in responses:
                    if r['protein_id'] == ENSP_id:
                        # double check if hgvsp is the same as loaded from dbNSFP
                        if r['hgvsp'] == hgvsp.replace('Ter', '*'):
                            coding_variant_key.append(r['_id'])
            else:
                for r in responses:
                    if r['protein_id'] == protein_id:
                        # hgvsp is null, no need to check that field
                        coding_variant_key.append(r['_id'])
            if len(coding_variant_key) > 1:
                self.logger.warning(
                    f"Warning: {spdi} has multiple mappings to {hgvs_p}, {', '.join(coding_variant_key)}")
            if len(coding_variant_key) == 0:
                self.logger.error(
                    f'Error: No coding variant mapping to {spdi}')
                return coding_variant_key
        except Exception as e:
            self.logger.error(f'Error: {e}, response: {responses}')
            return None
        return coding_variant_key[0]

    @staticmethod
    def get_protein_id(rows):
        # get protein id from the first row with available hgvs_p e.g. ENSP00000261584.4:p.Pro1153Leu,
        # all rows in a single file should have the same protein id
        for row in rows:
            if row['hgvs_p']:
                return row['hgvs_p'].split(':')[0].split('.')[0]
        return None

    def get_score_props(self, row):
        props = {}
        for field, value in row.items():
            if field in self.VARIANT_FIELDS:
                continue
            key = self.FIELD_NAME_OVERRIDES.get(field, field)
            if value in self.NULL_VALUES:
                props[key] = None
            elif field in self.FLOAT_FIELDS:
                props[key] = float(value)
            else:
                props[key] = value
        return props

    @staticmethod
    def is_coding_variant_row(row):
        # rows linked to a coding variant: protein change available (excluding synonymous change like
        # ENSP00000261584.4:p.Arg1117=), or a splice site variant
        hgvs_p = row['hgvs_p']
        return bool(hgvs_p and '=' not in hgvs_p and row['consequence'] != 'synonymous_variant') \
            or row['consequence'] == 'splice_site_variant'

    def build_deletion_coding_variant(self, row, protein_id, protein_name):
        # coding variant for a non-SNV row, in the same format as coding variants from dbNSFP:
        # _key escapes characters not allowed in arangodb keys, name keeps the hgvs notation
        if not self.is_coding_variant_row(row) or not row['hgvs_c']:
            return None
        gene_name = row['exon'].split('_X')[0]
        transcript_id, hgvsc = row['hgvs_c'].split(':')
        transcript_id = transcript_id.split('.')[0]
        if row['hgvs_p']:
            # e.g. p.Leu24del, p.Leu98_Asp99delinsTer, p.Met1?, p.Ter778delextTer9; stop codon written as * like dbNSFP
            hgvsp = row['hgvs_p'].split(':')[1].replace('Ter', '*')
            name = '_'.join([gene_name, transcript_id, hgvsp, hgvsc])
            aapos = int(re.search(r'\d+', hgvsp).group())
        else:
            # splice site deletion, e.g. BRCA2_ENST00000380152__NC_000013.11:g.32319076_32319078del_splicing
            hgvsp = None
            name = '_'.join([gene_name, transcript_id, '',
                            row['hgvs_g'], 'splicing'])
            aapos = -1
        # '?' (e.g. p.Met1?) is not allowed in arangodb keys -> '!' as in dbNSFP Met1! keys
        key = name.replace('>', '-').replace('?', '!')
        return {
            '_key': key,
            'name': name,
            'aapos': aapos,
            'gene_name': gene_name,
            'protein_name': protein_name,
            'protein_id': protein_id,
            'hgvsp': hgvsp,
            'hgvsc': hgvsc,
            'transcript_id': transcript_id,
            'source': self.SOURCE,
            'source_url': self.source_url
        }

    def build_edge_key(self, from_key, spdi, row, spdi_counts):
        key = from_key + '_' + self.PHENOTYPE_TERM + '_' + self.file_accession
        if spdi_counts[spdi] > 1:
            key += '_' + row['target']
        return key

    def get_common_props(self):
        return {
            'source': self.SOURCE,
            'source_url': self.source_url,
            'files_filesets': 'files_filesets/' + self.file_accession,
            'method': self.file_fileset.get('method'),
            'class': self.file_fileset.get('class'),
            'label': self.COLLECTION_LABEL,
            'biosample_term': self.file_fileset.get('samples')[0] if self.file_fileset.get('samples') else None,
            'biological_context': self.file_fileset.get('simple_sample_summaries')[0] if self.file_fileset.get('simple_sample_summaries') else None,
        }

    def write_doc(self, props):
        if self.validate:
            self.validate_doc(props)
        self.writer.write(json.dumps(props))
        self.writer.write('\n')

    def parse(self):
        self.writer.add_tag('portal_accessions', self.file_accession)
        file_set_accession = self.file_fileset.get('file_set_id')
        if file_set_accession:
            self.writer.add_tag('portal_accessions', file_set_accession)

        rows = self.read_rows()
        variants = [self.build_variant(row) for row in rows]
        spdis = [variant['spdi'] if variant else None for variant in variants]
        invalid = sum(1 for spdi in spdis if spdi is None)
        if invalid:
            self.logger.warning(f'Skipping {invalid} invalid variants.')

        # check if all variants in file is already loaded, load the new ones
        skipped_spdis = set(self.validate_variants(spdis))
        if self.label == 'variants':
            for variant_props in {v['spdi']: v for v in variants if v and v['spdi'] in skipped_spdis}.values():
                variant_props.update({
                    'source': self.SOURCE,
                    'source_url': self.source_url,
                    'files_filesets': 'files_filesets/' + self.file_accession
                })
                self.write_doc(variant_props)
            return

        protein_id = self.get_protein_id(rows)
        if protein_id is None:
            self.logger.error(
                f'Error: unable to get protein id from the file.')
            return

        if self.label in ['coding_variants', 'variants_coding_variants']:
            self.write_deletion_coding_variants(
                rows, spdis, protein_id)
            return

        if not self.ontology_term_validator.ensure(self.PHENOTYPE_TERM):
            self.ontology_term_validator.log()
            return

        common_props = self.get_common_props()
        # the same deletion can be assayed in two overlapping SGE libraries (targets), written with
        # different anchor bases (e.g. TATA>T in BRCA2_X3B and ATAA>A in BRCA2_X3C) that normalize to
        # one spdi -> append target to the edge key for those rows so both measurements are kept
        spdi_counts = collections.Counter(spdis)
        for row, spdi in zip(rows, spdis):
            # only skip invalid variants - new variants loaded from this adapter will be included
            if spdi is None:
                continue

            if self.label == 'variants_phenotypes':
                props = {
                    '_key': self.build_edge_key(spdi, spdi, row, spdi_counts),
                    '_from': 'variants/' + spdi,
                    '_to': 'ontology_terms/' + self.PHENOTYPE_TERM,
                    'protein_id': protein_id,
                    **common_props,
                    'name': self.VARIANTS_PHENOTYPES_COLLECTION_NAME,
                    'inverse_name': self.VARIANTS_PHENOTYPES_COLLECTION_INVERSE_NAME
                }
                props.update(self.get_score_props(row))
                self.write_doc(props)

            elif self.label == 'coding_variants_phenotypes':
                if not self.is_coding_variant_row(row):
                    # no coding variants phenotype edge loading for other rows
                    continue
                hgvs_p = row['hgvs_p']
                if not self.is_snv(row):
                    # deletion coding variants are loaded by this adapter (coding_variants label),
                    # protein_name is not part of the key so no need to look it up here
                    coding_variant = self.build_deletion_coding_variant(
                        row, protein_id, None)
                    coding_variant_key = coding_variant['_key'] if coding_variant else None
                elif hgvs_p and '=' not in hgvs_p and row['consequence'] != 'synonymous_variant':
                    coding_variant_key = self.validate_coding_variant(
                        hgvs_p, spdi)
                else:
                    coding_variant_key = self.validate_coding_variant(
                        hgvs_p, spdi, protein_id, splice=True)
                if not coding_variant_key:
                    self.logger.warning(
                        f'Skipping coding variant phenotype edge to {spdi}')
                    continue

                props = {
                    '_key': self.build_edge_key(coding_variant_key, spdi, row, spdi_counts),
                    '_from': 'coding_variants/' + coding_variant_key,
                    '_to': 'ontology_terms/' + self.PHENOTYPE_TERM,
                    'variants': 'variants/' + spdi,
                    **common_props,
                    'name': self.CODING_VARIANTS_PHENOTYPES_COLLECTION_NAME,
                    'inverse_name': self.CODING_VARIANTS_PHENOTYPES_COLLECTION_INVERSE_NAME,
                }
                props.update(self.get_score_props(row))
                self.write_doc(props)

    def write_deletion_coding_variants(self, rows, spdis, protein_id):
        protein_name = get_protein_name_by_protein_id_in_arangodb(protein_id)
        if protein_name is None:
            self.logger.warning(
                f'No protein name found for {protein_id} in coding_variants.')
        written = set()
        for row, spdi in zip(rows, spdis):
            if self.is_snv(row) or spdi is None:
                continue
            coding_variant = self.build_deletion_coding_variant(
                row, protein_id, protein_name)
            if coding_variant is None:
                continue
            coding_variant_key = coding_variant['_key']
            if self.label == 'coding_variants':
                # the same deletion can be in two overlapping targets -> write once
                if coding_variant_key in written:
                    continue
                written.add(coding_variant_key)
                self.write_doc(coding_variant)
            else:
                edge_key = build_variant_coding_variant_key(
                    spdi, coding_variant_key)
                if edge_key in written:
                    continue
                written.add(edge_key)
                chr, pos, ref, alt = split_spdi(spdi)
                self.write_doc({
                    '_key': edge_key,
                    '_from': 'variants/' + spdi,
                    '_to': 'coding_variants/' + coding_variant_key,
                    'name': 'codes for',
                    'inverse_name': 'encoded by',
                    'chr': chr,
                    'pos': pos,  # 0-indexed
                    'ref': ref,
                    'alt': alt,
                    'label': 'codes for',
                    'source': self.SOURCE,
                    'source_url': self.source_url
                })
        self.logger.info(
            f'Wrote {len(written)} {self.label} records for deletions.')
