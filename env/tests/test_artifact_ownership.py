"""Track physical artifact copies from planning into combat after a merge or sale."""
import unittest

from env.combat.engine import Combat
from env.game.engine import Match
from env.tests.test_artifact_edges import CARRY, FIGHTER, GRANTS, IDS, MAGE, TANK


UNIQUE = {'DeathsDefiance', 'GamblersBlade', 'GoldCollector', 'MogulsMail',
          'TheIndomitable', 'VoidGauntlet', 'ZhonyasParadox'}
# Completed item and its recipe, radiant companion, early holder.
GEAR = {
    TANK: ('BrambleVest', 'ChainVest', 'ChainVest', 'DragonsClawRadiant', 'Taric'),
    CARRY: ('InfinityEdge', 'BFSword', 'SparringGloves', 'LastWhisperRadiant', 'Varus'),
    FIGHTER: ('Bloodthirster', 'BFSword', 'NegatronCloak', 'SteraksGageRadiant', 'Olaf'),
    MAGE: ('JeweledGauntlet', 'NeedlesslyLargeRod', 'SparringGloves', 'BlueBuffRadiant', 'Zoe'),
}


class ArtifactOwnership(unittest.TestCase):
    def setUp(self):
        self.game = Match(71, domain_randomization=False)
        self.p = self.game.players[0]
        self.game.sell(self.p, 3)
        self.p.level = 5

    def field(self, champion, gear=(), star=1):
        u = self.game.acquire(self.p, champion, star=star, items=gear)
        self.game.move_piece(self.p, self.p.slots.index(u), 3)
        return u

    def check_combat(self, name, count):
        cid = IDS[name]
        champion, stat, delta = GRANTS[name]
        board = self.game.combat_board(self.p)
        holder, = board
        self.assertEqual(holder['champion'], champion)
        self.assertEqual(holder['items'].count(cid), count)
        control = dict(holder, items=[item for item in holder['items'] if item != cid])
        sim = Combat([board, [control]], traits=False, stage=3)
        u, bare = sim.units
        scale = {'ad': u.base_ad, 'as': u.base_as}.get(stat, 1)
        if name == 'GamblersBlade':
            delta += .01 * min(self.p.gold, 30)
        if champion == TANK and stat == 'max_hp':
            # Bramble Vest and Radiant Dragon's Claw scale base HP only.
            bonus = .06 + (.28 if 'DA_DragonsClawRadiant' in bare.items else 0)
            self.assertAlmostEqual(bare.hp, bare.base_hp * (1 + bonus))
        self.assertAlmostEqual(u.stat(stat) - bare.stat(stat), count * delta * scale)
        self.assertEqual(u.star, 2)
        self.assertTrue(self.game.pool.audit(self.game))

    def merge(self, name):
        cid = IDS[name]
        champion = GRANTS[name][0]
        completed, _, _, radiant, _ = GEAR[champion]
        primary, spare = 'DA_' + completed, 'DA_' + radiant
        base = self.field(champion, [cid, primary])
        self.game.acquire(self.p, champion, items=[cid, spare])
        # No inventory slot is free for the item displaced by the merge.
        for _ in range(20 - len(self.p.items)):
            self.game.add_item(self.p, 'DA_Component_ChainVest')
        merged = self.game.acquire(self.p, champion)
        self.assertIs(merged, base)
        unique = name in UNIQUE
        self.assertEqual(merged.items, [cid, primary, spare if unique else cid])
        self.assertEqual(self.p.overflow_items, [cid if unique else spare])
        self.assertFalse(self.p.bench)
        self.check_combat(name, 1 if unique else 2)

    def salvage(self, name):
        cid = IDS[name]
        champion = GRANTS[name][0]
        recipe, left, right, radiant, starter = GEAR[champion]
        primary, spare = 'DA_' + recipe, 'DA_' + radiant
        parts = ['DA_Component_' + item for item in (left, right)]
        self.p.augment_offers = ['DA_SalvageBin']
        self.game.select_augment(self.p, 0)
        original = self.p.items.copy()
        self.field('DA_' + starter + '19', [primary, cid, spare])
        self.game.apply(0, dict(type='sell', slot=3))
        self.assertCountEqual(self.p.items, original + parts + [cid, spare])
        holder = self.field(champion, star=2)
        # The final component has to combine even though all three slots are full.
        for item in [spare, parts[0], cid, parts[1]]:
            self.game.apply(0, dict(type='equip', item=self.p.items.index(item), slot=3))
        self.assertEqual(holder.items, [spare, primary, cid])
        self.assertCountEqual(self.p.items, original)
        self.assertFalse(self.p.overflow_items)
        self.check_combat(name, 1)


for artifact in IDS:
    for action in (ArtifactOwnership.merge, ArtifactOwnership.salvage):
        setattr(ArtifactOwnership, f'test_{action.__name__}_{artifact}',
                lambda self, name=artifact, run=action: run(self, name))
