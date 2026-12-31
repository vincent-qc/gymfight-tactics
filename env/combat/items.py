"""Item data and ordered canonical-ID dispatch. Family rules live in combat/item/."""
import json
import math
from collections import Counter
from pathlib import Path
from env.lib.paths import ROOT
CATALOG = json.loads((ROOT.parent / 'data/rules/items.data.json').read_text())
STATS = json.loads((ROOT.parent / 'data/rules/item_stats_live_crosscheck.data.json').read_text())['entities']


def _apply_patch_19_2():
    """Apply Riot's 19.2 item changes in memory, keeping the 19.1 exports intact.

    https://teamfighttactics.leagueoflegends.com/en-us/news/game-updates/teamfight-tactics-patch-19-2/
    https://static.communitydragon.org/tft/19.2/cdragon/tft/en_us.json
    """
    def patch(cid, effects, stats=None, replacement=None):
        row = CATALOG[cid]
        row.setdefault('effects', {}).update(effects)
        if stats:
            STATS[cid]['stats'].update(stats)
        if replacement:
            row['description'] = row['description'].replace(*replacement)

    patch('DA_AdaptiveHelm', {'ArmorForTanksAndFighters': 35, 'MRForTanksandFighters': 35},
          replacement=('>30<', '>35<'))
    patch('DA_AdaptiveHelm_Radiant', {'ArmorForTanksAndFighters': 85, 'MRForTanksAndFighters': 85},
          replacement=('>80<', '>85<'))
    # 19.2 stat lines omitted from the older local cross-check.
    patch('DA_SteadfastHeartRadiant', {}, {'health': 500})
    for cid in ('DA_ZekesHerald', 'DA_ChaliceOfPower', 'DA_ZZRotPortal'):
        patch(cid, {'Health': 150})
    patch('DA_Heavenscale19_DangerousItem',
          {'BaseAD': .2, 'BaseAP': .2, 'BaseOmnivamp': .15, 'ManaRegen': 3})
    # Only emblems with a unique flag in the Set 19.2 item export.
    for trait in ('KDA', 'Heartsteel', 'Arcanist', 'Bodyguard', 'IllBeats',
                  'IonicSpark', 'DemonVision', 'Oceansong', 'Pentakill',
                  'Swiftstriker', 'Renegade', 'Virtuosos', 'Mosher', 'Hitmaker',
                  'Frontman', 'Prodigy'):
        CATALOG[f'DA_{trait}19_Emblem']['unique'] = True
    CATALOG['TFT_Emblem_CHANGEME']['unique'] = True
    patch('DA_DragonsClaw', {'MaxHealthMultiplier': 1.09, 'MaxHealthMultiplierMinusOne': .09},
          replacement=('>6%<', '>9%<'))
    patch('DA_NashorsTooth', {'AttackSpeedBase': 1.15, 'AS': 15}, {'attack_speed_pct': .15})
    patch('DA_SteadfastHeart', {'Base_Health': 300}, {'health': 300})
    patch('DA_Artifact_BlightingJewel', {'MagicResistShred': 2}, replacement=('>3<', '>2<'))
    patch('DA_Artifact_ForbiddenIdol', {'ShieldConversionPercent': .5}, replacement=('>40%<', '>50%<'))
    patch('DA_Artifact_LichBane', {'ProcDamage': 175}, replacement=('?', '175/275/375/475/575'))
    # CDragon stores a multiplier. Unit.amp stores the additive bonus.
    patch('DA_Artifact_RapidFireCannon', {'DamageAmp': 1.08, 'BonusDamage': 1.08}, {'damage_amp': .08})
    patch('DA_Artifact_SeekersArmguard', {'Armor': 15, 'MagicResist': 15, 'Omnivamp': .25},
          {'armor': 15, 'magic_resist': 15, 'omnivamp': .25})
    indomitable = CATALOG['DA_Artifact_TheIndomitable']
    indomitable['description'] += '<br><br><rules>Unique - only 1 per champion</rules>'
    # The original catalog records these restrictions only in tooltip text.
    for row in CATALOG.values():
        if 'Unique - only 1 per champion' in row.get('description', ''):
            row['unique'] = True
    patch('DA_Artifact_TheIndomitable', {'Armor': 20}, {'armor': 20})
    # The support item is absent from the original base-stat table.
    patch('DA_RanduinsOmen', {'AllyResists': 40, 'AllyHexes': 1, 'Health': 150},
          replacement=('>33<', '>40<'))
    # CDragon and the live recipe use this placeholder ID for the Prodigy Emblem.
    patch('TFT_Emblem_CHANGEME', CATALOG['DA_Prodigy19_Emblem']['effects'])
    CATALOG['DA_CrownguardRadiant']['name'] = 'Radiant Crownguard'


