from env.lib.paths import ROOT
"""User-accepted TFTraits timings with explicit phase and shield-lock semantics."""
import json
from pathlib import Path
from env.combat import reference as reference_rules, augments as augment_rules

POLICY = json.loads((ROOT.parent / 'data/rules/timing_policy.data.json').read_text())
PROFILES = POLICY['champions']
RECOVERY_FRACTIONS = {'DA_Amumu19': .5}


def begin_cast(sim, unit):
    plan = augment_rules.cast_plan(unit) or unit.module.PLAN
    profile = PROFILES[unit.cid]
    scale = 1. if unit.kernel_state.get('augment_hero') else reference_rules.cast_scale(sim, unit)
    values = {} if unit.kernel_state.get('augment_hero') else sim.parameter_values.get(unit.cid, {})
    cast = values.get('cast_seconds', plan['cast_seconds'])
    channel = values.get('channel_seconds', plan.get('channel_seconds', 0))
    action_end = round(sim.t + cast * scale + channel, 8)
    unit.attack_generation += 1
    unit.attack_launch_id = None
    unit.next_action = action_end
    unit.attack_ready_at = action_end
    unit.action_kind = 'cast'
    unit.mana_locked_until = round(sim.t + values.get('mana_lock_seconds', plan['mana_lock_seconds']), 8)
    unit.kernel_state.pop('mana_fill_trigger', None)
    unit.kernel_state['mana_overflow_pending'] = unit.kernel_state.get('mana_overflow_bank', 0) > 0
    state = {'mode': 'time' if unit.kernel_state.get('augment_hero') else profile['lock_mode'], 'action_end': action_end, 'animation_scale': scale,
             'deadline': unit.mana_locked_until, 'pending_effect': True,
             'shields': [], 'unlocked': False}
    unit.kernel_state['cast_timing'] = state
    return state


def resolve_cast(sim, unit, target, state):
    if not unit.alive:
        return
    sim.emit('cast_effect', unit, target)
    sim.invoke(unit, 'on_cast', target)
    state['pending_effect'] = False
    refresh_mana_lock(sim, unit)


def refresh_mana_lock(sim, unit):
    state = unit.kernel_state.get('cast_timing')
    if unit.alive and state and state['mode'] == 'shield' and not state['unlocked']:
        if not state['pending_effect'] and sim.t >= state['action_end']:
            held = any(shield[0] > sim.t and shield[1] > 0 and any(shield is current for current in unit.shields)
                       for shield in state['shields'])
            if not held and sim.t < state['deadline']:
                unit.mana_locked_until = min(unit.mana_locked_until, sim.t)
                state['unlocked'] = True
                sim.emit('mana_unlock', unit, reason='spell_shield_depleted')
    reference_rules.restore_mana_overflow(sim, unit)


def effect_delay(sim, unit, state=None):
    plan = augment_rules.cast_plan(unit) or unit.module.PLAN
    scale = state['animation_scale'] if state is not None else (1. if unit.kernel_state.get('augment_hero') else reference_rules.cast_scale(sim, unit))
    delay = plan.get('effect_seconds', plan['cast_seconds'])
    if not unit.kernel_state.get('augment_hero'):
        delay = sim.domain.get('effect_seconds', {}).get(unit.cid, delay)
    return delay * scale


def begin_attack(sim, unit, target):
    profile = {} if unit.kernel_state.get('summon') else PROFILES[unit.cid]['cast']
    period = 1 / sim.attack_speed(unit)
    fraction = profile.get('attackLaunchFraction')
    fraction = sim.domain.get('attack_launch_fraction', {}).get(unit.cid, fraction)
    unlock_fraction = profile.get('attackUnlockFraction')
    if profile:
        unlock_fraction = sim.domain.get('attack_unlock_fraction', {}).get(unit.cid, unlock_fraction)
    launch = period * (fraction if fraction is not None else 0)
    unlock = period * (unlock_fraction if unlock_fraction is not None else 1)
    unit.attack_ready_at = sim.t + period
    unit.next_action = sim.t + unlock
    # A shorter casting delay must not release movement or a second attack.
    unit.attack_cast_at = sim.t
    recovery = sim.attack_recovery.get(unit.cid) if sim.attack_cast_lock == 'normal' else None
    if sim.attack_cast_lock == 'half_recovery':
        recovery = .5
    if recovery is not None:
        if launch > unlock and sim.attack_cast_lock == 'normal':
            raise ValueError('Attack recovery requires launch before unlock')
        unit.attack_cast_at += launch + max(0., unlock - launch) * recovery
    unit.action_kind = 'attack'
    unit.attack_generation += 1
    generation = unit.attack_generation
    if unit.items_state.get('random_attack_targets'):
        unit.random_attack = generation, target.uid
    event = sim.emit('attack_start', unit, target, launch_delay=launch,
                     action_unlock_delay=unlock, attack_period=period)
    with sim.rule('kernel.attack', event), sim.actor(unit):
        if launch > 0:
            unit.attack_launch_id = sim.later(launch, lambda: sim.resolve_attack(unit, target, generation))
        else:
            sim.resolve_attack(unit, target, generation)


def audit(root=None):
    """Check accepted values against pinned API bytes and current literal plans."""
    import ast
    import hashlib
    root = Path(root) if root is not None else ROOT
    policy = json.loads((root.parent / 'data/rules/timing_policy.data.json').read_text())
    source_dir = root.parent / 'data/rules/sources/timing'
    manifest = json.loads((source_dir / 'manifest.data.json').read_text())
    errors = []
    for name, source in manifest['sources'].items():
        if source.get('status') != 'downloaded':
            continue
        if hashlib.sha256((source_dir / name).read_bytes()).hexdigest() != source['sha256']:
            errors.append('Timing source hash mismatch: ' + name)
    raw = {row['characterId']: row for row in json.loads((source_dir / 'champions.data.json').read_text())}
    for cid, row in policy['champions'].items():
        if raw[row['source_id']]['cast'] != row['cast']:
            errors.append('Timing profile differs from accepted export: ' + cid)
        tree = ast.parse((root / 'combat/champions' / (row['module'] + '.py')).read_text())
        plan = next(ast.literal_eval(node.value) for node in tree.body if isinstance(node, ast.Assign)
                    and any(isinstance(target, ast.Name) and target.id == 'PLAN' for target in node.targets))
        for key, value in row['plan_locks'].items():
            if isinstance(plan.get(key), bool) or plan.get(key) != value:
                errors.append('Timing plan mismatch: ' + cid + '.' + key)
    return {'schema_version': 1, 'reference': policy['source'], 'acceptance': policy['acceptance'],
            'champions': len(policy['champions']),
            'matching_effective_fields_before': policy['matching_effective_numeric_fields_before'],
            'changed_effective_fields': len(policy['changes']),
            'reported_cast_fields': 94, 'reported_mana_lock_fields': 94,
            'reported_effect_fields': 94 - len(policy['unreported_effect_fields']),
            'reported_attack_fraction_pairs': sum(row['cast'].get('attackLaunchFraction') is not None for row in policy['champions'].values()),
            'shield_locks': [cid for cid, row in policy['champions'].items() if row['lock_mode'] == 'shield'],
            'unreported_effect_fields': policy['unreported_effect_fields'], 'errors': errors}
