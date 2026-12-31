"""Play constructed ladder-style boards through the match and replay adapters."""
from collections import Counter
from copy import deepcopy
import unittest

from env.combat import traits
from env.game.engine import Match
from env.game.state import CHAMPIONS, RULES, SOURCE_TO_ID
from env.tests.test_team_traits import UNAVAILABLE


# First unit on each line carries the listed gear. The last field names a core
# synergy that the lineup must actually activate, including in ghost combats.
# A trailing * marks a three-star unit.
MATCHUPS = {
    3: (('Kobuko Elise', 'Ziggs', '', 'Component_RecurveBow', 'GlitterBomb'),
        ('Olaf Taric', 'Zoe', '', 'Component_TearOfTheGoddess', 'Juggernaut')),
    4: (('Kennen Lillia', 'Neeko Varus', 'Component_ChainVest', 'NashorsTooth', 'Encore'),
        ('Sett Kayn', 'Ezreal Lucian', 'Component_GiantsBelt', 'SpearOfShojin', 'Heartsteel')),
    5: (('Annie Elise Renekton', 'Lux Yunara', 'SunfireCape', 'BlueBuff Morellonomicon', 'IonicSpark'),
        ('Nasus Katarina', 'Samira RenataGlasc Gnar', 'GargoyleStoneplate',
         'LastWhisper InfinityEdge', 'Trickshot')),
    6: (('Jax Lillia Kennen Nasus', 'Ashe Ziggs', 'BrambleVest WarmogsArmor',
         'GuinsoosRageblade KrakensFury', 'Bodyguard'),
        ('Swain Annie Kobuko', 'Ziggs Karthus Lulu', 'IonicSpark SpiritVisage',
         'JeweledGauntlet HextechGunblade', 'Arcanist')),
    7: (('Ekko Kennen Qiyana Yasuo', 'Senna Lucian Ezreal', 'AdaptiveHelm DragonsClaw',
         'RedBuff Deathblade LastWhisper', 'TrueDamage'),
        ('Braum Illaoi Galio', 'Draven Bard Kaisa Gnar', 'SteadfastHeart SpiritVisage',
         'InfinityEdge GiantSlayer HandOfJustice', 'Illbeats')),
    8: (('Leona Gragas Lillia Evelynn', 'Ahri Kaisa Neeko Alune', 'SunfireCape ProtectorsVow WarmogsArmor',
         'BlueBuff JeweledGauntlet RabadonsDeathcap', 'Manager'),
        ('Thresh Nasus Katarina Galio', 'Jhin RenataGlasc Samira Varus', 'Evenshroud SteraksGage BrambleVest',
         'SpearOfShojin InfinityEdge StrikersFlail', 'Virtuosos')),
    9: (('Wukong Garen LeeSin Vi Jax', 'Xayah Janna Lucian Bard', 'GargoyleStoneplate SpiritVisage DragonsClaw',
         'KrakensFury RedBuff Quicksilver', 'Heavenscale'),
        ('Yorick Olaf Viego Mordekaiser Annie', 'Kayle Karthus Gnar Zeri', 'Crownguard IonicSpark SteadfastHeart',
         'GuinsoosRageblade VoidStaff HextechGunblade', 'Pentakill')),
    10: (('Shyvana Tibbers Annie Briar Gwen', 'Jinx Lux Aurora Yunara MissFortune',
          'WarmogsArmor SteadfastHeart Evenshroud', 'KrakensFury GiantSlayer EdgeOfNight', 'IonicSpark'),
         ('Zac Taric Renekton Graves Nunu', 'Taliyah Ashe Syndra Zoe TwistedFate',
          'DragonsClaw SunfireCape AdaptiveHelm', 'ArchangelsStaff SpearOfShojin JeweledGauntlet', 'OceanSong')),
}


