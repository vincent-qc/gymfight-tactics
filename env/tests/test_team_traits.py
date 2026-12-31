"""Check fieldable trait activations across team positions, opponents and builds."""
import unittest

from env.combat import traits
from env.combat.engine import Combat
from env.game.engine import Match
from training.matchups import board as opponent


# Front line first, followed by flankers and ranged units.
TEAMS = (
    "Jax Vi Kobuko Nunu Lulu Teemo Ziggs Zeri",
    "Leona Lillia DrMundo Gragas Evelynn Neeko Kaisa Alune",
    "Olaf Yorick Swain Viego Pyke Karthus Vayne Camille",
    "Ekko Kennen Akali_TrueDamage Qiyana Samira Senna Lucian Bard",
    "Taric Renekton Braum Graves Draven Taliyah Varus TwistedFate",
    "Shyvana Elise Annie Gwen Briar Jinx Malzahar Lux",
    "Garen Rakan LeeSin Wukong Nidalee Janna Xayah MissFortune",
    "Alistar Amumu Rell BaronNashor Mel Sona Jhin Seraphine",
)
POSITIONS = ((0, 1), (0, 3), (0, 5), (1, 2), (1, 4), (3, 0), (3, 3), (3, 6))

# A shop collectible. Its description explicitly precludes combat.
UNAVAILABLE = {'DA_MysticInstrument19'}


def board(names):
    return [dict(champion='DA_' + name + ('19_Indie' if name == 'Seraphine' else '19'),
                 position=list(pos)) for name, pos in zip(names.split(), POSITIONS, strict=True)]


class TeamTraitTests(unittest.TestCase):
    def lineups(self):
        teams = [board(names) for names in TEAMS]
        # Let the game adapter grant Collab only to the selected lobby roster.
        game = Match(7)
        player = game.players[0]
        player.level = 8
        # The starter already occupies the center front hex.
        slots = [7 * row + col for row, col in POSITIONS]
        slots.remove(player.board[0][0])
        for cid, slot in zip(['DA_Thresh19', *game.collab_roster], slots, strict=True):
            unit = game.acquire(player, cid)
            player.slots[player.slots.index(unit)] = None
            player.slots[slot] = unit
        teams.extend([game.combat_board(player), board(TEAMS[0])])
        for count in (1, 4):
            lineup = board("Olaf Taric Lillia Gragas Jax Seraphine Neeko Zoe")
            for slot in (0, 1, 6, 7)[:count]:
                lineup[slot]['star'] = 3
            teams.append(lineup)

        return teams

    def check_traits(self, sim, side):
        active = sim.active_traits[side]
        members = {}
        for u in sim.living(side):
            for tid in traits.unit_traits(u):
                by_name = members.setdefault(tid, {})
                by_name[u.cid] = max(by_name.get(u.cid, 0), u.star if tid == 'DA_KDA19' else 1)
        expected = {}
        for tid, units in members.items():
            count = sum(units.values())
            tiers = [row['minUnits'] for row in traits.RESEARCH[tid]['effects'] if row['minUnits'] <= count]
            if tiers:
                expected[tid] = count, max(tiers)
        self.assertEqual({k: (v['count'], v['tier']) for k, v in active.items()}, expected)
        for tid in active:
            for u in sim.living(side):
                if tid in traits.unit_traits(u):
                    self.assertTrue(u.traits_state[tid]['member'], tid)
        return set(active)

    def test_team_activations(self):
        teams = self.lineups()
        covered = set()
        for i in range(0, len(teams), 2):
            sim = Combat(teams[i:i + 2], stage=5, seed=i)
            for side in (0, 1):
                covered.update(self.check_traits(sim, side))
            self.assertFalse(sim.run()['truncated'])
        self.assertEqual(set(traits.MODULES) - covered, UNAVAILABLE)

    def test_equipped_teams_on_both_sides(self):
        for side, enemy, size, gear in ((0, 'K/DA', 8, 'DA_BrambleVest'),
                                        (1, 'Heartsteel', 9, 'DA_DragonsClaw')):
            covered = set()
            for i, team in enumerate(self.lineups()):
                with self.subTest(side=side, lineup=i):
                    for unit in team:
                        unit['star'] = max(unit.get('star', 1), 2)
                        if side:
                            unit['position'][1] = 6 - unit['position'][1]
                    team[0]['items'] = [gear, 'DA_WarmogsArmor']
                    team[-1]['items'] = ['DA_SpearOfShojin', 'DA_GuinsoosRageblade']
                    teams = [opponent(enemy, flip=bool(i % 2), size=size)]
                    teams.insert(side, team)
                    sim = Combat(teams, stage=size - 4, seed=100 * size + i, domain_randomization=True,
                                 augments=[['DA_CyberneticImplants_Gold'], ['DA_CyberneticUplink_Gold']])
                    covered.update(self.check_traits(sim, side))
                    self.assertFalse(sim.run()['truncated'])
            self.assertEqual(set(traits.MODULES) - covered, UNAVAILABLE)
