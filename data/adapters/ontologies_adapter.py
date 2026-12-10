"""Ontology adapter that reads RDF/XML with the Inspector loader.

Inspector collects classes, English labels, and definitions. This adapter
writes the catalog record shape: primary and secondary terms, GO subontology,
database cross-references, and the subclass, part, and derives-from edges.
Names stay lowercased. One run writes three shared files for every ontology
it parses. Pass one ontology, or every ontology in a fixed order. A secondary
term is written once: a later copy replaces it only when that copy adds a
name, or adds a definition, description, or comment to a name. A term this run writes as primary is
left out of the secondary file. A database cross-reference is written only
when its target is a term this run writes.
"""

import gzip
import json
import re
from contextlib import ExitStack
from typing import Optional

import pyoxigraph
from jsonschema import Draft202012Validator, ValidationError

from adapters.archive_utils import get_file_accession
from adapters.helpers import get_file_fileset_by_accession_in_arangodb
from adapters.ontology_inspector import (
    ALL_VALUES_FROM,
    HAS_DB_XREF,
    HAS_OBO_NAMESPACE,
    HAS_RELATED_SYNONYM,
    INTERSECTION_OF,
    ON_PROPERTY,
    RDF_FIRST,
    RDF_REST,
    SOME_VALUES_FROM,
    SUBCLASS,
    Inspector,
    is_blank,
    node_text,
)
from adapters.writer import Writer
from schemas.registry import get_schema

# Catalog edge predicates. develops_from and achieves_planned_objective are
# portal relations and are not in the catalog type_uri enum.
_RESTRICTION_PREDICATES = {
    'http://purl.obolibrary.org/obo/BFO_0000051',
    'http://purl.obolibrary.org/obo/BFO_0000050',
    'http://purl.obolibrary.org/obo/RO_0001000',
}


