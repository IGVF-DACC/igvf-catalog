import json

from jsonschema import Draft202012Validator
from rdflib import URIRef
from unittest.mock import patch

from adapters.ontologies_adapter import Ontology
from adapters.writer import SpyWriter
from schemas.registry import get_schema


class TagWriter(SpyWriter):
    def __init__(self):
        super().__init__()
        self.tags = []

    def add_tag(self, key, value):
        self.tags.append((key, value))


SAMPLE_OWL = '''<?xml version="1.0"?>
<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
         xmlns:rdfs="http://www.w3.org/2000/01/rdf-schema#"
         xmlns:owl="http://www.w3.org/2002/07/owl#"
         xmlns:oboInOwl="http://www.geneontology.org/formats/oboInOwl#">
  <owl:Class rdf:about="http://purl.obolibrary.org/obo/CL_0000000">
    <rdfs:label>cell</rdfs:label>
  </owl:Class>
  <owl:Class rdf:about="http://purl.obolibrary.org/obo/CL_0000001">
    <rdfs:label>animal cell</rdfs:label>
    <rdfs:subClassOf rdf:resource="http://purl.obolibrary.org/obo/CL_0000000"/>
    <oboInOwl:hasDbXref>GO:0005623</oboInOwl:hasDbXref>
  </owl:Class>
  <owl:Class rdf:about="http://purl.obolibrary.org/obo/CL_0000002">
    <rdfs:label>cell part</rdfs:label>
    <rdfs:subClassOf>
      <owl:Restriction>
        <owl:onProperty rdf:resource="http://purl.obolibrary.org/obo/BFO_0000050"/>
        <owl:someValuesFrom rdf:resource="http://purl.obolibrary.org/obo/CL_0000001"/>
      </owl:Restriction>
    </rdfs:subClassOf>
  </owl:Class>
  <owl:Class rdf:about="http://purl.obolibrary.org/obo/CLM_0000001">
    <rdfs:label>marker</rdfs:label>
    <rdfs:subClassOf rdf:resource="http://purl.obolibrary.org/obo/CL_0000001"/>
  </owl:Class>
</rdf:RDF>
'''


def _records(writer):
    return [json.loads(line) for line in writer.contents]


@patch('adapters.ontologies_adapter.get_file_fileset_by_accession_in_arangodb')
def test_ontology_parses_primary_secondary_and_edges(mock_fileset, tmp_path):
    mock_fileset.return_value = {
        'class': 'biological relationship',
        'method': None,
        'file_set_id': None,
    }
    owl_path = tmp_path / 'IGVFFI1876TWNM.owl'
    owl_path.write_text(SAMPLE_OWL)
    writers = {name: TagWriter() for name in (
        'node_primary', 'node_secondary', 'edge_primary', 'edge_secondary')}

    Ontology(
        filepath=str(owl_path),
        ontology='cl',
        node_primary_writer=writers['node_primary'],
        node_secondary_writer=writers['node_secondary'],
        edge_primary_writer=writers['edge_primary'],
        edge_secondary_writer=writers['edge_secondary'],
    ).process_file()

    primary_ids = {record['term_id']
                   for record in _records(writers['node_primary'])}
    secondary_ids = {record['term_id']
                     for record in _records(writers['node_secondary'])}
    assert primary_ids == {'CL_0000000', 'CL_0000001', 'CL_0000002'}
    assert secondary_ids == {'CLM_0000001'}
    assert all(record['source'] == 'CL' for record in _records(
        writers['node_primary']))

    edges = {(record['_from'], record['name'], record['_to'])
             for record in _records(writers['edge_primary'])}
    assert (
        'ontology_terms/CL_0000001',
        'subclass',
        'ontology_terms/CL_0000000',
    ) in edges
    # GO:0005623 is only an xref literal. This run writes no GO term.
    assert (
        'ontology_terms/CL_0000001',
        'database cross-reference',
        'ontology_terms/GO_0005623',
    ) not in edges
    assert (
        'ontology_terms/CL_0000002',
        'part of',
        'ontology_terms/CL_0000001',
    ) in edges
    assert writers['edge_secondary'].contents == []
    assert writers['node_primary'].tags == [
        ('portal_accessions', 'IGVFFI1876TWNM')]
    assert writers['node_secondary'].tags == []
    assert writers['edge_primary'].tags == []


