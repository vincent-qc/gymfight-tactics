"""Set19 combat augments. Source values are separate from explicit input history."""
from collections import Counter
from copy import deepcopy
import json
import math
from pathlib import Path
from types import SimpleNamespace

from env.lib.paths import ROOT
CATALOG = json.loads((ROOT.parent / 'data/rules/augments.data.json').read_text())
# Riot patch 19.2 and CommunityDragon 19.2. Keep the pinned 19.1 source intact.
_PATCH_PARAMS = {
    'DA_Dummify': dict(combined_health_fraction=.75),
    'DA_18_FOURcing': dict(hp_per_item=120),
    'DA_Augment19_Heartsteel_SmallSquad': dict(gain=1.4),
    'DA_Jazz19_DigOnThis': dict(gain=2.2),
    'DA_MakeshiftArmorII': dict(resists=55),
    'DA_PromisedProtection': dict(mana_gain=.15),
    'DA_SubmitToThePit': dict(gain=.025),
    'DA_MadScience': {'ad':.16,'ap':16,'as':.16},
}
_PATCH_TEXT = {
    'DA_Dummify': ('60%', '75%'),
    'DA_18_FOURcing': ('100 health', '120 health'),
    'DA_Augment19_Heartsteel_SmallSquad': ('125%', '140%'),
    'DA_Jazz19_DigOnThis': ('150%', '220%'),
    'DA_MakeshiftArmorI': ('Champions', 'Allies'),
    'DA_MakeshiftArmorII': ('Champions without items equipped gain 50', 'Allies without items equipped gain 55'),
    'DA_PromisedProtection': ('20%', '15%'),
    'DA_SubmitToThePit': ('3%', '2.5%'),
    'DA_MadScience': ('20%', '16%'),
    'DA_CognitiveOverload': ('7 gold', '11 gold'),
    'DA_19_AimHigh': ('a recommended item', '7 gold and a recommended item'),
    'DA_Epoch': ('2 free rerolls','3 free rerolls'),
    'DA_EpochPlus': ('2 free rerolls','3 free rerolls'),
    'DA_LevelUp': ('10 immediately','8 immediately'),
    'DA_19_PyramidScheme': ('steal 3 gold','steal 1 gold'),
    'DA_19_PyramidScheme_Level2': ('steal 2 gold','steal 1 gold'),
    'DA_Swiftstriker19_DeathByAThousandCuts': ('12 Gold','7 Gold'),
    'DA_Augment19_Manager_ManagementTrackPlus': ('25 gold','20 gold'),
    'DA_19_KDAPrismaticTourPlus': ('1 Tiny Duplicators, 1 Lesser Champion Duplicators, and 6 free rerolls','1 Lesser Champion Duplicator and 8 free rerolls'),
    'DA_19_PentakillPrismaticTourPlus': ('10 gold','6 gold'),
    'DA_RanduinsOmenAugment': ('33','40'),
    'DA_19_ArcanistCirclet': ('a Swain.', 'a Swain and a Karthus.'),
    'DA_19_ArcanistCrown': ('a Swain.', 'a Swain and a Ziggs.'),
    'DA_19_OceanSongCirclet': ('a Syndra.', 'a Renekton.'),
    'DA_19_OceanSongCrown': ('Blue Buff', 'Tear of the Goddess'),
    'DA_19_HeartsteelCirclet': ("a K'Sante.", "a K'Sante and an Ezreal."),
    'DA_19_HeartsteelCrown': ("a K'Sante.", "a K'Sante and a Kayn."),
    'DA_19_HitmakerCirclet': ('a Senna.', 'a Senna and a Lucian.'),
    'DA_19_HitmakerCrown': ('a Senna.', 'a Senna and a Lucian.'),
    'DA_19_IllBeatsCrown': ('Spear of Shojin', 'B.F. Sword'),
    'DA_19_IonicSparkCrown': ('an Elise.', 'an Elise and an Annie.'),
    'DA_19_JazzCirclet': ('a Bard.', 'a Bard and a 2-star Lucian.'),
    'DA_19_JazzCrown': ('a Galio.', 'a Galio and a Lucian.'),
    'DA_19_KDACrown': ('a Neeko.', 'a Neeko and a Gragas.'),
    'DA_19_PentakillCirclet': ('a Viego.', 'a Karthus.'),
    'DA_19_RenegadeCrown': ('a Qiyana.', '2 Qiyana.'),
    'DA_19_SwiftstrikerCirclet': ('a Bard.', 'a Bard and a 2-star Yunara.'),
    'DA_19_SwiftstrikerCrown': ('a Bard.', 'a Bard and a Jax.'),
    'DA_19_TrueDamageCirclet': ('an Ekko.', 'an Ekko and a Qiyana.'),
}
for _key, _params in _PATCH_PARAMS.items():
    CATALOG[_key]['rule']['params'].update(_params)
for _key, (_old, _new) in _PATCH_TEXT.items():
    _row = CATALOG[_key]
    _row['description'] = _row['description_plain'] = _row['description_plain'].replace(_old,_new)
CATALOG['DA_PandorasBox']['name']='Supercombobulator'
_SLAY = 'DA_19_HundredPercentChanceOfSlay'
_SLAY_TEXT = ("Gain a Kai'Sa and an Evelynn. When your strongest Kai'Sa attacks, she and "
              "your strongest Evelynn gain 3% Critical Strike Chance. At 100%, Evelynn "
              "executes enemies below 12% Health.")
CATALOG[_SLAY] = dict(key=_SLAY, name='100% Chance of Slay', tier='tier2', trait=None,
    description=_SLAY_TEXT, description_plain=_SLAY_TEXT, icon=_SLAY, slug='100-chance-of-slay',
    tags=['Augment.Variant.19HundredPercentChanceOfSlay'], classification='combat',
    rule=dict(kind='slay', params=dict(crit=.03,execute=.12), requires=[]))
