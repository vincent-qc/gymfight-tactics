from env.lib.paths import ROOT
"""Reviewed Set19 reference rules and explicit interpolation assumptions."""
import json
from pathlib import Path

POLICY = json.loads((ROOT.parent / 'data/rules/set19_reference_policy.data.json').read_text())


def cast_scale(sim, unit):
    profile = POLICY['cast_speed'].get(unit.cid)
    if not profile:
        return 1.
    base = sim.domain.get('cast_seconds', {}).get(unit.cid, unit.module.PLAN['cast_seconds'])
    if base <= 0:
        return 1.
    inverse = profile['reference_attack_speed'] / sim.attack_speed(unit)
    lower = profile['minimum_animation_seconds'] / base
    scale = max(lower, min(1., inverse))
    exponent = sim.domain.get('cast_curve_exponent', {}).get(unit.cid, 1.)
    if exponent != 1. and lower < scale < 1.:
        scale = lower + (1. - lower) * ((scale - lower) / (1. - lower)) ** exponent
    return scale


def mana_trigger(sim):
    parent = sim._parent_event_id
    visited = set()
    while type(parent) is int and 0 <= parent < len(sim.events) and parent not in visited:
        visited.add(parent)
        event = sim.events[parent]
        if event['kind'] in ('attack', 'cast'):
            return str(parent) + ':' + str(sim.t)
        parent = event.get('parent_event_id')
    return 'time:' + str(sim.t)


def restore_mana_overflow(sim, unit):
    if not unit.alive or not unit.kernel_state.get('mana_overflow_pending') or sim.t < unit.mana_locked_until:
        return
    bank = unit.kernel_state.pop('mana_overflow_bank', 0.)
    unit.kernel_state['mana_overflow_pending'] = False
    restored = min(bank, max(0., unit.stat('max_mana') - unit.mana))
    unit.mana += restored
    if restored:
        sim.emit('mana', unit, unit, amount=restored, reason='overflow_restore')
    if bank > restored:
        sim.emit('mana_overflow_discard', unit, amount=bank - restored)


def audit(root=None):
    """Validate pinned applicability evidence and adopted health overrides."""
    import ast
    import hashlib
    root=Path(root) if root is not None else ROOT
    policy=json.loads((root.parent / 'data/rules/set19_reference_policy.data.json').read_text())
    folder=root.parent / 'data/rules/sources/reference'
    manifest=json.loads((folder/'manifest.data.json').read_text())
    errors=[]
    if policy['set']!=19 or manifest['target_set']!=19:
        errors.append('Wrong target set')
    for name,row in manifest['sources'].items():
        body=(folder/name).read_bytes()
        if hashlib.sha256(body).hexdigest()!=row['sha256']:
            errors.append('Source hash mismatch: '+name)
        if name!='tftraits_board.html' and 'set 19' not in body.decode().lower():
            errors.append('Missing explicit Set19 scope: '+name)
    catalog=json.loads((root.parent / 'data/rules/champions.data.json').read_text())
    for cid,row in policy['health_overrides'].items():
        tree=ast.parse((root/'combat/champions'/(catalog[cid]['module']+'.py')).read_text())
        overrides=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign)
                       and any(isinstance(t,ast.Name) and t.id=='BASE_STATS_OVERRIDES' for t in n.targets))
        if overrides.get('health')!=row['health']:
            errors.append('Health override mismatch: '+cid)
    return {'schema_version':1,'set':19,'pinned_sources':len(manifest['sources']),
            'locked_runtime_health_values':len(policy['health_overrides']),
            'cast_speed_profiles':list(policy['cast_speed']),
            'acceptance':'Reviewed Set19 public references, not independent client verification',
            'assumptions':policy['decisions'],'errors':errors}
