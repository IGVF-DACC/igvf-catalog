from unittest.mock import patch, mock_open
from adapters.writer import SpyWriter
import json
from adapters.SGE_variant_phenotype_adapter import SGE
from adapters.ontology_term_validator import OntologyTermValidator
import pytest

from adapters.helpers import CHR_MAP


# mock load_variant so tests don't need seqrepo: SNVs map straight to spdi, all deletions normalize to DELETION_SPDI
@pytest.fixture(autouse=True)
def mock_load_variant():
    def load_variant(variant_id):
        chr, pos, ref, alt = variant_id.split('-')
        if len(ref) == 1 and len(alt) == 1:
            spdi = f"{CHR_MAP['GRCh38'][chr]}:{int(pos) - 1}:{ref}:{alt}"
        else:
            spdi = DELETION_SPDI
        _, spdi_pos, spdi_ref, spdi_alt = spdi.split(':')
        return {
            '_key': spdi,
            'name': spdi,
            'chr': chr,
            'pos': int(spdi_pos),
            'ref': spdi_ref,
            'alt': spdi_alt,
            'variation_type': 'SNP' if len(ref) == len(alt) else 'deletion',
            'spdi': spdi,
            'hgvs': 'NC_000016.10:g.' + pos,
            'organism': 'Homo sapiens'
        }, None

    with patch('adapters.SGE_variant_phenotype_adapter.load_variant', side_effect=load_variant) as m:
        yield m


# mock get_file_fileset_by_accession_in_arangodb so files_fileset data change will not affect the test
@pytest.fixture
def mock_file_fileset():
    """Fixture to mock get_file_fileset_by_accession_in_arangodb function."""
    with patch('adapters.SGE_variant_phenotype_adapter.get_file_fileset_by_accession_in_arangodb') as mock_get_file_fileset:
        mock_get_file_fileset.return_value = {
            'method': 'SGE',
            'class': 'observed data',
            'simple_sample_summaries': ['HAP-1'],
            'samples': ['ontology_terms/EFO_0007598']
        }
        yield mock_get_file_fileset


@pytest.fixture
def mock_ontology_term_validator():
    with patch('adapters.SGE_variant_phenotype_adapter.OntologyTermValidator') as MockValidator:
        MockValidator.normalize_term_key = staticmethod(
            OntologyTermValidator.normalize_term_key)
        mock_validator = MockValidator.return_value
        mock_validator.validate.return_value = True
        mock_validator.ensure.return_value = True
        yield mock_validator


SAMPLE_TSV = (
    'chrom\tpos\tref\talt\texon\ttarget\tconsequence\tscore\tstandard_error\t95_ci_upper\t95_ci_lower\tamino_acid_change\thgvs_p\thgvs_c\thgvs_g\tCDS_position\tcDNA_position\tfunctional_consequence\tgmm_density_abnormal\tgmm_density_normal\tvariant_qc_flag\tRNA_score\n'
    'chr16\t23603562\tG\tA\tPALB2_X13\tPALB2_X13A\tmissense_variant\t-0.140561\t0.0469519\t-0.0485354\t-0.232587\tP1153L\tENSP00000261584.4:p.Pro1153Leu\tENST00000261584.9:c.3458C>T\tNC_000016.10:g.23603562G>A\t3458\t3611\tfunctionally_abnormal\t0.987\t0.013\tPASS\t-0.0790115\n'
    'chr16\t23603460\tTATG\tT\tPALB2_X13\tPALB2_X13B\tinframe_indel\t0.0138517\t0.0226727\t0.0582902\t-0.0305869\tS1186-1187/\tENSP00000261584.4:p.Ser1186del\tENST00000261584.9:c.3557_3559del\tNC_000016.10:g.23603462_23603464del\t3557-3559\t3710-3712\tfunctionally_normal\t0.0106379\t0.989362\tPASS\t\n'
)

DELETION_SPDI = 'NC_000016.10:23603460:ATG:'
DELETION_CODING_VARIANT_KEY = 'PALB2_ENST00000261584_p.Ser1186del_c.3557_3559del'


