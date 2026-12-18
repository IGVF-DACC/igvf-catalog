"""Ontology adapter that reads RDF/XML with the Inspector loader.

Inspector collects classes, English labels, and definitions. This adapter
writes the catalog record shape: primary and secondary terms, GO subontology,
database cross-references, and the subclass, part, and derives-from edges.
Names stay lowercased. One run writes three shared files for every ontology
it parses. Pass one ontology, or every ontology in a fixed order. A secondary
term is written once. A later copy replaces it when only the later copy has
a name, otherwise a definition, otherwise a description, otherwise a comment.
A term this run writes as primary is left out of the secondary file. A
database cross-reference is written only
when its target is a term this run writes.
"""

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
    INTERSECTION_OF,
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


class Ontology:
    """Parse RDF/XML ontologies with pyoxigraph into three shared output files.

    ``filepath`` is ``name=path``, or a list of those values, parsed in that
    order into the same writers. One value is one ontology. A stable secondary
    file needs every ontology, in a fixed order. Secondary terms are held
    until the run finishes, so a term imported before its home ontology is
    parsed can be dropped once that home record is primary.
    """

    # Full-run parse order: the IGVF portal ontology order, then the
    # catalog-only ontologies. The parser uses this to reject an unknown
    # name. File accessions come from the filepath. Download URLs live in
    # data_sources.yaml.
    ONTOLOGIES = (
        'uberon',
        'cl',
        'efo',
        'mondo',
        'oba',
        'obi',
        'clo',
        'doid',
        'hp',
        'ncit',
        'pcl',
        'go',
        'bao',
        'xco',
        # Catalog only. The portal ontology does not include these.
        'chebi',
        'vario',
        'orphanet',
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

    # Direct triples on the class.
    SUBCLASS = 'http://www.w3.org/2000/01/rdf-schema#subClassOf'
    DB_XREF = 'http://www.geneontology.org/formats/oboInOwl#hasDbXref'
    # NamedNodes for store queries. DB_XREF above is the edge-name key.
    ON_PROPERTY = pyoxigraph.NamedNode(
        'http://www.w3.org/2002/07/owl#onProperty')
    HAS_DB_XREF = pyoxigraph.NamedNode(
        'http://www.geneontology.org/formats/oboInOwl#hasDbXref')
    HAS_OBO_NAMESPACE = pyoxigraph.NamedNode(
        'http://www.geneontology.org/formats/oboInOwl#hasOBONamespace')
    # owl:onProperty values inside an owl:Restriction under rdfs:subClassOf.
    # develops_from and achieves_planned_objective are portal relations and
    # are not in the type_uri enum, so they are left out. These three plus
    # SUBCLASS and DB_XREF are that enum.
    # has part (BFO:0000051). The source entity has the target entity as a part.
    HAS_PART = 'http://purl.obolibrary.org/obo/BFO_0000051'
    # part of (BFO:0000050). The source entity is part of the target entity.
    PART_OF = 'http://purl.obolibrary.org/obo/BFO_0000050'
    # derives from (RO:0001000). The source entity derives from the target entity.
    DERIVES_FROM = 'http://purl.obolibrary.org/obo/RO_0001000'
    RESTRICTION_PREDICATES = [HAS_PART, PART_OF, DERIVES_FROM]
    # Catalog edge name and its inverse, keyed by predicate IRI.
    EDGE_NAMES = {
        HAS_PART: ('has part', 'part of'),
        PART_OF: ('part of', 'has part'),
        SUBCLASS: ('subclass', 'type of'),
        DB_XREF: ('database cross-reference', 'database cross-reference'),
        DERIVES_FROM: ('derives from', 'derives'),
    }

    # ArangoDB document keys only allow letters, digits, and _ - : . @ ( ) + , = ; $ ! * ' %
    ILLEGAL_KEY_CHARS_RE = re.compile(r"[^a-zA-Z0-9_\-:.@()+,=;$!*'%]")

    def __init__(
        self,
        filepath,
        node_primary_writer: Optional[Writer] = None,
        node_secondary_writer: Optional[Writer] = None,
        edge_primary_writer: Optional[Writer] = None,
        validate=True,
    ):
        self.filepaths = self._filepaths(filepath)
        self.node_primary_writer = node_primary_writer
        self.node_secondary_writer = node_secondary_writer
        self.edge_primary_writer = edge_primary_writer
        self.validate = validate
        if self.validate:
            self.schema_node = get_schema(
                'nodes', 'ontology_terms', 'Ontology')
            self.schema_edge = get_schema(
                'edges', 'ontology_terms_ontology_terms', 'Ontology')
            self.validator_node = Draft202012Validator(self.schema_node)
            self.validator_edge = Draft202012Validator(self.schema_edge)

    def _validate_doc(self, doc, type):
        try:
            if type == 'node':
                self.validator_node.validate(doc)
            else:
                self.validator_edge.validate(doc)
        except ValidationError as e:
            raise ValueError(f'Document validation failed: {e.message}')

    @staticmethod
    def source_name(ontology):
        key = ontology.lower()
        return Ontology.SOURCE_NAMES.get(key, key.upper())

    def _save_node(self, props, primary=True):
        writer = self.node_primary_writer if primary else self.node_secondary_writer
        writer.write(json.dumps(props) + '\n')

    def _save_edge(self, props):
        self.edge_primary_writer.write(json.dumps(props) + '\n')

    def predicate_name(self, predicate):
        labels = Ontology.EDGE_NAMES.get(str(predicate))
        return labels[0] if labels else ''

    @classmethod
    def _get_term_id(cls, tail):
        """Local id for the last path segment.

        A fragment is the id when it is already that prefix's term id.
        Otherwise the whole segment is the id.

        bao#BAO_0000005 -> BAO_0000005
        rdf-schema#subClassOf -> rdf-schema#subClassOf
        GO_0000001 -> GO_0000001
        """
        head, separator, fragment = tail.partition('#')
        if separator and fragment.lower().startswith(head.lower() + '_'):
            return fragment
        return tail

    @classmethod
    def get_key(cls, node_uri):
        """ArangoDB key for a term or predicate IRI.

        The key is the last path segment. A fragment that is already that
        prefix's term id is kept whole. '#', '?', '&', and '=' are rewritten,
        and spaces are removed. An empty key, or one that is only digits once
        dots are removed, is None because ArangoDB would reject it.

        http://purl.obolibrary.org/obo/GO_0000001 -> GO_0000001
        http://www.bioassayontology.org/bao#BAO_0000005 -> BAO_0000005
        http://www.w3.org/2000/01/rdf-schema#subClassOf -> rdf-schema.subClassOf
        http://example.org/nsf2_full_mtg#CL_0000128 -> nsf2_full_mtg.CL_0000128
        http://purl.obolibrary.org/obo/CLO_0027762#subclass?id=123 -> CLO_0027762.subclass_id_123
        http://example.org/hgnc/10001 -> HGNC_10001
        http://example.org/12345 -> None
        https://creativecommons.org/licenses/by/4.0/ -> None
        """
        components = str(node_uri).split('/')
        key = Ontology._get_term_id(components[-1])
        key = key.replace('#', '.').replace('?', '_')
        key = key.replace('&', '.').replace('=', '_')
        key = key.replace('/', '_').replace('~', '.')
        key = key.replace(' ', '')
        if len(components) >= 2 and components[-2] == 'hgnc':
            key = components[-2].upper() + '_' + components[-1]
        # A trailing slash leaves an empty last segment. ArangoDB rejects an empty key.
        if not key or key.replace('.', '').isnumeric():
            return None
        return cls.sanitize_key(key)

    @classmethod
    def sanitize_key(cls, key):
        """Replace characters ArangoDB disallows in document keys (e.g. '#', '/') with '_'."""
        return cls.ILLEGAL_KEY_CHARS_RE.sub('_', key)

    @staticmethod
    def _filepaths(filepath):
        """Turn name=path values into (ontology name, path) pairs.

        One string is one file. A list is several files, in that order.
        cl=/data/IGVFFI1458LIUD.owl.gz -> ('cl', '/data/IGVFFI1458LIUD.owl.gz')
        """
        if filepath is None:
            raise ValueError(
                'Pass filepath as name=path, for example '
                'cl=/data/IGVFFI1458LIUD.owl.gz')
        specs = [filepath] if isinstance(filepath, str) else list(filepath)
        if not specs:
            raise ValueError('filepath is empty')
        files = []
        for spec in specs:
            name, separator, path = str(spec).partition('=')
            if not separator or not name or not path:
                raise ValueError(
                    'filepath must be name=path, for example '
                    'cl=/data/IGVFFI1458LIUD.owl.gz')
            files.append((name, path))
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

            # The same subject, predicate, and object can be asserted by more
            # than one ontology. Keep the first copy, in filepath order.
            self._edge_keys = set()
            # Primary keys are known only after every file. Secondary records
            # stay here until then, one per key.
            self._primary_term_keys = set()
            self._secondary_terms = {}
            # A cross-reference target may be a class in a later file. Hold
            # these edges until every term this run will write is known.
            self._pending_dbxrefs = []

            for ontology, filepath in self.filepaths:
                self.ontology = ontology
                self.filepath = filepath
                self.file_accession = get_file_accession(filepath)
                self._process_ontology()
            self._flush_secondary_terms()
            self._flush_dbxrefs()

    def _process_ontology(self):
        self.file_fileset = get_file_fileset_by_accession_in_arangodb(
            self.file_accession)
        file_set_accession = self.file_fileset.get(
            'file_set_id') if self.file_fileset else None
        # The edge file is not tagged. Its accessions are the same as the
        # ontology_terms files. File accessions go on the primary terms file
        # and file-set accessions go on the secondary terms file. We tag this
        # way to fit the 256-character limit on one S3 tag value.
        self.node_primary_writer.add_tag(
            'portal_accessions', self.file_accession)
        if file_set_accession:
            self.node_secondary_writer.add_tag(
                'portal_accessions', file_set_accession)

        self.collection_class = self.file_fileset['class']
        self.method = self.file_fileset['method']
        print('Processing {}...'.format(self.ontology))
        inspector = Inspector(self.filepath)
        # BAO is the only ontology whose class text is not in the portal file.
        if self.ontology == 'bao':
            inspector.load_bao_annotations()
        # Keys already written for this file. Two IRIs can share a key after
        # get_key rewrites them, and the first one is kept.
        self._current_file_term_keys = set()
        for cls in inspector.allclasses:
            self._write_term(inspector, cls)
            self._write_edges_none_dbxrefs(inspector, cls)
        self._write_edges_dbxrefs(inspector)

    def _write_term(self, inspector, subject):
        iri = node_text(subject)
        key = Ontology.get_key(iri)
        if key is None or key in self._current_file_term_keys:
            return
        if not isinstance(subject, pyoxigraph.NamedNode):
            return
        # Same id get_key uses, so bao#BAO_0000005 is the primary term BAO_0000005.
        tail = iri.split('/')[-1]
        term_id = Ontology._get_term_id(tail)
        synonyms = inspector.get_synonyms(subject)
        fields = inspector.definition_fields(subject)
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
            'source': self.source_name(self.ontology),
            'source_url': Ontology.SOURCE_LINKS.get(self.ontology.lower()),
            'subontology': self._subontology(inspector, subject),
            'class': self.collection_class,
            'method': self.method,
            'files_filesets': 'files_filesets/' + self.file_accession,
        }
        # Own terms are primary; terms imported from another ontology are secondary.
        # Match the id prefix as a token so CL keeps CL_* and not CLM_* or CLO_*.
        primary = term_id.lower().startswith(self.ontology.lower() + '_')
        if self.validate:
            self._validate_doc(props, 'node')
        if primary:
            self._save_node(props, True)
            self._primary_term_keys.add(key)
        else:
            # Keep one secondary record for this key. Compare name, then
            # definition, then description, then comments. When only one
            # record has that field, that record is kept.
            stored = self._secondary_terms.get(key)
            if stored is None or self._later_secondary_is_more_complete(stored, props):
                self._secondary_terms[key] = props
        self._current_file_term_keys.add(key)

    @staticmethod
    def _later_secondary_is_more_complete(earlier, later):
        """True when later should replace earlier.

        Compare name, then definition, then description, then comments.
        When only one record has the field, that record wins. When both
        have it or both lack it, compare the next field.
        """
        for field in ('name', 'definition', 'description', 'comments'):
            earlier_has = bool(earlier.get(field))
            later_has = bool(later.get(field))
            if later_has and not earlier_has:
                return True
            if earlier_has and not later_has:
                return False
        return False

    def _flush_secondary_terms(self):
        """Write secondary terms that this run did not also write as primary."""
        for key, props in self._secondary_terms.items():
            if key in self._primary_term_keys:
                continue
            self._save_node(props, False)

    def _flush_dbxrefs(self):
        """Write cross-references whose target is a term this run wrote."""
        term_keys = self._primary_term_keys | self._secondary_terms.keys()
        for props in self._pending_dbxrefs:
            to_key = props['_to'].split('/', 1)[-1]
            if to_key not in term_keys:
                continue
            self._save_edge(props)

    def _subontology(self, inspector, subject):
        if self.ontology != 'go':
            return None
        for namespace in inspector.objects(subject, Ontology.HAS_OBO_NAMESPACE):
            text = node_text(namespace)
            if text in Ontology.GO_SUBONTOLGIES:
                return text
        return None

    def _write_edges_none_dbxrefs(self, inspector, cls):
        """A named rdfs:subClassOf parent is a subclass edge.

        A blank parent is an owl:Restriction. Its edge uses the onProperty
        value, not subClassOf.
        """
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
        """Write has-part, part-of, and derives-from edges from one restriction."""
        for prop in inspector.objects(restriction, Ontology.ON_PROPERTY):
            predicate = node_text(prop)
            if predicate not in Ontology.RESTRICTION_PREDICATES:
                continue
            if predicate == Ontology.DERIVES_FROM:
                targets = self._derives_from_targets(inspector, restriction)
            else:
                targets = [
                    filler for filler in inspector.objects(
                        restriction, SOME_VALUES_FROM)
                    if not is_blank(filler)
                ]
            if not targets:
                targets = [
                    filler for filler in inspector.objects(
                        restriction, ALL_VALUES_FROM)
                    if not is_blank(filler)
                ]
            for target in targets:
                self._write_edge(cls, predicate, target)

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

    def _write_edges_dbxrefs(self, inspector):
        """Write oboInOwl:hasDbXref literals. These are not OWL restrictions."""
        for subject, dbxref in inspector.subject_objects(Ontology.HAS_DB_XREF):
            if is_blank(subject) or not isinstance(dbxref, pyoxigraph.Literal):
                continue
            self._write_term(inspector, subject)
            dbxref_text = node_text(dbxref)
            if dbxref_text == node_text(subject):
                continue
            if len(dbxref_text.split(':')) != 2:
                continue
            to_key = Ontology.sanitize_key(dbxref_text.replace(':', '_'))
            from_key = Ontology.get_key(node_text(subject))
            if from_key is None or from_key == to_key:
                continue
            self._write_edge(subject, Ontology.DB_XREF,
                             to_key, target_is_key=True)

    def _write_edge(self, source, predicate, target, target_is_key=False):
        from_key = Ontology.get_key(node_text(source))
        predicate_iri = str(predicate)
        if target_is_key:
            to_key = target
        else:
            to_key = Ontology.get_key(node_text(target))
        predicate_key = Ontology.get_key(predicate_iri)
        if from_key is None or to_key is None or predicate_key is None:
            return
        key = f'{from_key}_{predicate_key}_{to_key}'
        if key in self._edge_keys:
            return
        labels = Ontology.EDGE_NAMES.get(predicate_iri)
        if labels is None:
            return
        name, inverse_name = labels
        props = {
            '_key': key,
            '_from': 'ontology_terms/' + from_key,
            '_to': 'ontology_terms/' + to_key,
            'name': name,
            'inverse_name': inverse_name,
            'type_uri': predicate_iri,
            'source': self.source_name(self.ontology),
            'source_url': Ontology.SOURCE_LINKS.get(self.ontology.lower()),
            'class': self.collection_class,
            'method': self.method,
            'files_filesets': 'files_filesets/' + self.file_accession,
        }
        if self.validate:
            self._validate_doc(props, 'edge')
        self._edge_keys.add(key)
        if name == 'database cross-reference':
            self._pending_dbxrefs.append(props)
        else:
            self._save_edge(props)
