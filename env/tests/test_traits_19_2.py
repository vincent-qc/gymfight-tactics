"""Set 19.2 trait changes and normal versus quest breakpoints."""
import unittest
from unittest.mock import patch

from env.combat.engine import CHAMPIONS, Combat
from env.combat import traits
from env.tests import test_game
from env.tests.test_combat import spec
from env.tests.test_mechanics import advance, fixture


def board(trait, count, *, extra=False, state=None):
    champions = [cid for cid, c in CHAMPIONS.items() if trait in c['traits']][:count]
    if extra:
        champions.append('DA_Sett19')
    allies = [dict(champion=c, position=list(divmod(i, 7))) for i, c in enumerate(champions)]
    allies[0]['state'] = state or {}
    sim = Combat([allies, [dict(champion='DA_Sett19', position=[0, i]) for i in range(2)]])
    for u in sim.units:
        u.next_action = 100
    return sim


class TraitPatchTests(unittest.TestCase):
    setUp = test_game.GameTraitTests.setUp
    field = test_game.GameTraitTests.field
    clear_player = test_game.GameTraitTests.clear_player
    replay = test_game.GameTraitTests.replay

    def test_emo_checks_allied_neighbors_at_combat_start(self):
        for star, bonus in enumerate((25, 40, 55), 1):
            for adjacent in (True, False):
                with self.subTest(star=star, adjacent=adjacent):
                    team = [spec('DA_Amumu19', star, ['DA_Component_ChainVest']),
                            spec('DA_Bard19', pos=[0, 2] if adjacent else [3, 0])]
                    boards = [team, [spec('DA_Taric19')]]
                    base = Combat(boards, traits=False)
                    sim = Combat(boards)
                    for unit, before in zip(sim.units, base.units):
                        expected = bonus if unit.cid == 'DA_Amumu19' and not adjacent else 0
                        for stat in ('armor', 'mr'):
                            self.assertEqual(unit.stat(stat) - before.stat(stat), expected)

    def test_breakpoints(self):
        for tid, index, field, value in (
            ('Arcanist', 2, 'NonArcanistAP', .35), ('Arcanist', 2, 'ArcanistAP', .80),
            ('Hitmaker', 1, 'BonusAD', .45), ('Virtuosos', 2, 'VirtuosoDA', .38),
            ('Virtuosos', 1, 'VirtuosoHeal', .08), ('Collab', 1, 'CollabInspiredADAP', .25),
            ('Heartsteel', 2, 'StanPercentIncrease', 0), ('Heartsteel', 3, 'StanPercentIncrease', 1.4),
            ('Heartsteel', 4, 'StanPercentIncrease', 1.4),
        ):
            self.assertEqual(traits.RESEARCH['DA_' + tid + '19']['effects'][index]['variables'][field], value)

    def test_jazz_only_four_buffs_members_extra(self):
        tid = 'DA_Jazz19'
        for n, factor in ((3, 1), (4, 1.5)):
            sim, bard, _ = fixture(['Bard', 'Sett', 'Taric'], [(4, 2)])
            v = traits.RESEARCH[tid]['effects'][n - 2]['variables']
            for unit in sim.living(0):
                initial_hp = unit.stat('max_hp')
                traits.MODULES[tid].apply(sim, unit, unit is bard, v, {tid: n})
                expected = .015 * (factor if unit is bard else 1)
                self.assertAlmostEqual(unit.stat('amp'), expected)
                health_gain = expected * (1.3 if unit.cid == 'DA_Sett19' else 1)
                self.assertAlmostEqual(unit.stat('max_hp') / initial_hp, 1 + health_gain)
                self.assertAlmostEqual(unit.hp, unit.stat('max_hp'))

    def test_disco(self):
        sim = board('DA_Nunu19_UniqueTrait', 1, extra=True)
        nunu, ally = sim.living(0)
        ally.hp -= 100
        before = ally.hp
        advance(sim, 1)
        self.assertAlmostEqual(ally.hp - before, ally.stat('max_hp') * .008)
        base = ally.stat('as')
        for n in (4, 5, 6):
            nunu.casts = n
            traits.on_cast(sim, nunu)
            self.assertAlmostEqual(ally.stat('as'), base + (1.25 * ally.base_as if n >= 5 else 0))

    def test_true_damage_quest_protects_bling(self):
        p = self.field(['DA_Kennen19', 'DA_Qiyana19', 'DA_Senna19', 'DA_Ekko19', 'DA_Yasuo19'])
        p.progress.update(true_damage_side='B', bling=100)
        self.game.trait_progression(p, self.replay(p), 0, True)
        self.assertEqual(p.progress['bling'], 90)
        p.progress['prismatic_completed'] = ['DA_TrueDamage19']
        self.game.trait_progression(p, self.replay(p), 0, True)
        self.assertEqual(p.progress['bling'], 90)

    def test_illbeats_gold(self):
        sim = board('DA_Illbeats19', 2, extra=True, state={'illbeats_mix': [0, 0, 0, 10]})
        states = [u.traits_state for u in sim.living(0)]
        self.assertEqual([s['DA_Illbeats19']['gold_chance'] for s in states], [.24, .24, .12])
        p = self.field(['DA_Braum19', 'DA_Draven19', 'DA_Sett19'])
        death = dict(kind='death', source='0:0', target='1:0')
        for stage, gold in ((4, 1), (5, 2), (6, 2)):
            self.game.stage = stage
            before = p.gold
            with patch.object(self.game.rng, 'random', return_value=.23):
                self.game.trait_progression(p, self.replay(p, [death], states), 0, True)
            self.assertEqual(p.gold - before, gold)

    def test_pentakill_quest_only(self):
        tid = 'DA_Pentakill19'
        for index in (2, 3):
            sim = board(tid, 7, state={'trait_effect_indices': {tid: index}})
            advance(sim, 1)
            hits = [e for e in sim.events if e.get('label') == 'mosh_pit']
            self.assertEqual(len(hits), 2 if index == 3 else 0)
            if hits:
                self.assertEqual(hits[0]['calculation']['raw'], .12 * sim.living(1)[0].stat('max_hp'))

    def test_pentakill_pulses_follow_the_combat_clock(self):
        tid = 'DA_Pentakill19'
        sim = board(tid, 7, state={'trait_effect_indices': {tid: 3}})
        sim.dt = .24
        advance(sim, 5)
        times = [e['t'] for e in sim.events if e.get('label') == 'mosh_pit' and e['target'] == '1:0']
        self.assertEqual(times, [1.2, 2.16, 3.12, 4.08, 5.04])

    def test_fan_wave_ramps_and_ignores_half_mr(self):
        sim = board('DA_IonicSpark19', 10)
        for v in sim.living(1):
            v.hp = v.stats['max_hp'] = 10000
        advance(sim, 3.8)
        hits = [e for e in sim.events if e.get('label') == 'fan_wave']
        self.assertEqual(len(hits), 3)
        self.assertNotEqual(hits[1]['target'], hits[2]['target'])
        for hit in hits:
            self.assertEqual(hit['calculation']['raw'], 700)
            self.assertEqual(hit['calculation']['resistance_ignore'], .5)


