"""Zoe: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_attack, on_tick, modify_incoming_damage, on_death, on_kill
from env.combat.engine import distance
CHAMPION_ID = 'DA_Zoe19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1.814,
 'effect_seconds': 0.288,
 'source_lock_seconds': 1.814,
 'estimate': True,
 'projectile_radius_hex': .25,
 'limitations': ['First enemy collision implemented on redirected segment; projectile width uses an estimated0.25hex radius.',
                 'Backward leg, curved flight, travel time and ricochet path remain approximated.'],
 'mana_lock_seconds': 1.814,
 'source_cast_seconds': 1.814,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'SpellDamageAP': [470, 470, 705, 1200, 1200]}
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Fire a paddle ball backwards and redirect it towards the farthest enemy, dealing <magicDamage>@SpellDamageAP@&nbsp;(%i:scaleAP%)</magicDamage> magic damage to the first enemy hit. If they die, the ball ricochets, dealing excess damage to the next enemy hit.'

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _ap(u,key):
    return _n(u,key)*u.stat('ap')/100

def on_start(sim,u):
    sim.buff(u,'mana_regen',2)

def on_cast(sim,u,target):
    aimed = min(sim.nearest(u), key=lambda v: (-distance(u.pos, v.pos), v.uid), default=None)
    if aimed is None:return
    from env.combat.projectiles import segment_hits
    hits=segment_hits(sim,u,aimed.pos,PLAN['projectile_radius_hex'])
    if not hits:return
    v=hits[0];raw=_ap(u,'SpellDamageAP')
    sim.emit('projectile_collision',u,v,aimed_target=aimed.uid,projectile='zoe_paddle_ball',approximate_geometry=True)
    dealt = sim.damage(u, v, raw, 'magic')
    excess = v.kernel_state.get('fatal_overkill', 0)
    if v.alive or excess <= 0:
        return
    other = next(iter(sim.nearest(u)), None)
    if other:
        # Carry the unused fraction of the original roll through the next target's defenses.
        remaining = u.kernel_state['ricochet_base'] * excess / (dealt + excess)
        sim.damage(u, other, remaining, 'magic', can_crit=False)