@patch('adapters.SGE_variant_phenotype_adapter.bulk_check_variants_in_arangodb', return_value=[])
@patch('gzip.open', new_callable=mock_open, read_data=SAMPLE_TSV)
def test_process_file_variants(mock_gzip_open, mock_bulk_check, mock_file_fileset):
    writer = SpyWriter()
    adapter = SGE('IGVFFI2810SLAX.tsv.gz', label='variants',
                  writer=writer, validate=True)
    adapter.process_file()

    first_item = json.loads(writer.contents[0])
    assert len(writer.contents) > 0
    assert first_item['_key'] == 'NC_000016.10:23603561:G:A'
    assert first_item['source'] == 'IGVF'
    assert first_item['source_url'] == 'https://data.igvf.org/tabular-files/IGVFFI2810SLAX'
    assert first_item['files_filesets'] == 'files_filesets/IGVFFI2810SLAX'


@patch('adapters.SGE_variant_phenotype_adapter.bulk_check_variants_in_arangodb', return_value=[])
@patch('gzip.open', new_callable=mock_open, read_data=SAMPLE_TSV)
def test_process_file_variants_phenotypes(
        mock_gzip_open, mock_bulk_check, mock_file_fileset,
        mock_ontology_term_validator):
    writer = SpyWriter()
    adapter = SGE('IGVFFI2810SLAX.tsv.gz',
                  label='variants_phenotypes', writer=writer, validate=True)
    adapter.process_file()

    first_item = json.loads(writer.contents[0])
    assert len(writer.contents) > 0
    assert first_item['_key'] == 'NC_000016.10:23603561:G:A_' + \
        SGE.PHENOTYPE_TERM + '_IGVFFI2810SLAX'
    assert first_item['source'] == 'IGVF'
    assert first_item['source_url'] == 'https://data.igvf.org/tabular-files/IGVFFI2810SLAX'
    assert first_item['files_filesets'] == 'files_filesets/IGVFFI2810SLAX'
    assert first_item['protein_id'] == 'ENSP00000261584'

    deletion_item = json.loads(writer.contents[2])
    assert deletion_item['_key'] == DELETION_SPDI + '_' + \
        SGE.PHENOTYPE_TERM + '_IGVFFI2810SLAX'
    assert deletion_item['_from'] == 'variants/' + DELETION_SPDI
    assert deletion_item['consequence'] == 'inframe_indel'
    assert deletion_item['CDS_position'] == '3557-3559'
    assert deletion_item['hgvsp'] == 'ENSP00000261584.4:p.Ser1186del'
    assert deletion_item['RNA_score'] is None


