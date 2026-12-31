"""Semantic source-fact guards for ordinary fitting, not a Python security sandbox."""
import ast
import json
import math
from pathlib import Path


def _read(path):
    return json.loads(path.read_text())


def _pointer(value, pointer):
    for part in pointer.strip('/').split('/'):
        key = part.replace('~1', '/').replace('~0', '~')
        value = value[int(key)] if isinstance(value, list) else value[key]
    return value


def _literal_assignment(path, name):
    nodes = [n for n in ast.parse(path.read_text()).body if isinstance(n, ast.Assign)
             and any(isinstance(t, ast.Name) and t.id == name for t in n.targets)]
    if len(nodes) != 1:
        raise ValueError(f'{path.name}: expected one literal {name} assignment')
    return ast.literal_eval(nodes[0].value)


def _crit_constants(path):
    tree = ast.parse(path.read_text())
    unit = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'Unit')
    init = next(n for n in unit.body if isinstance(n, ast.FunctionDef) and n.name == '__init__')
    dictionaries = [n.value for n in ast.walk(init) if isinstance(n, ast.Assign)
                    and any(isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name)
                            and t.value.id == 'self' and t.attr == 'stats' for t in n.targets)
                    and isinstance(n.value, ast.Dict)]
    if len(dictionaries) != 1:
        raise ValueError('Expected one explicit Unit.__init__ stats dictionary')
    result = {}
    for key, value in zip(dictionaries[0].keys, dictionaries[0].values):
        if isinstance(key, ast.Constant) and key.value in ('crit', 'crit_mult'):
            if key.value in result:
                raise ValueError('Duplicate base critical-strike entry')
            result[key.value] = ast.literal_eval(value)
    return result


