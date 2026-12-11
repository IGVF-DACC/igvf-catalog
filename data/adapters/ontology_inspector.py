"""Read one RDF/XML ontology and answer class, label, and definition queries.

This is the catalog copy of the IGVF portal Inspector. It loads a plain or
gzipped RDF/XML file with pyoxigraph. Callers use it to list classes and read
labels, definitions, synonyms, and parents. Portal slims, closures, and NTR
terms stay in the ontology repo.
"""

import collections
import gzip
import io
import urllib.error
import urllib.parse
import urllib.request

import pyoxigraph as ox


RDF = 'http://www.w3.org/1999/02/22-rdf-syntax-ns#'
RDFS = 'http://www.w3.org/2000/01/rdf-schema#'
OWL = 'http://www.w3.org/2002/07/owl#'
SKOS = 'http://www.w3.org/2004/02/skos/core#'
OBO = 'http://purl.obolibrary.org/obo/'
OBO_OWL = 'http://www.geneontology.org/formats/oboInOwl#'
XSD = 'http://www.w3.org/2001/XMLSchema#'


def N(iri):
    return ox.NamedNode(iri)


TYPE = N(RDF + 'type')
RDF_FIRST = N(RDF + 'first')
RDF_REST = N(RDF + 'rest')
RDF_NIL = N(RDF + 'nil')
LABEL = N(RDFS + 'label')
SUBCLASS = N(RDFS + 'subClassOf')
OWL_THING = N(OWL + 'Thing')
OWL_DEPRECATED = N(OWL + 'deprecated')
SOME_VALUES_FROM = N(OWL + 'someValuesFrom')
ALL_VALUES_FROM = N(OWL + 'allValuesFrom')
INTERSECTION_OF = N(OWL + 'intersectionOf')
UNION_OF = N(OWL + 'unionOf')
EQUIVALENT_CLASS = N(OWL + 'equivalentClass')
DISJOINT_WITH = N(OWL + 'disjointWith')
ON_PROPERTY = N(OWL + 'onProperty')
OWL_IMPORTS = N(OWL + 'imports')
CLASS_TYPES = {N(OWL + 'Class'), N(RDFS + 'Class'), N(SKOS + 'Concept')}
DATATYPE = RDFS + 'Datatype'
USED_SUBJECT_AND_OBJECT = {SUBCLASS, EQUIVALENT_CLASS, DISJOINT_WITH}
USED_OBJECT = {SOME_VALUES_FROM, ALL_VALUES_FROM}
LIST_HEADS = {INTERSECTION_OF, UNION_OF}
NOT_A_REAL_CLASS = {OWL + 'Thing', OWL +
                    'Nothing', RDFS + 'Literal', RDFS + 'Resource'}

ALTERNATIVE_TERM = N(OBO + 'IAO_0000118')
HAS_EXACT_SYNONYM = N(OBO_OWL + 'hasExactSynonym')
HAS_RELATED_SYNONYM = N(OBO_OWL + 'hasRelatedSynonym')
OBOINOWL_DEPRECATED = N(OBO_OWL + 'deprecated')
# BAO vocabulary modules use this IRI, not oboInOwl:deprecated.
OBO_DEPRECATED = N(OBO + 'deprecated')
OBOINOWL_OBSOLETE_CLASS = N(OBO_OWL + 'ObsoleteClass')
HAS_DB_XREF = N(OBO_OWL + 'hasDbXref')
HAS_OBO_NAMESPACE = N(OBO_OWL + 'hasOBONamespace')

# OLS shows one heading per property. The heading is Definition for IAO:0000115
# and for a property whose local name is "definition". Dublin Core description
# properties are Description. rdfs:comment is the portal comments list.
IAO_DEFINITION = OBO + 'IAO_0000115'
EFO_DEFINITION = 'http://www.ebi.ac.uk/efo/definition'
DC_DESCRIPTION = 'http://purl.org/dc/elements/1.1/description'
DCTERMS_DESCRIPTION = 'http://purl.org/dc/terms/description'
COMMENT_IRI = RDFS + 'comment'
DEFINITION_FIELD = {
    IAO_DEFINITION: 'definition',
    EFO_DEFINITION: 'definition',
    DC_DESCRIPTION: 'description',
    DCTERMS_DESCRIPTION: 'description',
    COMMENT_IRI: 'comments',
}
# Every ontology reads the same properties from its own file. Orphanet's
# definitions are the EFO definition property. EFO class comments are
# rdfs:comment. BAO's text is in its vocabulary imports, recorded below.
DEFINITION_PROPERTIES = [
    IAO_DEFINITION,
    EFO_DEFINITION,
    DC_DESCRIPTION,
    DCTERMS_DESCRIPTION,
    COMMENT_IRI,
]
# Copied from a BAO vocabulary import into the store. Labels and definition
# fields are recorded separately. Subclass triples are not copied, so an
# import cannot add a class or an edge.
BAO_IMPORT_STORE_PREDICATES = {
    LABEL,
    HAS_EXACT_SYNONYM,
    ALTERNATIVE_TERM,
    HAS_RELATED_SYNONYM,
    OWL_DEPRECATED,
    OBOINOWL_DEPRECATED,
    OBO_DEPRECATED,
}
DEFINITION_PREDICATES = {N(iri) for iri in DEFINITION_FIELD}