@patch('adapters.SGE_variant_phenotype_adapter.bulk_check_variants_in_arangodb', return_value=[])
@patch('gzip.open', new_callable=mock_open, read_data=SAMPLE_TSV)
def test_process_file_coding_variants_phenotypes(
        mock_gzip_open, mock_bulk_check, mock_file_fileset,
        mocker, mock_ontology_term_validator):
    mocker.patch.object(
        SGE,
        'validate_coding_variant',
        return_value='dummy_coding_variant_key'  # Mocked coding variant ID
    )
    writer = SpyWriter()
    adapter = SGE('IGVFFI2810SLAX.tsv.gz',
                  label='coding_variants_phenotypes', writer=writer, validate=True)
    adapter.process_file()

    first_item = json.loads(writer.contents[0])
    assert len(writer.contents) > 0
    assert first_item['_key'] == 'dummy_coding_variant_key_' + \
        SGE.PHENOTYPE_TERM + '_IGVFFI2810SLAX'
    assert first_item['_from'] == 'coding_variants/dummy_coding_variant_key'
    assert first_item['_to'] == 'ontology_terms/' + SGE.PHENOTYPE_TERM
    assert first_item['variants'] == 'variants/NC_000016.10:23603561:G:A'
    assert first_item['source'] == 'IGVF'
    assert first_item['source_url'] == 'https://data.igvf.org/tabular-files/IGVFFI2810SLAX'
    assert first_item['files_filesets'] == 'files_filesets/IGVFFI2810SLAX'
    assert first_item['name'] == SGE.CODING_VARIANTS_PHENOTYPES_COLLECTION_NAME
    assert first_item['inverse_name'] == SGE.CODING_VARIANTS_PHENOTYPES_COLLECTION_INVERSE_NAME
    assert first_item['exon'] == 'PALB2_X13'
    assert first_item['target'] == 'PALB2_X13A'
    assert first_item['consequence'] == 'missense_variant'
    assert first_item['score'] == -0.140561
    assert first_item['standard_error'] == 0.0469519
    assert first_item['95_ci_upper'] == -0.0485354
    assert first_item['95_ci_lower'] == -0.232587
    assert first_item['amino_acid_change'] == 'P1153L'
    assert first_item['hgvsp'] == 'ENSP00000261584.4:p.Pro1153Leu'
    assert first_item['functional_consequence'] == 'functionally_abnormal'
    assert first_item['hgvsc'] == 'ENST00000261584.9:c.3458C>T'
    assert first_item['hgvsg'] == 'NC_000016.10:g.23603562G>A'
    assert first_item['CDS_position'] == '3458'
    assert first_item['cDNA_position'] == '3611'
    assert first_item['gmm_density_abnormal'] == 0.987
    assert first_item['gmm_density_normal'] == 0.013
    assert first_item['variant_qc_flag'] == 'PASS'
    assert first_item['RNA_score'] == -0.0790115
    assert 'functional_consequence_zscore' not in first_item

    # deletion links to the coding variant created by this adapter, no lookup needed
    deletion_item = json.loads(writer.contents[2])
    assert deletion_item['_from'] == 'coding_variants/' + \
        DELETION_CODING_VARIANT_KEY
    assert deletion_item['variants'] == 'variants/' + DELETION_SPDI
    assert deletion_item['_key'] == DELETION_CODING_VARIANT_KEY + '_' + \
        SGE.PHENOTYPE_TERM + '_IGVFFI2810SLAX'
    assert len(writer.contents) == 4
    assert SGE.validate_coding_variant.call_count == 1  # SNV only


def test_invalid_label(mock_file_fileset):
    writer = SpyWriter()
    with pytest.raises(ValueError):
        adapter = SGE('IGVFFI2810SLAX.tsv.gz',
                      label='invalid_label', writer=writer, validate=True)


def test_validate_doc_invalid(mock_file_fileset):
    writer = SpyWriter()
    adapter = SGE('IGVFFI2810SLAX.tsv.gz',
                  label='variants_phenotypes', writer=writer, validate=True)
    invalid_doc = {
        'invalid_field': 'invalid_value',
        'another_invalid_field': 123
    }
    with pytest.raises(ValueError):
        adapter.validate_doc(invalid_doc)


# same deletion assayed in two overlapping targets with different anchor bases -> one spdi
OVERLAPPING_TARGETS_TSV = SAMPLE_TSV + (
    'chr16\t23603461\tATGA\tA\tPALB2_X13\tPALB2_X13C\tinframe_indel\t0.02\t0.01\t0.04\t0.0\tS1186-1187/\tENSP00000261584.4:p.Ser1186del\tENST00000261584.9:c.3557_3559del\tNC_000016.10:g.23603462_23603464del\t3557-3559\t3710-3712\tfunctionally_normal\t0.01\t0.99\tPASS\t\n'
)