# Constructed level-nine endgames assume the special units have been unlocked.
# Baron occupies two team slots. The opposing Sona board uses the seed's Collab roster.
ENDGAMES = {
    'rock_heartsteel': (
        ('Swain Olaf Camille Locke Pyke', 'Vayne Varus Gnar Kayle', 'Crownguard IonicSpark',
         'GuinsoosRageblade HandOfJustice LastWhisper', 'DemonVision'),
        ('KSante Sett Yone Kayn DrMundo', 'Aphelios Ezreal Alune Neeko', 'SteadfastHeart BrambleVest',
         'KrakensFury GiantSlayer InfinityEdge', 'Heartsteel')),
    'opposing_akalis': (
        ('Leona Gragas Lillia* Evelynn AkaliKDA', 'Ahri Kaisa Neeko SeraphineIndie', 'AdaptiveHelm SpiritVisage',
         'BlueBuff RabadonsDeathcap NashorsTooth', 'KDA'),
        ('Ekko Kennen Akali_TrueDamage Yasuo Qiyana', 'Senna Lucian Ezreal Yuumi', 'SunfireCape Crownguard',
         'SpearOfShojin StrikersFlail LastWhisper', 'TrueDamage')),
    'jazz_hyperpop': (
        ('Braum Illaoi Galio Smeech Sett', 'Yuumi Lucian Bard Draven', 'ProtectorsVow GargoyleStoneplate',
         'ArchangelsStaff BlueBuff HextechGunblade', 'Jazz'),
        ('Kobuko Jax Swain Kennen', 'Tristana Lulu Ziggs Teemo Lucian', 'WarmogsArmor DragonsClaw',
         'RedBuff InfinityEdge Deathblade', 'GlitterBomb')),
    'arcanists_classical': (
        ('Rell Amumu Annie Gragas', 'Mel Karthus Zoe Ziggs Lux', 'IonicSpark BrambleVest',
         'NashorsTooth JeweledGauntlet Morellonomicon', 'RnB'),
        ('Thresh Nasus Katarina Vladimir Rakan', 'Jhin RenataGlasc Samira Nidalee', 'SteadfastHeart SpiritVisage',
         'Deathblade LastWhisper HandOfJustice', 'Virtuosos')),
    'baron_collab': (
        ('Alistar BaronNashor Ekko Annie', 'Malzahar Neeko Lux Janna', 'GargoyleStoneplate SunfireCape',
         'HextechGunblade SpearOfShojin VoidStaff', 'Prodigy'),
        ('Galio Garen Lillia Leona', 'Ezreal Yunara Sona Lucian Kaisa', 'Evenshroud ProtectorsVow',
         'SpearOfShojin InfinityEdge GiantSlayer', 'Collab')),
    'reroll_renegades': (
        ('Kobuko* Elise* Annie Swain', 'Ziggs* Lulu Zoe* SeraphineIndie Tristana', 'BrambleVest SpiritVisage',
         'NashorsTooth ArchangelsStaff JeweledGauntlet', 'GlitterBomb'),
        ('Galio Illaoi Evelynn Qiyana Graves', 'Samira Draven Yuumi SeraphineIndie', 'Evenshroud WarmogsArmor',
         'LastWhisper InfinityEdge Deathblade', 'Renegade')),
}
SCENARIOS = {f'level_{level}': (level, pair) for level, pair in MATCHUPS.items()}
SCENARIOS.update({name: (9, pair) for name, pair in ENDGAMES.items()})


def field(game, player, size, lineup, flip):
    game.sell(player, 3)
    player.level = size
    front, back, tank, carry, _ = lineup
    for names, slots, build in [(front, (3, 1, 5, 9, 11), tank), (back, (21, 26, 23, 27, 18), carry)]:
        for i, name in enumerate(names.split()):
            cid = SOURCE_TO_ID['DA_' + name.rstrip('*') + '19']
            star = 1 + int(CHAMPIONS[cid]['cost'] <= min(4, size - 4) or (i == 0 and size >= 5))
            if name.endswith('*'):
                star = 3
            gear = ['DA_' + item for item in build.split()] if i == 0 else []
            unit = game.acquire(player, cid, star=star, items=gear)
            slot = slots[i]
            game.move_piece(player, player.slots.index(unit), slot + 6 - 2 * (slot % 7) if flip else slot)
    if size >= 6:
        pick = 'DA_StandUnited' if flip else 'DA_MakeshiftArmorII'
        player.augment_offers = [pick]
        game.select_augment(player, 0)


