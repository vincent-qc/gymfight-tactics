"""Bounded alternatives to unresolved mechanics. Never tune published amounts."""
from dataclasses import dataclass
from importlib import import_module
from math import ceil

from env.combat.reference import POLICY
from training.repair.additional import contextual, local_hooks
from training.repair.local import PROFILES, Effect, bounds
from training.repair.models import Model, children
from training.runner import STORE, read


@dataclass(frozen=True)
class Edit:
    owner: str
    gap: str
    axis: str
    value: object
    file: str
    before: str = ''
    after: str = ''

    @property
    def key(self):
        return self.owner, self.axis

    @property
    def shared(self):
        return self.owner not in PROFILES

    def apply(self, source):
        if self.axis == 'first_effect':
            return Effect(self.owner, self.value).render(source)
        if self.axis == 'movement':
            return self.value.render(source)
        if source.count(self.before) != 1:
            raise ValueError(f'Recheck {self.owner}/{self.axis} against {self.file}')
        source = source.replace(self.before, self.after)
        if self.axis == 'stat_snapshot':
            # Capture one scaling term at release, leaving the other live.
            start = 'def on_cast(sim,u,target):'
            if source.count(start) != 1:
                raise ValueError('Recheck cast hook')
            source = source.replace(start, start + '\n    snapshot=' + self.before)
        if self.axis == 'field_center':
            for anchor in ('distance(ally.pos,u.pos)', '_area(sim,u,u.pos,2)'):
                if source.count(anchor) != 1:
                    raise ValueError('Recheck Nasus field')
                source = source.replace(anchor, anchor.replace('u.pos', 'center'))
        return source


@dataclass(frozen=True)
class Variant:
    edits: tuple = ()

    def change(self, edit):
        other = [e for e in self.edits if e.key != edit.key]
        return Variant(tuple(sorted(other + [edit], key=lambda e: e.key)))

    def render_files(self, original):
        result = {}
        for e in self.edits:
            source = result[e.file] if e.file in result else original(e.file)
            result[e.file] = e.apply(source)
        return result


def roster(case):
    return {u['champion'] for b in case['boards'] for u in b}


def owners(case):
    from env.combat.engine import CHAMPIONS
    from env.combat.traits import EMBLEMS, RESEARCH
    actors = roster(case)
    equipment = {i for board in case['boards'] for u in board for i in u.get('items', [])}
    equipment.update(i for e in case.get('config', {}).get('item_events', []) for i in e['after'])
    # Gloves can roll an item absent from the starting inventory.
    if any('ThiefsGloves' in i for i in equipment):
        equipment.update(('DA_ProtectorsVow', 'DA_SteraksGage', 'DA_SunfireCape'))
    if case.get('config', {}).get('traits', True):
        tid = 'DA_Pentakill19'
        threshold = min(t['minUnits'] for t in RESEARCH[tid]['effects'])
        for board in case['boards']:
            members = {u['champion'] for u in board if tid in CHAMPIONS[u['champion']]['traits']
                       or any(tid in EMBLEMS.get(i, []) for i in u.get('items', []))}
            if len(members) >= threshold:
                actors.add(tid)
    return actors | equipment


