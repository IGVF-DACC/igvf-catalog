import json
from typing import Optional

from adapters.archive_utils import get_file_accession
from adapters.base import BaseAdapter
from adapters.helpers import get_file_fileset_by_accession_in_arangodb, normalize_ensembl_gene_id
from adapters.writer import Writer
from adapters.gene_validator import GeneValidator

# Data file for genes_pathways: https://reactome.org/download/current/Ensembl2Reactome_All_Levels.txt
# data format:
# Source database identifier, e.g. UniProt, ENSEMBL, NCBI Gene or ChEBI identifier
# Reactome Pathway Stable identifier
# URL
# Event (Pathway or Reaction) Name
# Evidence Code
# Species

# Example file:
# ENSDART00000193986	R-DRE-5653656	https://reactome.org/PathwayBrowser/#/R-DRE-5653656	Vesicle-mediated transport	IEA	Danio rerio
# ENSG00000000419	R-HSA-162699	https://reactome.org/PathwayBrowser/#/R-HSA-162699	Synthesis of dolichyl-phosphate mannose	TAS	Homo sapiens
# ENSG00000000419	R-HSA-163125	https://reactome.org/PathwayBrowser/#/R-HSA-163125	Post-translational modification: synthesis of GPI-anchored proteins	TAS	Homo sapiens
# ENSG00000000419	R-HSA-1643685	https://reactome.org/PathwayBrowser/#/R-HSA-1643685	Disease	TAS	Homo sapiens
# ENSG00000000419.14	R-HSA-162699	https://reactome.org/PathwayBrowser/#/R-HSA-162699	Synthesis of dolichyl-phosphate mannose	TAS	Homo sapiens

# Data file for parent_pathway_of: https://reactome.org/download/current/ReactomePathwaysRelation.txt
# example file:
# R-BTA-109581	R-BTA-109606
# R-BTA-109581	R-BTA-169911
# R-BTA-109581	R-BTA-5357769
# R-BTA-109581	R-BTA-75153
# R-BTA-109582	R-BTA-140877


class Reactome(BaseAdapter):

    ALLOWED_LABELS = ['genes_pathways',
                      'parent_pathway_of']

    def __init__(self, filepath, label, writer: Optional[Writer] = None, validate=False, **kwargs):
        if label == 'genes_pathways':
            self.gene_validator = GeneValidator()

        super().__init__(filepath, label, writer, validate)
        self.file_accession = get_file_accession(filepath)

    def _get_schema_type(self):
        """Return schema type."""
        return 'edges'

    def _get_collection_name(self):
        """Get collection based on label."""
        if self.label == 'genes_pathways':
            return 'genes_pathways'
        elif self.label == 'parent_pathway_of':
            return 'pathways_pathways'

    def parse(self):
        self.file_fileset = get_file_fileset_by_accession_in_arangodb(
            self.file_accession)
        self.collection_class = self.file_fileset['class']
        self.method = self.file_fileset['method']
        self.writer.add_tag('portal_accessions', self.file_accession)
        file_set_accession = self.file_fileset.get('file_set_id')
        if file_set_accession:
            self.writer.add_tag('portal_accessions', file_set_accession)

        with open(self.filepath) as input:
            _props = {
                'source': 'Reactome',
                'source_url': 'https://reactome.org/',
                'organism': 'Homo sapiens',
                'class': self.collection_class,
                'method': self.method,
                'label': self.method,
                'files_filesets': 'files_filesets/' + self.file_accession
            }
            _ids_dict = {}
            for line in input:
                if self.label == 'genes_pathways':
                    data = line.strip().split('\t')
                    pathway_id = data[1]
                    if pathway_id.startswith('R-HSA') and data[0].startswith('ENSG'):
                        try:
                            ensg_id = normalize_ensembl_gene_id(data[0])
                        except ValueError:
                            continue
                        is_valid_gene_id = self.gene_validator.validate(
                            ensg_id)
                        if not is_valid_gene_id:
                            continue
                        _id = ensg_id + '_' + pathway_id
                        if _id in _ids_dict:
                            continue
                        _ids_dict[_id] = True
                        _source = 'genes/' + ensg_id
                        _target = 'pathways/' + pathway_id
                        _props.update(
                            {
                                '_key': _id,
                                '_from': _source,
                                '_to': _target,
                                'name': 'belongs to',
                                'inverse_name': 'has part'
                            }
                        )
                        if self.validate:
                            self.validate_doc(_props)
                        self.writer.write(json.dumps(_props))
                        self.writer.write('\n')
                else:
                    parent, child = line.strip().split('\t')
                    if parent.startswith('R-HSA'):
                        _id = parent + '_' + child
                        _source = 'pathways/' + parent
                        _target = 'pathways/' + child
                        _props.update(
                            {
                                '_key': _id,
                                '_from': _source,
                                '_to': _target,
                                'name': 'parent of',
                                'inverse_name': 'child of'
                            }
                        )
                        if self.validate:
                            self.validate_doc(_props)
                        self.writer.write(json.dumps(_props))
                        self.writer.write('\n')
        if self.label == 'genes_pathways':
            self.gene_validator.log()