COMBAT_IDS = {k for k,v in CATALOG.items() if v['classification']=='combat'}
BANDS = {k for k,v in json.loads((ROOT.parent / 'data/rules/traits.data.json').read_text()).items() if v['category']=='origin' and not json.loads((ROOT.parent / 'data/rules/effective_traits.data.json').read_text())[k].get('unique')}


def resolve_id(value):
    if value in CATALOG:return value
    found=[k for k,v in CATALOG.items() if v['name'].casefold()==str(value).casefold()]
    if len(found)!=1:raise ValueError(f'Unknown or ambiguous augment: {value}')
    return found[0]


def resolve(selections):
    if selections is None:return [[],[]]
    if isinstance(selections,dict):
        if set(selections)-{'0','1'}:raise ValueError('Augments use side keys 0 and 1')
        selections=[selections.get(str(t),[]) for t in (0,1)]
    if not isinstance(selections,list) or len(selections)!=2:raise ValueError('Provide augment selections for exactly two sides')
    result=[]
    for side in selections:
        if not isinstance(side,list) or len(side)>8:raise ValueError('Use at most eight explicit augments per side')
        selected=[];seen=set()
        for value in side:
            if isinstance(value,dict):
                cid=resolve_id(value.get('id') or value.get('name'));state=deepcopy(value.get('state',{}))
            else:cid=resolve_id(value);state={}
            if cid in seen:raise ValueError('Duplicate augment ID on one side')
            if not isinstance(state,dict):raise ValueError('Augment state must be an object')
            rule=CATALOG[cid].get('rule',{})
            for field in rule.get('requires',[]):
                if field=='ability' and rule.get('kind')=='hero':continue
                if field not in state:raise ValueError(f'{CATALOG[cid]["name"]} requires state.{field}')
            seen.add(cid);selected.append({'id':cid,'state':state})
        result.append(selected)
    # Reject nonfinite context instead of allowing NaN to poison combat state.
    json.dumps(result,allow_nan=False)
    return result


def context_number(context,key,default=None):
    value=context.get(key,default)
    if type(value) not in (int,float) or not math.isfinite(value) or value<0:
        raise ValueError(f'Augment context {key} must be a finite nonnegative number')
    return value


def member(u,tid):
    from env.combat.traits import unit_traits
    return tid in unit_traits(u)


def distance(a,b):
    from env.combat.engine import distance as hex_distance
    return hex_distance(a,b)


def units(sim,team):return [u for u in sim.living(team) if not u.kernel_state.get('summon')]


def state(u,cid):return u.kernel_state.setdefault('augments',{}).setdefault(cid,{})


def boost(sim,u,**stats):
    before=u.stat('max_hp')
    for key,value in stats.items():
        if key=='hp_pct':u.kernel_state['augment_hp_multiplier']=u.kernel_state.get('augment_hp_multiplier',0)+value
        elif key=='ad_pct':sim.buff(u,'ad',u.base_ad*value)
        elif key=='as_pct':sim.buff(u,'as',u.base_as*value)
        elif key=='mana':sim.gain_mana(u,value,reason='augment')
        else:sim.buff(u,key,value)
    if u.hp > 0:
        u.hp += max(0, u.stat('max_hp') - before)


def precision(sim,u,crit=0,crit_mult=0):
    from env.combat.items import has
    duplicate=bool(u.traits_state.get('ability_crit') or u.kernel_state.get('augment_precision') or has(u,'infinityedge','jeweledgauntlet'))
    u.kernel_state['augment_precision']=True
    boost(sim,u,crit=crit,crit_mult=crit_mult+(.1 if duplicate else 0))


def every(sim,team,cid,period,fn,delay=None):
    def tick():
        if not sim.living(team):return False
        fn()
    with sim.rule(f'augments.{cid}.periodic'):
        sim.repeat(period, tick, delay)


def once(sim,team,cid,delay,fn):
    with sim.rule(f'augments.{cid}.timed'):
        sim.later(delay,lambda:fn() if sim.living(team) else None)


def selections(sim,team,kind=None):
    for selection in getattr(sim,'augments',[[],[]])[team]:
        cid=selection['id'];rule=CATALOG[cid].get('rule')
        if rule and (kind is None or rule['kind']==kind):yield cid,rule['params'],selection['state']


def nonunique_traits(sim,team):
    from env.combat.traits import RESEARCH
    return [tid for tid in getattr(sim,'active_traits',[{},{}])[team] if not RESEARCH[tid].get('unique')]


def recommended(u):
    # ponytail: three role-appropriate items, replace with exact per-champion pools when known.
    role=u.definition['role_source']
    return ['DA_WarmogsArmor','DA_GargoyleStoneplate','DA_SpiritVisage'] if 'Tank' in role else ['DA_ArchangelsStaff','DA_JeweledGauntlet','DA_BlueBuff'] if 'Caster' in role else ['DA_InfinityEdge','DA_GuinsoosRageblade','DA_Deathblade']


def family_items(u,family):
    from env.combat.items import REGISTRY
    return [i for i in u.items if REGISTRY.get(i)==family]


def grant_item(sim,u,item):
    from env.combat import items
    original=u.hp;u.items.append(item)
    for key,value in items.base_stats(item).items():boost(sim,u,**{key:value})
    fn=getattr(items.MODULES[item],'start_primary',None)
    if fn:fn(sim,u,item,original)
    sim.emit('augment_item',u,item=item)


