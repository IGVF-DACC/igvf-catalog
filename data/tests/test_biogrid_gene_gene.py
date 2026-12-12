import json
import pytest
from unittest.mock import patch

from adapters.biogrid_gene_gene_adapter import GeneGeneBiogrid
from adapters.writer import SpyWriter


@pytest.fixture
def mock_file_fileset():
    with patch('adapters.biogrid_gene_gene_adapter.get_file_fileset_by_accession_in_arangodb') as mock_get:
        mock_get.return_value = {
            'class': 'observed data',
            'method': 'genetic interference'
        }
        yield mock_get


def test_biogrid_gene_gene_adapter_gene_gene_biogrid(mock_file_fileset):
    writer = SpyWriter()
    adapter = GeneGeneBiogrid(
        filepath='./tests/fixtures/IGVFFI4317VDGK.merged_PPI.UniProt.example.csv', label='human_gene_gene_biogrid', writer=writer, validate=True)
    adapter.process_file()
    first_item = json.loads(writer.contents[0])
    assert len(writer.contents) == 2
    assert len(first_item) == 19
    # z_score used to be a fake 0 written only to share a ZKD index with COXPRESdb; dropped
    # since it made z_score range-filterable across BioGRID edges too, matching values that
    # were never real.
    assert 'z_score' not in first_item
    assert first_item['source'] == 'BioGRID'
    assert first_item['confidence_value_biogrid'] is None
    assert first_item['class'] == 'observed data'
    assert first_item['files_filesets'] == 'files_filesets/IGVFFI4317VDGK'
    assert first_item['interaction_type'] == [
        'positive genetic interaction (sensu BioGRID)']
    assert first_item['method'] == 'genetic interaction'
    assert first_item[
        'experimental_detail'] == 'positive genetic interaction (sensu BioGRID)'
    mock_file_fileset.assert_called_once_with('IGVFFI4317VDGK')


def test_biogrid_gene_gene_adapter_mouse_gene_gene_biogrid(mock_file_fileset):
    writer = SpyWriter()
    adapter = GeneGeneBiogrid(filepath='./tests/fixtures/IGVFFI1165YVBA.merged_PPI_mouse.UniProt.example.csv',
                              label='mouse_gene_gene_biogrid', writer=writer, validate=True)
    adapter.process_file()
    first_item = json.loads(writer.contents[0])
    assert len(writer.contents) == 14
    assert len(first_item) == 19
    assert first_item['source'] == 'BioGRID'
    assert first_item['class'] == 'observed data'
    assert first_item['files_filesets'] == 'files_filesets/IGVFFI1165YVBA'
    assert first_item['interaction_type'] == [
        'positive genetic interaction (sensu BioGRID)']
    assert first_item['method'] == 'genetic interaction'
    assert first_item[
        'experimental_detail'] == 'positive genetic interaction (sensu BioGRID)'
    mock_file_fileset.assert_called_once_with('IGVFFI1165YVBA')


def test_biogrid_gene_gene_adapter_dedupes_repeated_pmids(tmp_path, mock_file_fileset):
    # Real source rows sometimes repeat the same (often 'unassigned...') pmid several times.
    csv_content = (
        'Protein ID 1,Protein ID 2,PMID,Detection Method,Detection Method (PSI-MI),'
        'Interaction Type,Interaction Type (PSI-MI),Confidence Value (biogrid),'
        'Confidence Value (intact),Source\n'
        "P1,P2,\"['unassigned1271', 'unassigned1271', 'unassigned1271']\","
        'genetic interference,MI:0254,positive genetic interaction,MI:2371,0.5,,BioGRID\n'
    )
    dup_filepath = tmp_path / 'IGVFFI4317VDGK.dedupe_pmids.csv'
    dup_filepath.write_text(csv_content)

    writer = SpyWriter()
    adapter = GeneGeneBiogrid(
        filepath=str(dup_filepath), label='human_gene_gene_biogrid', writer=writer, validate=True)
    with patch.object(GeneGeneBiogrid, 'load_protein_gene_mapping',
                      lambda self: setattr(self, 'protein_gene_mapping',
                                           {'P1': ['ENSG00000113552'], 'P2': ['ENSG00000182831']})):
        adapter.process_file()

    docs = [json.loads(line)
            for line in writer.contents if line.strip().startswith('{')]
    assert len(docs) == 1
    assert docs[0]['pmids'] == [
        'http://pubmed.ncbi.nlm.nih.gov/unassigned1271']


def test_biogrid_gene_gene_adapter_validate_doc_invalid():
    writer = SpyWriter()
    adapter = GeneGeneBiogrid(filepath='./tests/fixtures/IGVFFI4317VDGK.merged_PPI.UniProt.example.csv',
                              label='human_gene_gene_biogrid', writer=writer, validate=True)
    invalid_doc = {
        'invalid_field': 'invalid_value',
        'another_invalid_field': 123
    }
    with pytest.raises(ValueError, match='Document validation failed:'):
        adapter.validate_doc(invalid_doc)