_apply_patch_19_2()

def effect(u, name, default):
    for i in u.items:
        d = CATALOG[i].get('effects', {})
        if name in d:
            return d[name]
    return default

_PRODIGY_IDS = {'DA_Prodigy19_Emblem', 'TFT_Emblem_CHANGEME'}


GU_FENG_SCROLLS = {'DA_Heavenscale19_HeavenlyPrayer', 'DA_Heavenscale19_DangerousItem'}


def unique_conflict(cid, equipped):
    if cid in _PRODIGY_IDS:
        return not _PRODIGY_IDS.isdisjoint(equipped)
    return bool(CATALOG[cid].get('unique') and cid in equipped)


def resolve(values):
    if not isinstance(values, list) or len(values) > 3:
        raise ValueError('items must be a list of at most three entries')
    result = []
    for x in values:
        if x in CATALOG:
            cid = x
        elif str(x).casefold() == 'prismatic crownguard':
            cid = 'DA_CrownguardRadiant'
        elif str(x).casefold() == 'prodigy emblem':
            cid = 'DA_Prodigy19_Emblem'
        else:
            matches = [k for k, v in CATALOG.items() if v['name'].casefold() == str(x).casefold()]
            if len(matches) != 1:
                raise ValueError(f'Unknown or ambiguous item: {x}')
            cid = matches[0]
        category = CATALOG[cid].get('rich_category', CATALOG[cid].get('category_source'))
        if category == 'consumable' or cid in CONSUMABLE_IDS:
            raise ValueError(f'{cid} is a consumable. Apply its effect to input state before combat.')
        if unique_conflict(cid, result):
            raise ValueError(f'{cid} can only be equipped once per champion')
        result.append(cid)
    gloves = sum(cid in ('DA_ThiefsGloves', 'DA_ThiefsGlovesRadiant') for cid in result)
    if gloves > 1 or (gloves and len(result) == 2):
        raise ValueError("Thief's Gloves require all slots. Supply the gloves alone or both observed rolls.")
    return result

def base_stats(cid):
    source = STATS.get(cid, {}).get('stats', {})
    mapping = {'health': 'max_hp', 'armor': 'armor', 'magic_resist': 'mr', 'attack_damage_pct': 'ad_pct', 'attack_speed_pct': 'as_pct', 'ability_power': 'ap', 'crit_chance': 'crit', 'crit_damage': 'crit_mult', 'mana': 'mana', 'mana_regen': 'mana_regen', 'damage_amp': 'amp', 'durability': 'durability', 'omnivamp': 'vamp', 'attack_range': 'range'}
    if source:
        return {mapping[k]: v for k, v in source.items() if k in mapping}
    d = CATALOG[cid].get('effects', {})
    out = {}
    for target, keys in {'max_hp': ['Health', 'BaseHealth', 'Base_Health'], 'armor': ['Armor', 'BaseArmor'], 'mr': ['MagicResist', 'MagicResistBase', 'BaseMR'], 'ad_pct': ['AD', 'AttackDamage', 'BaseAD'], 'as_pct': ['BaseAS', 'AttackSpeed', 'EmblemAS'], 'ap': ['AP', 'AbilityPower', 'BaseAP'], 'crit': ['CritChance', 'CriticalStrikeChance'], 'mana': ['Mana', 'InitialMana'], 'mana_regen': ['ManaRegen'], 'vamp': ['Omnivamp', 'BaseOmnivamp'], 'amp': ['DamageAmp'], 'durability': ['Durability']}.items():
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