def prepare(sim):
    from env.combat.traits import RESEARCH
    for unit in sim.units:
        extra=unit.initial_state.get('additional_traits',[])
        if not isinstance(extra,list)or any(tid not in RESEARCH for tid in extra):raise ValueError('Unknown additional trait in unit state')
        if extra:unit.definition=deepcopy(unit.definition);unit.definition['traits']=sorted(set(unit.definition['traits'])|set(extra))
    sim.augment_runtime=[{},{}]
    for team in (0,1):
        for cid,p,ctx in selections(sim,team):
            sim.augment_runtime[team][cid]={}
            if CATALOG[cid]['rule']['kind']=='hero':prepare_hero(sim,team,cid,p,ctx)
            if CATALOG[cid]['rule']['kind']=='lucky_gloves':
                for u in units(sim,team):u.kernel_state['augment_glove_pool']=recommended(u)
            if CATALOG[cid]['rule']['kind']=='manager':
                for u in units(sim,team):
                    if u.uid in ctx['manager_uids'] and member(u,'DA_Manager19'):
                        u.kernel_state['augment_manager_multiplier']=1+p['gain'];u.initial_state['manager_spotlight']=True


    for unit in sim.units:
        bonuses=unit.initial_state.get('permanent_bonuses',{})
        if not isinstance(bonuses,dict)or set(bonuses)-{'max_hp','hp_pct','ad_pct','ap','as_pct','armor','mr','crit','mana_regen'}:raise ValueError('Invalid persistent stat bonuses')
        for key,value in bonuses.items():context_number(bonuses,key)
        if bonuses:boost(sim,unit,**bonuses)

def start(sim):
    for team in (0,1):
        for cid,p,ctx in selections(sim,team,'dummy'):
            with sim.rule(f'augments.{cid}.start'):spawn_dummy(sim,team,cid,p,ctx)
    for team in (0,1):
        # Grant temporary items before evaluating equipment-dependent bonuses.
        def start_priority(selection):
            rule = CATALOG[selection['id']].get('rule')
            return 0 if rule and rule['kind'] == 'running' else 1
        for selection in sorted(sim.augments[team], key=start_priority):
            cid=selection['id'];rule=CATALOG[cid].get('rule')
            with sim.rule(f'augments.{cid}.start'):
                sim.emit('augment',team=team,augment=cid,combat=bool(rule))
                if rule:start_rule(sim,team,cid,rule['kind'],rule['params'],selection['state'])


def apply_cybernetic(sim, u, params):
    boost(sim, u, max_hp=params['hp'], ad_pct=params.get('ad', 0),
          mana_regen=params.get('mana_regen', 0))


def component_bonus(sim, u, params, count):
    if count:
        boost(sim, u, **{k: v * count for k, v in params.items() if k != 'item'})


def on_equip(sim, u, before, after, item):
    """Apply the net change in ongoing bonuses for one equip or recipe."""
    if u.kernel_state.get('summon'):
        return
    added = sum(after.values()) - sum(before.values())
    for cid, p, ctx in selections(sim, u.team):
        kind = CATALOG[cid]['rule']['kind']
        with sim.rule(f'augments.{cid}.equip'):
            if kind == 'makeshift' and not before:
                boost(sim, u, armor=-p['resists'], mr=-p['resists'])
            elif kind == 'cybernetic' and not before:
                apply_cybernetic(sim, u, p)
            elif kind == 'component':
                part = p['item']
                component_bonus(sim, u, p, after[part] - before[part])
            elif kind == 'spatula':
                from env.combat.items import SPATULA_ITEMS
                delta = sum(after[i] - before[i] for i in (before.keys() | after.keys()) & SPATULA_ITEMS)
                if delta:
                    boost(sim, u, as_pct=p['as'] * delta, mana_regen=p['mana_regen'] * delta)
            elif kind == 'deadlier_cap' and item == 'DA_RabadonsDeathcap':
                boost(sim, u, mana_regen=p['mana_regen'])
            elif kind == 'retribution' and item == 'DA_HandOfJustice':
                from env.combat.items import REGISTRY
                if len(family_items(u, REGISTRY[item])) == 1:
                    precision(sim, u, p['crit'])
                else:
                    boost(sim, u, crit=p['crit'])
            elif added and (kind == 'sweet' or kind == 'fourcing' and u.uid == ctx['champion_uid']):
                health = p['hp'] if kind == 'sweet' else p['hp_per_item']
                for ally in units(sim, u.team):
                    boost(sim, ally, max_hp=health * added)