UBERON_OWL = '''<?xml version="1.0"?>
<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
         xmlns:rdfs="http://www.w3.org/2000/01/rdf-schema#"
         xmlns:owl="http://www.w3.org/2002/07/owl#">
  <owl:Class rdf:about="http://purl.obolibrary.org/obo/UBERON_0000001">
    <rdfs:label>body</rdfs:label>
    <rdfs:subClassOf rdf:resource="http://purl.obolibrary.org/obo/CL_0000001"/>
  </owl:Class>
</rdf:RDF>
'''


@patch('adapters.ontologies_adapter.get_file_fileset_by_accession_in_arangodb')
def test_ontology_writes_every_file_into_the_same_outputs(mock_fileset, tmp_path):
    mock_fileset.side_effect = lambda accession: {
        'class': 'biological relationship',
        'method': None,
        'file_set_id': {
            'IGVFFI1876TWNM': 'IGVFDS2588RYXK',
            'IGVFFI7407XTPX': 'IGVFDS2035XPMB',
        }[accession],
    }
    cl_path = tmp_path / 'IGVFFI1876TWNM.owl'
    uberon_path = tmp_path / 'IGVFFI7407XTPX.owl'
    cl_path.write_text(SAMPLE_OWL)
    uberon_path.write_text(UBERON_OWL)
    writers = {name: TagWriter() for name in (
        'node_primary', 'node_secondary', 'edge_primary', 'edge_secondary')}

    Ontology(
        ontology_files=[('cl', str(cl_path)), ('uberon', str(uberon_path))],
        node_primary_writer=writers['node_primary'],
        node_secondary_writer=writers['node_secondary'],
        edge_primary_writer=writers['edge_primary'],
        edge_secondary_writer=writers['edge_secondary'],
    ).process_file()

    primary = _records(writers['node_primary'])
    secondary = _records(writers['node_secondary'])
    primary_by_id = {record['term_id']: record for record in primary}
    assert set(primary_by_id) == {
        'CL_0000000', 'CL_0000001', 'CL_0000002', 'UBERON_0000001'}
    assert primary_by_id['CL_0000001']['source'] == 'CL'
    assert primary_by_id['CL_0000001']['files_filesets'] == 'files_filesets/IGVFFI1876TWNM'
    assert primary_by_id['UBERON_0000001']['source'] == 'UBERON'
    assert primary_by_id['UBERON_0000001']['files_filesets'] == 'files_filesets/IGVFFI7407XTPX'

    # CL_0000001 is primary in the CL file, so the UBERON import is not written again.
    assert {record['term_id'] for record in secondary} == {'CLM_0000001'}
    assert secondary[0]['source'] == 'CL'
    assert secondary[0]['files_filesets'] == 'files_filesets/IGVFFI1876TWNM'
    assert writers['edge_secondary'].contents == []
    assert writers['node_primary'].tags == [
        ('portal_accessions', 'IGVFFI1876TWNM'),
        ('portal_accessions', 'IGVFFI7407XTPX'),
    ]
    assert writers['node_secondary'].tags == [
        ('portal_accessions', 'IGVFDS2588RYXK'),
        ('portal_accessions', 'IGVFDS2035XPMB'),
    ]
    assert writers['edge_primary'].tags == []
    assert writers['edge_secondary'].tags == []


SHARED_EDGE_OWL = '''<?xml version="1.0"?>
<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
         xmlns:rdfs="http://www.w3.org/2000/01/rdf-schema#"
         xmlns:owl="http://www.w3.org/2002/07/owl#">
  <owl:Class rdf:about="http://purl.obolibrary.org/obo/CL_0000000">
    <rdfs:label>cell</rdfs:label>
  </owl:Class>
  <owl:Class rdf:about="http://purl.obolibrary.org/obo/CL_0000001">
    <rdfs:label>animal cell</rdfs:label>
    <rdfs:subClassOf rdf:resource="http://purl.obolibrary.org/obo/CL_0000000"/>
  </owl:Class>
  <owl:Class rdf:about="http://purl.obolibrary.org/obo/UBERON_0000001">
    <rdfs:label>body</rdfs:label>
    <rdfs:subClassOf rdf:resource="http://purl.obolibrary.org/obo/CL_0000001"/>
  </owl:Class>
</rdf:RDF>
'''


