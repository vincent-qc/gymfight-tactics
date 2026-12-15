"""Item data and ordered canonical-ID dispatch. Family rules live in combat/item/."""
import json
from pathlib import Path
from env.lib.paths import ROOT
CATALOG = json.loads((ROOT.parent / 'data/rules/items.data.json').read_text())
STATS = json.loads((ROOT.parent / 'data/rules/item_stats_live_crosscheck.data.json').read_text())['entities']

def effect(u, name, default):
    for i in u.items:
        d = CATALOG[i].get('effects', {})
        if name in d:
            return d[name]
    return default

def resolve(values):
    if not isinstance(values, list) or len(values) > 3:
        raise ValueError('items must be a list of at most three entries')
    result = []
    for x in values:
        if x in CATALOG:
            cid = x
        else:
            matches = [k for k, v in CATALOG.items() if v['name'].casefold() == str(x).casefold()]
            if len(matches) != 1:
                raise ValueError(f'Unknown or ambiguous item: {x}')
            cid = matches[0]
        category = CATALOG[cid].get('rich_category', CATALOG[cid].get('category_source'))
        if category == 'consumable' or cid in CONSUMABLE_IDS:
            raise ValueError(f'{cid} is a consumable. Apply its effect to input state before combat.')
        result.append(cid)
    return result

def base_stats(cid):
    source = STATS.get(cid, {}).get('stats', {})
    mapping = {'health': 'max_hp', 'armor': 'armor', 'magic_resist': 'mr', 'attack_damage_pct': 'ad_pct', 'attack_speed_pct': 'as_pct', 'ability_power': 'ap', 'crit_chance': 'crit', 'crit_damage': 'crit_mult', 'mana': 'mana', 'mana_regen': 'mana_regen', 'damage_amp': 'amp', 'durability': 'durability', 'omnivamp': 'vamp', 'attack_range': 'range'}
    if source:
        return {mapping[k]: v for k, v in source.items() if k in mapping}
    d = CATALOG[cid].get('effects', {})
    out = {}
    for target, keys in {'max_hp': ['Health', 'BaseHealth', 'Base_Health'], 'armor': ['Armor', 'BaseArmor'], 'mr': ['MagicResist', 'MagicResistBase', 'BaseMR'], 'ad_pct': ['AD', 'AttackDamage', 'BaseAD'], 'as_pct': ['BaseAS', 'AttackSpeed'], 'ap': ['AP', 'AbilityPower', 'BaseAP'], 'crit': ['CritChance', 'CriticalStrikeChance'], 'mana': ['Mana', 'InitialMana'], 'mana_regen': ['ManaRegen'], 'vamp': ['Omnivamp', 'BaseOmnivamp'], 'amp': ['DamageAmp'], 'durability': ['Durability']}.items():
        for k in keys:
            if k in d:
                n = d[k]
                if isinstance(n, (int, float)):
                    if target == 'as_pct' and n >= 1:
                        n -= 1
                    if target == 'ap' and abs(n) < 2:
                        n *= 100
                    out[target] = n
                break
    return out

GENERATED_POOLS = {'radiant': ['DA_AdaptiveHelm_Radiant',
             'DA_ArchangelsStaffRadiant',
             'DA_BloodthirsterRadiant',
             'DA_BlueBuffRadiant',
             'DA_BrambleVestRadiant',
             'DA_CrownguardRadiant',
             'DA_DeathbladeRadiant',
             'DA_DragonsClawRadiant',
             'DA_EdgeOfNightRadiant',
             'DA_EvenshroudRadiant',
             'DA_GargoyleStoneplate_Radiant',
             'DA_GiantSlayer_Radiant',
             'DA_GuinsoosRagebladeRadiant',
             'DA_HandOfJusticeRadiant',
             'DA_HextechGunbladeRadiant',
             'DA_InfinityEdgeRadiant',
             'DA_IonicSparkRadiant',
             'DA_JeweledGauntletRadiant',
             'DA_KrakensFury_Radiant',
             'DA_LastWhisperRadiant',
             'DA_MorellonomiconRadiant',
             'DA_NashorsToothRadiant',
             'DA_ProtectorsVowRadiant',
             'DA_QuicksilverRadiant',
             'DA_RabadonsDeathcap_Radiant',
             'DA_RedBuffRadiant',
             'DA_SpearOfShojinRadiant',
             'DA_SpiritVisage_Radiant',
             'DA_SteadfastHeartRadiant',
             'DA_SteraksGageRadiant',
             'DA_StrikersFlailRadiant',
             'DA_SunfireCape_Radiant',
             'DA_TitansResolve_Radiant',
             'DA_VoidStaffRadiant',
             'DA_WarmogsArmorRadiant'],
 'completed': ['DA_AdaptiveHelm',
               'DA_ArchangelsStaff',
               'DA_Bloodthirster',
               'DA_BlueBuff',
               'DA_BrambleVest',
               'DA_Crownguard',
               'DA_Deathblade',
               'DA_DragonsClaw',
               'DA_EdgeOfNight',
               'DA_Evenshroud',
               'DA_GargoyleStoneplate',
               'DA_GiantSlayer',
               'DA_GuinsoosRageblade',
               'DA_HandOfJustice',
               'DA_HextechGunblade',
               'DA_InfinityEdge',
               'DA_IonicSpark',
               'DA_JeweledGauntlet',
               'DA_KrakensFury',
               'DA_LastWhisper',
               'DA_Morellonomicon',
               'DA_NashorsTooth',
               'DA_ProtectorsVow',
               'DA_Quicksilver',
               'DA_RabadonsDeathcap',
               'DA_RedBuff',
               'DA_SpearOfShojin',
               'DA_SpiritVisage',
               'DA_SteadfastHeart',
               'DA_SteraksGage',
               'DA_StrikersFlail',
               'DA_SunfireCape',
               'DA_TacticiansCape',
               'DA_TacticiansCrown',
               'DA_TacticiansShield',
               'DA_TitansResolve',
               'DA_VoidStaff',
               'DA_WarmogsArmor']}