def start_rule(sim,team,cid,kind,p,ctx):
    allies=sim.living(team)if kind in ('boxing','group_hug','hold_line','makeshift')else units(sim,team);front=[u for u in allies if u.initial_state.get('augment_start_row',u.pos[0])==(3 if team==0 else 4)]
    back=lambda u:u.pos[0]<2 if team==0 else u.pos[0]>5
    active=getattr(sim,'active_traits',[{},{}])[team]
    trait_count=len(nonunique_traits(sim,team))
    if kind=='slay':
        for champion in ('DA_Kaisa19','DA_Evelynn19'):
            winner=max((u for u in allies if u.cid==champion),
                       key=lambda u:(u.star,len(u.items),u.base_ad,u.uid),default=None)
            if winner:sim.augment_runtime[team][cid][champion]=winner.uid
    elif kind=='stats':
        for u in allies:boost(sim,u,**p)
    elif kind=='boxing':
        for u in allies:boost(sim,u,max_hp=p['hp']*len(front))
    elif kind=='shipping':
        for u in allies:
            if u.uid in ctx['received_uids']:boost(sim,u,max_hp=p['hp'],as_pct=p['as'])
    elif kind=='celestial':
        for u in allies:boost(sim,u,vamp=p['vamp']);state(u,cid)['shield_cap']=p['cap']
    elif kind=='corrosion':
        def corrode():
            for v in units(sim,1-team):
                if (v.pos[0] in (4,5) if team==0 else v.pos[0] in (2,3)):boost(sim,v,armor=-p['amount'],mr=-p['amount'])
        every(sim,team,cid,p['period'],corrode)
    elif kind=='growing_ad':
        for u in allies:boost(sim,u,ad_pct=p['initial'])
        every(sim,team,cid,p['period'],lambda:[boost(sim,u,ad_pct=p['gain']) for u in units(sim,team)])
    elif kind=='glass':
        for u in allies:
            if u.pos[0]==(0 if team==0 else 7):boost(sim,u,amp=p['amp']);u.hp=u.stat('max_hp')*p['health_fraction']
    elif kind=='group_hug':
        for u in allies:
            n=sum(v is not u and distance(u.pos,v.pos)==1 for v in allies)
            boost(sim,u,armor=n*p['resists'],mr=n*p['resists'])
    elif kind=='makeshift':
        for u in allies:
            if not u.items:boost(sim,u,armor=p['resists'],mr=p['resists'])
    elif kind=='ascension':once(sim,team,cid,p['delay'],lambda:[boost(sim,u,amp=p['amp'])for u in units(sim,team)])
    elif kind=='duet':
        adjacent={u.uid:[v for v in allies if v is not u and distance(u.pos,v.pos)==1]for u in allies}
        for u in allies:
            linked=adjacent[u.uid]
            if len(linked)==1 and len(adjacent[linked[0].uid])==1:boost(sim,u,durability=p['durability'],amp=p['amp'])
    elif kind=='drop':
        def drop():
            for u in units(sim,team):sim.heal(u,u.stat('max_hp')*p['heal'])
            source=next(iter(sim.living(team)),None)
            if source:
                for v in list(sim.living(1-team)):sim.damage(source,v,v.stat('max_hp')*p['hurt'],'true',proc=False,label='augment')
        once(sim,team,cid,p['delay'],drop)
    elif kind=='twin':
        if len(front)==2:
            for u in front:boost(sim,u,max_hp=p['hp'],armor=p['resists'],mr=p['resists'])
    elif kind=='vertical':
        from env.combat.traits import unit_traits
        for u in allies:
            n=sum(v is not u and bool(unit_traits(u)&unit_traits(v))for v in allies)
            boost(sim,u,ad_pct=n*p['ad'],ap=n*p['ap'],armor=n*p['resists'],mr=n*p['resists'])
    elif kind=='center':
        for u in front:
            if u.pos[1]==3:boost(sim,u,amp=p['amp'],hp_pct=p['hp_pct'])
    elif kind=='fourcing':
        champion=next((u for u in allies if u.uid==ctx['champion_uid']),None)
        if not champion:raise ValueError('FOURcing champion_uid is not on this board')
        for u in allies:boost(sim,u,max_hp=p['hp_per_item']*len(champion.items))
    elif kind=='rare':
        n=len(set(ctx['unlockable_ids'])&{u.cid for u in allies})
        for u in allies:boost(sim,u,max_hp=n*p['hp'],as_pct=n*p['as'])
    elif kind=='viktor':
        for t in p['times']:once(sim,team,cid,t,lambda:[sim.cc(v,'stun',p['duration'])for v in list(sim.living(1-team))])
    elif kind=='bands':
        if len(set(active)&BANDS)>=2:
            for u in allies:boost(sim,u,ad_pct=p['ad'],ap=p['ap'])
    elif kind=='bodyguard':
        n=p['base']+p['per_level']*context_number(ctx,'level')
        for u in allies:boost(sim,u,armor=n,mr=n)
    elif kind in ('bronze','stand','partners'):
        n=trait_count
        if kind=='bronze':
            from env.combat.traits import RESEARCH
            n=sum(active[t]['tier']==min(x['minUnits']for x in RESEARCH[t]['effects'])for t in nonunique_traits(sim,team))
            for u in allies:boost(sim,u,amp=n*p['amp'],armor=n*p['resists'],mr=n*p['resists'])
        elif kind=='stand':
            for u in allies:boost(sim,u,ad_pct=n*p['gain'],ap=100*n*p['gain'])
        else:
            n+=len(ctx['partner_active_traits'])
            for u in allies:boost(sim,u,armor=n*p['resists'],mr=n*p['resists'])
    elif kind=='challenger':
        for u in allies:challenger(sim,u,cid,p)
    elif kind=='clockwork':every(sim,team,cid,p['period'],lambda:[boost(sim,u,as_pct=p['as'])for u in units(sim,team)])
    elif kind=='river':
        for u in allies:boost(sim,u,mana_regen=p['initial'])
        once(sim,team,cid,p['delay'],lambda:[boost(sim,u,mana_regen=p['after']-p['initial'])for u in units(sim,team)])
    elif kind=='cybernetic':
        for u in allies:
            if u.items:apply_cybernetic(sim,u,p)
    elif kind=='double':
        counts=Counter(u.cid for u in allies)
        for u in allies:
            if counts[u.cid]==2:boost(sim,u,ad_pct=p['ad'],ap=p['ap'],armor=p['resists'],mr=p['resists'])
    elif kind=='early':
        n=p['initial']+p['per_round']*context_number(ctx,'rounds_fought')
        for u in allies:
            gain=n*(2 if u.definition['cost']==1 else 1);boost(sim,u,ad_pct=gain,ap=100*gain)
    elif kind=='gilded':
        if any(u.definition['cost']==5 for u in allies):
            for u in allies:
                if u.definition['cost']<=4:boost(sim,u,durability=p['durability'])
    elif kind=='precision':
        for u in allies:precision(sim,u,p['crit'],p['crit_mult'])
    elif kind=='know_enemy':
        shared=bool(set(active)&set(getattr(sim,'active_traits',[{},{}])[1-team]))
        for u in allies:boost(sim,u,amp=p['shared']if shared else p['base'])
    elif kind=='five_cost':
        for u in allies:
            if u.definition['cost']==5:boost(sim,u,hp_pct=p['hp_pct'],as_pct=p['as'])
    elif kind=='legion':
        from env.combat.traits import EMBLEMS
        for u in allies:
            if u.definition['cost']==3 or any(i in EMBLEMS for i in u.items):boost(sim,u,max_hp=p['hp'],as_pct=p['as'])
    elif kind=='plot':
        for u in allies:boost(sim,u,armor=p['initial'],mr=p['initial'])
    elif kind=='corner':
        for u in allies:
            if u.pos==(0,6)if team==0 else u.pos==(7,0):boost(sim,u,amp=p['amp'],as_pct=p['as'])
    elif kind=='espresso':
        for u in allies:boost(sim,u,as_pct=p['initial'])
        once(sim,team,cid,p['delay'],lambda:[boost(sim,u,as_pct=p['after']-p['initial'])for u in units(sim,team)])
    elif kind=='baron':every(sim,team,cid,1,lambda:[boost(sim,u,ad_pct=p['gain'],ap=100*p['gain'])for u in units(sim,team)],p['delay']+1)
    elif kind=='component':
        for u in allies:
            component_bonus(sim, u, p, u.items.count(p['item']))
    elif kind=='comeback':
        missing=max(0,100-context_number(ctx,'player_health'))
        for u in allies:boost(sim,u,max_hp=missing*p['hp'],as_pct=missing*p['as'])
    elif kind in ('flexible','sweet'):
        from env.combat.traits import EMBLEMS
        n=sum(len(u.items)if kind=='sweet'else sum(i in EMBLEMS for i in u.items)for u in allies)
        for u in allies:boost(sim,u,max_hp=n*p['hp'])
    elif kind=='giant':
        for u in allies:boost(sim,u,max_hp=p['hp'],hp_pct=p['hp_pct'])
    elif kind=='hold_line':
        for u in allies:
            if back(u):boost(sim,u,ad_pct=len(front)*p['gain'],ap=100*len(front)*p['gain'])
    elif kind=='mad':
        for u in allies:
            huge=ctx.get('huge_by_unit',{}).get(u.uid,sim.rng.random()<.5)
            if huge:boost(sim,u,hp_pct=p['hp_pct'],ad_pct=p['ad'],ap=p['ap'])
            else:boost(sim,u,durability=p['durability'],as_pct=p['as'])
            state(u,cid)['huge']=bool(huge)
    elif kind=='soul':
        def grow():
            runtime=sim.augment_runtime[team][cid];n=runtime.get('ticks',0)
            if n<p['ticks']:
                for u in units(sim,team):boost(sim,u,ad_pct=p['gain'],ap=100*p['gain'])
                runtime['ticks']=n+1
                if n+1==p['ticks']:
                    for u in units(sim,team):u.kernel_state['augment_true_damage_bonus']=p['true_bonus']
        every(sim,team,cid,1,grow)
    elif kind=='stick':
        for u in allies:
            if member(u,ctx['trait']):boost(sim,u,as_pct=p['as'])
    elif kind=='investment':
        for u in allies:
            earned=ctx['interest_earned']
            n=context_number(earned,u.uid,0)if isinstance(earned,dict)else context_number(ctx,'interest_earned')
            boost(sim,u,max_hp=p['hp']*n)
    elif kind=='history_growth':
        for u in allies:
            n=context_number(ctx['combats_fought_by_unit'],u.uid);boost(sim,u,hp_pct=n*p['gain'],ad_pct=n*p['gain'],ap=100*n*p['gain'])
    elif kind in ('cooking','heart'):
        for u in allies:boost(sim,u,max_hp=context_number(ctx['permanent_health_by_unit'],u.uid))
        if kind=='heart':every(sim,team,cid,p['period'],lambda:[boost(sim,u,max_hp=p['hp'])for u in units(sim,team)if family_items(u,'steadfastheart')])
    elif kind=='gifts':
        n=p['base']+math.floor(context_number(ctx,'gifts')/p['every'])*p['gain']
        for u in allies:
            if member(u,'DA_IonicSpark19'):boost(sim,u,ad_pct=n,ap=100*n)
    elif kind=='gathering':
        for u in allies:
            if member(u,'DA_Pentakill19'):boost(sim,u,max_hp=p['hp']*context_number(ctx,'executions'))
    elif kind=='bling':
        if ctx['side']=='A':
            n=math.floor(context_number(ctx,'bling')/p['every'])
            for u in allies:
                if member(u,'DA_TrueDamage19'):boost(sim,u,max_hp=n*p['hp'],as_pct=n*p['as'])
    elif kind=='rock':
        for u in allies:
            if member(u,'DA_DemonVision19'):boost(sim,u,ad_pct=p['initial'],ap=100*p['initial'])
        def rock():
            if any('Idol'in u.definition['name']or u.cid=='DA_TheInfernalIdol19'for u in sim.living(team)):
                for u in units(sim,team):
                    if member(u,'DA_DemonVision19'):boost(sim,u,ad_pct=p['gain'],ap=100*p['gain'])
        every(sim,team,cid,p['period'],rock)
    elif kind=='deathbringer':apply_deathbringer(sim,team,cid,p,context_number(ctx,'takedowns'))
    elif kind=='light_sky':
        def sky():
            members=[u for u in units(sim,team)if member(u,'DA_IonicSpark19')]
            if not members:return
            for v in sorted(sim.living(1-team),key=lambda v:(-v.hp,v.uid))[:p['count']]:sim.damage(members[0],v,v.stat('max_hp')*(p['base']+p['per_member']*len(members)),'magic',proc=False,label='augment')
        every(sim,team,cid,p['period'],sky)
    elif kind=='boost_trait':
        selected=[u for u in allies if member(u,p['trait'])]
        if p.get('max_members')and len({u.cid for u in selected})>p['max_members']:return
        if p.get('bias_only'):selected=[u for u in selected if u.uid in ctx['bias_uids']]
        for u in selected:
            events=[e for e in list(sim.events)if e['kind']=='buff'and e['source']==u.uid and e['rule_id'].startswith('traits.'+p['trait']+'.')]
            for e in events:boost(sim,u,**{e['stat']:e['value']*p['gain']})
            if p['trait']=='DA_Jazz19':
                from env.combat.traits import RESEARCH
                v=active.get(p['trait'],{}).get('variables',{});boost(sim,u,hp_pct=v.get('JazzHealthPercent',0)*trait_count*p['gain'])
    elif kind=='manager':
        for u in allies:
            if u.uid in ctx['manager_uids'] and member(u,'DA_Manager19'):boost(sim,u,hp_pct=p['hp_pct'])
    elif kind in ('vow','solo_plate','dragon','spatula','retribution','seraphim','deadlier_blade','deadlier_cap','infinity_shield'):
        item={'vow':'DA_ProtectorsVow','solo_plate':'DA_GargoyleStoneplate','dragon':'DA_Artifact_MogulsMail','retribution':'DA_HandOfJustice','deadlier_blade':'DA_Deathblade','deadlier_cap':'DA_RabadonsDeathcap','infinity_shield':'DA_Artifact_InfinityForce'}.get(kind)
        for u in allies:
            from env.combat.items import REGISTRY, SPATULA_ITEMS
            n=len(family_items(u,REGISTRY[item]))if item else sum(i in SPATULA_ITEMS for i in u.items)if kind=='spatula'else 0
            if kind=='vow'and n:
                boost(sim,u,max_hp=p['hp']*n);u.items_state['mana_gain_multiplier']=u.items_state.get('mana_gain_multiplier',1)+p['mana_gain']*n
            elif kind=='solo_plate'and n and sum(v.pos[0]==u.pos[0]for v in allies)==1:boost(sim,u,hp_pct=p['hp_pct']*n)
            elif kind=='dragon'and n:boost(sim,u,max_hp=p['hp']*n,durability=p['durability']*n)
            elif kind=='spatula'and n:boost(sim,u,as_pct=p['as']*n,mana_regen=p['mana_regen']*n)
            elif kind=='retribution'and n:precision(sim,u,p['crit']*n)
            elif kind=='deadlier_blade'and n:boost(sim,u,ad_pct=context_number(ctx['takedowns_by_unit'],u.uid)*p['gain']*n)
            elif kind=='deadlier_cap'and n:boost(sim,u,ap=context_number(ctx['takedowns_by_unit'],u.uid)*p['gain']*n,mana_regen=p['mana_regen']*n)
            elif kind=='infinity_shield'and n:
                for v in allies:
                    if v.pos[0]==u.pos[0]:sim.shield(v,v.stat('max_hp')*p['fraction']*n,45)
    elif kind=='running':
        choices=sorted((u for u in allies if member(u,'DA_KDA19')and len(u.items)<3),key=lambda u:(-u.star,-len(u.items),-u.stat('ad'),u.uid))[:2]
        for u in choices:
            grant_item(sim,u,sim.rng.choice(recommended(u)));boost(sim,u,max_hp=p['hp'])
    elif kind=='spirit':
        def redeem():
            for owner in units(sim,team):
                if family_items(owner,'spiritvisage'):
                    for v in units(sim,team):
                        if distance(owner.pos,v.pos)<=1:sim.heal(v,max(0,v.stat('max_hp')-v.hp)*p['missing_hp'],owner)
        every(sim,team,cid,p['period'],redeem)
    elif kind=='dummy':pass # Spawned before start-rule scopes are evaluated.
    elif kind=='solo':
        if context_number(ctx,'combats_remaining')>0:
            if len(allies)!=1:raise ValueError('Active Solo Leveling requires exactly one fielded champion')
            boost(sim,allies[0],ap=p['ap'],ad_pct=p['ad'],as_pct=p['as'],crit=p['crit'],amp=p['amp'],durability=p['durability'],max_hp=p['max_hp'],vamp=p['vamp'])
    elif kind not in ('orbs','electro','gunblade','hearts','statues','hero','fighter_flight','pit','lucky_gloves'):
        raise ValueError('Missing augment rule: '+kind)
    # Event-only rules register through the explicit hook functions below.


