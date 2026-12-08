import pytest
import hashlib
from adapters.helpers import build_variant_id, build_regulatory_region_id, to_float, check_illegal_base_in_spdi, load_variant, convert_aa_letter_code_and_Met1, build_spdi
from unittest.mock import patch, MagicMock
from adapters.helpers import bulk_check_variants_in_arangodb, get_file_fileset_by_accession_in_arangodb, get_gene_map_from_arangodb
from adapters.helpers import normalize_ensembl_gene_id


@pytest.mark.parametrize('value, expected', [
    ('ENSG00000119707', 'ENSG00000119707'),
    (' ENSG00000119707.15\t', 'ENSG00000119707'),
    ('ENSG00000119707_PAR_Y', 'ENSG00000119707_PAR_Y'),
    ('ENSG00000119707.15_PAR_Y', 'ENSG00000119707_PAR_Y'),
    ('ENSG00000119707_PAR_Y.15', 'ENSG00000119707_PAR_Y'),
    ('ENSMUSG00000000001', 'ENSMUSG00000000001'),
    (' ENSMUSG00000000001.5\t', 'ENSMUSG00000000001'),
])
def test_normalize_ensembl_gene_id(value, expected):
    assert normalize_ensembl_gene_id(value) == expected


@pytest.mark.parametrize('value', [
    '', ' ', 'TP53', 'ENSG123', 'ENSMUSG123',
    'ENSG00000119707.bad', 'ENSG00000119707_PAR_X', 'ENSG00000119707;',
])
def test_normalize_ensembl_gene_id_rejects_invalid_ids(value):
    with pytest.raises(ValueError, match='Invalid Ensembl gene ID'):
        normalize_ensembl_gene_id(value)


def test_build_variant_id_fails_for_unsupported_assembly():
    with pytest.raises(ValueError, match='Assembly not supported'):
        build_variant_id(None, None, None, None, 'hg19')


class _FakeChromosomeSeq:
    """Returns a fixed sequence for any slice - only the returned bases matter for these tests."""

    def __init__(self, bases):
        self.bases = bases

    def __getitem__(self, _slice):
        return self.bases


def test_build_spdi_empty_alt_matching_ref_skips_translator():
    # A bare deletion with no anchor base (alt == '') can't be expressed as gnomad-style
    # "chr-pos-ref-alt" notation, so this must be handled without ever calling the translator.
    seq_repo = {'NC_000009.12': _FakeChromosomeSeq(
        'AAACATCACACAGAATTACCGTACGAGGCCGGGCGC')}
    translator = MagicMock()
    spdi = build_spdi('9', 133276164, 'AAACATCACACAGAATTACCGTACGAGGCCGGGCGC', '',
                      translator, seq_repo)
    assert spdi == 'NC_000009.12:133276163:AAACATCACACAGAATTACCGTACGAGGCCGGGCGC:'
    translator.translate_from.assert_not_called()


def test_build_spdi_empty_ref_skips_translator():
    seq_repo = {'NC_000010.11': _FakeChromosomeSeq('')}
    translator = MagicMock()
    spdi = build_spdi('10', 79347445, '', 'CCTCCTCAGG', translator, seq_repo)
    assert spdi == 'NC_000010.11:79347444::CCTCCTCAGG'
    translator.translate_from.assert_not_called()


def test_build_spdi_raises_on_empty_alt_ref_mismatch():
    seq_repo = {'NC_000009.12': _FakeChromosomeSeq('G' * 36)}
    translator = MagicMock()
    with pytest.raises(ValueError, match='Ref allele mismatch'):
        build_spdi('9', 133276164, 'AAACATCACACAGAATTACCGTACGAGGCCGGGCGC', '',
                   translator, seq_repo)


def test_build_regulatory_region_id_creates_id_string():
    class_name = 'class_name'
    chr = 'chr'
    pos_start = 'start'
    pos_end = 'end'
    assembly = 'GRCh38'

    id = build_regulatory_region_id(
        chr, pos_start, pos_end, class_name, assembly)

    assert id == '{}_{}_{}_{}_{}'.format(
        class_name, chr, pos_start, pos_end, assembly)


