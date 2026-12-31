"""Planning invariants reproduced with randomized eight-player matches."""
import unittest
from importlib.util import find_spec

from env.combat.items import resolve
from env.game.bots import BaselinePolicy
from env.game.engine import Match


class BoardSettlement(unittest.TestCase):
    def setUp(self):
        self.g = Match(7)
        self.p = self.g.players[0]

    def test_glove_craft_returns_incompatible_result_to_inventory(self):
        p = self.p
        gloves = 'DA_Component_SparringGloves'
        p.slots[3].items = ['DA_WarmogsArmor', gloves]
        p.items = [gloves]
        self.g.equip(p, 0, 3)
        self.assertEqual(p.slots[3].items, ['DA_WarmogsArmor'])
        self.assertEqual(p.items, ['DA_ThiefsGloves'])
        self.assertEqual(resolve(p.slots[3].items), p.slots[3].items)
        p.slots[3].items = [gloves]
        self.g.add_equipped(p, p.slots[3], gloves)
        self.assertEqual(p.slots[3].items, ['DA_ThiefsGloves'])

    def test_baseline_can_recover_full_bench_crown_overflow(self):
        g, p = self.g, self.p
        for cid in ('Jax', 'Garen', 'Bard', 'Lulu', 'Senna', 'Annie', 'Olaf', 'Sett', 'Galio'):
            g.acquire(p, 'DA_' + cid + '19')
        p.augment_offers = ['DA_Pinata']
        g.select_augment(p, 0)
        p.augment_offers = ['DA_19_ArcanistCrown']
        g.select_augment(p, 0)
        self.assertIsNone(p.slots[p.progress['dummy_positions']['DA_Pinata']])
        self.assertFalse(g.can_end(p))
        BaselinePolicy().plan(g, p.index)
        self.assertTrue(p.ready)
        self.assertLessEqual(g.used_team_size(p), g.team_cap(p))
        self.assertTrue(g.pool.audit(g))

    def test_one_bench_slot_requires_removing_two_size_piece(self):
        g, p = self.g, self.p
        g.acquire(p, 'DA_BaronNashor19')
        p.slots[4], p.slots[28] = p.slots[28], None
        for cid in ('Jax', 'Garen', 'Bard', 'Lulu', 'Senna', 'Annie', 'Olaf', 'Sett'):
            g.acquire(p, 'DA_' + cid + '19')
        self.assertTrue(g.can_end(p))
        g.apply(p.index, {'type': 'end'})
        self.assertEqual(g.used_team_size(p), 1)
        self.assertIsNone(p.slots[4])
        self.assertTrue(g.pool.audit(g))

    def test_board_to_bench_swap_cannot_sneak_in_larger_piece(self):
        self.g.acquire(self.p, 'DA_BaronNashor19')
        self.assertFalse(self.g.can_move(self.p, 3, 28))
        self.assertFalse(self.g.can_move(self.p, 28, 3))

    def test_automatic_benching_respects_no_scout_locks(self):
        g, p = self.g, self.p
        p.augments = ['DA_NoScoutNoPivot']
        locked = p.slots[3]
        locked.rounds_fought = 2
        g.acquire(p, 'DA_Garen19')
        p.slots[4], p.slots[28] = p.slots[28], None
        g.prepare_board(p)
        self.assertIs(p.slots[3], locked)
        self.assertIsNone(p.slots[4])

    def test_prodigy_aliases_are_unique_even_during_crafting(self):
        g, p = self.g, self.p
        unit = p.slots[3]
        canonical, alias = 'DA_Prodigy19_Emblem', 'TFT_Emblem_CHANGEME'
        for first, second in ((canonical, alias), (alias, canonical)):
            unit.items = [first]
            self.assertFalse(g.can_equip(unit, second))
        unit.items = [canonical, 'DA_Component_FryingPan']
        p.items = ['DA_Component_TearOfTheGoddess']
        g.equip(p, 0, 3)
        self.assertEqual(unit.items, [canonical])
        self.assertEqual(p.items, [alias])

    def test_statue_uses_nearest_free_hex_when_death_tile_was_claimed(self):
        from env.combat.engine import Combat, distance
        from env.tests.test_combat import spec
        selection = {'id': 'DA_Classical19_CombatAugment', 'state': {'statue_health_fraction': .5}}
        sim = Combat([[spec()], [spec('DA_Ziggs19')]], augments=[[selection], []])
        victim, killer = sim.units
        # A takedown dash can land on the defeated champion before its statue appears.
        killer.pos = victim.pos
        sim.die(victim, killer)
        statue = sim.units[-1]
        self.assertTrue(statue.kernel_state['augment_statue'])
        self.assertEqual(distance(statue.pos, victim.pos), 1)
        self.assertEqual(killer.pos, victim.pos)

    @unittest.skipUnless(find_spec("gymnasium"), "Gymnasium needed for action-mask checks")
    def test_heartsteel_bias_accepts_an_emblem_holder(self):
        from env.game.gym import TFTEnv
        world = TFTEnv()
        world.reset(seed=7)
        g, p = world.game, world.game.players[0]
        p.level = 7
        for slot, champion in enumerate(('Sett', 'Kayn', 'Yone', 'Taric'), start=4):
            u = g.acquire(p, 'DA_' + champion + '19')
            source = p.slots.index(u)
            p.slots[slot], p.slots[source] = u, None
        action = {'type': 'bias', 'index': 0, 'slot': 7}
        self.assertFalse(world.action_masks()[world.action_id(action)])
        p.slots[7].items = ['DA_Heartsteel19_Emblem']
        self.assertTrue(world.action_masks()[world.action_id(action)])
        g.apply(0, action)
        self.assertEqual(p.progress['bias_uid'], p.slots[7].uid)