class LineupSettlement(unittest.TestCase):
    def test_roster(self):
        champions, active = set(), set()
        for size, teams in SCENARIOS.values():
            game = Match(329 + size)
            for player, team in zip(game.players, teams):
                field(game, player, size, team, False)
                champions.update(u.champion for _, u in player.board)
                active.update(game.active_traits(player))
        self.assertEqual(champions, set(CHAMPIONS))
        self.assertEqual(set(traits.MODULES) - active, UNAVAILABLE)

    def play(self, size, lineups, reverse, ghost):
        game = Match(329 + size, domain_randomization=ghost)
        game.stage = {3: 2, 4: 2, 5: 2, 6: 3, 7: 3, 8: 4, 9: 5, 10: 6}[size]
        players = game.players[:2]
        if reverse:
            lineups = lineups[::-1]
        for side, (player, lineup) in enumerate(zip(players, lineups)):
            field(game, player, size, lineup, flip=bool(side) != ghost)
            self.assertEqual(game.used_team_size(player), size)
        expected = [game.active_traits(p) for p in players]
        before = {p.index: p.hp for p in game.players}
        # Match.resolve_round uses a frozen opponent for ghost rounds. Generating a
        # combat board may refresh its derived Ocean Song hex list.
        opponent = deepcopy(players[1]) if ghost else players[1]
        replay = game.fight(players[0], opponent, ghost=ghost)
        self.assertFalse(replay['truncated'])
        final = {u['id']: u for u in replay['snapshots'][-1]['units']}
        deaths = Counter(e['target'] for e in replay['events'] if e['kind'] == 'death')
        for side, player in enumerate(players):
            counts = {tid: data['count'] for tid, data in replay['active_traits'][side].items()}
            self.assertEqual(counts, expected[side])
            self.assertIn('DA_' + lineups[side][-1] + '19', counts)
            roster = {f'{side}:{i}': u for i, (_, u) in enumerate(player.board)}
            for uid, piece in roster.items():
                actor = final[uid]
                self.assertEqual(actor['champion'], piece.champion)
                self.assertEqual(deaths[uid], int(not actor['alive']), uid)
                self.assertEqual(piece.rounds_fought, int(not (side and ghost)))
                if piece.items and CHAMPIONS[piece.champion]['base_stats']['attack_range'] >= 4:
                    self.assertGreater(actor['damage_dealt'], 0, uid)
            if side and ghost:
                self.assertEqual(player.board, opponent.board)
                self.assertEqual(player.gold, opponent.gold)
                self.assertEqual(player.augment_state, opponent.augment_state)
                self.assertNotIn('damage', opponent.progress)
                continue
            # The replay rounds each packet and each actor independently.
            damage = sum(final[uid]['damage_dealt'] for uid in roster)
            self.assertAlmostEqual(player.progress['damage'], damage, delta=.05)
            self.assertEqual(player.progress['last_survivors'], sum(final[uid]['alive'] for uid in roster))
            game.apply_outcome(player, replay, side, before, opponent if not side else players[0])
            won = replay['winner'] == side
            # Only surviving fielded enemies count, never summoned ghouls or clones.
            survivors = sum(final[f'{1-side}:{i}']['alive'] for i in range(len(players[1-side].board)))
            loss = 0 if won else RULES['player_damage'][str(game.stage)] + survivors
            self.assertEqual(player.history[-1]['damage_taken'], loss)
            self.assertEqual(player.streak, 1 if won else -1)
        self.assertTrue(game.pool.audit(game))


def matchup(size, lineups):
    def test(self):
        for reverse, ghost in ((False, False), (True, False), (False, True)):
            with self.subTest(reverse=reverse, ghost=ghost):
                self.play(size, lineups, reverse, ghost)
    return test


for name, (level, teams) in SCENARIOS.items():
    setattr(LineupSettlement, 'test_' + name, matchup(level, teams))