def test_build_regulatory_region_id_fails_for_unsupported_assembly():
    with pytest.raises(ValueError, match='Assembly not supported'):
        build_regulatory_region_id(None, None, None, None, 'hg19')

    try:
        build_regulatory_region_id(None, None, None, None, 'GRCh38')
        build_regulatory_region_id(None, None, None, None)
    except:
        assert False, 'build_regulatory_region_id raised exception for GRCh38'


def test_to_float_adapts_exponent_correctly():
    number = '3.14'
    assert to_float('3.14') == 3.14

    number = '3.14e10'
    assert to_float(number) == float(number)

    number = '3.14e400'
    assert to_float(number) == float('1e307')

    number = '3.14e-10'
    assert to_float(number) == float(number)

    number = float('3.14e-310')
    assert to_float(number) == (number * 1000)  # 3.14e-307

    number = float('3.14e-400')
    assert to_float(number) == 0


def test_bulk_check_variants_in_arangodb_returns_correct_set():
    spdis = ['NC_000001.11:100:A:T', 'NC_000002.12:200:G:C']
    expected_result = {'NC_000001.11:100:A:T'}

    mock_cursor = MagicMock()
    mock_cursor.__iter__.return_value = iter(expected_result)

    with patch('adapters.helpers.ArangoDB') as MockArangoDB:
        mock_db_instance = MockArangoDB.return_value.get_igvf_connection.return_value
        mock_db_instance.aql.execute.return_value = mock_cursor

        result = bulk_check_variants_in_arangodb(spdis)

        assert result == expected_result
        mock_db_instance.aql.execute.assert_called_once_with(
            'FOR v IN variants FILTER v.spdi IN @ids RETURN v._key',
            bind_vars={'ids': spdis}
        )


def test_bulk_check_variants_in_arangodb_handles_empty_input():
    spdis = []
    expected_result = set()

    mock_cursor = MagicMock()
    mock_cursor.__iter__.return_value = iter(expected_result)

    with patch('adapters.helpers.ArangoDB') as MockArangoDB:
        mock_db_instance = MockArangoDB.return_value.get_igvf_connection.return_value
        mock_db_instance.aql.execute.return_value = mock_cursor

        result = bulk_check_variants_in_arangodb(spdis)

        assert result == expected_result
        mock_db_instance.aql.execute.assert_called_once_with(
            'FOR v IN variants FILTER v.spdi IN @ids RETURN v._key',
            bind_vars={'ids': spdis}
        )


def test_bulk_check_variants_in_arangodb_handles_no_matches():
    spdis = ['NC_000003.12:300:T:A']
    expected_result = set()

    mock_cursor = MagicMock()
    mock_cursor.__iter__.return_value = iter(expected_result)

    with patch('adapters.helpers.ArangoDB') as MockArangoDB:
        mock_db_instance = MockArangoDB.return_value.get_igvf_connection.return_value
        mock_db_instance.aql.execute.return_value = mock_cursor

        result = bulk_check_variants_in_arangodb(spdis)

        assert result == expected_result
        mock_db_instance.aql.execute.assert_called_once_with(
            'FOR v IN variants FILTER v.spdi IN @ids RETURN v._key',
            bind_vars={'ids': spdis}
        )


def test_bulk_check_variants_in_arangodb():
    spdis = ['NC_000003.12:300:T:A', 'NC_000003.12:300:G:C']
    expected_result = set(['NC_000003.12:300:G:C'])

    mock_cursor = MagicMock()
    mock_cursor.__iter__.return_value = iter(expected_result)

    with patch('adapters.helpers.ArangoDB') as MockArangoDB:
        mock_db_instance = MockArangoDB.return_value.get_igvf_connection.return_value
        mock_db_instance.aql.execute.return_value = mock_cursor

        result = bulk_check_variants_in_arangodb(spdis)

        assert result == expected_result
        mock_db_instance.aql.execute.assert_called_once_with(
            'FOR v IN variants FILTER v.spdi IN @ids RETURN v._key',
            bind_vars={'ids': spdis}
        )


