"""Coverage of the source-policy fields and residual audit questions for a sweep."""
from collections import Counter
from importlib import import_module
from types import SimpleNamespace
from math import isfinite

from env.combat.behavior import value
from training.repair.hypotheses import PROFILES, roster
from training.runner import STORE, read, save


def packet_checks(plan):
    """Measure sensitivity of every declared packet, including secondary terms.
    A declaration may be bypassed by the live hook, so these are not client checks.
    """
    rows = []
    stats = dict(ad=50., ap=100., armor=40., mr=40., max_hp=1000., **{'as': 1.})
    for key, op in [*(('cast/' + str(i), o) for i, o in enumerate(plan['cast'])),
                    ('passive', plan.get('passive'))]:
        if not op or not ('terms' in op or 'values' in op and 'scaling' in op):
            continue
        for star in (1, 2, 3):
            u = SimpleNamespace(star=star, base_ad=stats['ad'], base_hp=stats['max_hp'], hp=500., stat=stats.get)
            base = value(u, op)
            changes = {}
            for field, initial in stats.items():
                u.stat = dict(stats, **{field: initial * 1.5}).get
                delta = value(u, op) - base
                if not isfinite(delta):
                    raise ValueError('Nonfinite packet response')
                if delta:
                    changes[field] = delta
            rows.append({'path': key, 'kind': op['kind'], 'star': star,
                         'baseline': base, 'delta_at_150_percent': changes})
    return rows


def inventory(train, edits, scaling):
    def rules(name):
        return read(STORE / ('rules/' + name + '.data.json'))

    active = set.union(*map(roster, train.values()))
    policy = rules('parameter_policy')
    catalog = rules('champions')
    audited = {cid: row for half in ('first', 'second')
               for cid, row in rules('champions/audit_' + half)['champions'].items()}
    checked = {r['id']: r for r in scaling['rows']}
    items = {item for case in train.values() for b in case['boards'] for u in b for item in u.get('items', [])}
    items.update(item for case in train.values() for e in case['config'].get('item_events', [])
                 for item in e['after'])
    traits = {tid for cid in active for tid in catalog[cid]['traits']}
    champions = {}
    for cid, profile in PROFILES.items():
        module = import_module('env.combat.champions.' + profile['module'])
        note = audited[cid]
        champions[cid] = {
            'present': cid in active,
            'fixed_base': {r['field']: r['value'] for r in policy['locked_base_fields'] if r['champion'] == cid},
            'fixed_overrides': module.BASE_STATS_OVERRIDES,
            'fixed_timings': profile['plan_locks'],
            'fixed_packets': [r for r in policy['champion_plan_locks'] if r['champion'] == cid],
            'selected_hook_formula': checked[cid]['formula_status'],
            'declared_packets': packet_checks(module.PLAN),
            'alternatives': dict(Counter(e.axis for e in edits if e.owner == cid)),
            'historical_questions': note.get('remaining_unknowns', note.get('unresolved_branches_or_conflicts', [])),
            'limitations': module.PLAN.get('limitations', []),
        }
    return {
        'champions': champions,
        'items': {k: v.get('unresolved', []) for k, v in rules('item/audit')['items'].items() if k in items},
        'traits': {k: v.get('unresolved', []) for k, v in rules('trait/audit')['traits'].items() if k in traits},
        'gaps': {g['id']: {'status': g['status'], 'question': g.get('question'),
                           'alternatives': sum(e.gap == g['id'] for e in edits)}
                 for g in rules('agents/gaps')},
        'not_exhaustive': ['Historical free-text questions may overlap, be superseded or lack a bounded test.',
                           'Absent actors and unobserved shop, summon or persistent state need additional evidence.',
                           'Packet sensitivities do not prove the runtime hook used the declaration.'],
    }


def check(train, edits, output):
    from training.audit_scaling import audit
    from training.repair.frozen import frozen_manifests
    with frozen_manifests():
        scaling = audit()
    save(output / 'scaling.data.json', scaling)
    result = inventory(train, edits, scaling)
    save(output / 'inventory.data.json', result)
    return {k: v['selected_hook_formula'] for k, v in result['champions'].items()
            if v['selected_hook_formula'] != 'pass'}