def validate_policy(base_env_root, candidate_env_root):
    """Return violation strings. Both arguments are env directories, not project roots."""
    base, candidate = Path(base_env_root), Path(candidate_env_root)
    violations = []
    try:
        patch_file = Path('combat/patch19_2.py')
        if (base / patch_file).exists() and (base / patch_file).read_bytes() != (candidate / patch_file).read_bytes():
            violations.append('Reviewed patch constants cannot change during fitting')
        policy_path = Path('../data/rules/parameter_policy.data.json')
        policy = _read(base / policy_path)
        if _read(candidate / policy_path) != policy:
            violations.append('Parameter policy cannot change during ordinary fitting')
        reference_file = policy.get('set19_reference_policy_file')
        if reference_file:
            if _read(base / reference_file) != _read(candidate / reference_file):
                violations.append('Set19 reference policy cannot change during ordinary fitting')
            source_dir = Path('../data/rules/sources/reference')
            manifest = _read(base / source_dir / 'manifest.data.json')
            for name in ['manifest.data.json'] + [name for name, row in manifest['sources'].items() if row.get('status') == 'downloaded']:
                if (base / source_dir / name).read_bytes() != (candidate / source_dir / name).read_bytes():
                    violations.append('Set19 reference source changed: ' + name)
        timing_file = policy.get('timing_policy_file')
        if timing_file:
            accepted = _read(base / timing_file)
            if _read(candidate / timing_file) != accepted:
                violations.append('Accepted timing policy cannot change during ordinary fitting')
            for cid, row in accepted['champions'].items():
                plan = _literal_assignment(candidate / 'combat/champions' / (row['module'] + '.py'), 'PLAN')
                for field, value in row['plan_locks'].items():
                    if isinstance(plan.get(field), bool) or plan.get(field) != value:
                        violations.append(f'{cid}.{field}: accepted reference timing changed')
            source_dir = Path('../data/rules/sources/timing')
            manifest = _read(base / source_dir / 'manifest.data.json')
            for name in ['manifest.data.json'] + [name for name, row in manifest['sources'].items() if row.get('status') == 'downloaded']:
                if (base / source_dir / name).read_bytes() != (candidate / source_dir / name).read_bytes():
                    violations.append(f'Accepted timing source changed: {name}')
        official_file = policy.get('official_rules_file')
        if official_file:
            official = _read(base / official_file)
            if _read(candidate / official_file) != official:
                violations.append('Reviewed official rules cannot change during ordinary fitting')
            protected = {}
            for fact in official['facts']:
                file = fact['file']
                if file not in protected:
                    protected[file] = _read(candidate / file)
                try:
                    actual = _pointer(protected[file], fact['pointer'])
                    if isinstance(actual, bool) or actual != fact['value']:
                        violations.append(f"{file}{fact['pointer']}: reviewed official fact changed")
                except (KeyError, IndexError, TypeError):
                    violations.append(f"Missing reviewed official field: {file}{fact['pointer']}")
            source_dir = Path('../data/rules/sources/riot')
            manifest = _read(base / source_dir / 'manifest.data.json')
            for name in ['manifest.data.json'] + list(manifest['sources']):
                if (base / source_dir / name).read_bytes() != (candidate / source_dir / name).read_bytes():
                    violations.append(f'Pinned official source changed: {name}')
        catalogs = {root: _read(root.parent / 'data/rules/champions.data.json') for root in (base, candidate)}
        original, proposed = catalogs[base], catalogs[candidate]
        if set(original) != set(proposed):
            violations.append('Champion identity set cannot change during ordinary fitting')
        # Keep source exports intact even where evidence conflicts or omits values.
        exported = Path(policy['source_catalog_policy']['freeze_export_file_semantically'])
        if _read(base / exported) != _read(candidate / exported):
            violations.append('Pinned primary source export cannot change during ordinary fitting')
        for entry in policy['locked_base_fields'] + policy['disputed_base_fields'] + policy['missing_base_fields']:
            try:
                actual = _pointer(proposed, entry['pointer'])
                if isinstance(actual, bool) or actual != entry['value']:
                    violations.append(f"{entry['pointer']}: source catalog value is frozen ({entry['status']})")
            except (KeyError, IndexError, TypeError):
                violations.append(f"Missing protected field {entry['pointer']}")
        missing_health = {(r['champion'], r['field']) for r in policy['missing_base_fields']}
        resolved = {(r['champion'], r['field']):r['value'] for r in policy.get('resolved_base_overrides', [])}
        for cid, row in original.items():
            if cid not in proposed:
                continue
            for identity in ('id', 'module', 'source_id'):
                if proposed[cid].get(identity) != row.get(identity):
                    violations.append(f'{cid}: protected identity mapping changed: {identity}')
            for field in policy['source_catalog_policy']['freeze_champion_ability_fields']:
                if proposed[cid].get('ability', {}).get(field) != row['ability'].get(field):
                    violations.append(f'{cid}: source ability evidence changed: {field}')
            try:
                source_file=Path('combat/champions') / f'{row["module"]}.py'
                if _literal_assignment(base / source_file,'SOURCE_VARIABLES') != _literal_assignment(candidate / source_file,'SOURCE_VARIABLES'):
                    violations.append(f'{cid}: source variable constants cannot change during ordinary fitting')
                overrides = _literal_assignment(candidate / source_file, 'BASE_STATS_OVERRIDES')
                if not isinstance(overrides, dict):
                    raise ValueError('BASE_STATS_OVERRIDES must be a literal mapping')
                for (owner, field), value in resolved.items():
                    if owner == cid and (isinstance(overrides.get(field), bool) or overrides.get(field) != value):
                        violations.append(f'{cid}.{field}: fixed Set19 reference override changed or missing')
                for field, value in overrides.items():
                    if (cid, field) in resolved:
                        continue
                    if (cid, field) in missing_health:
                        if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
                            violations.append(f'{cid}: estimated health override must be finite and positive')
                    elif isinstance(value, bool) or field not in row['base_stats'] or value != row['base_stats'][field]:
                        violations.append(f'{cid}: override of frozen or disputed base field {field}')
            except (ValueError, TypeError, SyntaxError, OSError) as error:
                violations.append(f'{cid}: cannot verify overrides: {error}')
        for lock in policy['champion_plan_locks']:
            try:
                plan = _literal_assignment(candidate / lock['file'], 'PLAN')
                operation = plan['cast'][lock['cast_index']]
                for key, value in lock['fields'].items():
                    if operation.get(key) != value:
                        violations.append(f"{lock['champion']}: source-confirmed {lock['source_variable']}.{key} changed")
            except (ValueError, TypeError, SyntaxError, OSError, IndexError, KeyError) as error:
                violations.append(f"{lock['champion']}: cannot verify source packet: {error}")
        try:
            constants = _crit_constants(candidate / 'combat/engine.py')
            for name, value in policy['kernel_constants'].items():
                key = name.rsplit('.', 1)[-1]
                if constants.get(key) != value:
                    violations.append(f'{name}: base critical-strike source constant changed')
        except (ValueError, TypeError, SyntaxError, OSError, StopIteration) as error:
            violations.append(f'Cannot verify base critical-strike constants: {error}')
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as error:
        violations.append(f'Cannot verify parameter policy: {error}')
    return violations