def test_bulk_check_variants_in_arangodb_excludes_self_file():
    keys = ['var1', 'var2', 'var3']
    files_fs = 'files_filesets/IGVFFI0000AAAA'
    db_rows = [
        ('var1', 'files_filesets/IGVFFI0000BBBB'),
        ('var2', 'files_filesets/IGVFFI0000AAAA'),
        ('var3', None),
    ]
    expected = {'var1', 'var3'}

    mock_cursor = MagicMock()
    mock_cursor.__iter__.return_value = iter(db_rows)

    with patch('adapters.helpers.ArangoDB') as MockArangoDB:
        mock_db = MockArangoDB.return_value.get_igvf_connection.return_value
        mock_db.aql.execute.return_value = mock_cursor

        result = bulk_check_variants_in_arangodb(
            keys, check_by='_key', excluded_files_filesets=files_fs)

        assert result == expected
        mock_db.aql.execute.assert_called_once_with(
            'FOR v IN variants FILTER v._key IN @ids RETURN [v._key, v.files_filesets]',
            bind_vars={'ids': keys},
        )


def test_bulk_check_variants_in_arangodb_excludes_multiple_files_filesets():
    keys = ['var1', 'var2', 'var3', 'var4']
    excluded = [
        'files_filesets/IGVFFI0000AAAA',
        'files_filesets/IGVFFI0000BBBB',
    ]
    db_rows = [
        ('var1', 'files_filesets/IGVFFI0000BBBB'),  # excluded
        ('var2', 'files_filesets/IGVFFI0000AAAA'),  # excluded
        ('var3', 'files_filesets/IGVFFI0000CCCC'),  # included
        ('var4', None),  # included
    ]
    expected = {'var3', 'var4'}

    mock_cursor = MagicMock()
    mock_cursor.__iter__.return_value = iter(db_rows)

    with patch('adapters.helpers.ArangoDB') as MockArangoDB:
        mock_db = MockArangoDB.return_value.get_igvf_connection.return_value
        mock_db.aql.execute.return_value = mock_cursor

        result = bulk_check_variants_in_arangodb(
            keys, check_by='_key', excluded_files_filesets=excluded)

        assert result == expected
        mock_db.aql.execute.assert_called_once_with(
            'FOR v IN variants FILTER v._key IN @ids RETURN [v._key, v.files_filesets]',
            bind_vars={'ids': keys},
        )


def test_check_illegal_base_valid_bases():
    spdi = 'NC_000001.11:12345:A:T'
    assert check_illegal_base_in_spdi(spdi) is None


def test_check_illegal_base_invalid_ref():
    spdi = 'NC_000001.11:12345:N:T'
    result = check_illegal_base_in_spdi(spdi)
    assert result == {'variant_id': spdi, 'reason': 'Ambigious ref allele'}


def test_check_illegal_base_invalid_alt():
    spdi = 'NC_000001.11:12345:A:N'
    result = check_illegal_base_in_spdi(spdi)
    assert result == {'variant_id': spdi, 'reason': 'Ambigious alt allele'}


@patch('adapters.helpers.get_ref_seq_by_spdi', return_value='A')
@patch('adapters.helpers.get_seqrepo')
@patch('adapters.helpers.SeqRepoDataProxy')
@patch('adapters.helpers.AlleleTranslator')
@patch('adapters.helpers.build_spdi', return_value='NC_000001.11:12345:A:T')
@patch('adapters.helpers.build_hgvs_from_spdi', return_value='NC_000001.11:g.12346A>T')
def test_valid_spdi_input(mock_hgvs, mock_build, mock_translator, mock_proxy, mock_seqrepo, mock_ref_seq):
    variant_id = 'NC_000001.11:12345:A:T'
    result, skipped = load_variant(variant_id)
    assert skipped is None
    assert result['ref'] == 'A'
    assert result['alt'] == 'T'
    assert result['variation_type'] == 'SNP'
    assert result['hgvs'] == 'NC_000001.11:g.12346A>T'


