"""Canonical trait counting and dispatch. All mechanics live in combat/trait/."""
import json
from pathlib import Path
from importlib import import_module
from env.combat.trait import REGISTRY
from env.combat.trait.patch_19_2 import apply_patch
from env.lib.paths import ROOT
CATALOG=json.loads((ROOT.parent / 'data/rules/traits.data.json').read_text())
RESEARCH=json.loads((ROOT.parent / 'data/rules/effective_traits.data.json').read_text())
apply_patch(RESEARCH)
EMBLEMS=json.loads((ROOT.parent / 'data/rules/emblem_traits.data.json').read_text())
MODULES={tid:import_module(f'{__package__}.trait.{module}') for tid,module in REGISTRY.items()}

SERAPHINE = 'DA_Seraphine19_Indie'
INDIE, RISING_STAR, SUPERSTAR = (
    f'DA_Seraphine19_{form}Trait' for form in ('Indie', 'RisingStar', 'Superstar')
)


def seraphine_form(three_stars):
    limits = RESEARCH[INDIE]['effects'][0]['variables']
    if three_stars >= limits['RewardsForSecondUpgrade']:
        return SUPERSTAR
    if three_stars >= limits['RewardsForFirstUpgrade']:
        return RISING_STAR
    return INDIE


def prepare_seraphine(allies):
    singers = [u for u in allies if u.cid == SERAPHINE]
    if not singers:
        return
    # A standalone board may omit prior upgrades on the bench or sold units.
    count = len({u.cid for u in allies if u.star == 3})
    for u in singers:
        prior = u.initial_state.get('three_star_count', 0)
        if type(prior) is not int or prior < 0:
            raise ValueError('three_star_count must be a nonnegative integer')
        count = max(count, prior)
    form = seraphine_form(count)
    for u in singers:
        other = set(u.definition['traits']) - {INDIE, RISING_STAR, SUPERSTAR}
        u.definition['traits'] = sorted(other | {form})


def unit_traits(u):
    result=set(u.definition['traits'])
    for cid in u.items:result.update(EMBLEMS.get(cid,()))
    return result

def apply_traits(sim):
    sim.active_traits=[{},{}]
    for team in (0,1):
        allies=sim.living(team);counts={}
        prepare_seraphine(allies)
        for cid in {u.cid for u in allies}:
            for tid in set().union(*(unit_traits(u) for u in allies if u.cid==cid)):
                counts[tid]=counts.get(tid,0)+1
        if 'DA_KDA19' in counts:
            counts['DA_KDA19']=sum(max(u.star for u in allies if u.cid==cid and 'DA_KDA19' in unit_traits(u)) for cid in sorted({u.cid for u in allies if 'DA_KDA19' in unit_traits(u)}))
        for tid in sorted(counts):
            count=counts[tid]
            row=RESEARCH[tid];tiers=[x for x in row.get('effects',[]) if x['minUnits']<=count]
            if not tiers:continue
            highest=max(x['minUnits'] for x in tiers)
            tied=[i for i,x in enumerate(row['effects']) if x['minUnits']==highest]
            choices=[u.initial_state.get('trait_effect_indices',{}).get(tid) for u in allies if tid in u.initial_state.get('trait_effect_indices',{})]
            if len(set(choices))>1:raise ValueError('Conflicting team trait effect selections')
            index=choices[0] if choices else tied[0]
            if type(index) is not int or index not in range(len(row['effects'])) or row['effects'][index]['minUnits']>count:raise ValueError('Invalid trait source effect index')
            tier=row['effects'][index];v=tier['variables']
            sim.active_traits[team][tid]={'count':count,'tier':tier['minUnits'],'variables':v,'source_effect_index':index,'ambiguous_source_tier':len(tied)>1,'selection':'explicit_input' if choices else 'first_at_maximum_threshold'}
            for u in allies:
                with sim.rule(f'traits.{tid}.apply'):MODULES[tid].apply(sim,u,tid in unit_traits(u),v,counts)
            if tier.get('style') == 6:
                if tid == 'DA_Pentakill19':
                    MODULES[tid].mosh_pit(sim, team, v)
                elif tid == 'DA_IonicSpark19':
                    MODULES[tid].fan_waves(sim, team, v)
            with sim.rule(f'traits.{tid}.activate'):
                sim.emit('trait',team=team,trait=tid,count=count,tier=tier['minUnits'])


def dispatch(hook,sim,u,*args):
    if u.kernel_state.get('augment_dummy'):return
    if not hasattr(sim,'active_traits'):return
    for tid in sorted(sim.active_traits[u.team]):
        fn=getattr(MODULES[tid],hook,None)
        if fn:
            with sim.rule(f'traits.{tid}.{hook}'),sim.actor(u):fn(sim,u,*args)


def on_attack(sim,u,target):dispatch('on_attack',sim,u,target)
def on_cast(sim,u):dispatch('on_cast',sim,u)
def on_tick(sim,u,dt):dispatch('on_tick',sim,u,dt)
def on_damage(sim,u,target,amount,label):dispatch('on_damage',sim,u,target,amount,label)
def on_damaged(sim,u,source,amount):dispatch('on_damaged',sim,u,source,amount)
def on_ally_death(sim,u,ally):dispatch('on_ally_death',sim,u,ally)