EARLY_SECONDARY_OWL = '''<?xml version="1.0"?>
<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
         xmlns:rdfs="http://www.w3.org/2000/01/rdf-schema#"
         xmlns:owl="http://www.w3.org/2002/07/owl#"
         xmlns:obo="http://purl.obolibrary.org/obo/">
  <owl:Class rdf:about="http://purl.obolibrary.org/obo/UBERON_0000001">
    <rdfs:label>body</rdfs:label>
  </owl:Class>
  <owl:Class rdf:about="http://purl.obolibrary.org/obo/NCBITaxon_2"/>
  <owl:Class rdf:about="http://purl.obolibrary.org/obo/NCBITaxon_2157">
    <rdfs:label>archaea</rdfs:label>
  </owl:Class>
  <owl:Class rdf:about="http://purl.obolibrary.org/obo/NCBITaxon_3176">
    <rdfs:label>zygnematales</rdfs:label>
    <obo:IAO_0000115>first definition</obo:IAO_0000115>
  </owl:Class>
  <owl:Class rdf:about="http://purl.obolibrary.org/obo/CL_0000000">
    <rdfs:label>imported cell</rdfs:label>
    <obo:IAO_0000115>imported definition</obo:IAO_0000115>
  </owl:Class>
</rdf:RDF>
'''

LATER_SECONDARY_OWL = '''<?xml version="1.0"?>
<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
         xmlns:rdfs="http://www.w3.org/2000/01/rdf-schema#"
         xmlns:owl="http://www.w3.org/2002/07/owl#"
         xmlns:obo="http://purl.obolibrary.org/obo/">
  <owl:Class rdf:about="http://purl.obolibrary.org/obo/CLO_0000001">
    <rdfs:label>cell line</rdfs:label>
  </owl:Class>
  <owl:Class rdf:about="http://purl.obolibrary.org/obo/NCBITaxon_2">
    <rdfs:label>bacteria</rdfs:label>
  </owl:Class>
  <owl:Class rdf:about="http://purl.obolibrary.org/obo/NCBITaxon_2157">
    <rdfs:label>archaea domain</rdfs:label>
    <obo:IAO_0000115>later definition</obo:IAO_0000115>
  </owl:Class>
  <owl:Class rdf:about="http://purl.obolibrary.org/obo/NCBITaxon_3176">
    <rdfs:label>other name</rdfs:label>
    <obo:IAO_0000115>second definition</obo:IAO_0000115>
  </owl:Class>
  <owl:Class rdf:about="http://purl.obolibrary.org/obo/CL_0000000">
    <rdfs:label>cell</rdfs:label>
    <obo:IAO_0000115>home definition</obo:IAO_0000115>
  </owl:Class>
</rdf:RDF>
'''


@patch('adapters.ontologies_adapter.get_file_fileset_by_accession_in_arangodb')
def test_secondary_keeps_the_more_complete_record_and_drops_primary(mock_fileset, tmp_path):
    mock_fileset.return_value = {
        'class': 'biological relationship',
        'method': None,
        'file_set_id': None,
    }
    early_path = tmp_path / 'IGVFFI7407XTPX.owl'
    later_path = tmp_path / 'IGVFFI0354CFDI.owl'
    home_path = tmp_path / 'IGVFFI1876TWNM.owl'
    early_path.write_text(EARLY_SECONDARY_OWL)
    later_path.write_text(LATER_SECONDARY_OWL)
    home_path.write_text(SAMPLE_OWL)
    writers = {name: SpyWriter() for name in (
        'node_primary', 'node_secondary', 'edge_primary', 'edge_secondary')}

    Ontology(
        ontology_files=[
            ('uberon', str(early_path)),
            ('clo', str(later_path)),
            ('cl', str(home_path)),
        ],
        node_primary_writer=writers['node_primary'],
        node_secondary_writer=writers['node_secondary'],
        edge_primary_writer=writers['edge_primary'],
        edge_secondary_writer=writers['edge_secondary'],
    ).process_file()

    secondary = {record['term_id']: record for record in _records(
        writers['node_secondary'])}
    assert secondary['NCBITaxon_2']['name'] == 'bacteria'
    assert secondary['NCBITaxon_2']['source'] == 'CLO'
    assert secondary['NCBITaxon_2157']['name'] == 'archaea domain'
    assert secondary['NCBITaxon_2157']['definition'] == 'later definition'
    assert secondary['NCBITaxon_3176']['name'] == 'zygnematales'
    assert secondary['NCBITaxon_3176']['definition'] == 'first definition'
    assert secondary['NCBITaxon_3176']['source'] == 'UBERON'
    assert 'CL_0000000' not in secondary
    primary = {record['term_id']: record for record in _records(
        writers['node_primary'])}
    assert primary['CL_0000000']['source'] == 'CL'
    assert primary['CL_0000000']['name'] == 'cell'


