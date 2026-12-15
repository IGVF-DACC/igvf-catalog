import csv
import json
import hashlib
import obonet
import pickle
from typing import Optional

from adapters.archive_utils import get_file_accession
from adapters.base import BaseAdapter
from adapters.writer import Writer
from adapters.helpers import get_file_fileset_by_accession_in_arangodb

# Example lines in merged_PPI.UniProt.csv (and merged_PPI_mouse.UniProt.csv for mouse):
# (Only loading lines with 'genetic interference' in Detection Method column, the other lines are loaded in ProteinsInteraction Adapter)
# Protein ID 1,Protein ID 2,PMID,Detection Method,Detection Method (PSI-MI),Interaction Type,Interaction Type (PSI-MI),Confidence Value (biogrid),Confidence Value (intact),Source
# P82675,Q8WVC0,"[30033366, 30033366]",genetic interference,MI:0254,sensu biogrid,MI:2371; MI:2375,5.400625349,,BioGRID

# The Interaction Type column doesn't have the correct full term name
# We need to look up the full term name from ontology file psi-mi.obo with MI code in Interaction Type (PSI-MI) column
# psi-mi.obo is downloaded from https://github.com/HUPO-PSI/psi-mi-CV/blob/master/psi-mi.obo


class GeneGeneBiogrid(BaseAdapter):
    ALLOWED_LABELS = ['human_gene_gene_biogrid', 'mouse_gene_gene_biogrid']
    INTERACTION_MI_CODE_PATH = './data_loading_support_files/Biogrid_gene_gene/psi-mi.obo'
    COLLECTION_LABEL = 'genetic interference'
    METHOD = 'genetic interaction'

    def __init__(self, filepath, label='human_gene_gene_biogrid', writer: Optional[Writer] = None, validate=False, **kwargs):
        self.file_accession = get_file_accession(filepath)
        # Determine gene collection BEFORE calling super().__init__()
        # because _get_collection_name() needs it for schema loading
        if label == 'mouse_gene_gene_biogrid':
            self.gene_collection = 'mm_genes'
            self.protein_to_gene_mapping_path = './data_loading_support_files/Biogrid_gene_gene/biogrid_protein_mapping_mouse.pkl'
        else:
            self.gene_collection = 'genes'
            self.protein_to_gene_mapping_path = './data_loading_support_files/Biogrid_gene_gene/biogrid_protein_mapping.pkl'
        self.source_url = 'https://data.igvf.org/reference-files/' + self.file_accession

        # Initialize base adapter after setting gene_collection
        super().__init__(filepath, label, writer, validate)

    def _get_schema_type(self):
        """This adapter creates edges."""
        return 'edges'

    def _get_collection_name(self):
        """Get collection based on gene collection type."""
        if self.gene_collection == 'genes':
            return 'genes_genes'
        else:
            return 'mm_genes_mm_genes'

    def parse(self):
        self.file_fileset = get_file_fileset_by_accession_in_arangodb(
            self.file_accession)
        self.collection_class = self.file_fileset['class']
        self.writer.add_tag('portal_accessions', self.file_accession)
        file_set_accession = self.file_fileset.get('file_set_id')
        if file_set_accession:
            self.writer.add_tag('portal_accessions', file_set_accession)

        self.logger.info('Loading MI code mappings')
        self.load_MI_code_mapping()

        self.logger.info('Loading protein to gene mappings')
        self.load_protein_gene_mapping()

        with open(self.filepath, 'r') as interaction_file:
            interaction_csv = csv.reader(interaction_file)
            next(interaction_csv)
            for row in interaction_csv:
                # only load rows with detection method = 'genetic interference'
                if row[3] != 'genetic interference':
                    continue

                pmid_url = 'http://pubmed.ncbi.nlm.nih.gov/'
                # Source rows sometimes repeat the same (often 'unassigned...') pmid several
                # times in a row - dedupe here, before it feeds both the _key hash and the
                # output field, so the key isn't sensitive to an arbitrary duplicate count.
                pmids = list(dict.fromkeys(
                    pmid.replace("'", '') for pmid in row[2].replace(
                        '[', '').replace(']', '').split(', ')))

                # look up the full name of MI code in column 7 from obo file, instead of loading from column 6
                interaction_type_code = row[6].split('; ')
                interaction_type = sorted([self.MI_code_mapping.get(
                    code) for code in interaction_type_code])
                experimental_detail = ', '.join(interaction_type)
                # there are some cases where one protein -> multiple genes
                genes_1 = self.protein_gene_mapping.get(row[0])
                genes_2 = self.protein_gene_mapping.get(row[1])
                if genes_1 is None or genes_2 is None:
                    continue

                if row[-1] != 'BioGRID':  # ignore gene-gene pairs from IntAct
                    continue

                for gene_1 in genes_1:
                    for gene_2 in genes_2:
                        # load each combination of gene pairs + pmids as individual edges
                        # some pairs have a long list of pmids
                        _key = hashlib.sha256('_'.join(
                            [gene_1, gene_2] + pmids).encode()).hexdigest()

                        props = {
                            '_key': _key,
                            '_from': self.gene_collection + '/' + gene_1,
                            '_to': self.gene_collection + '/' + gene_2,

                            'detection_method': row[3],
                            'detection_method_code': row[4],
                            'interaction_type': interaction_type,
                            'interaction_type_code': interaction_type_code,
                            'confidence_value_biogrid': float(row[7]) if row[7] else None,
                            'confidence_value_intact': float(row[-2]) if row[-2] else None,
                            # should be BioGRID for all edges loaded
                            'source': row[-1],
                            'pmids': [pmid_url + pmid for pmid in pmids],
                            'name': 'interacts with',
                            'inverse_name': 'interacts with',
                            'method': GeneGeneBiogrid.METHOD,
                            'experimental_detail': experimental_detail,
                            'label': self.COLLECTION_LABEL,
                            'class': self.collection_class,
                            'source_url': self.source_url,
                            'files_filesets': 'files_filesets/' + self.file_accession
                        }
                        if self.validate:
                            self.validate_doc(props)
                        self.writer.write(json.dumps(props))
                        self.writer.write('\n')

    def load_MI_code_mapping(self):
        # get mapping for MI code -> name from obo file (e.g. MI:2370 -> synthetic lethality (sensu BioGRID))
        self.MI_code_mapping = {}
        graph = obonet.read_obo(GeneGeneBiogrid.INTERACTION_MI_CODE_PATH)
        for node in graph.nodes():
            self.MI_code_mapping[node] = graph.nodes[node]['name']

    def load_protein_gene_mapping(self):
        # get mapping from protein uniprot id to gene id
        self.protein_gene_mapping = {}
        with open(self.protein_to_gene_mapping_path, 'rb') as mapfile:
            self.protein_gene_mapping = pickle.load(mapfile)