class Ontology:
    """Parse RDF/XML ontologies with pyoxigraph into three shared output files.

    ``ontology_files`` is a list of ``(ontology name, filepath)`` pairs parsed
    in that order into the same writers. A single ``filepath`` and ``ontology``
    is the one-ontology case. Load secondary files before primary files. A
    stable secondary file needs every ontology, in a fixed order. Secondary
    terms are held until the run finishes, so a term imported before its home
    ontology is parsed can be dropped once that home record is primary.
    """

    # Known ontology names, in the order a full run parses them. The parser
    # uses this only to reject an unknown name. File accessions come from the
    # filepath. Download URLs live in data_sources.yaml.
    ONTOLOGIES = (
        'uberon',
        'clo',
        'cl',
        'pcl',
        'hp',
        'mondo',
        'go',
        'efo',
        'chebi',
        'vario',
        'orphanet',
        'ncit',
        'oba',
        'doid',
        'obi',
        'xco',
        'bao',
    )

    SOURCE_LINKS = {
        'go': 'https://geneontology.org/',
        'clo': 'https://obofoundry.org/ontology/clo.html',
        'chebi': 'https://www.ebi.ac.uk/chebi/',
        'cl': 'https://obophenotype.github.io/cell-ontology/',
        'pcl': 'https://obophenotype.github.io/provisional_cell_ontology/',
        'efo': 'https://www.ebi.ac.uk/efo/',
        'mondo': 'https://mondo.monarchinitiative.org/',
        'ncit': 'https://github.com/NCI-Thesaurus/thesaurus-obo-edition',
        'oncotree': 'https://github.com/cBioPortal/oncotree',
        'uberon': 'https://obophenotype.github.io/uberon/',
        'vario': 'http://variationontology.org/',
        'hp': 'https://hpo.jax.org/',
        'encode': 'https://encodeproject.org',
        'bao': 'http://bioassayontology.org/',
        'oba': 'https://github.com/obophenotype/bio-attribute-ontology',
        'orphanet': 'https://www.orpha.net/',
        'doid': 'https://disease-ontology.org/',
        'obi': 'https://obi-ontology.org/',
        'xco': 'https://obofoundry.org/ontology/xco.html',
    }

    # Catalog source label when it is not the ontology key in uppercase.
    # The key is the term-id prefix (hp matches HP_*); parsed records stay HPO.
    SOURCE_NAMES = {
        'hp': 'HPO',
    }

    GO_SUBONTOLGIES = ['molecular_function',
                       'cellular_component', 'biological_process']

    HAS_PART = 'http://purl.obolibrary.org/obo/BFO_0000051'
    PART_OF = 'http://purl.obolibrary.org/obo/BFO_0000050'
    SUBCLASS = 'http://www.w3.org/2000/01/rdf-schema#subClassOf'
    DB_XREF = 'http://www.geneontology.org/formats/oboInOwl#hasDbXref'
    DERIVES_FROM = 'http://purl.obolibrary.org/obo/RO_0001000'

    # Keep this in sync with the type_uri enum in
    # data/schemas/edges/ontology_terms_ontology_terms.Ontology.json.
    PREDICATES = [SUBCLASS, DB_XREF]
    RESTRICTION_PREDICATES = [HAS_PART, PART_OF, DERIVES_FROM]

    # ArangoDB document keys only allow letters, digits, and _ - : . @ ( ) + , = ; $ ! * ' %
    ILLEGAL_KEY_CHARS_RE = re.compile(r"[^a-zA-Z0-9_\-:.@()+,=;$!*'%]")

    OUTPUTS = (
        ('-ontology-terms-primary.jsonl', 'ontology_terms/primary.jsonl.gz'),
        ('-ontology-terms-secondary.jsonl', 'ontology_terms/secondary.jsonl.gz'),
        ('-ontology-terms-edge-primary.jsonl',
         'ontology_terms_ontology_terms/primary.jsonl.gz'),
    )

    def __init__(
        self,
        filepath=None,
        ontology=None,
        node_primary_writer: Optional[Writer] = None,
        node_secondary_writer: Optional[Writer] = None,
        edge_primary_writer: Optional[Writer] = None,
        edge_secondary_writer: Optional[Writer] = None,
        validate=True,
        ontology_files=None,
    ):
        files = self._ontology_files(filepath, ontology, ontology_files)
        first_ontology, first_path = files[0]
        self.ontology_files = files
        self.filepath = first_path
        self.ontology = first_ontology
        self.file_accession = get_file_accession(first_path)
        self.node_primary_writer = node_primary_writer
        self.node_secondary_writer = node_secondary_writer
        self.edge_primary_writer = edge_primary_writer
        self.edge_secondary_writer = edge_secondary_writer
        self.validate = validate
        if self.validate:
            self.schema_node = get_schema(
                'nodes', 'ontology_terms', 'Ontology')
            self.schema_edge = get_schema(
                'edges', 'ontology_terms_ontology_terms', 'Ontology')
            self.validator_node = Draft202012Validator(self.schema_node)
            self.validator_edge = Draft202012Validator(self.schema_edge)

    def validate_doc(self, doc, type):
        try:
            if type == 'node':
                self.validator_node.validate(doc)
            else:
                self.validator_edge.validate(doc)
        except ValidationError as e:
            raise ValueError(f'Document validation failed: {e.message}')

    def source_name(self):
        key = self.ontology.lower()
        return Ontology.SOURCE_NAMES.get(key, key.upper())

    def save_props(self, props, primary=True, prop_type='node'):
        save_to = self.outputs[prop_type]['primary']
        if not primary:
            save_to = self.outputs[prop_type]['secondary']
        save_to.write(json.dumps(props) + '\n')

    def predicate_name(self, predicate):
        predicate = str(predicate)
        if predicate == Ontology.HAS_PART:
            return 'has part'
        elif predicate == Ontology.PART_OF:
            return 'part of'
        elif predicate == Ontology.SUBCLASS:
            return 'subclass'
        elif predicate == Ontology.DB_XREF:
            return 'database cross-reference'
        elif predicate == Ontology.DERIVES_FROM:
            return 'derives from'
        return ''

    @classmethod
    def to_key(cls, node_uri):
        components = str(node_uri).split('/')
        key = components[-1]
        key = key.replace('#', '.').replace('?', '_')
        key = key.replace('&', '.').replace('=', '_')
        key = key.replace('/', '_').replace('~', '.')
        key = key.replace(' ', '')
        if len(components) >= 2 and components[-2] == 'hgnc':
            key = components[-2].upper() + '_' + components[-1]
        if key.replace('.', '').isnumeric():
            return None
        return cls.sanitize_key(key)

    @classmethod
    def sanitize_key(cls, key):
        """Replace characters ArangoDB disallows in document keys (e.g. '#', '/') with '_'."""
        return cls.ILLEGAL_KEY_CHARS_RE.sub('_', key)

    @staticmethod
    def _ontology_files(filepath, ontology, ontology_files):
        if ontology_files is not None:
            files = list(ontology_files)
        elif filepath is not None and ontology is not None:
            files = [(ontology, filepath)]
        else:
            raise ValueError(
                'Pass filepath and ontology, or ontology_files as '
                '(ontology name, filepath) pairs')
        if not files:
            raise ValueError('ontology_files is empty')
        unknown = [name for name,
                   _path in files if name not in Ontology.ONTOLOGIES]
        if unknown:
            raise ValueError(
                'Unknown ontology names: ' + ', '.join(unknown))
        return files

    def process_file(self):
        # Writers stay open for every ontology so one run appends into the
        # same three files. ExitStack still closes them if a later file fails.
        # Every edge is a statement from the file being parsed, so there is
        # no secondary edge file.
        with ExitStack() as stack:
            stack.enter_context(self.node_primary_writer)
            stack.enter_context(self.node_secondary_writer)
            stack.enter_context(self.edge_primary_writer)

            self.outputs = {
                'node': {
                    'primary': self.node_primary_writer,
                    'secondary': self.node_secondary_writer
                },
                'edge': {
                    'primary': self.edge_primary_writer,
                    'secondary': self.edge_primary_writer
                }
            }
            # The same subject, predicate, and object can be asserted by more
            # than one ontology. Keep the first copy, in ontology_files order.
            self._written_edges = set()
            # Primary keys are known only after every file. Secondary records
            # stay here until then, one per key.
            self._primary_term_keys = set()
            self._secondary_terms = {}
            # A cross-reference target may be a class in a later file. Hold
            # these edges until every term this run will write is known.
            self._pending_xrefs = []
            self._tagged_accessions = set()

            for ontology, filepath in self.ontology_files:
                self.ontology = ontology
                self.filepath = filepath
                self.file_accession = get_file_accession(filepath)
                self.process_ontology()
            self._flush_secondary_terms()
            self._flush_dbxrefs()

    def process_ontology(self):
        self.file_fileset = get_file_fileset_by_accession_in_arangodb(
            self.file_accession)
        file_set_accession = self.file_fileset.get(
            'file_set_id') if self.file_fileset else None
        # The edge file is not tagged. Its accessions are the same as the
        # ontology_terms files. File accessions go on the primary terms file
        # and file-set accessions go on the secondary terms file. We tag this
        # way to fit the 256-character limit on one S3 tag value.
        self._tag_portal_accession(
            self.node_primary_writer, self.file_accession)
        self._tag_portal_accession(
            self.node_secondary_writer, file_set_accession)

        self.collection_class = self.file_fileset['class']
        self.method = self.file_fileset['method']
        self._ensure_rdf_xml()
        print('Processing {}...'.format(self.ontology))
        inspector = Inspector(self.filepath)
        self._written_terms = set()
        for cls in inspector.allclasses:
            self._write_term(inspector, cls)
            self._write_class_edges(inspector, cls)
        self._write_dbxrefs(inspector)

    def _tag_portal_accession(self, writer, accession):
        if not accession or accession in self._tagged_accessions:
            return
        self._tagged_accessions.add(accession)
        writer.add_tag('portal_accessions', accession)

    def _ensure_rdf_xml(self):
        opener = gzip.open if str(self.filepath).endswith('.gz') else open
        with opener(self.filepath, 'rb') as handle:
            head = handle.read(4096).lstrip()
        if not head.startswith(b'<'):
            raise ValueError(
                f'{self.filepath} is not RDF/XML. Ontology reads '
                'RDF/XML ontology files.'
            )

    def _write_term(self, inspector, subject):
        iri = node_text(subject)
        key = Ontology.to_key(iri)
        if key is None or key in self._written_terms:
            return
        if not isinstance(subject, pyoxigraph.NamedNode):
            return
        term_id = iri.split('/')[-1]
        synonyms = inspector.get_synonyms(subject)
        for synonym in inspector.objects(subject, HAS_RELATED_SYNONYM):
            text = node_text(synonym)
            if text not in synonyms:
                synonyms.append(text)
        fields = inspector.definition_fields(subject, self.ontology)
        props = {
            '_key': key,
            'uri': iri,
            'term_id': term_id,
            'name': inspector.preferred_label(subject).lower(),
            'definition': fields.get('definition') or '',
            'description': fields.get('description') or '',
            'comments': fields.get('comments') or [],
            'is_obsolete': inspector.is_obsolete(subject),
            'synonyms': synonyms,
            'source': self.source_name(),
            'source_url': Ontology.SOURCE_LINKS.get(self.ontology.lower()),
            'subontology': self._subontology(inspector, subject),
            'class': self.collection_class,
            'method': self.method,
            'files_filesets': 'files_filesets/' + self.file_accession,
        }
        if self.validate:
            self.validate_doc(props, 'node')
        # Own terms are primary; terms imported from another ontology are secondary.
        # Match the id prefix as a token so CL keeps CL_* and not CLM_* or CLO_*.
        if term_id.lower().startswith(self.ontology.lower() + '_'):
            self.save_props(props, True, 'node')
            self._primary_term_keys.add(key)
        else:
            self._keep_secondary_term(props)
        self._written_terms.add(key)

    def _keep_secondary_term(self, props):
        """Keep one secondary record for this key.

        A later record replaces the stored one when it has a name and the
        stored record does not, or when it has a name and a definition,
        description, or comment and the stored record has a name only. Every
        other later record is dropped.
        """
        stored = self._secondary_terms.get(props['_key'])
        if stored is None or self._later_secondary_is_more_complete(stored, props):
            self._secondary_terms[props['_key']] = props

    @staticmethod
    def _has_term_text(props):
        return bool(
            props.get('definition')
            or props.get('description')
            or props.get('comments')
        )

    @staticmethod
    def _later_secondary_is_more_complete(earlier, later):
        earlier_name = earlier.get('name') or ''
        later_name = later.get('name') or ''
        if later_name and not earlier_name:
            return True
        if (later_name and Ontology._has_term_text(later)
                and earlier_name and not Ontology._has_term_text(earlier)):
            return True
        return False

    def _flush_secondary_terms(self):
        """Write secondary terms that this run did not also write as primary."""
        for key, props in self._secondary_terms.items():
            if key in self._primary_term_keys:
                continue
            self.save_props(props, False, 'node')

    def _written_term_keys(self):
        """Primary terms plus secondary terms that were not also primary."""
        return self._primary_term_keys | self._secondary_terms.keys()

    def _flush_dbxrefs(self):
        """Write cross-references whose target is a term this run wrote."""
        term_keys = self._written_term_keys()
        for props in self._pending_xrefs:
            to_key = props['_to'].split('/', 1)[-1]
            if to_key not in term_keys:
                continue
            self.save_props(props, True, 'edge')

    def _subontology(self, inspector, subject):
        if self.ontology != 'go':
            return None
        for namespace in inspector.objects(subject, HAS_OBO_NAMESPACE):
            text = node_text(namespace)
            if text in Ontology.GO_SUBONTOLGIES:
                return text
        return None

    def _write_class_edges(self, inspector, cls):
        for parent in inspector.objects(cls, SUBCLASS):
            if is_blank(parent):
                self._write_restriction(inspector, cls, parent)
                continue
            if parent.value in (
                    'http://www.w3.org/2002/07/owl#Thing',
                    'http://www.w3.org/2002/07/owl#Nothing',
                    'http://www.w3.org/2000/01/rdf-schema#Resource',
                    'http://www.w3.org/2000/01/rdf-schema#Literal',
            ):
                continue
            self._write_edge(cls, Ontology.SUBCLASS, parent)

    def _write_restriction(self, inspector, cls, restriction):
        for prop in inspector.objects(restriction, ON_PROPERTY):
            predicate = node_text(prop)
            if predicate not in _RESTRICTION_PREDICATES:
                continue
            for target in self._restriction_targets(inspector, restriction, predicate):
                self._write_edge(cls, predicate, target)

    def _restriction_targets(self, inspector, restriction, predicate):
        if predicate == str(Ontology.DERIVES_FROM):
            targets = self._derives_from_targets(inspector, restriction)
            if targets:
                return targets
        else:
            targets = [
                filler for filler in inspector.objects(restriction, SOME_VALUES_FROM)
                if not is_blank(filler)
            ]
            if targets:
                return targets
        return [
            filler for filler in inspector.objects(restriction, ALL_VALUES_FROM)
            if not is_blank(filler)
        ]

    def _derives_from_targets(self, inspector, restriction):
        """Named derives_from fillers, including intersection lists.

        A named filler is stored as itself. A blank filler is an intersection
        list. Each named rdf:first member is stored. The following restriction's
        someValuesFrom intersection is walked the same way: each named first
        member, then the named member on the rest of that list.
        """
        targets = []
        for filler in inspector.objects(restriction, SOME_VALUES_FROM):
            if not is_blank(filler):
                targets.append(filler)
                continue
            for intersection in inspector.objects(filler, INTERSECTION_OF):
                for first in inspector.objects(intersection, RDF_FIRST):
                    if not is_blank(first):
                        targets.append(first)
                for rest in inspector.objects(intersection, RDF_REST):
                    for rest_first in inspector.objects(rest, RDF_FIRST):
                        for inner_filler in inspector.objects(
                                rest_first, SOME_VALUES_FROM):
                            for inner_intersection in inspector.objects(
                                    inner_filler, INTERSECTION_OF):
                                targets.extend(self._intersection_members(
                                    inspector, inner_intersection))
        return targets

    def _intersection_members(self, inspector, intersection):
        members = []
        for member in inspector.objects(intersection, RDF_FIRST):
            if not is_blank(member):
                members.append(member)
        for rest in inspector.objects(intersection, RDF_REST):
            for next_member in inspector.objects(rest, RDF_FIRST):
                if not is_blank(next_member):
                    members.append(next_member)
        return members

    def _write_dbxrefs(self, inspector):
        for subject, xref in inspector.subject_objects(HAS_DB_XREF):
            if is_blank(subject) or not isinstance(xref, pyoxigraph.Literal):
                continue
            self._write_term(inspector, subject)
            xref_text = node_text(xref)
            if xref_text == node_text(subject):
                continue
            if len(xref_text.split(':')) != 2:
                continue
            to_key = Ontology.sanitize_key(xref_text.replace(':', '_'))
            from_key = Ontology.to_key(node_text(subject))
            if from_key is None or from_key == to_key:
                continue
            self._write_edge(subject, Ontology.DB_XREF,
                             to_key, target_is_key=True)

    def _write_edge(self, source, predicate, target, target_is_key=False):
        from_key = Ontology.to_key(node_text(source))
        # rdflib URIRef is a str subclass. Keep a plain str so schema
        # validation accepts the predicate IRI.
        predicate_iri = predicate if type(
            predicate) is str else node_text(predicate)
        if target_is_key:
            to_key = target
        else:
            to_key = Ontology.to_key(node_text(target))
        predicate_key = Ontology.to_key(predicate_iri)
        if from_key is None or to_key is None or predicate_key is None:
            return
        key = f'{from_key}_{predicate_key}_{to_key}'
        if key in self._written_edges:
            return
        name = self.predicate_name(predicate_iri)
        inverse_name = {
            'subclass': 'type of',
            'database cross-reference': 'database cross-reference',
            'derives from': 'derives',
            'has part': 'part of',
            'part of': 'has part',
            'originate from same individual as': 'originate from same individual as',
        }.get(name)
        if inverse_name is None:
            return
        props = {
            '_key': key,
            '_from': 'ontology_terms/' + from_key,
            '_to': 'ontology_terms/' + to_key,
            'name': name,
            'inverse_name': inverse_name,
            'type_uri': predicate_iri,
            'source': self.source_name(),
            'source_url': Ontology.SOURCE_LINKS.get(self.ontology.lower()),
            'class': self.collection_class,
            'method': self.method,
            'files_filesets': 'files_filesets/' + self.file_accession,
        }
        if self.validate:
            self.validate_doc(props, 'edge')
        self._written_edges.add(key)
        if name == 'database cross-reference':
            self._pending_xrefs.append(props)
            return
        self.save_props(props, True, 'edge')