MONDO_XREF_OWL = '''<?xml version="1.0"?>
<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
         xmlns:rdfs="http://www.w3.org/2000/01/rdf-schema#"
         xmlns:owl="http://www.w3.org/2002/07/owl#"
         xmlns:oboInOwl="http://www.geneontology.org/formats/oboInOwl#">
  <owl:Class rdf:about="http://purl.obolibrary.org/obo/MONDO_0000001">
    <rdfs:label>disease</rdfs:label>
    <oboInOwl:hasDbXref>UMLS:C123</oboInOwl:hasDbXref>
    <oboInOwl:hasDbXref>https://orcid.org/0000-0001</oboInOwl:hasDbXref>
    <oboInOwl:hasDbXref>DOID:0000001</oboInOwl:hasDbXref>
    <oboInOwl:hasDbXref>CLM:0000001</oboInOwl:hasDbXref>
  </owl:Class>
</rdf:RDF>
'''

DOID_XREF_OWL = '''<?xml version="1.0"?>
<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
         xmlns:rdfs="http://www.w3.org/2000/01/rdf-schema#"
         xmlns:owl="http://www.w3.org/2002/07/owl#">
  <owl:Class rdf:about="http://purl.obolibrary.org/obo/DOID_0000001">
    <rdfs:label>later disease</rdfs:label>
  </owl:Class>
</rdf:RDF>
'''


@patch('adapters.ontologies_adapter.get_file_fileset_by_accession_in_arangodb')
def test_dbxref_is_kept_only_when_the_target_term_is_written(mock_fileset, tmp_path):
    mock_fileset.return_value = {
        'class': 'biological relationship',
        'method': None,
        'file_set_id': None,
    }
    mondo_path = tmp_path / 'IGVFFI7520SEBS.owl'
    doid_path = tmp_path / 'IGVFFI6329ZTOH.owl'
    cl_path = tmp_path / 'IGVFFI1876TWNM.owl'
    mondo_path.write_text(MONDO_XREF_OWL)
    doid_path.write_text(DOID_XREF_OWL)
    cl_path.write_text(SAMPLE_OWL)
    writers = {name: SpyWriter() for name in (
        'node_primary', 'node_secondary', 'edge_primary', 'edge_secondary')}

    Ontology(
        ontology_files=[
            ('mondo', str(mondo_path)),
            ('doid', str(doid_path)),
            ('cl', str(cl_path)),
        ],
        node_primary_writer=writers['node_primary'],
        node_secondary_writer=writers['node_secondary'],
        edge_primary_writer=writers['edge_primary'],
        edge_secondary_writer=writers['edge_secondary'],
    ).process_file()

    xrefs = {
        record['_to']: record
        for record in _records(writers['edge_primary'])
        if record['name'] == 'database cross-reference'
        and record['_from'] == 'ontology_terms/MONDO_0000001'
    }
    assert set(xrefs) == {
        'ontology_terms/DOID_0000001',
        'ontology_terms/CLM_0000001',
    }
    assert xrefs['ontology_terms/DOID_0000001']['source'] == 'MONDO'
    assert xrefs['ontology_terms/DOID_0000001']['files_filesets'] == (
        'files_filesets/IGVFFI7520SEBS')
    term_ids = {record['term_id']
                for record in _records(writers['node_primary'])}
    term_ids.update(record['term_id']
                    for record in _records(writers['node_secondary']))
    assert 'DOID_0000001' in term_ids
    assert 'CLM_0000001' in term_ids
    assert 'UMLS_C123' not in term_ids

    alone = {name: SpyWriter() for name in (
        'node_primary', 'node_secondary', 'edge_primary', 'edge_secondary')}
    Ontology(
        filepath=str(mondo_path),
        ontology='mondo',
        node_primary_writer=alone['node_primary'],
        node_secondary_writer=alone['node_secondary'],
        edge_primary_writer=alone['edge_primary'],
        edge_secondary_writer=alone['edge_secondary'],
    ).process_file()
    assert _records(alone['edge_primary']) == []


