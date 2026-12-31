"""Opponents sharing an augment must keep their own recipients and history."""
import unittest

from env.combat import augments
from env.combat.engine import Combat
from env.tests.test_team_augments import lineup, selection
from training.loadouts import HEROES


TRIGGERS = {
    'viktor', 'ascension', 'baron', 'statues', 'clockwork', 'corrosion',
    'electro', 'fighter_flight', 'orbs', 'light_sky', 'hearts', 'seraphim', 'soul',
    'spirit', 'pit', 'drop', 'slay',
}


def opening(sim, cid, side):
    # Exclude global event IDs, which shift when the other team has extra buffs.
    return [(e['kind'], e['source'], e['target'], e.get('stat'), e.get('value'), e.get('amount'))
            for e in sim.events if e['rule_id'] == f'augments.{cid}.start'
            and e['kind'] in ('buff', 'shield', 'augment_item') and e.get('value', 1)
            and e['source'].startswith(f'{side}:')]


class SharedAugments(unittest.TestCase):
    def shared(self, cid):
        rule = augments.CATALOG[cid]['rule']
        kind, params = rule['kind'], rule['params']
        teams = [lineup(cid, 7, True), lineup(cid, 8, False)]
        extras = [c for c in ('DA_TonsOfStatsI', 'DA_BoxingLessons', 'DA_CritQuintessence') if c != cid]
        picks = [[extras[i], selection(cid, team, i, 7+i)] for i, team in enumerate(teams)]
        sim = Combat(teams, seed=31, stage=4, augments=picks)
        self.assertIsNot(sim.augment_runtime[0][cid], sim.augment_runtime[1][cid])
        allies = [augments.units(sim, side) for side in (0, 1)]
        if kind in TRIGGERS:
            self.assertFalse(sim.run()['truncated'])
        for side, units in enumerate(allies):
            with self.subTest(side=side):
                if kind in TRIGGERS:
                    self.trigger(sim, cid, kind, side, units)
                    continue
                if kind == 'gunblade':
                    # Gunblade itself heals the lowest ally. The augment must
                    # separately heal the second-lowest on the same hit.
                    owner, low, middle = units[:3]
                    low.hp, middle.hp = 30, 300
                    damage = sim.damage(owner, allies[1-side][-1], 100, 'true', proc=False)
                    self.assertGreater(damage, 0)
                    self.assertAlmostEqual(low.hp, 30 + damage * .20)
                    self.assertAlmostEqual(middle.hp, 300 + damage * .15)
                elif kind == 'deathbringer':
                    self.assertEqual(sim.augment_runtime[side][cid]['takedowns'], 4 + 2 * side)
                elif kind == 'dummy':
                    dummy, = [u for u in sim.living(side) if u.kernel_state.get('augment_dummy')]
                    self.assertEqual(dummy.kernel_state['augment_dummy'], params['mode'])
                    if 'dummy_health' in rule['requires']:
                        bonus = sum(e[4] for e in opening(sim, extras[side], side)
                                    if e[1] == units[0].uid and e[3] == 'max_hp') if side else 0
                        self.assertEqual(dummy.hp, 600 * (side + 2) + bonus)
                elif kind == 'challenger':
                    for unit in units:
                        buff = unit.kernel_state['augments'][cid]['buff']
                        self.assertIn(buff, unit.buffs)
                        self.assertEqual(buff, (params['duration'], 'as', unit.base_as * params['as']))
                elif kind in ('manager', 'solo_plate'):
                    self.assertEqual([u.uid for u in units if u.kernel_state.get('augment_hp_multiplier')],
                                     [f'{side}:0'])
                elif kind == 'lucky_gloves':
                    self.assertEqual(len(units[0].items), 3)
                    self.assertTrue(set(units[0].items[1:]) <= set(augments.recommended(units[0])))
                elif kind == 'mad':
                    for unit in units:
                        huge = unit.kernel_state['augments'][cid]['huge']
                        stats = {e[3] for e in opening(sim, cid, side) if e[1] == unit.uid}
                        self.assertEqual(stats, {'ad', 'ap'} if huge else {'durability', 'as'})
                elif kind == 'running':
                    self.assertEqual(sum(e[0] == 'augment_item' for e in opening(sim, cid, side)), 2)
                else:
                    solo = picks.copy()
                    solo[1-side] = [extras[1-side]]
                    control = Combat(teams, seed=31, stage=4, augments=solo)
                    actual = opening(sim, cid, side)
                    self.assertTrue(actual)
                    self.assertEqual(actual, opening(control, cid, side))
                    self.assertFalse(opening(control, cid, 1-side))

    def trigger(self, sim, cid, kind, side, units):
        runtime = sim.augment_runtime[side][cid]
        ids = {u.uid for u in units}
        key = {'electro': 'ready_at', 'pit': 'ticks', 'seraphim': 'regen', 'fighter_flight': 'move'}
        if kind in key:
            states = [u.kernel_state.get('augments', {}).get(cid, {}) for u in units]
            self.assertTrue(any(s.get(key[kind], 0) > 0 for s in states))
        elif kind == 'hearts':
            members = {u.uid for u in units if augments.member(u, 'DA_IonicSpark19')}
            mana = sum(e['mana_spent'] for e in sim.events if e['kind'] == 'cast' and e['source'] in members)
            self.assertGreaterEqual(mana, 650)
            self.assertEqual(runtime.get('mana'), mana % 650)
            triggers = {e['parent_event_id'] for e in sim.events if e['kind'] == 'shield'
                        and e['rule_id'] == 'kernel.cast' and e['source'] in members and e['duration'] == 6}
            self.assertEqual(len(triggers), mana // 650)
        elif kind == 'statues':
            self.assertGreater(runtime['count'], 0)
        elif kind == 'slay':
            self.assertEqual({e['source'] for e in sim.events if e['kind'] == 'buff'
                              and e['stat'] == 'crit' and e['rule_id'] == 'kernel.attack'
                              and e['source'] in ids}, set(runtime.values()))
            self.assertEqual(len(runtime), 2)
        elif kind == 'orbs':
            self.assertTrue(any(e['kind'] == 'heal' and e['rule_id'] == 'kernel.death'
                                and e['amount'] > 0 and e['target'] in ids
                                and e['source'] == e['target'] for e in sim.events))
        else:
            event = {'viktor': 'status', 'light_sky': 'damage', 'drop': 'damage', 'spirit': 'heal'}.get(kind, 'buff')
            field = 'target' if kind == 'viktor' else 'source'
            self.assertTrue(any(e['kind'] == event and e['rule_id'].startswith(f'augments.{cid}.')
                                and e[field] in ids for e in sim.events), event)


for augment in sorted(augments.COMBAT_IDS - set(HEROES.values())):
    setattr(SharedAugments, 'test_' + augment, lambda self, cid=augment: self.shared(cid))


class AugmentCoverage(unittest.TestCase):
    def test_focused_checks_cover_every_combat_pick(self):
        from env.tests.test_augment_deltas import AugmentDeltas
        from env.tests.test_augment_triggers import AugmentTriggers
        from env.tests.test_hero_edges import HeroEdgeTests

        names = unittest.defaultTestLoader.getTestCaseNames
        expected = augments.COMBAT_IDS - set(HEROES.values())
        focused = ['DA_' + n[5:] for n in names(AugmentDeltas)]
        focused.extend(n[5:] for n in names(AugmentTriggers))
        self.assertCountEqual(focused, expected)
        self.assertCountEqual([n[5:] for n in names(SharedAugments)], expected)
        for champion in HEROES:
            prefix = 'test_' + champion[3:-2].lower() + '_'
            self.assertGreaterEqual(sum(n.startswith(prefix) for n in names(HeroEdgeTests)), 5, champion)