def options(champions, context=()):
    """Timing first, then local interpretations, then isolated shared comparisons."""
    gaps = {g['id']: g for g in read(STORE / 'rules/agents/gaps.data.json')}
    edits = []

    def add(cid, gap, axis, value, before='', after='', file=None):
        rule = gaps[gap]
        if rule['status'] != 'open' or not set(rule['champions']).intersection(('*', cid)):
            return
        if cid != '*' and cid not in champions and cid not in context:
            return
        file = file or 'champions/' + PROFILES[cid]['module'] + '.py'
        edits.append(Edit(cid, gap, axis, value, file, before, after))

    for cid in sorted(champions):
        limits = bounds(cid)
        if limits:
            lo, base, hi = limits
            # One representative per 50 ms release tick, plus both exact bounds.
            grid = {lo, hi} | {i / 20 for i in range(ceil(lo * 20), ceil(hi * 20)) if lo <= i / 20 <= hi}
            for x in sorted(grid):
                if abs(x - base) > 1e-8:
                    add(cid, 'first_effect', 'first_effect', x)
        if cid in POLICY['cast_speed']:
            for exponent in (.8, 1.2):
                add(cid, 'cast_speed_curve', 'animation_exponent', exponent,
                    "exponent = sim.domain.get('cast_curve_exponent', {}).get(unit.cid, 1.)",
                    "exponent = sim.domain.get('cast_curve_exponent', {}).get(unit.cid, 1.)"
                    f"\n    if unit.cid == '{cid}' and unit.cid not in sim.domain.get('cast_curve_exponent', {{}}): exponent = {exponent}",
                    'reference.py')
    if PROFILES['DA_Jhin19']['cast'].get('attackLaunchFraction') is None:
        for fraction in (.1, .2, .3):
            add('DA_Jhin19', 'attack_phase', 'launch', fraction,
                "fraction = sim.domain.get('attack_launch_fraction', {}).get(unit.cid)",
                f"fraction = sim.domain.get('attack_launch_fraction', {{}}).get(unit.cid, {fraction} if unit.cid == 'DA_Jhin19' else None)",
                'timing.py')

    for cid in sorted(champions):
        plan = import_module('env.combat.champions.' + PROFILES[cid]['module']).PLAN
        for key in ('line_radius_hex', 'projectile_radius_hex'):
            if key in plan and key not in PROFILES[cid]['plan_locks']:
                for width in (.15, .5):
                    old = '.25' if cid == 'DA_Zoe19' else str(plan[key])
                    add(cid, 'spell_geometry', key, width, f"'{key}': {old}", f"'{key}': {width}")
    for angle in (45, 75):
        add('DA_Annie19', 'spell_geometry', 'cone_half_angle', angle, 'target.pos, reach=2)',
            f'target.pos, reach=2, half_angle={angle})')
    for radius in (.15, .5):
        add('DA_KSante19', 'spell_geometry', 'charge_width', radius, 'segment_hits(sim, u, target.pos, .25)',
            f'segment_hits(sim, u, target.pos, {radius})')
    for duration in (1., 1.5):
        add('DA_KSante19', 'spell_geometry', 'taunt_duration', duration, "sim.cc(v, 'taunted', 1.25)",
            f"sim.cc(v, 'taunted', {duration})")
    for cid, n in [('DA_Lucian19', 4), ('DA_Vayne19', 3)]:
        for radius in (n - 1, n + 1):
            anchor = 'distance(u.pos,p)' + ('>' if n == 4 else '<=')
            add(cid, 'movement_order', 'dash_range', radius, anchor + str(n), anchor + str(radius))
    add('DA_Vayne19', 'movement_order', 'dash_priority', 'depth_first',
        'return reach,-safety,-row,-distance(u.pos,p),col', 'return reach,-row,-safety,-distance(u.pos,p),col')
    add('DA_Lucian19', 'movement_order', 'dash_priority', 'lateral_first',
        'return depth,-abs(p[1]-previous[1]),distance(p,target.pos)',
        'return -abs(p[1]-previous[1]),depth,distance(p,target.pos)')
    add('DA_Lux19', 'spell_geometry', 'split_target', 'near_victim',
        'v for v in sim.nearest(u) if v is not target',
        'v for v in sorted(sim.nearest(u),key=lambda x:distance(x.pos,target.pos)) if v is not target')
    add('DA_Taric19', 'spell_geometry', 'shield_tie', 'missing_hp',
        "v.hp/max(1,v.stat('max_hp')),v.uid", "v.hp-v.stat('max_hp'),v.uid")
    add('DA_Syndra19', 'spell_geometry', 'secondary_target', 'strictly_behind',
        'distance(u.pos,v.pos)>=distance(u.pos,target.pos)', 'distance(u.pos,v.pos)>distance(u.pos,target.pos)')
    for multiplier in (1.15, 1.3):
        add('DA_19_Ahri', 'movement_order', 'flow_speed', multiplier,
            "if u.champion_state['foxfires']>=MAX_FOX_FIRES:u.champion_state['flow']=True",
            "if u.champion_state['foxfires']>=MAX_FOX_FIRES and not u.champion_state.get('flow'):\n"
            "        u.champion_state['flow']=True\n"
            f"        u.items_state['move_speed_multiplier']=u.items_state.get('move_speed_multiplier',1.)*{multiplier}")
    add('DA_Nasus19', 'spell_geometry', 'field_center', 'stationary',
        '    for i in range(5):\n        def field():', '    center=u.pos\n    for i in range(5):\n        def field():')
    # Preserve all coefficients while testing release-time vs per-hit AD/AP.
    for cid, ad, ap in [('DA_Samira19', 'DamageAD', 'DamageAP'),
                        ('DA_Viego19', 'DamagePerSwordAD', 'DamagePerSwordAP'),
                        ('DA_Mel19', None, 'APDamage')]:
        for stat, key in [('ad', ad), ('ap', ap)]:
            if key:
                add(cid, 'proc_stacking', 'stat_snapshot', stat,
                    f"_{stat}(u,'{key}')", 'snapshot')
    for width in (.15, .4):
        add('DA_Graves19', 'spell_geometry', 'bullet_width', width, 'width=.27', f'width={width}')
    for reach in (2., 3.):
        add('DA_Graves19', 'spell_geometry', 'bullet_reach', reach, 'length=2.5', f'length={reach}')
    for degree in (12, 20):
        add('DA_Graves19', 'spell_geometry', 'bullet_spread', degree, '(-32, -16, 0, 16, 32)',
            str(tuple(degree * i for i in range(-2, 3))))
    for ticks in (1, 2, 4):
        add('DA_Thresh19', 'multihit_spacing', 'drain_phase', ticks,
            '_after(sim,u,i+1,drain)', f'_after(sim,u,i+{ticks}/5,drain)')
    for duration in (2, 3, 4):
        add('DA_Yorick19', 'multihit_spacing', 'zone_duration', duration,
            "duration=max(1,PLAN['cast_seconds']-PLAN['effect_seconds'])", f'duration={duration}')
    add('DA_Zoe19', 'proc_stacking', 'overkill_scaling', 'unspent_raw_fraction',
        "excess=packet.get('calculation',{}).get('overkill',0)",
        "excess=packet.get('calculation',{}).get('overkill',0)\n"
        "    if excess:excess=raw*excess/packet['calculation']['after_item_rules']")
    for reduction in (.15, .3, .5):
        add('DA_Jax19', 'spell_geometry', 'beam_falloff', reduction,
            'for v in sim.nearest(u)[:2]:_packet(sim,u,v,1)',
            "from env.combat.projectiles import segment_hits\n"
            "        for v in sim.nearest(u)[:2]:\n"
            "            hits=segment_hits(sim,u,v.pos,0.)\n"
            f"            if v in hits:_packet(sim,u,v,1,(1-{reduction})**hits.index(v))")
    for cid, count in [('DA_Samira19','10'), ('DA_Mel19','count'), ('DA_Viego19','count')]:
        for power in (.75, 1.5):
            old = f'i*_spacing({count})' if cid != 'DA_Mel19' else '_spacing(count)*i'
            new = f'_spacing({count})*max(1,{count}-1)*(i/max(1,{count}-1))**{power}'
            add(cid, 'multihit_spacing', 'missile_cadence', power, old, new)
    add('DA_Mel19', 'projectile_travel', 'retarget', 'nearest',
        'if not v or not v.alive:return', 'if not v or not v.alive:v=next(iter(sim.nearest(u)),None)\n            if not v:return')
    for speed in (6, 12):
        add('DA_Ziggs19', 'projectile_travel', 'bomb_hexes_per_second', speed,
            'def on_cast(sim,u,target):', f'def on_cast(sim,u,target):\n    sim.later(distance(u.pos,target.pos)/{speed},lambda: _impact(sim,u,target))\n\ndef _impact(sim,u,target):')
    add('DA_Karthus19', 'proc_stacking', 'recast_scaling', 'compound', 'strike(nxt[0],.7)', 'strike(nxt[0],mult*.7)')
    add('DA_Gragas19', 'proc_stacking', 'bonus_damage_label', 'passive',
        "return sim.damage(u, target, n, op['kind'])", "return sim.damage(u, target, n, op['kind'], label='passive')")
    add('DA_Draven19', 'interruption', 'vortex_after_death', True,
        '            if not u.alive:return\n            victims=', '            victims=')
    add('DA_Swain19', 'multihit_spacing', 'initial_pulse', 'immediate',
        "u.champion_state['swain_bonus_damage']=0", "u.champion_state['swain_bonus_damage']=0;u.champion_state['swain_pulse']=1")
    for ticks in (2, 8):
        add('DA_Zac19', 'multihit_spacing', 'heal_ticks', ticks,
            'for i in range(4):\n        _after(sim,u,(i+1)*duration/4,lambda:sim.heal(u,total/4,u))',
            f'for i in range({ticks}):\n        _after(sim,u,(i+1)*duration/{ticks},lambda:sim.heal(u,total/{ticks},u))')
    add('DA_Malzahar19', 'proc_stacking', 'shred_order', 'before_beam',
        "sim.damage(u, target, _ap(u,'DamageAP')/4, 'magic')",
        "sim.cc(target,'shred',4)\n                sim.damage(u, target, _ap(u,'DamageAP')/4, 'magic')")
    for model in [*Model().neighbors(0), *children(Model(), True)]:
        add('*', 'movement_order', 'movement', model, file='engine.py')
    add('*', 'movement_order', 'path_tie', 'reverse', 'sorted(neighbors(pos),key=', 'sorted(reversed(list(neighbors(pos))),key=', 'engine.py')
    add('*', 'interruption', 'stun_cancels_cast', True, "sim.invoke(unit, 'on_cast', target)",
        "if unit.status.get('stun', 0) <= sim.t:\n        sim.invoke(unit, 'on_cast', target)", 'timing.py')
    add('*', 'proc_stacking', 'shield_damage_order', 'application',
        'for shield in sorted(target.shields):', 'for shield in target.shields:', 'engine.py')
    a, b = "if not u.kernel_state.get('summon'):self.invoke(u,'on_attack',target)", 'items.on_attack(self,u,target)'
    a += "\n            self.lulu_onhit(u, target)"
    add('*', 'proc_stacking', 'attack_proc_order', 'item_first', a+'\n            '+b, b+'\n            '+a, 'engine.py')
    local_hooks(add)
    contextual(add, context)
    return edits