@patch('adapters.ontologies_adapter.get_file_fileset_by_accession_in_arangodb')
def test_shared_relation_is_written_once(mock_fileset, tmp_path):
    mock_fileset.return_value = {
        'class': 'biological relationship',
        'method': None,
        'file_set_id': None,
    }
    cl_path = tmp_path / 'IGVFFI1876TWNM.owl'
    uberon_path = tmp_path / 'IGVFFI7407XTPX.owl'
    cl_path.write_text(SAMPLE_OWL)
    uberon_path.write_text(SHARED_EDGE_OWL)
    writers = {name: SpyWriter() for name in (
        'node_primary', 'node_secondary', 'edge_primary', 'edge_secondary')}

    Ontology(
        ontology_files=[('cl', str(cl_path)), ('uberon', str(uberon_path))],
        node_primary_writer=writers['node_primary'],
        node_secondary_writer=writers['node_secondary'],
        edge_primary_writer=writers['edge_primary'],
        edge_secondary_writer=writers['edge_secondary'],
    ).process_file()

    shared = [
        record for record in _records(writers['edge_primary'])
        if record['_from'] == 'ontology_terms/CL_0000001'
        and record['_to'] == 'ontology_terms/CL_0000000'
        and record['name'] == 'subclass'
    ]
    assert len(shared) == 1
    assert shared[0]['source'] == 'CL'
    assert shared[0]['files_filesets'] == 'files_filesets/IGVFFI1876TWNM'
    assert any(
        record['_from'] == 'ontology_terms/UBERON_0000001'
        and record['source'] == 'UBERON'
        for record in _records(writers['edge_primary'])
    )


INSPECTOR_OWL = '''<?xml version="1.0"?>
<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
         xmlns:rdfs="http://www.w3.org/2000/01/rdf-schema#"
         xmlns:owl="http://www.w3.org/2002/07/owl#"
         xmlns:obo="http://purl.obolibrary.org/obo/"
         xmlns:oboInOwl="http://www.geneontology.org/formats/oboInOwl#"
         xmlns:dc="http://purl.org/dc/elements/1.1/">
  <owl:Class rdf:about="http://purl.obolibrary.org/obo/CL_0000010">
    <rdfs:label xml:lang="fr">Cellule</rdfs:label>
    <rdfs:label xml:lang="en">Animal Cell</rdfs:label>
    <rdfs:label>untagged cell</rdfs:label>
    <obo:IAO_0000115 xml:lang="en">English definition</obo:IAO_0000115>
    <obo:IAO_0000115 xml:lang="fr">Definition francaise</obo:IAO_0000115>
    <rdfs:comment xml:lang="en">English comment</rdfs:comment>
    <oboInOwl:hasExactSynonym>exact one</oboInOwl:hasExactSynonym>
    <oboInOwl:hasRelatedSynonym>related one</oboInOwl:hasRelatedSynonym>
    <rdfs:subClassOf rdf:resource="http://www.w3.org/2002/07/owl#Thing"/>
    <rdfs:subClassOf>
      <owl:Restriction>
        <owl:onProperty rdf:resource="http://purl.obolibrary.org/obo/RO_0001000"/>
        <owl:someValuesFrom rdf:resource="http://purl.obolibrary.org/obo/CL_0000099"/>
      </owl:Restriction>
    </rdfs:subClassOf>
    <rdfs:subClassOf>
      <owl:Restriction>
        <owl:onProperty rdf:resource="http://purl.obolibrary.org/obo/RO_0001000"/>
        <owl:someValuesFrom>
          <owl:Class>
            <owl:intersectionOf rdf:parseType="Collection">
              <rdf:Description rdf:about="http://purl.obolibrary.org/obo/CL_0000001"/>
              <owl:Restriction>
                <owl:onProperty rdf:resource="http://purl.obolibrary.org/obo/BFO_0000050"/>
                <owl:someValuesFrom>
                  <owl:Class>
                    <owl:intersectionOf rdf:parseType="Collection">
                      <rdf:Description rdf:about="http://purl.obolibrary.org/obo/UBERON_0000001"/>
                      <rdf:Description rdf:about="http://purl.obolibrary.org/obo/CL_0000000"/>
                    </owl:intersectionOf>
                  </owl:Class>
                </owl:someValuesFrom>
              </owl:Restriction>
            </owl:intersectionOf>
          </owl:Class>
        </owl:someValuesFrom>
      </owl:Restriction>
    </rdfs:subClassOf>
  </owl:Class>
  <owl:Class rdf:about="http://purl.obolibrary.org/obo/CL_0000011">
    <rdfs:label>commented cell</rdfs:label>
    <dc:description>Dublin description</dc:description>
  </owl:Class>
  <owl:Class rdf:about="http://purl.obolibrary.org/obo/CL_0000199">
    <rdfs:label>obsolete: retired cell</rdfs:label>
  </owl:Class>
  <rdfs:Datatype rdf:about="http://purl.obolibrary.org/obo/CL_0000088">
    <rdfs:label>not a class</rdfs:label>
  </rdfs:Datatype>
  <owl:Class rdf:about="http://www.w3.org/2001/XMLSchema#string">
    <rdfs:label>xsd string</rdfs:label>
  </owl:Class>
</rdf:RDF>
'''