@patch('adapters.SGE_variant_phenotype_adapter.bulk_check_variants_in_arangodb', return_value=[])
@patch('gzip.open', new_callable=mock_open, read_data=OVERLAPPING_TARGETS_TSV)
def test_overlapping_targets_get_unique_edge_keys(
        mock_gzip_open, mock_bulk_check, mock_file_fileset,
        mock_ontology_term_validator):
    writer = SpyWriter()
    adapter = SGE('IGVFFI2810SLAX.tsv.gz',
                  label='variants_phenotypes', writer=writer, validate=True)
    adapter.process_file()

    keys = [json.loads(c)['_key'] for c in writer.contents if c != '\n']
    assert len(keys) == 3
    assert len(set(keys)) == 3
    # the SNV keeps the plain key; only the duplicated deletion gets the target appended
    assert keys[0] == 'NC_000016.10:23603561:G:A_' + \
        SGE.PHENOTYPE_TERM + '_IGVFFI2810SLAX'
    base = DELETION_SPDI + '_' + SGE.PHENOTYPE_TERM + '_IGVFFI2810SLAX'
    assert keys[1:] == [base + '_PALB2_X13B', base + '_PALB2_X13C']


@patch('adapters.SGE_variant_phenotype_adapter.bulk_check_variants_in_arangodb', return_value=[])
@patch('gzip.open', new_callable=mock_open, read_data=OVERLAPPING_TARGETS_TSV)
def test_variants_deduplicated(mock_gzip_open, mock_bulk_check, mock_file_fileset, mock_load_variant):
    writer = SpyWriter()
    adapter = SGE('IGVFFI2810SLAX.tsv.gz', label='variants',
                  writer=writer, validate=True)
    adapter.process_file()
    # 1 SNV + 1 deletion (2 rows, same spdi) -> each variant written once
    keys = [json.loads(c)['_key'] for c in writer.contents if c != '\n']
    assert keys == ['NC_000016.10:23603561:G:A', DELETION_SPDI]
    assert mock_load_variant.call_count == 3


@patch('adapters.SGE_variant_phenotype_adapter.bulk_check_variants_in_arangodb', return_value=[])
@patch('gzip.open', new_callable=mock_open, read_data=SAMPLE_TSV)
def test_invalid_variants_skipped(mock_gzip_open, mock_bulk_check, mock_file_fileset, mock_load_variant,
                                  mock_ontology_term_validator):
    # deletion fails ref allele validation -> no variant, no edge
    mock_load_variant.side_effect = lambda variant_id: (
        ({}, {'variant_id': variant_id, 'reason': 'Ref allele mismatch'}) if variant_id.startswith('chr16-23603460')
        else ({'_key': 'NC_000016.10:23603561:G:A', 'spdi': 'NC_000016.10:23603561:G:A'}, None))
    writer = SpyWriter()
    adapter = SGE('IGVFFI2810SLAX.tsv.gz', label='variants_phenotypes',
                  writer=writer, validate=True)
    adapter.process_file()
    docs = [json.loads(c) for c in writer.contents if c != '\n']
    assert [d['_from'] for d in docs] == ['variants/NC_000016.10:23603561:G:A']


@patch('adapters.SGE_variant_phenotype_adapter.get_protein_name_by_protein_id_in_arangodb', return_value='PALB2_HUMAN')
@patch('adapters.SGE_variant_phenotype_adapter.bulk_check_variants_in_arangodb', return_value=[])
@patch('gzip.open', new_callable=mock_open, read_data=OVERLAPPING_TARGETS_TSV)
def test_process_file_coding_variants(mock_gzip_open, mock_bulk_check, mock_protein_name, mock_file_fileset):
    writer = SpyWriter()
    adapter = SGE('IGVFFI2810SLAX.tsv.gz', label='coding_variants',
                  writer=writer, validate=True)
    adapter.process_file()

    docs = [json.loads(c) for c in writer.contents if c != '\n']
    # SNV coding variants come from dbNSFP; the deletion in two overlapping targets is written once
    assert docs == [{
        '_key': DELETION_CODING_VARIANT_KEY,
        'name': DELETION_CODING_VARIANT_KEY,
        'aapos': 1186,
        'gene_name': 'PALB2',
        'protein_name': 'PALB2_HUMAN',
        'protein_id': 'ENSP00000261584',
        'hgvsp': 'p.Ser1186del',
        'hgvsc': 'c.3557_3559del',
        'transcript_id': 'ENST00000261584',
        'source': 'IGVF',
        'source_url': 'https://data.igvf.org/tabular-files/IGVFFI2810SLAX'
    }]