from importlib import import_module
from env.combat.item import REGISTRY, FEATURES, HOLDER_KILL_HOOKS, CONSUMABLE_IDS
MODULES={cid:import_module(f'{__package__}.item.{family}') for cid,family in REGISTRY.items()}

def has(u,*features):
    identities=set().union(*(set(FEATURES[f]) for f in features))
    return any(cid in identities for cid in u.items)

def dispatch(phase,sim,u,*args):
    for cid in list(u.items):
        fn=getattr(MODULES[cid],phase,None)
        if fn is not None:
            with sim.rule(f'items.{cid}.{phase}'),sim.actor(u):
                fn(sim,u,cid,*args)

def start(sim,u):
    original_hp=u.stat('max_hp')
    # Preserve original order: stats + primary hook for each permanent item,
    # then secondary hooks (including generated children), then HP reset.
    for cid in list(u.items):
        with sim.rule(f'items.{cid}.base_stats'):
            for stat,n in base_stats(cid).items():
                if stat=='mana':u.mana+=n
                elif stat=='ad_pct':sim.buff(u,'ad',u.base_ad*n)
                elif stat=='as_pct':sim.buff(u,'as',u.base_as*n)
                else:sim.buff(u,stat,n)
        fn=getattr(MODULES[cid],'start_primary',None)
        if fn is not None:
            with sim.rule(f'items.{cid}.start_primary'),sim.actor(u):fn(sim,u,cid,original_hp)
    u.hp=u.stat('max_hp');u.mana=min(u.stat('max_mana'),u.mana)
    dispatch('start_secondary',sim,u,original_hp)
    u.hp=u.stat('max_hp')

def on_attack(sim,u,target):
    dispatch('on_attack_primary',sim,u,target)
    dispatch('on_attack_secondary',sim,u,target)

def on_damage(sim,u,target,amount,label):dispatch('on_damage_primary',sim,u,target,amount,label)
def on_damaged(sim,u,source,amount):
    dispatch('on_damaged_primary',sim,u,source,amount)
    dispatch('on_damaged_secondary',sim,u,source,amount)
def on_cast(sim,u):
    dispatch('on_cast_primary',sim,u)
    dispatch('on_cast_secondary',sim,u)
def tick(sim,u,dt):
    dispatch('tick_continuous',sim,u,dt)
    sec=int(sim.t)
    if u.items_state.get('item_second',-1)==sec:return
    u.items_state['item_second']=sec
    dispatch('tick_primary',sim,u)
    dispatch('tick_secondary',sim,u)
def on_death(sim,u):
    for cid in list(u.items):
        fn=getattr(MODULES[cid],'on_death',None)
        if fn is not None:
            with sim.rule(f'items.{cid}.on_death'):
                if fn(sim,u,cid):return True
    return False
def on_kill(sim,u,target):
    # Holder hooks run once per explicit ID group, before per-copy hooks.
    for identities,family in HOLDER_KILL_HOOKS:
        cid=next((cid for cid in u.items if cid in identities),None)
        if cid is not None:
            with sim.rule(f'items.{cid}.on_kill_holder'):
                import_module(f'{__package__}.item.{family}').on_kill_holder(sim,u,target)
    dispatch('on_kill_secondary',sim,u,target)


def modify_outgoing_damage(sim,u,target,value,kind,label):
    for cid in list(u.items):
        fn=getattr(MODULES[cid],'modify_outgoing_damage',None)
        if fn:
            with sim.rule(f'items.{cid}.modify_outgoing_damage'),sim.actor(u):value=fn(sim,u,cid,target,value,kind,label)
    return max(0,value)


def modify_incoming_damage(sim,u,source,value,kind,label):
    for cid in list(u.items):
        fn=getattr(MODULES[cid],'modify_incoming_damage',None)
        if fn:
            with sim.rule(f'items.{cid}.modify_incoming_damage'),sim.actor(u):value=fn(sim,u,cid,source,value,kind,label)
    return max(0,value)


def modify_shield(sim,u,value,duration):
    for cid in list(u.items):
        fn=getattr(MODULES[cid],'modify_shield',None)
        if fn:
            with sim.rule(f'items.{cid}.modify_shield'),sim.actor(u):value=fn(sim,u,cid,value,duration)
    return max(0,value)


def filter_status(sim,u,key):
    for cid in list(u.items):
        fn=getattr(MODULES[cid],'filter_status',None)
        if fn:
            with sim.rule(f'items.{cid}.filter_status'),sim.actor(u):
                if not fn(sim,u,cid,key):return False
    return True


def on_critical(sim,u,target):dispatch('on_critical',sim,u,target)
def on_enemy_cast(sim,u,enemy,mana_spent):dispatch('on_enemy_cast',sim,u,enemy,mana_spent)
def on_ally_cast(sim,u,ally,mana_spent):dispatch('on_ally_cast',sim,u,ally,mana_spent)
def on_ally_death(sim,u,ally):dispatch('on_ally_death',sim,u,ally)
def on_stun(sim,u,target):dispatch('on_stun',sim,u,target)