def challenger(sim,u,cid,p,dash=False):
    if dash:
        from env.combat.heroes import relocate
        target=next(iter(sim.nearest(u)),None)
        if target:relocate(sim,u,target)
    previous=state(u,cid).get('buff')
    if previous in u.buffs:u.buffs.remove(previous)
    record=(sim.t+p['duration'],'as',u.base_as*p['as']);u.buffs.append(record);state(u,cid)['buff']=record


def before_regeneration(sim, u):
    if not u.items or not sim.augments[u.team] or u.kernel_state.get('summon'):
        return
    for cid, p, _ in selections(sim, u.team, 'seraphim'):
        s = state(u, cid)
        active = family_items(u, 'archangelsstaff') and u.stat('ap') >= p['threshold']
        desired = p['mana_regen'] if active else 0
        delta = desired - s.get('regen', 0)
        if delta:
            sim.buff(u, 'mana_regen', delta)
            s['regen'] = desired


def tick(sim,u):
    if u.kernel_state.get('summon'):return
    for cid,p,ctx in selections(sim,u.team):
        kind=CATALOG[cid]['rule']['kind'];s=state(u,cid)
        if kind=='fighter_flight'and any(r in u.definition['role_source']for r in ('Fighter','Assassin')):
            mult=2 if u.hp<u.stat('max_hp')*.5 else 1;desired=u.base_as*p['as']*mult
            if abs(desired-s.get('as',0))>1e-9:sim.buff(u,'as',desired-s.get('as',0))
            s['as']=desired
            # Keep additive ownership of the augment's speed instead of multiplying every tick.
            old=s.get('move',0);base=u.items_state.get('move_speed_multiplier',1)-old
            s['move']=p['move_bonus']*mult;u.items_state['move_speed_multiplier']=base+s['move']
        elif kind=='plot'and not s.get('triggered')and u.hp<u.stat('max_hp')*p['threshold']:
            s['triggered']=True;boost(sim,u,armor=p['after']-p['initial'],mr=p['after']-p['initial'])
        elif kind=='pit':
            in_pit=u.pos[0]in (2,3,4,5)
            s['elapsed']=s.get('elapsed',0)+(sim.dt if in_pit else 0)
            n=math.floor((s['elapsed']+1e-8)/p['period'])
            difference=n-s.get('ticks',0)
            if difference:boost(sim,u,ad_pct=difference*p['gain'],ap=100*difference*p['gain']);s['ticks']=n


