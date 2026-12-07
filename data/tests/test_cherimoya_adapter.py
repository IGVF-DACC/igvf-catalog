import json
from unittest.mock import patch

import pytest

from adapters.cherimoya_adapter import Cherimoya
from adapters.writer import SpyWriter

VARSCORE_FIXTURE = './tests/fixtures/IGVFFI0144PPVX.varscore.chr11.sample.tsv'
CHERIMOYA_FIXTURE = './tests/fixtures/IGVFFI7556KRZO.cherimoya.chr11.sample.tsv'
METADATA_FIXTURE = './tests/fixtures/IGVFFI1197KNYZ.cherimoya.metadata.sample.tsv'

# Same fixtures as test_varscore_adapter.py (see its comment for why only V1/V4
# survive the intersection).
V1 = 'NC_000011.10:61477:G:A'
V4 = 'NC_000011.10:90000:T:C'


@pytest.fixture
def mock_file_fileset():
    with patch('adapters.cherimoya_adapter.get_file_fileset_by_accession_in_arangodb') as mock:
        mock.return_value = {'method': 'Cherimoya', 'class': 'prediction',
                             'file_set_id': 'IGVFDS8138DHCS'}
        yield mock


@pytest.fixture
def mock_bulk_check_variants():
    with patch('adapters.cherimoya_adapter.bulk_check_variants_in_arangodb') as mock:
        mock.side_effect = lambda variant_ids, **kwargs: set(variant_ids)
        yield mock


@pytest.fixture
def mock_bulk_check_genomic_elements():
    with patch('adapters.cherimoya_adapter.bulk_check_genomic_elements_in_arangodb') as mock:
        mock.side_effect = lambda keys: set(keys)
        yield mock


def make_adapter(label, writer, validate=True):
    return Cherimoya(
        filepath=CHERIMOYA_FIXTURE,
        label=label,
        writer=writer,
        reference_filepath=METADATA_FIXTURE,
        comparing_method_filepath=VARSCORE_FIXTURE,
        validate=validate,
    )


def test_genomic_element_nodes_only_for_the_intersected_and_not_yet_loaded_variants(
        mock_file_fileset):
    with patch('adapters.cherimoya_adapter.bulk_check_genomic_elements_in_arangodb',
               return_value=set()) as mock_check:
        writer = SpyWriter()
        make_adapter('genomic_element', writer).process_file()
        docs = [json.loads(doc) for doc in writer.contents]

    assert {doc['_key'] for doc in docs} == {
        'variant_window_chr11_60977_61978_GRCh38',
        'variant_window_chr11_89500_90501_GRCh38',
    }
    mock_check.assert_called_once()
    assert set(mock_check.call_args[0][0]) == {
        'variant_window_chr11_60977_61978_GRCh38',
        'variant_window_chr11_89500_90501_GRCh38',
    }
    v1_node = next(d for d in docs if d['_key'] ==
                   'variant_window_chr11_60977_61978_GRCh38')
    assert v1_node['chr'] == 'chr11'
    assert v1_node['start'] == 60977
    assert v1_node['end'] == 61978
    assert v1_node['type'] == 'accessible dna elements'
    assert v1_node['method'] == 'Cherimoya'
    assert v1_node['files_filesets'] == 'files_filesets/IGVFFI7556KRZO'


def test_genomic_element_nodes_already_loaded_are_not_re_emitted(mock_file_fileset):
    with patch('adapters.cherimoya_adapter.bulk_check_genomic_elements_in_arangodb',
               return_value={'variant_window_chr11_60977_61978_GRCh38'}):
        writer = SpyWriter()
        make_adapter('genomic_element', writer).process_file()
        docs = [json.loads(doc) for doc in writer.contents]

    assert {doc['_key'] for doc in docs} == {
        'variant_window_chr11_89500_90501_GRCh38'}


def test_edges_only_for_the_mutually_significant_pairs_and_point_at_varscores_window(
        mock_file_fileset, mock_bulk_check_variants, mock_bulk_check_genomic_elements):
    writer = SpyWriter()
    make_adapter('variant_genomic_element', writer).process_file()
    docs = [json.loads(doc) for doc in writer.contents]

    assert {doc['_from'] for doc in docs} == {
        f'variants/{V1}', f'variants/{V4}'}

    v1_edge = next(d for d in docs if d['_from'] == f'variants/{V1}')
    # Same key VarScoreAdapter's test asserts its genomic_element node gets, computed
    # independently from the variant's own SPDI - no cross-adapter coordination needed.
    assert v1_edge['_to'] == 'genomic_elements/variant_window_chr11_60977_61978_GRCh38'
    assert v1_edge['label'] == 'predicted variant effect on chromatin accessibility'
    assert v1_edge['method'] == 'Cherimoya'
    assert v1_edge['logfc'] == pytest.approx(0.35)
    assert v1_edge['reference_pred_log_counts'] == pytest.approx(4.6508)
    assert v1_edge['in_peak'] is True
    assert v1_edge['biological_context'] == 'Homo sapiens A549'
    assert v1_edge['biosample_term'] == 'ontology_terms/EFO_0001086'
    assert 'active_allele_quantile' not in v1_edge

    v4_edge = next(d for d in docs if d['_from'] == f'variants/{V4}')
    assert v4_edge['_to'] == 'genomic_elements/variant_window_chr11_89500_90501_GRCh38'
    assert v4_edge['in_peak'] is False


def test_edges_skip_variants_missing_from_arangodb(mock_file_fileset, mock_bulk_check_genomic_elements):
    with patch('adapters.cherimoya_adapter.bulk_check_variants_in_arangodb', return_value=set()):
        writer = SpyWriter()
        make_adapter('variant_genomic_element', writer).process_file()
        assert writer.contents == []


def test_edges_skip_genomic_elements_missing_from_arangodb(mock_file_fileset, mock_bulk_check_variants):
    with patch('adapters.cherimoya_adapter.bulk_check_genomic_elements_in_arangodb', return_value=set()):
        writer = SpyWriter()
        make_adapter('variant_genomic_element', writer).process_file()
        assert writer.contents == []


def test_missing_comparing_method_filepath_raises(mock_file_fileset):
    writer = SpyWriter()
    adapter = Cherimoya(filepath=CHERIMOYA_FIXTURE, label='variant_genomic_element',
                        writer=writer, reference_filepath=METADATA_FIXTURE, validate=True)
    with pytest.raises(ValueError, match='comparing_method_filepath'):
        adapter.process_file()


def test_variants_label_backfills_only_mutually_significant_variants(mock_file_fileset):
    with patch('adapters.cherimoya_adapter.bulk_check_variants_in_arangodb', return_value=set()), \
            patch('adapters.cherimoya_adapter.load_variant') as mock_load_variant:
        mock_load_variant.side_effect = lambda variant_id: (
            {'_key': variant_id, 'name': variant_id}, None)
        writer = SpyWriter()
        make_adapter('variants', writer, validate=False).process_file()
        docs = [json.loads(doc) for doc in writer.contents]
        assert {doc['_key'] for doc in docs} == {V1, V4}