def test_unable_to_parse_variant():
    variant_id = 'BAD_FORMAT'
    result, skipped = load_variant(variant_id)
    assert result == {}
    assert skipped == {'variant_id': variant_id,
                       'reason': 'Unable to parse this variant id'}


def test_spdi_shaped_id_with_unsupported_accession():
    # 4 colon-separated parts looks parseable as spdi format, but split_spdi() only
    # recognizes NC_ accessions and returns None for anything else (e.g. an NW_ scaffold/alt
    # contig accession). Regression test for a bug where load_variant() unpacked that None
    # return value directly (`chr, pos_start, ref, alt = split_spdi(variant_id)`) and crashed
    # with TypeError instead of skipping, the same way it already does for other unparseable ids.
    variant_id = 'NW_009646208.1:1000:A:T'
    result, skipped = load_variant(variant_id)
    assert result == {}
    assert skipped == {'variant_id': variant_id,
                       'reason': 'Unable to parse this variant id'}


@patch('adapters.helpers.get_ref_seq_by_spdi', return_value='A')
def test_empty_alt(mock_ref_seq):
    variant_id = 'NC_000001.11:12345:A:'
    result, skipped = load_variant(variant_id)
    assert result['ref'] == 'A'
    assert result['alt'] == ''
    assert result['variation_type'] == 'deletion'
    assert skipped is None or 'Ref allele mismatch' not in skipped.get(
        'reason', '')


@patch('adapters.helpers.get_ref_seq_by_spdi', return_value='')
def test_spdi_empty_ref(mock_ref_seq):
    variant_id = 'NC_000010.11:79347444::CCTCCTCAGG'
    result, skipped = load_variant(variant_id)
    assert result['ref'] == ''
    assert result['alt'] == 'CCTCCTCAGG'
    assert result['variation_type'] == 'insertion'
    assert skipped is None or 'Ref allele mismatch' not in skipped.get(
        'reason', '')


@patch('adapters.helpers.get_ref_seq_by_spdi', return_value='T')
def test_ref_mismatch_on_partial_spdi(mock_ref_seq):
    variant_id = 'NC_000001.11:12345:A:'  # ref != genome
    result, skipped = load_variant(variant_id)
    assert result == {}
    assert skipped['reason'] == 'Ref allele mismatch'


@patch('adapters.helpers.get_seqrepo')
@patch('adapters.helpers.SeqRepoDataProxy')
@patch('adapters.helpers.AlleleTranslator')
@patch('adapters.helpers.build_spdi', side_effect=ValueError('Ref allele mismatch'))
def test_build_spdi_raises_error(mock_build, mock_translator, mock_proxy, mock_seqrepo):
    variant_id = 'NC_000001.11:12345:A:T'
    result, skipped = load_variant(variant_id)
    assert result == {}
    assert skipped['reason'] == 'Ref allele mismatch'


@patch('adapters.helpers.get_seqrepo')
@patch('adapters.helpers.SeqRepoDataProxy')
@patch('adapters.helpers.AlleleTranslator')
@patch('adapters.helpers.build_spdi', return_value='NC_000001.11:12345:A:N')
def test_illegal_base_in_alt(mock_build, mock_translator, mock_proxy, mock_seqrepo):
    variant_id = 'NC_000001.11:12345:A:N'
    result, skipped = load_variant(variant_id)
    assert result == {}
    assert skipped == {'variant_id': variant_id,
                       'reason': 'Ambigious alt allele'}


@patch('adapters.helpers.get_seqrepo')
@patch('adapters.helpers.SeqRepoDataProxy')
@patch('adapters.helpers.AlleleTranslator')
@patch('adapters.helpers.build_spdi', return_value='NC_000010.11:79347444:T:CCTCCTCAGG')
@patch('adapters.helpers.build_hgvs_from_spdi', return_value='NC_000010.11:g.79347445T>CCTCCTCAGG')
def test_valid_vcf_input(mock_hgvs, mock_build, mock_translator, mock_proxy, mock_seqrepo):
    variant_id = '10-79347445-T-CCTCCTCAGG'
    result, skipped = load_variant(variant_id)
    assert skipped is None
    assert result['chr'] == 'chr10'
    assert result['ref'] == 'T'
    assert result['alt'] == 'CCTCCTCAGG'
    assert result['spdi'] == 'NC_000010.11:79347444:T:CCTCCTCAGG'
    assert result['variation_type'] == 'insertion'
    assert result['hgvs'] == 'NC_000010.11:g.79347445T>CCTCCTCAGG'