def after_heal(sim,u,excess):
    if excess<=0:return
    for cid,p,ctx in selections(sim,u.team,'celestial'):
        s=state(u,cid);shields=s.setdefault('shields',[])
        shields[:]=[x for x in shields if any(x is y for y in u.shields)and x[0]>sim.t and x[1]>0]
        value=min(excess,max(0,p['cap']-sum(x[1]for x in shields)))
        if value:
            before={id(x)for x in u.shields};sim.shield(u,value,45)
            shields.extend(x for x in u.shields if id(x)not in before)
            # Healing amplification must not push the augment's shield beyond its sourced cap.
            total=sum(x[1]for x in shields)
            if total>p['cap']:shields[-1][1]-=total-p['cap']


def on_attack(sim,u,target):
    if u.cid=='DA_Kaisa19':
        for cid,p,ctx in selections(sim,u.team,'slay'):
            pair=sim.augment_runtime[u.team][cid]
            if pair.get(u.cid)==u.uid:
                for ally in units(sim,u.team):
                    if ally.uid in pair.values():boost(sim,ally,crit=p['crit'])
    if not target.alive:return
    for cid,p,ctx in selections(sim,target.team,'electro'):
        s=state(target,cid);s['attacks']=s.get('attacks',0)+1
        if s['attacks']%p['attacks']==0 and sim.t>=s.get('ready_at',0):
            s['ready_at']=sim.t+p['cooldown'];amount=p['damage_by_stage'][min(len(p['damage_by_stage'])-1,max(0,sim.stage-1))]
            for v in list(sim.enemies(target)):
                if distance(target.pos,v.pos)<=1:sim.damage(target,v,amount,'magic',proc=False,label='augment')


