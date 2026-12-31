"""Upgrade one item between fights without converting its neighbors or carrying over rolls."""
import unittest

from env.combat import items
from env.game.engine import Match
from env.game.state import CHAMPIONS
from env.tests.test_artifact_edges import IDS
from env.tests.test_lineup_settlement import MATCHUPS, field
from env.tests.test_team_gear import FAMILIES, RADIANT


# Two other slots hold an artifact and a second, independently upgradeable item.
PAIRINGS = {
    'AdaptiveHelm': 'ForbiddenIdol', 'BrambleVest': 'AegisOfDawn',
    'Crownguard': 'HorizonFocus', 'DragonsClaw': 'AegisOfDusk',
    'Evenshroud': 'TheIndomitable', 'GargoyleStoneplate': 'LightshieldCrest',
    'IonicSpark': 'VoidGauntlet', 'ProtectorsVow': 'MogulsMail',
    'SpiritVisage': 'DeathsDefiance', 'SteadfastHeart': 'TitanicHydra',
    'SunfireCape': 'Hullcrusher', 'WarmogsArmor': 'TalismanOfAscension',
    'Deathblade': 'RapidFireCannon', 'GiantSlayer': 'GoldCollector',
    'GuinsoosRageblade': 'GamblersBlade', 'InfinityEdge': 'SnipersFocus',
    'KrakensFury': 'Fishbones', 'LastWhisper': 'NavoriFlickerblade',
    'RedBuff': 'CappaJuice', 'StrikersFlail': 'StatikkShiv',
    'ArchangelsStaff': 'ZhonyasParadox', 'BlueBuff': 'LichBane',
    'HextechGunblade': 'BlightingJewel', 'JeweledGauntlet': 'LudensTempest',
    'Morellonomicon': 'EternalPact', 'NashorsTooth': 'WitsEnd',
    'RabadonsDeathcap': 'SeekersArmguard', 'SpearOfShojin': 'Manazane',
    'VoidStaff': 'Dawncore', 'Bloodthirster': 'SilvermereDawn',
    'EdgeOfNight': 'Mittens', 'HandOfJustice': 'HellfireHatchet',
    'Quicksilver': 'InfinityForce', 'SteraksGage': 'DeathsDefiance',
    'TitansResolve': 'TitanicHydra', 'ThiefsGloves': None,
}
# Level, lineup index, holder slot, ordinary item that must stay equipped.
BUILDS = {
    'tank': (7, 0, 3, 'WarmogsArmor'),       # Ekko
    'fighter': (7, 0, 9, 'Bloodthirster'),   # Yasuo
    'caster': (6, 1, 21, 'JeweledGauntlet'), # Ziggs
    'carry': (7, 1, 21, 'LastWhisper'),      # Draven
}


class MasterworkFights(unittest.TestCase):
    def test_upgrade_coverage(self):
        self.assertCountEqual(PAIRINGS, FAMILIES)
        self.assertEqual(set(PAIRINGS.values()) - {None}, set(IDS))

    def upgrade(self, name):
        game = Match(901, domain_randomization=False)
        game.stage = 3
        player, rival = game.players[:2]
        role, stat, normal, radiant = FAMILIES[name]
        size, index, slot, second = BUILDS[role]
        front, back, tank, carry, synergy = MATCHUPS[size][index]
        allies = (front, back, '' if slot == 3 else tank, '' if slot == 21 else carry, synergy)
        field(game, player, size, allies, False)
        field(game, rival, size, MATCHUPS[size][1-index], True)
        holder = player.slots[slot]
        if name == second:
            second = {'tank': 'BrambleVest', 'fighter': 'TitansResolve',
                      'caster': 'BlueBuff', 'carry': 'Deathblade'}[role]
        artifact = PAIRINGS[name]
        others = ['DA_' + second, IDS[artifact]] if artifact else []
        old = 'DA_' + name
        new = RADIANT[old]

        def equip(cid):
            game.add_item(player, cid)
            game.apply(0, dict(type='equip', item=player.items.index(cid), slot=slot))

        for item in [*others, old]:
            equip(item)
        for side, cid, expected in [(0, old, normal), (1, new, radiant)]:
            if side:
                game.grant_consumable(player, 'masterwork', 1)
                game.apply(0, dict(type='consumable', consumable='masterwork', slot=slot))
                choices = player.choices[0]
                self.assertEqual(choices['options'], [RADIANT[x] for x in others[:1]] + [new])
                game.apply(0, dict(type='choose_item', index=len(choices['options']) - 1))
                self.assertEqual(player.consumables['masterwork'], 0)
                self.assertEqual(holder.items, others)
                equip(new)
            replay = game.fight(rival, player) if side else game.fight(player, rival)
            self.assertEqual(holder.items, [*others, cid])
            self.assertEqual(holder.rounds_fought, side + 1)
            uid = f'{side}:{[s for s, _ in player.board].index(slot)}'
            actor = next(u for u in replay['snapshots'][-1]['units'] if u['id'] == uid)
            self.assertGreater(actor['damage_dealt'], 0)
            if not artifact:
                rolls = set(actor['items']) - {cid}
                self.assertEqual(len(rolls), 2)
                self.assertLessEqual(rolls, set(items.RADIANT if side else items.COMPLETED))
                continue
            self.assertEqual(actor['items'], [*others, cid])
            grants = [e['value'] for e in replay['events'] if e['source'] == uid
                      and e['rule_id'] == f'items.{cid}.base_stats' and e.get('stat') == stat]
            self.assertEqual(len(grants), 1)
            if stat == 'ad':
                expected *= CHAMPIONS[holder.champion]['base_stats']['attack_damage'] * 1.5**(holder.star - 1)
            self.assertAlmostEqual(grants[0], expected)
        self.assertTrue(game.pool.audit(game))


for family in PAIRINGS:
    setattr(MasterworkFights, 'test_' + family, lambda self, name=family: self.upgrade(name))