@patch('adapters.helpers.build_allele')
def test_long_spdi_triggers_digest(mock_build_allele):
    long_alt = 'T' * 245
    variant_id = f'1-12345-A-{long_alt}'
    long_spdi = f'NC_000001.11:12344:A:{long_alt}'

    # Mock build_spdi to return long SPDI
    with patch('adapters.helpers.build_spdi', return_value=long_spdi), \
            patch('adapters.helpers.build_hgvs_from_spdi', return_value='NC_000001.11:g.12345delins' + long_alt), \
            patch('adapters.helpers.get_seqrepo'), \
            patch('adapters.helpers.SeqRepoDataProxy'), \
            patch('adapters.helpers.AlleleTranslator'):

        mock_build_allele.return_value.digest = 'digest123'

        result, skipped = load_variant(variant_id)

        assert skipped is None
        assert result['_key'] == 'digest123'
        assert result['spdi'] == long_spdi


def test_convert_aa_letter_code_and_Met1():
    # one letter to three letter code
    original_id = 'DSG2_ENST00000261590_p.Q873T_c.2617_2618delinsAC'
    converted_id = convert_aa_letter_code_and_Met1(original_id)
    assert converted_id == 'DSG2_ENST00000261590_p.Gln873Thr_c.2617_2618delinsAC'

    # Met1 case
    original_id = 'AFF2_ENST00000370460_p.Met1Arg_c.2T-G'
    converted_id = convert_aa_letter_code_and_Met1(original_id)
    assert converted_id == 'AFF2_ENST00000370460_p.Met1!_c.2T-G'

    # PAR_Y transcript id contains _
    original_id = 'DHRSX_ENST00000334651_PAR_Y_p.Met1Ala_c.1_3delinsGCA'
    converted_id = convert_aa_letter_code_and_Met1(original_id)
    assert converted_id == 'DHRSX_ENST00000334651_PAR_Y_p.Met1!_c.1_3delinsGCA'

    original_id = 'DHRSX_ENST00000334651_PAR_Y_p.L5P_c.14T-C'
    converted_id = convert_aa_letter_code_and_Met1(original_id)
    assert converted_id == 'DHRSX_ENST00000334651_PAR_Y_p.Leu5Pro_c.14T-C'


def test_get_file_fileset_by_accession_in_arangodb_returns_document():
    """Test that get_file_fileset_by_accession_in_arangodb returns the correct document."""
    accession = 'IGVFFI1663LKVQ'
    expected_document = {
        '_key': accession,
        'name': accession,
        'method': 'BlueSTARR',
        'class': 'prediction',
        'source': 'IGVF',
        'source_url': 'https://data.igvf.org/tabular-files/IGVFFI1663LKVQ/'
    }

    mock_collection = MagicMock()
    mock_collection.get.return_value = expected_document

    with patch('adapters.helpers.ArangoDB') as MockArangoDB:
        mock_db_instance = MockArangoDB.return_value.get_igvf_connection.return_value
        mock_db_instance.collection.return_value = mock_collection

        result = get_file_fileset_by_accession_in_arangodb(accession)

        assert result == expected_document
        mock_db_instance.collection.assert_called_once_with('files_filesets')
        mock_collection.get.assert_called_once_with(accession)


def test_get_gene_map_from_arangodb_applies_hgnc_overrides():
    mock_cursor = MagicMock()
    mock_cursor.__iter__.return_value = iter([
        {'key': 'ENSG00000000001', 'value': 'HGNC:1'},
    ])

    with patch('adapters.helpers.ArangoDB') as MockArangoDB:
        mock_db = MockArangoDB.return_value.get_igvf_connection.return_value
        mock_db.aql.execute.return_value = mock_cursor

        result = get_gene_map_from_arangodb('hgnc')

        assert result['HGNC:1'] == ['ENSG00000000001']
        assert result['HGNC:32925'] == ['ENSG00000288330']