def is_blank(node):
    return isinstance(node, ox.BlankNode)


def node_text(node):
    """Lexical value of a named node or literal. Blank nodes use their local id."""
    if isinstance(node, (ox.NamedNode, ox.Literal, ox.BlankNode)):
        return node.value
    return '' if node is None else str(node)


def ignorable(iri):
    """Built-in OWL/RDFS terms and XSD datatypes are not classes."""
    return iri in NOT_A_REAL_CLASS or iri.startswith(XSD)


def is_bao_vocabulary_import(iri):
    """BAO's own modules. bao_external.owl and its /external/ slices are not."""
    parsed = urllib.parse.urlparse(str(iri))
    host = parsed.netloc.lower()
    if host not in ('www.bioassayontology.org', 'bioassayontology.org'):
        return False
    return 'external' not in parsed.path.lower()


def fetch_ontology_iri(iri):
    """Download one RDF/XML ontology. Used for BAO vocabulary imports."""
    request = urllib.request.Request(
        iri, headers={'User-Agent': 'igvf-catalog'})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return response.read()
    except urllib.error.URLError as exc:
        raise ValueError(f'Could not read BAO import {iri}: {exc}') from exc


class Inspector:
    """Load one OWL file and answer questions about its classes.

    The file is RDF/XML, plain or gzipped. After loading, ``allclasses`` holds
    each named class. Callers then read a class's label, definition, comments,
    synonyms, and parents.
    """

    def __init__(self, uri):
        self.source_path = uri
        self.store = ox.Store()
        # File order. The store index does not preserve it, and label preference
        # uses the order the triples were written in.
        self._labels = collections.defaultdict(list)
        self._definition_literals = collections.defaultdict(
            lambda: collections.defaultdict(list))
        opener = gzip.open if str(uri).endswith('.gz') else open
        with opener(uri, 'rb') as handle:
            self.store.bulk_extend(self._recording_quads(handle))
        self.allclasses = self._all_classes()

    def load_bao_annotations(self, fetch=None):
        """Record labels and text from BAO's own vocabulary imports.

        The portal file declares the classes and axioms. Their names,
        definitions, and comments live in imported vocabulary files. Imports
        under bao_external are skipped. Classes and edges from an import are
        not added.
        """
        fetch = fetch or fetch_ontology_iri
        seen = set()
        pending = collections.deque(
            node.value for node in self.objects(None, OWL_IMPORTS)
            if isinstance(node, ox.NamedNode)
        )
        while pending:
            iri = pending.popleft()
            if iri in seen or not is_bao_vocabulary_import(iri):
                continue
            seen.add(iri)
            print('Loading BAO import {}...'.format(iri))
            payload = fetch(iri)
            if isinstance(payload, str):
                payload = payload.encode('utf-8')
            copied = []
            for quad in ox.parse(io.BytesIO(payload), format=ox.RdfFormat.RDF_XML):
                if quad.predicate == OWL_IMPORTS and isinstance(quad.object, ox.NamedNode):
                    pending.append(quad.object.value)
                    continue
                self._record_literal(quad)
                if (quad.predicate in BAO_IMPORT_STORE_PREDICATES
                        and isinstance(quad.subject, ox.NamedNode)):
                    copied.append(quad)
            if copied:
                self.store.bulk_extend(copied)

    def _recording_quads(self, handle):
        for quad in ox.parse(handle, format=ox.RdfFormat.RDF_XML):
            self._record_literal(quad)
            yield quad

    def _record_literal(self, quad):
        if quad.predicate != LABEL and quad.predicate not in DEFINITION_PREDICATES:
            return
        if not isinstance(quad.subject, ox.NamedNode) or not isinstance(quad.object, ox.Literal):
            return
        record = (quad.object.value, quad.object.language or '')
        if quad.predicate == LABEL:
            self._labels[quad.subject.value].append(record)
        else:
            self._definition_literals[quad.subject.value][quad.predicate.value].append(
                record)

    def definition_fields(self, subject):
        """OLS heading to text for this class IRI. An empty heading is omitted."""
        by_property = self._definition_literals.get(node_text(subject), {})
        records = []
        for iri in DEFINITION_PROPERTIES:
            field = DEFINITION_FIELD[iri]
            for text, lang in by_property.get(iri, []):
                records.append((text, lang, field))
        grouped = collections.defaultdict(list)
        for text, field in prefer_field_literals(records):
            grouped[field].append(text)
        fields = {}
        for field, texts in grouped.items():
            if not texts:
                continue
            # The portal comments property is an array. definition and
            # description stay one string.
            if field == 'comments':
                fields[field] = texts
            else:
                fields[field] = ' '.join(texts)
        return fields

    def preferred_label(self, subject):
        """English rdfs:label, otherwise an untagged one. The first in the file wins."""
        if not isinstance(subject, ox.NamedNode):
            return ''
        chosen = prefer_literals(self._labels.get(subject.value, []))
        return chosen[0] if chosen else ''

    def objects(self, subject, predicate=None):
        for quad in self.store.quads_for_pattern(subject, predicate, None):
            yield quad.object

    def triples(self, subject, predicate, obj):
        for quad in self.store.quads_for_pattern(subject, predicate, obj):
            yield quad.subject, quad.predicate, quad.object

    def subject_objects(self, predicate):
        for quad in self.store.quads_for_pattern(None, predicate, None):
            yield quad.subject, quad.object

    def value(self, subject, predicate, default=''):
        for obj in self.objects(subject, predicate):
            return obj
        return default

    def rdf_list(self, head):
        """Members of an rdf:first / rdf:rest list, in order."""
        items = []
        seen = set()
        while head is not None and head != RDF_NIL and head not in seen:
            seen.add(head)
            item = None
            nxt = None
            for obj in self.objects(head, RDF_FIRST):
                item = obj
                break
            for obj in self.objects(head, RDF_REST):
                nxt = obj
                break
            if item is not None:
                items.append(item)
            head = nxt
        return items

    def is_obsolete(self, subject):
        for predicate in (OWL_DEPRECATED, OBOINOWL_DEPRECATED, OBO_DEPRECATED):
            for obj in self.objects(subject, predicate):
                if node_text(obj).lower() == 'true':
                    return True
        for _subject, _predicate, _obj in self.triples(
                subject, SUBCLASS, OBOINOWL_OBSOLETE_CLASS):
            return True
        for label in self.objects(subject, LABEL):
            if node_text(label).lower().startswith('obsolete:'):
                return True
        return False

    def _all_classes(self):
        # A class is typed owl:Class, rdfs:Class, or skos:Concept, or it is used
        # as a class and is not a built-in or an rdfs:Datatype.
        declared = set()
        types = collections.defaultdict(set)
        used = set()
        first = {}
        rest = {}
        heads = []
        for quad in self.store:
            subject = quad.subject
            predicate = quad.predicate
            obj = quad.object
            subject_named = isinstance(subject, ox.NamedNode)
            object_named = isinstance(obj, ox.NamedNode)
            if predicate == TYPE and subject_named and object_named:
                types[subject.value].add(obj.value)
                if obj in CLASS_TYPES:
                    declared.add(subject.value)
            elif predicate == RDF_FIRST:
                first[subject] = obj
            elif predicate == RDF_REST:
                rest[subject] = obj
            if predicate in USED_SUBJECT_AND_OBJECT:
                if subject_named:
                    used.add(subject.value)
                if object_named:
                    used.add(obj.value)
            elif predicate in USED_OBJECT and object_named:
                used.add(obj.value)
            elif predicate in LIST_HEADS:
                heads.append(obj)
        for head in heads:
            seen = set()
            while head is not None and head != RDF_NIL and head not in seen:
                seen.add(head)
                member = first.get(head)
                if isinstance(member, ox.NamedNode):
                    used.add(member.value)
                head = rest.get(head)
        iris = set(declared)
        for iri, type_iris in types.items():
            if DATATYPE in type_iris:
                iris.discard(iri)
        for iri in used:
            if ignorable(iri) or DATATYPE in types.get(iri, ()):
                continue
            iris.add(iri)
        iris = {
            iri for iri in iris
            if not ignorable(iri) and DATATYPE not in types.get(iri, ())
        }
        return sort_uri_list_by_name([N(iri) for iri in iris])

    def get_classDirectSupers(self, a_class, exclude_bnodes=True):
        parents = set()
        for obj in self.objects(a_class, SUBCLASS):
            if obj == OWL_THING:
                continue
            if exclude_bnodes and is_blank(obj):
                continue
            parents.add(obj)
        return list(parents)

    def get_synonyms(self, entity):
        synonyms = []
        for predicate in (HAS_EXACT_SYNONYM, ALTERNATIVE_TERM):
            for obj in self.objects(entity, predicate):
                synonyms.append(node_text(obj))
        return list(dict.fromkeys(synonyms))


def sort_uri_list_by_name(uri_list):
    def local_name(uri_string):
        if '#' in uri_string:
            return uri_string.split('#')[1]
        return uri_string.split('/')[-1]

    return sorted(uri_list, key=lambda uri: local_name(node_text(uri)))


def prefer_literals(records):
    """Literals in file order. Prefer xml:lang en, then no language tag."""
    english = [text for text, lang in records if lang.lower() == 'en']
    if english:
        return english
    untagged = [text for text, lang in records if lang == '']
    if untagged:
        return untagged
    return [text for text, _lang in records]


def prefer_field_literals(records):
    """Language choice of prefer_literals, applied to each field on its own.

    An English definition does not drop an untagged comment or description.
    """
    by_field = collections.defaultdict(list)
    for text, lang, field in records:
        by_field[field].append((text, lang))
    chosen = []
    for field, field_records in by_field.items():
        for text in prefer_literals(field_records):
            chosen.append((text, field))
    return chosen