GO_OWL = '''<?xml version="1.0"?>
<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
         xmlns:rdfs="http://www.w3.org/2000/01/rdf-schema#"
         xmlns:owl="http://www.w3.org/2002/07/owl#"
         xmlns:oboInOwl="http://www.geneontology.org/formats/oboInOwl#">
  <owl:Class rdf:about="http://purl.obolibrary.org/obo/GO_0000001">
    <rdfs:label>mitochondrion inheritance</rdfs:label>
    <oboInOwl:hasOBONamespace>biological_process</oboInOwl:hasOBONamespace>
  </owl:Class>
</rdf:RDF>
'''


@patch('adapters.ontologies_adapter.get_file_fileset_by_accession_in_arangodb')
def test_inspector_labels_definitions_classes_and_derives_from(mock_fileset, tmp_path):
    mock_fileset.return_value = {
        'class': 'biological relationship',
        'method': None,
        'file_set_id': None,
    }
    cl_path = tmp_path / 'IGVFFI1876TWNM.owl'
    go_path = tmp_path / 'IGVFFI7433WATG.owl'
    cl_path.write_text(INSPECTOR_OWL)
    go_path.write_text(GO_OWL)
    writers = {name: SpyWriter() for name in (
        'node_primary', 'node_secondary', 'edge_primary', 'edge_secondary')}

    Ontology(
        ontology_files=[('cl', str(cl_path)), ('go', str(go_path))],
        node_primary_writer=writers['node_primary'],
        node_secondary_writer=writers['node_secondary'],
        edge_primary_writer=writers['edge_primary'],
        edge_secondary_writer=writers['edge_secondary'],
    ).process_file()

    primary = {record['term_id']: record for record in _records(
        writers['node_primary'])}
    primary_uris = {record['uri'] for record in primary.values()}
    assert 'http://purl.obolibrary.org/obo/CL_0000088' not in primary_uris
    assert 'http://www.w3.org/2001/XMLSchema#string' not in primary_uris
    assert 'http://www.w3.org/2002/07/owl#Thing' not in primary_uris
    labeled = primary['CL_0000010']
    assert labeled['name'] == 'animal cell'
    assert labeled['definition'] == 'English definition'
    assert labeled['description'] == ''
    assert labeled['comments'] == ['English comment']
    assert labeled['is_obsolete'] is False
    assert set(labeled['synonyms']) == {'exact one', 'related one'}
    assert primary['CL_0000011']['definition'] == ''
    assert primary['CL_0000011']['description'] == 'Dublin description'
    assert primary['CL_0000011']['comments'] == []
    assert primary['CL_0000199']['is_obsolete'] is True
    assert primary['CL_0000199']['name'] == 'obsolete: retired cell'
    # Used as a derives_from filler, and not declared as a class.
    assert primary['CL_0000099']['name'] == ''
    assert primary['GO_0000001']['name'] == 'mitochondrion inheritance'
    assert primary['GO_0000001']['subontology'] == 'biological_process'
    assert primary['CL_0000010']['subontology'] is None

    derives = {
        record['_to'] for record in _records(writers['edge_primary'])
        if record['_from'] == 'ontology_terms/CL_0000010' and record['name'] == 'derives from'
    }
    assert derives == {
        'ontology_terms/CL_0000099',
        'ontology_terms/CL_0000001',
        'ontology_terms/UBERON_0000001',
        'ontology_terms/CL_0000000',
    }
    assert all(
        record['name'] != 'subclass' or record['_to'] != 'ontology_terms/Thing'
        for record in _records(writers['edge_primary'])
    )