class _Copy(str):
    """Canonical ID for catalog lookups, distinct state for extra copies."""
    def __new__(cls, cid, ordinal):
        instance = super().__new__(cls, cid)
        instance.state_key = f'{cid}#{ordinal}'
        return instance


def copies(u):
    inventory = tuple(u.items)
    for i, cid in enumerate(inventory):
        if cid in inventory[:i]:
            yield _Copy(cid, inventory[:i].count(cid) + 1)
        else:
            yield cid


def dispatch(phase,sim,u,*args):
    for cid in copies(u):
        fn=getattr(MODULES[cid],phase,None)
        if fn is not None:
            with sim.rule(f'items.{cid}.{phase}'),sim.actor(u):
                fn(sim,u,cid,*args)

def apply_stats(sim, u, cid, sign=1):
    with sim.rule(f'items.{cid}.base_stats'):
        for stat, value in base_stats(cid).items():
            n = sign * value
            if stat == 'mana':
                u.mana += n
            elif stat == 'ad_pct':
                sim.buff(u, 'ad', u.base_ad * n)
            elif stat == 'as_pct':
                sim.buff(u, 'as', u.base_as * n)
            else:
                sim.buff(u, stat, n)


def primary(sim, u, cid, original_hp):
    fn = getattr(MODULES[cid], 'start_primary', None)
    if fn is not None:
        with sim.rule(f'items.{cid}.start_primary'), sim.actor(u):
            fn(sim, u, cid, original_hp)


# Timed grants use normal item stats and ongoing effects. A passive explicitly
# tied to combat start cannot fire retroactively. Quicksilver needs a separate
# remaining-duration rule, so exclude it pending verification.
_START_ONLY = {'DA_BlueBuff', 'DA_ProtectorsVow', 'DA_Crownguard', 'DA_Evenshroud'}


def schedule(boards, events, limit):
    if events is None:
        return []
    if not isinstance(events, list):
        raise ValueError('item_events must be a list')
    if not events:
        return []
    owned = {f'{team}:{i}': resolve(spec.get('items', []))
             for team, board in enumerate(boards) for i, spec in enumerate(board)}
    result = []
    for event in events:
        if not isinstance(event, dict) or set(event) != {'unit', 't', 'before', 'after'}:
            raise ValueError('Each item event requires unit, t, before and after')
        uid, t = event['unit'], event['t']
        if (not isinstance(uid, str) or uid not in owned or type(t) not in (int, float)
                or not math.isfinite(t) or not 0 < t <= limit or (result and t < result[-1]['t'])):
            raise ValueError('Invalid item owner, time or event order')
        before, after = resolve(event['before']), resolve(event['after'])
        if Counter(before) != Counter(owned[uid]):
            raise ValueError('Item event disagrees with previous inventory')
        added = list((Counter(after) - Counter(before)).elements())
        removed = list((Counter(before) - Counter(after)).elements())
        if len(added) != 1 or len(removed) > 1:
            raise ValueError('Only one addition or component upgrade per event')
        cid = added[0]
        if (CATALOG[cid].get('category_source') != 'basic' and
                (cid not in GENERATED_POOLS['completed'] or cid.startswith('DA_Tacticians') or cid == 'DA_Quicksilver')):
            raise ValueError(f'Unsupported timed item: {cid}')
        if removed and removed[0] not in CATALOG[cid].get('components', []):
            raise ValueError('Only recipe components may be replaced')
        owned[uid] = after
        result.append(dict(unit=uid, t=t, before=before, after=after))
    return result