class BaronTraitTests(unittest.TestCase):
    def test_first_cast_scales_baron_and_each_enemy_once(self):
        for star, fraction in ((1, .05), (2, .05), (3, .30)):
            with self.subTest(star=star):
                team = [spec('DA_BaronNashor19', star), spec('DA_Ashe19', pos=[3, 0])]
                enemies = [spec('DA_Amumu19', 2, pos=[0, i]) for i in range(5)]
                sim = Combat([team, enemies])
                baron, ally, *targets = sim.units
                sim.buff(targets[-1], 'ap', 50)
                stats = ('ad', 'ap', 'as', 'crit', 'armor')
                before = {u.uid: {k: u.stat(k) for k in stats} for u in sim.units}
                ally.casts = 1
                traits.on_cast(sim, ally)
                self.assertEqual(targets[-1].stat('ap'), 150)
                for cast in (1, 2):
                    baron.casts = cast
                    traits.on_cast(sim, baron)
                    for unit in sim.units:
                        factor = 1 + fraction if unit is baron else 1 if unit is ally else 1 - fraction
                        for key, base in before[unit.uid].items():
                            expected = base if key == 'armor' else base * factor
                            self.assertAlmostEqual(unit.stat(key), expected, msg=(unit.uid, key))
                sim.summon(baron, 'orchestra', ad=35)
                self.assertEqual(sim.units[-1].stat('ad'), 35)

    def test_only_baron_is_unstoppable(self):
        allies = [spec('DA_BaronNashor19'), spec('DA_Ashe19', pos=[3, 0])]
        boards = [allies, [spec('DA_Alistar19', 3)]]
        sim = Combat(boards)
        baron, ally, enemy = sim.units
        for status in ('stun', 'root', 'disarm', 'slow'):
            self.assertFalse(sim.cc(baron, status, 1, enemy))
            self.assertTrue(sim.cc(ally, status, 1, enemy))
        self.assertTrue(sim.cc(baron, 'wound', 1, enemy))
        disabled = Combat(boards, traits=False)
        self.assertTrue(disabled.cc(disabled.units[0], 'stun', 1))

    def test_alistar_damages_baron_without_stunning_him(self):
        baron = spec('DA_BaronNashor19', items=['DA_Component_BFSword'])
        sim = Combat([[baron], [spec('DA_Alistar19', 3)]], stage=4, seed=0)
        events = sim.run()['events']
        self.assertTrue(any(e['kind'] == 'damage' and e.get('label') == 'ability'
                            and e['source'] == '1:0' and e['target'] == '0:0'
                            and e['amount'] > 0 for e in events))
        stuns = [e['target'] for e in events if e.get('status') == 'stun'
                 and e['source'] == '1:0']
        self.assertNotIn('0:0', stuns)