def test_init_sets_attributes():
    ont = Ontology(filepath='IGVFFI7407XTPX.owl', ontology='uberon')
    assert ont.filepath == 'IGVFFI7407XTPX.owl'
    assert ont.ontology == 'uberon'
    assert ont.file_accession == 'IGVFFI7407XTPX'


def test_predicate_name_returns_expected_strings():
    ont = Ontology('IGVFFI7407XTPX.owl', 'uberon')
    assert ont.predicate_name(Ontology.HAS_PART) == 'has part'
    assert ont.predicate_name(Ontology.PART_OF) == 'part of'
    assert ont.predicate_name(Ontology.SUBCLASS) == 'subclass'
    assert ont.predicate_name(Ontology.DB_XREF) == 'database cross-reference'
    assert ont.predicate_name(Ontology.DERIVES_FROM) == 'derives from'
    assert ont.predicate_name('unknown') == ''


def test_type_uri_enum_covers_all_predicates():
    schema = get_schema('edges', 'ontology_terms_ontology_terms', 'Ontology')
    validator = Draft202012Validator(schema)
    base_doc = {
        '_key': 'CL_0000001_predicate_CL_0000002',
        '_from': 'ontology_terms/CL_0000001',
        '_to': 'ontology_terms/CL_0000002',
        'inverse_name': 'part of',
        'source': 'CL',
        'source_url': 'https://obophenotype.github.io/cell-ontology/',
        'class': 'biological relationship',
        'method': None,
        'files_filesets': 'files_filesets/IGVFFI0402TNDW',
    }
    ont = Ontology('IGVFFI1876TWNM.owl', 'cl')
    for predicate in Ontology.PREDICATES + Ontology.RESTRICTION_PREDICATES:
        doc = {
            **base_doc,
            'type_uri': str(predicate),
            'name': ont.predicate_name(predicate),
        }
        validator.validate(doc)


def test_to_key_handles_various_cases():
    assert Ontology.to_key(URIRef(
        'http://purl.obolibrary.org/obo/CLO_0027762#subclass?id=123'
    )) == 'CLO_0027762.subclass_id_123'
    assert Ontology.to_key(
        URIRef('http://example.org/hgnc/10001')) == 'HGNC_10001'
    assert Ontology.to_key(URIRef('http://example.org/12345')) is None
    assert Ontology.to_key(URIRef('http://example.org/abc def')) == 'abcdef'


def test_to_key_sanitizes_illegal_arangodb_key_characters():
    assert Ontology.sanitize_key(
        'Wikipedia_Artery#Systemic_arteries'
    ) == 'Wikipedia_Artery_Systemic_arteries'
    assert Ontology.sanitize_key('safe-Key_1.2:3') == 'safe-Key_1.2:3'


def test_source_name_keeps_hpo_label_for_hp_prefix():
    assert Ontology('IGVFFI0664IPKB.owl', 'hp').source_name() == 'HPO'
    assert Ontology('IGVFFI1876TWNM.owl', 'cl').source_name() == 'CL'