def equip(sim, u, event):
    if not u.alive or Counter(u.items) != Counter(event['before']):
        sim.emit('item_equip_skipped', u, requested_t=event['t'],
                 reason='dead' if not u.alive else 'inventory_changed')
        return
    old_max, hp = u.stat('max_hp'), u.hp
    before, after = Counter(u.items), Counter(event['after'])
    cid = next(iter(after - before))
    sim.emit('item_equip', u, item=cid, requested_t=event['t'],
             before=list(u.items), after=list(event['after']))
    for component in (before - after).elements():
        apply_stats(sim, u, component, -1)
    u.items = list(event['after'])
    apply_stats(sim, u, cid)
    if cid == 'DA_Crownguard':
        MODULES[cid].on_equip(sim, u, cid)
    elif cid not in _START_ONLY:
        primary(sim, u, _Copy(cid, after[cid]) if after[cid] > 1 else cid, old_max)
    if not before and not u.kernel_state.get('summon'):
        from env.combat import augments
        for bonus, params, _ in augments.selections(sim, u.team, 'makeshift'):
            with sim.rule(f'augments.{bonus}.equip'):
                augments.boost(sim, u, armor=-params['resists'], mr=-params['resists'])
        for bonus, params, _ in augments.selections(sim, u.team, 'cybernetic'):
            with sim.rule(f'augments.{bonus}.equip'):
                augments.apply_cybernetic(sim, u, params)
    # Keep missing health constant, including the net change from a recipe.
    u.hp = min(u.stat('max_hp'), max(0., hp + u.stat('max_hp') - old_max))
    u.mana = min(u.stat('max_mana'), u.mana)
    if u.hp <= 0:
        sim.die(u, None)


def start(sim,u):
    if not GU_FENG_SCROLLS.isdisjoint(u.items):
        from env.combat.traits import unit_traits
        if 'DA_Heavenscale19' not in unit_traits(u):
            raise ValueError('Only Gu Feng champions can hold Gu Feng scrolls')
    original_hp=u.stat('max_hp')
    # Preserve original order: stats + primary hook for each permanent item,
    # then secondary hooks (including generated children), then HP reset.
    for cid in copies(u):
        apply_stats(sim, u, cid)
        primary(sim, u, cid, original_hp)
    u.hp=u.stat('max_hp');u.mana=min(u.stat('max_mana'),u.mana)
    dispatch('start_secondary',sim,u,original_hp)
    u.hp=u.stat('max_hp')

def on_attack(sim,u,target):
    # Only damage-on-hit hooks consume the arrow ratios. Attack counters,
    # mana and other attack hooks still advance once per basic attack.
    try:
        dispatch('on_attack_primary',sim,u,target)
        dispatch('on_attack_secondary',sim,u,target)
    finally:
        if hasattr(u, '_item_hits'):
            del u._item_hits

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
    for cid in copies(u):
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


def critical_bonus(sim, u):
    cid = 'DA_Renegade19_Emblem'
    if cid in u.items:
        effects = CATALOG[cid]['effects']
        if sim.rng.random() < effects['EmpoweredCritDamageChance']:
            return effects['EmpoweredAdditionalCritDamage']
    return 0.


def on_critical(sim,u,target):dispatch('on_critical',sim,u,target)
def on_enemy_cast(sim,u,enemy,mana_spent):dispatch('on_enemy_cast',sim,u,enemy,mana_spent)
def on_ally_cast(sim,u,ally,mana_spent):dispatch('on_ally_cast',sim,u,ally,mana_spent)
def on_ally_death(sim,u,ally):dispatch('on_ally_death',sim,u,ally)
def on_stun(sim,u,target):dispatch('on_stun',sim,u,target)