def on_cast(sim,u,spent):
    if not member(u,'DA_IonicSpark19'):return
    for cid,p,ctx in selections(sim,u.team,'hearts'):
        s=sim.augment_runtime[u.team][cid];s['mana']=s.get('mana',0)+spent
        while s['mana']>=p['mana']:
            s['mana']-=p['mana']
            for ally in units(sim,u.team):
                if member(ally,'DA_IonicSpark19'):sim.shield(ally,ally.stat('max_hp')*p['hp_pct'],p['duration'])


def after_damage(sim,u,target,amount,label):
    if label=='augment':return
    if u.cid=='DA_Evelynn19' and u.stat('crit')>=1 and target.alive and target.hp>0:
        for cid,p,ctx in selections(sim,u.team,'slay'):
            if sim.augment_runtime[u.team][cid].get(u.cid)==u.uid and target.hp<target.stat('max_hp')*p['execute']:
                sim.execute(u,target,label='slay')
    if u.kernel_state.get('augment_true_damage_bonus')and target.alive:
        sim.damage(u,target,amount*u.kernel_state['augment_true_damage_bonus'],'true',proc=False,label='augment')
    if family_items(u,'hextechgunblade'):
        from env.combat.items import CATALOG as ITEMS
        for cid,p,ctx in selections(sim,u.team,'gunblade'):
            allies=sorted(units(sim,u.team),key=lambda v:(v.hp/max(1,v.stat('max_hp')),v.uid))
            if len(allies)>1:sim.heal(allies[1],amount*sum(ITEMS[i]['effects']['DamageToHealRatio']for i in family_items(u,'hextechgunblade'))*p['effectiveness'],u)


def incoming(sim,target,source,amount,label):
    if label=='augment_redirect' or target.kernel_state.get('summon'):return amount
    for dummy in sim.living(target.team):
        if dummy.kernel_state.get('augment_dummy')=='sacrifice':
            sim.damage(source,dummy,amount,'true',proc=False,label='augment_redirect');return 0.
    return amount


def apply_deathbringer(sim,team,cid,p,takedowns):
    runtime=sim.augment_runtime[team][cid];desired=math.floor(takedowns/p['every']);delta=desired-runtime.get('applied',0)
    if delta:
        idol=next((u for u in sim.living(team)if 'Idol'in u.definition['name']),None)
        if idol:boost(sim,idol,max_hp=delta*p['hp'],ad_pct=delta*p['ad'],ap=100*delta*p['ad']);runtime['applied']=desired
    runtime['takedowns']=takedowns


