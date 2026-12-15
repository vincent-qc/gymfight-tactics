"""Audit official snapshots offline and expose reviewed system rules."""
from env.lib.paths import data_file
import argparse
import hashlib
import json
from pathlib import Path

from env.lib.paths import ROOT
RULES = json.loads((ROOT.parent / 'data/rules/official_rules.data.json').read_text())


def pointer(value, path):
    for raw in path.strip('/').split('/'):
        key = raw.replace('~1', '/').replace('~0', '~')
        value = value[int(key)] if isinstance(value, list) else value[key]
    return value


def audit(root=ROOT):
    root = Path(root)
    source_root = root.parent / 'data/rules/sources/riot'
    manifest = json.loads((source_root / 'manifest.data.json').read_text())
    rules = json.loads((root.parent / 'data/rules/official_rules.data.json').read_text())
    errors, checks = [], []
    for name, source in manifest['sources'].items():
        path = source_root / name
        valid = source.get('status') == 'downloaded' and path.is_file()
        valid = valid and hashlib.sha256(path.read_bytes()).hexdigest() == source.get('sha256')
        if not valid:
            errors.append(f'Official source hash mismatch or missing file: {name}')
    catalog = json.loads((root.parent / 'data/rules/catalog.data.json').read_text())
    for filename, key, runtime in (
        ('tft-champion.data.json', 'champions', 'champions.data.json'),
        ('tft-item.data.json', 'items', 'items.data.json'),
        ('tft-trait.data.json', 'traits', 'traits.data.json'),
        ('tft-augments.data.json', 'augments', None),
    ):
        exported = json.loads((source_root / filename).read_text())
        official = exported['data']
        local = json.loads((root.parent / 'data/rules' / runtime).read_text()) if runtime else catalog[key]
        missing = sorted(set(official) - set(local))
        mismatches = []
        for identity in sorted(set(official) & set(local)):
            for field in ('name', 'cost'):
                if field in official[identity] and official[identity][field] != local[identity].get(field):
                    mismatches.append({'id': identity, 'field': field, 'official': official[identity][field], 'local': local[identity].get(field)})
        if missing or mismatches:
            errors.append(f'Official identity mismatch: {filename}')
        checks.append({'file': filename, 'export_version': exported.get('version'),
                       'matched_entities': len(set(official) & set(local)),
                       'missing_official_ids': missing, 'mismatches': mismatches,
                       'supplemental_runtime_ids': sorted(set(local) - set(official)),
                       'fields': sorted(set().union(*(row.keys() for row in official.values())))})
    values = {}
    for fact in rules['facts']:
        try:
            if fact['file'] not in values:
                values[fact['file']] = json.loads((root / fact['file']).read_text())
            actual = pointer(values[fact['file']], fact['pointer'])
            if isinstance(actual, bool) or actual != fact['value']:
                errors.append(f"Official fact mismatch: {fact['file']}{fact['pointer']}")
        except (KeyError, IndexError, TypeError):
            errors.append(f"Missing official fact: {fact['file']}{fact['pointer']}")
    return {'schema_version': 1, 'set': 19, 'reviewed_patch': '19.1 through 2026-12-08',
            'ddragon_cdn_version': manifest['ddragon_cdn_version'],
            'ddragon_patch_equivalence': 'Identity crosscheck only. CDN/export version is not proof of the combat hotfix.',
            'identity_checks': checks, 'reviewed_numeric_fields': len(rules['facts']),
            'source_files': len(manifest['sources']), 'errors': errors,
            'limitations': rules['unresolved']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.output: args.output = data_file(args.output)
    result = audit()
    output = json.dumps(result, indent=2) + '\n'
    if args.output:
        args.output.write_text(output)
    else:
        print(output, end='')
    return bool(result['errors'])


if __name__ == '__main__':
    raise SystemExit(main())
