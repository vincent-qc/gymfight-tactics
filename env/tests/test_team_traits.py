"""Exercise natural trait activations in eight-unit fights."""
import unittest

from env.combat import traits
from env.combat.engine import Combat
from env.game.engine import Match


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

# Unfieldable in the 19.2 export.
UNAVAILABLE = {'DA_MysticInstrument19'}


def board(names):
    return [dict(champion='DA_' + name + ('19_Indie' if name == 'Seraphine' else '19'),
                 position=list(pos)) for name, pos in zip(names.split(), POSITIONS, strict=True)]


class TeamTraitTests(unittest.TestCase):
    def test_team_activations(self):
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

        covered = set()
        for i in range(0, len(teams), 2):
            sim = Combat(teams[i:i + 2], stage=5, seed=i)
            for side, active in enumerate(sim.active_traits):
                with self.subTest(team=i + side):
                    allies = sim.living(side)
                    for tid, effect in active.items():
                        members = [u for u in allies if tid in traits.unit_traits(u)]
                        count = sum(u.star if tid == 'DA_KDA19' else 1 for u in members)
                        self.assertEqual(effect['count'], count, tid)
                        self.assertGreaterEqual(count, effect['tier'], tid)
                        for u in members:
                            self.assertTrue(u.traits_state[tid]['member'], tid)
                    covered.update(active)
            self.assertFalse(sim.run()['truncated'])
        self.assertEqual(set(traits.MODULES) - covered, UNAVAILABLE)