def on_death(sim,victim,killer,credited):
    if victim.cid == 'DA_Tibbers19':
        for ally in sim.living(victim.team):
            if ally.mount is victim:
                dismount(sim, ally)
    if victim.kernel_state.get('augment_statue'):
        for v in sim.enemies(victim):
            if distance(victim.pos,v.pos)<=1:sim.cc(v,'captivated',4,source=victim);sim.cc(v,'stun',4,source=victim)
    for cid,p,ctx in selections(sim,1-victim.team,'orbs'):
        all_allies = [u for u in units(sim, 1 - victim.team) if u.hp > 0]
        nearby=[u for u in all_allies if distance(u.pos,victim.pos)<=p['radius']]
        chosen=min(nearby,key=lambda u:(u.hp/max(1,u.stat('max_hp')),distance(u.pos,victim.pos),u.uid))if nearby else min(all_allies,key=lambda u:(distance(u.pos,victim.pos),u.uid),default=None)
        if chosen:sim.heal(chosen,p['heal'])
    for u in credited:
        for cid,p,ctx in selections(sim,u.team):
            kind=CATALOG[cid]['rule']['kind']
            if kind=='challenger':challenger(sim,u,cid,p,dash=True)
            elif kind in ('deadlier_blade', 'deadlier_cap'):
                family, stat = ('deathblade', 'ad_pct') if kind == 'deadlier_blade' else ('rabadonsdeathcap', 'ap')
                count = len(family_items(u, family))
                if count:
                    with sim.rule(f'augments.{cid}.takedown'):
                        boost(sim, u, **{stat: p['gain'] * count})
                        sim.emit('augment_takedown', u, victim, augment=cid)
        if u is killer:hero_kill(sim,u,victim)
    team = 1 - victim.team
    for cid, p, _ in selections(sim, team, 'deathbringer'):
        # One team credit per defeated enemy, including assists and Idol kills.
        rock_assist = any(member(u, 'DA_DemonVision19') for u in credited)
        if rock_assist or (killer and killer.team == team and
                           (member(killer, 'DA_DemonVision19') or 'Idol' in killer.definition['name'])):
            total = sim.augment_runtime[team][cid].get('takedowns', 0) + 1
            apply_deathbringer(sim, team, cid, p, total)
    if not victim.kernel_state.get('summon'):
        for cid,p,ctx in selections(sim,victim.team,'statues'):
            runtime=sim.augment_runtime[victim.team][cid]
            if runtime.get('count',0)<p['count']:
                runtime['count']=runtime.get('count',0)+1
                # summon() prefers the victim's hex, then the closest free one if a
                # takedown dash already claimed it. Only initial dummies pin positions.
                dummy=make_dummy(sim,victim,cid,victim.stat('max_hp')*context_number(ctx,'statue_health_fraction'))
                dummy.kernel_state['augment_statue']=True


def make_dummy(sim,owner,cid,hp,position=None,*,team=None):
    if hp<=0:raise ValueError('Augment dummy health must be positive')
    if position is not None:
        if len(position)!=2 or any(type(x)is not int for x in position)or not 0<=position[0]<8 or not 0<=position[1]<7:raise ValueError('Dummy position must be a global hex')
        if any(v.alive and v.pos==tuple(position)for v in sim.units):raise ValueError('Augment dummy position is occupied')
    before=len(sim.units)
    if owner is None:
        # Augment dummies still belong to the team after the last sale.
        # Default to the front center when no hex was specified.
        origin = tuple(position) if position is not None else (3 + team, 3)
        sim.summon(None,'Training Dummy',hp=hp,ad=0,team=team,position=origin,identity=cid)
    else:
        sim.summon(owner,'Training Dummy',hp=hp,ad=0)
    if len(sim.units)==before:raise ValueError('No free hex for augment dummy')
    u=sim.units[-1];u.definition=deepcopy(u.definition);u.definition.update(name='Training Dummy',role_source='Magic Tank',traits=[])
    u.cid='AUGMENT_TrainingDummy';u.uid=f'augment:{u.team}:{cid}:{before}';u.stats.update({'armor':30,'mr':30,'durability':0,'as':.1,'range':1,'amp':0,'crit':0,'vamp':0})
    u.base_as=.1;u.next_action=1000;u.action_kind=None;u.attack_ready_at=1000;u.attack_generation=0
    u.status.update(root=1000,disarm=1000)
    if position is not None:
        u.pos=tuple(position)
    u.module=SimpleNamespace(PLAN={'passive_only':True,'cast_seconds':0},on_kill=lambda *args:None)
    u.initial_state={};u.initial_items=[]
    u.kernel_state['augment_dummy']=True;sim.events[-1]['target']=u.uid
    return u


def spawn_dummy(sim,team,cid,p,ctx):
    owner=next(iter(units(sim,team)),None)
    hp=p.get('hp_by_stage',[None])[min(sim.stage-1,len(p.get('hp_by_stage',[None]))-1)]
    hp=context_number(ctx,'dummy_health',hp)
    u=make_dummy(sim,owner,cid,hp,ctx.get('position'),team=team);u.kernel_state['augment_dummy']=p['mode']
    if p['mode']=='sacrifice':boost(sim,u,durability=p['durability'])
    elif p['mode']=='tower':
        def zap():
            if u.alive:
                for v in sim.nearest(u)[:p['targets']]:sim.damage(u,v,v.stat('max_hp')*p['damage'],'true',proc=False,label='augment')
        every(sim,team,cid,p['period'],zap)
    elif p['mode']=='pinata':
        for _ in range(3):grant_item(sim,u,'DA_Component_GiantsBelt')
    elif p['mode']=='armor_stand':
        u.kernel_state['augment_glove_pool']=recommended(SimpleNamespace(definition={'role_source':'Tank'}))
        grant_item(sim,u,'DA_ThiefsGloves')


from env.combat.heroes import prepare_hero, hero_override, hero_kill, cast_plan, basic_attack, dismount


def damaged(sim,u):
    for cid,p,ctx in selections(sim,u.team,'plot'):
        s=state(u,cid)
        if u.alive and not s.get('triggered') and u.hp<u.stat('max_hp')*p['threshold']:
            s['triggered']=True;boost(sim,u,armor=p['after']-p['initial'],mr=p['after']-p['initial'])


def on_execute(sim,source,victim,label):
    if 'traits.DA_Pentakill19'not in (sim._rule_id or '')and label!='pentakill_execute':return
    for cid,p,ctx in selections(sim,source.team,'gathering'):
        for ally in units(sim,source.team):
            if member(ally,'DA_Pentakill19'):boost(sim,ally,max_hp=p['hp'])