def test_get_gene_map_from_arangodb_does_not_override_existing_hgnc():
    mock_cursor = MagicMock()
    mock_cursor.__iter__.return_value = iter([
        {'key': 'ENSG00000000099', 'value': 'HGNC:32925'},
    ])

    with patch('adapters.helpers.ArangoDB') as MockArangoDB:
        mock_db = MockArangoDB.return_value.get_igvf_connection.return_value
        mock_db.aql.execute.return_value = mock_cursor

        result = get_gene_map_from_arangodb('hgnc')

        assert result['HGNC:32925'] == ['ENSG00000000099']


def test_get_gene_map_from_arangodb_skips_hgnc_overrides_for_other_fields():
    mock_cursor = MagicMock()
    mock_cursor.__iter__.return_value = iter([
        {'key': 'ENSG00000000001', 'value': 'ENTREZ:1234'},
    ])

    with patch('adapters.helpers.ArangoDB') as MockArangoDB:
        mock_db = MockArangoDB.return_value.get_igvf_connection.return_value
        mock_db.aql.execute.return_value = mock_cursor

        result = get_gene_map_from_arangodb('entrez')

        assert result == {'ENTREZ:1234': ['ENSG00000000001']}
        assert 'HGNC:32925' not in result


def test_get_gene_map_from_arangodb_flattens_array_fields():
    mock_cursor = MagicMock()
    mock_cursor.__iter__.return_value = iter([
        {'key': 'ENSG00000000001', 'value': ['FOO', 'BAR']},
        {'key': 'ENSG00000000002', 'value': ['BAR']},
        {'key': 'ENSG00000000003', 'value': []},
    ])

    with patch('adapters.helpers.ArangoDB') as MockArangoDB:
        mock_db = MockArangoDB.return_value.get_igvf_connection.return_value
        mock_db.aql.execute.return_value = mock_cursor

        result = get_gene_map_from_arangodb('synonyms')

        assert result['FOO'] == ['ENSG00000000001']
        assert result['BAR'] == ['ENSG00000000001', 'ENSG00000000002']
        assert not any('ENSG00000000003' in ids for ids in result.values())


@pytest.mark.parametrize('spdi,chromosome', [
    ('NC_000067.7:11:A:C', 'chr1'),
    ('NC_000086.8:11:A:C', 'chrX'),
    ('NC_000087.8:11:A:C', 'chrY'),
])
def test_load_mouse_variant_uses_mouse_reference(spdi, chromosome):
    with patch('adapters.helpers.get_seqrepo') as seqrepo, \
            patch('adapters.helpers.AlleleTranslator') as translator:
        variant, skipped = load_variant(
            spdi, assembly='GRCm39', validate_SNV=False)
    assert skipped is None
    assert variant['chr'] == chromosome
    assert variant['organism'] == 'Mus musculus'
    assert variant['spdi'] == spdi
    assert variant['pos'] == 11
    seqrepo.assert_called_once_with('mouse')
    translator.assert_called_once()


def test_load_mouse_deletion_uses_mouse_reference():
    with patch('adapters.helpers.get_ref_seq_by_spdi', return_value='A') as reference:
        variant, skipped = load_variant('NC_000067.7:11:A:', assembly='GRCm39')
    assert skipped is None
    assert variant['organism'] == 'Mus musculus'
    assert variant['variation_type'] == 'deletion'
    reference.assert_called_once_with('NC_000067.7:11:A:', species='mouse')


def test_bulk_check_mouse_variants_queries_mouse_collection():
    with patch('adapters.helpers.ArangoDB') as arango:
        execute = arango.return_value.get_igvf_connection.return_value.aql.execute
        execute.return_value = ['NC_000067.7:11:A:C']
        assert bulk_check_variants_in_arangodb(
            ['NC_000067.7:11:A:C'], collection='mm_variants') == {'NC_000067.7:11:A:C'}
        assert 'FOR v IN mm_variants ' in execute.call_args.args[0]
