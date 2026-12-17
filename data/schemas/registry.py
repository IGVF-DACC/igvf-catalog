import json
import os
import jsonref
from jsonschema import Draft202012Validator

# Load the registry from JSON file


def load_registry():
    current_dir = os.path.dirname(os.path.abspath(__file__))
    registry_path = os.path.join(current_dir, 'registry.json')

    with open(registry_path, 'r') as f:
        return json.load(f)


# Export the registry
registry = load_registry()


def expand_ref_siblings(schema):
    """
    Convert {$ref, ...siblings} into allOf [{$ref}, siblings].

    jsonref drops keywords beside $ref; this preserves them so merge_allof_schema
    can combine mixin definitions with local overrides (JSON Schema 2020-12).
    """
    if isinstance(schema, list):
        return [expand_ref_siblings(item) for item in schema]
    if not isinstance(schema, dict):
        return schema

    if '$ref' in schema:
        siblings = {
            key: expand_ref_siblings(value)
            for key, value in schema.items()
            if key != '$ref'
        }
        if siblings:
            return {'allOf': [{'$ref': schema['$ref']}, siblings]}
        return {'$ref': schema['$ref']}

    return {
        key: expand_ref_siblings(value)
        for key, value in schema.items()
    }


def sibling_preserving_loader(uri, **kwargs):
    """
    jsonref loader that applies expand_ref_siblings to every referenced document.

    Without this, keywords beside $ref survive only in the top-level schema file;
    in referenced files (base schemas) jsonref silently drops them, so a base
    could not narrow a mixin (e.g. variants.base.json restricting organism).
    """
    return expand_ref_siblings(jsonref.jsonloader(uri, **kwargs))


def merge_allof_schema(schema):
    """
    Merge allOf schemas into a single schema.

    Resolve nested allOf entries before merging sequentially, so base schemas
    can compose shared mixins too. Also flattens property-level allOf (used when
    $ref siblings are expanded).

    For properties: Child definitions are MERGED with base definitions,
    not replaced. This means:
    - Base defines: {type, description}
    - Child adds: {enum, pattern, example}
    - Result: {type, description, enum, pattern, example}
    """
    if not isinstance(schema, dict):
        return schema

    # Flatten allOf inside property schemas (e.g. joined mixin $ref + enum)
    if 'properties' in schema:
        schema = {
            **schema,
            'properties': {
                key: merge_allof_schema(value) if isinstance(
                    value, dict) else value
                for key, value in schema['properties'].items()
            }
        }

    if 'allOf' not in schema:
        return schema

    # Start with an empty merged schema
    merged = {}

    # Merge each schema in allOf sequentially
    for schema_item in schema['allOf']:
        schema_item = merge_allof_schema(schema_item)
        # Merge properties (deep merge for each property)
        if 'properties' in schema_item:
            if 'properties' not in merged:
                merged['properties'] = {}

            for prop_name, prop_value in schema_item['properties'].items():
                if prop_name not in merged['properties']:
                    # New property, add it directly
                    merged['properties'][prop_name] = prop_value.copy(
                    ) if isinstance(prop_value, dict) else prop_value
                else:
                    # Property exists, merge the definitions
                    existing_prop = merged['properties'][prop_name]
                    if isinstance(existing_prop, dict) and isinstance(prop_value, dict):
                        # Deep merge: child's values override/extend base's values
                        merged['properties'][prop_name] = {
                            **existing_prop, **prop_value}
                    else:
                        # Not a dict, just replace
                        merged['properties'][prop_name] = prop_value

        # Merge required (combine and deduplicate)
        if 'required' in schema_item:
            if 'required' not in merged:
                merged['required'] = []
            merged['required'] = list(
                set(merged['required'] + schema_item['required']))

        # Copy or override other properties
        # Note: Later items override earlier items for non-mergeable properties
        for key, value in schema_item.items():
            if key not in ['properties', 'required']:
                merged[key] = value

    # Add top-level properties from the original schema (except allOf)
    result = {k: v for k, v in schema.items() if k != 'allOf'}
    result.update(merged)

    return result


def get_schema(collection_type, collection_name, adapter_name):
    schema_file = registry[collection_type][collection_name][adapter_name]
    current_dir = os.path.dirname(os.path.abspath(__file__))
    schema_path = os.path.join(current_dir, '..', schema_file)

    # Load the main schema
    with open(schema_path, 'r') as f:
        schema = json.load(f)

    # Preserve keywords beside $ref, then resolve references
    schema = expand_ref_siblings(schema)
    base_uri = f'file://{os.path.dirname(schema_path)}/'
    resolved_schema = jsonref.replace_refs(
        schema, base_uri=base_uri, loader=sibling_preserving_loader)

    # Merge allOf if present
    final_schema = merge_allof_schema(resolved_schema)

    return final_schema
