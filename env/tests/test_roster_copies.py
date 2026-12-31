"""Shop reservations and mixed real/duplicated copies across the Set 19 roster."""
import unittest

from env.game.engine import Match
from env.game.market import SharedPool
from env.game.state import CHAMPIONS, IllegalAction, Player


TIERS = {
    1: """
        Elise19 Gnar19 Katarina19 Kayn19 Kennen19 Kobuko19 Lillia19 Neeko19 Olaf19 Sett19
        Taric19 Varus19 Yunara19 Ziggs19 Zoe19""",
    2: """
        Annie19 Ashe19 Camille19 Ezreal19 Gragas19 Illaoi19 Jax19 Karthus19 Lucian19 Lulu19
        Lux19 Nasus19 Qiyana19 RenataGlasc19 Renekton19 Samira19 Seraphine19_Indie Tristana19""",
    3: """
        Amumu19 Bard19 Braum19 Briar19 Draven19 Ekko19 Evelynn19 Galio19 KSante19 Kaisa19
        Malzahar19 Senna19 Swain19 Syndra19 Tibbers19 Viego19""",
    4: """
        19_Ahri Alistar19 Alune19 Aurora19 Garen19 Graves19 Jhin19 Jinx19 Kayle19 Leona19
        Locke19 Mel19 Shyvana19 Thresh19 Vayne19 Wukong19 Xayah19 Yasuo19 Yone19 Yorick19
        Yuumi19 Zac19""",
    5: """
        AkaliKDA19 Akali_TrueDamage19 Aphelios19 DrMundo19 Gwen19 Janna19 LeeSin19 MissFortune19
        Mordekaiser19 Nidalee19 Nunu19 Pyke19 Rell19 Taliyah19 Teemo19 TwistedFate19 Vi19
        Vladimir19 Zeri19""",
    7: """
        BaronNashor19 Rakan19 Smeech19 Sona19""",
}
COSTS = {'DA_' + name: cost for cost, names in TIERS.items() for name in names.split()}
CAPACITY = {1: 30, 2: 25, 3: 18, 4: 10, 5: 9, 7: 9}
GEAR = 'DA_WarmogsArmor'


class RosterCopies(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if len(COSTS) != 94 or COSTS != {cid: row['cost'] for cid, row in CHAMPIONS.items()}:
            raise AssertionError('Review roster coverage after catalog changes')

    def setUp(self):
        self.game = Match(domain_randomization=False)
        # Remove opening units and shop reservations together.
        self.game.players = [Player(i) for i in range(8)]
        self.game.pool = SharedPool()
        self.player = self.game.players[0]
        self.addCleanup(self.game.pool.audit, self.game)

    def full_bench_purchase(self, cid, cost):
        game, p = self.game, self.player
        p.level = 2
        p.unlocked.add(cid)
        carry = game.acquire(p, cid, star=2)
        game.move_piece(p, 28, 3)
        carry.kills = 4
        game.acquire(p, cid, star=2).rounds_fought = 6
        game.acquire(p, cid, items=[GEAR]).kills = 3
        game.acquire(p, cid).rounds_fought = 2
        fillers = [c for c in sorted(CHAMPIONS) if c != cid and CHAMPIONS[c]['cost'] == 1][:6]
        for other in fillers:
            game.acquire(p, other)
        self.assertEqual(len(p.bench), 9)
        self.assertIn(cid, game.pool.candidates(game, p, min(cost, 5)))
        self.assertTrue(game.pool.take(cid))
        p.shop[0] = cid
        p.gold = cost - 1
        with self.assertRaises(IllegalAction):
            game.buy(p, 0)
        self.assertEqual((p.shop[0], p.gold, carry.star), (cid, cost - 1, 2))
        p.gold += 1
        game.buy(p, 0)
        self.assertEqual((p.shop[0], p.gold, len(p.slots), p.overflow_units), (None, 0, 37, []))
        self.assertIs(p.slots[3], carry)
        self.assertEqual((carry.star, carry.pool_copies, carry.items), (3, 9, [GEAR]))
        self.assertEqual((carry.kills, carry.rounds_fought), (7, 6))
        self.assertEqual([u.champion for _, u in p.bench], fillers)
        self.assertEqual(game.pool.available[cid], CAPACITY[cost] - 9)
        self.assertNotIn(cid, game.pool.candidates(game, p, min(cost, 5)))

    def contested_duplicate(self, cid, cost):
        game, p = self.game, self.player
        base = game.acquire(p, cid, items=[GEAR])
        game.acquire(p, cid)
        # Rivals hold every other copy, at most nine per player.
        for rival in game.players[1:]:
            for _ in range(min(9, game.pool.available[cid])):
                game.acquire(rival, cid)
        self.assertEqual(game.pool.available[cid], 0)
        game.pool.audit(game)
        for kind, limit in [('tiny_duplicator', 1), ('lesser_duplicator', 3), ('duplicator', 7)]:
            game.grant_consumable(p, kind)
            if cost <= limit:
                break
            with self.assertRaises(IllegalAction):
                game.use_consumable(p, kind, 28)
            self.assertEqual((p.consumables[kind], len(p.bench)), (1, 2))
        game.use_consumable(p, kind, 28)
        self.assertEqual((p.consumables[kind], p.bench), (0, [(28, base)]))
        self.assertEqual((base.star, base.pool_copies, base.items), (2, 2, [GEAR]))
        self.assertEqual(game.pool.available[cid], 0)
        game.sell(p, 28)
        self.assertEqual((p.gold, p.items, p.units), (3 * cost - int(cost > 1), [GEAR], []))
        self.assertEqual(game.pool.available[cid], 2)


def roster_case(scenario, cid, cost):
    def test(self):
        scenario(self, cid, cost)
    test.__name__ = f'test_{scenario.__name__}_{cid}'
    setattr(RosterCopies, test.__name__, test)


for champion, price in COSTS.items():
    roster_case(RosterCopies.full_bench_purchase, champion, price)
    roster_case(RosterCopies.contested_duplicate, champion, price)