@patch('adapters.SGE_variant_phenotype_adapter.get_protein_name_by_protein_id_in_arangodb', return_value='PALB2_HUMAN')
@patch('adapters.SGE_variant_phenotype_adapter.bulk_check_variants_in_arangodb', return_value=[])
@patch('gzip.open', new_callable=mock_open, read_data=OVERLAPPING_TARGETS_TSV)
def test_process_file_variants_coding_variants(mock_gzip_open, mock_bulk_check, mock_protein_name, mock_file_fileset):
    writer = SpyWriter()
    adapter = SGE('IGVFFI2810SLAX.tsv.gz', label='variants_coding_variants',
                  writer=writer, validate=True)
    adapter.process_file()

    docs = [json.loads(c) for c in writer.contents if c != '\n']
    assert len(docs) == 1
    assert docs[0]['_key'] == DELETION_SPDI + '_' + DELETION_CODING_VARIANT_KEY
    assert docs[0]['_from'] == 'variants/' + DELETION_SPDI
    assert docs[0]['_to'] == 'coding_variants/' + DELETION_CODING_VARIANT_KEY
    assert docs[0]['pos'] == 23603460
    assert docs[0]['ref'] == 'ATG'
    assert docs[0]['alt'] == ''


@pytest.mark.parametrize('hgvs_p,hgvs_c,consequence,expected_key,expected_name,expected_aapos', [
    ('ENSP00000369497.3:p.Leu98_Asp99delinsTer', 'ENST00000380152.8:c.294_296del', 'stop_gained',
     'BRCA2_ENST00000380152_p.Leu98_Asp99delins*_c.294_296del', 'BRCA2_ENST00000380152_p.Leu98_Asp99delins*_c.294_296del', 98),
    ('ENSP00000369497.3:p.Met1?', 'ENST00000380152.8:c.1_3del', 'start_lost',
     'BRCA2_ENST00000380152_p.Met1!_c.1_3del', 'BRCA2_ENST00000380152_p.Met1?_c.1_3del', 1),
    ('', 'ENST00000380152.8:c.68-1_69del', 'splice_site_variant',
     'BRCA2_ENST00000380152__NC_000013.11:g.32319076_32319078del_splicing',
     'BRCA2_ENST00000380152__NC_000013.11:g.32319076_32319078del_splicing', -1),
])
def test_build_deletion_coding_variant(hgvs_p, hgvs_c, consequence, expected_key, expected_name, expected_aapos, mock_file_fileset):
    adapter = SGE('IGVFFI2810SLAX.tsv.gz',
                  label='coding_variants', writer=SpyWriter())
    row = {'exon': 'BRCA2_X3', 'hgvs_p': hgvs_p, 'hgvs_c': hgvs_c, 'consequence': consequence,
           'hgvs_g': 'NC_000013.11:g.32319076_32319078del'}
    cv = adapter.build_deletion_coding_variant(
        row, 'ENSP00000369497', 'BRCA2_HUMAN')
    assert cv['_key'] == expected_key
    assert cv['name'] == expected_name
    assert cv['aapos'] == expected_aapos
    assert cv['hgvsp'] == (hgvs_p.split(
        ':')[1].replace('Ter', '*') if hgvs_p else None)


def test_build_deletion_coding_variant_skips_non_coding_rows(mock_file_fileset):
    adapter = SGE('IGVFFI2810SLAX.tsv.gz',
                  label='coding_variants', writer=SpyWriter())
    row = {'exon': 'BRCA2_X3', 'hgvs_p': '', 'hgvs_c': 'ENST00000380152.8:c.68-7_68-5del',
           'consequence': 'intron_variant', 'hgvs_g': 'NC_000013.11:g.32319070_32319072del'}
    assert adapter.build_deletion_coding_variant(
        row, 'ENSP00000369497', 'BRCA2_HUMAN') is None
