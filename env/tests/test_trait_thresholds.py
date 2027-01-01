"""Set 19.2 combat bonuses at and just below each class breakpoint."""
import unittest
from unittest.mock import patch

from env.combat import traits
from env.combat.engine import Combat
from env.tests.test_combat import spec
from env.tests.test_mechanics import advance


# Fixed expectations from effective_traits and the 19.2 overrides. Each tuple
# corresponds to the stats checked in check_bonus, in ascending tier order.
CASES = {
    'Arcanist': ('Zoe Karthus Vladimir Swain Ziggs Annie',
                 {2: (25, 12), 4: (50, 18), 6: (80, 35)}),
    'Bodyguard': ('Jax Kennen Nasus Leona Lillia KSante',
                  {2: (37, 15), 4: (70, 15), 6: (120, 15)}),
    'Choreographer': ('Syndra Lulu RenataGlasc Viego Garen',
                      {2: (150, .06), 3: (225, .09), 4: (375, .13), 5: (550, .18)}),
    'Frontman': ('Elise Galio Illaoi Nunu Renekton Thresh',
                 {2: (100, .15, .25), 4: (100, .22, .40), 6: (100, .35, .60)}),
    'GlitterBomb': ('Lulu Tristana Kobuko Teemo Ziggs',
                    {2: (100, 30, .10, .03), 3: (150, 40, .15, .04),
                     4: (200, 50, .20, .05), 5: (350, 60, .33, .06)}),
    'Juggernaut': ('Braum Taric Vi Gragas Ekko Annie',
                   {2: (.18, .25), 4: (.28, .35), 6: (.35, .48)}),
    'Mosher': ('Yasuo Camille Katarina Smeech Viego Briar',
               {2: (.20, .08), 4: (.35, .10), 6: (.55, .12)}),
    'Renegade': ('Graves Aurora Pyke Qiyana Samira',
                 {2: (.15, .12, 0), 3: (.20, .16, 0), 4: (.25, .20, 0), 5: (.35, .22, .10)}),
    'Swiftstriker': ('Bard Ashe Jax Kayle Ziggs',
                     {2: (.10, .05), 3: (.10, .08), 4: (.10, .15), 5: (.10, .22)}),
    'Virtuosos': ('Vladimir Thresh Nasus Samira Katarina RenataGlasc',
                  {2: (.08,), 4: (.20,), 6: (.38,)}),
}


class TraitThresholds(unittest.TestCase):
    def check_board(self, name, threshold, variant):
        tid = f'DA_{name}19'
        roster, tiers = CASES[name]
        count = threshold - int(variant in ('native_short', 'emblem_short'))
        holders = {'substitute': 1, 'emblem_short': 1, 'two_emblems': 2, 'split': 1}.get(variant, 0)
        names = roster.split()[:count - holders]
        lineup = [(n, False, True) for n in names]
        lineup.extend((n, True, True) for n in ('Malzahar', 'Gnar')[:holders])
        # Fill the missing seat with a stronger copy. Membership is per unit,
        # while the contribution toward a threshold is per champion identity.
        if variant in ('native_short', 'emblem_short'):
            lineup.append(lineup[-1])
        elif variant == 'split':
            lineup.append(('Malzahar', False, False))
        lineup.extend([('LeeSin', False, False), ('Varus', False, False)])
        board = []
        for i, (champ, equipped, _) in enumerate(lineup):
            gear = [tid + '_Emblem'] if equipped else []
            star = 2 if i >= count else 1
            unit = spec(f'DA_{champ}19', star, gear, [3 * (i % 2), i // 2])
            unit['state'] = {'hype_level': i % 3}
            board.append(unit)
        side = int(variant in ('emblem_short', 'two_emblems', 'split'))
        boards = [board, [spec('DA_Zoe19')]]
        if side:
            boards.reverse()
        sim = Combat(boards, dt=.25)
        # Keep all other traits and emblem base stats in the control.
        with patch.dict(traits.RESEARCH, {tid: {'effects': []}}):
            control = Combat(boards, dt=.25)
        tier = max((t for t in tiers if t <= count), default=0)
        if tier:
            active = sim.active_traits[side][tid]
            self.assertEqual((active['count'], active['tier']), (count, tier))
        else:
            self.assertNotIn(tid, sim.active_traits[side])
        self.assertNotIn(tid, sim.active_traits[1 - side])
        values = tiers.get(tier, (0,) * len(tiers[threshold]))
        pairs = list(zip(sim.living(side), control.living(side), lineup, strict=True))
        for u, baseline, (_, _, native_or_equipped) in pairs:
            member = native_or_equipped and bool(tier)
            if tier:
                self.assertEqual(u.traits_state[tid]['member'], member)
            self.check_bonus(sim, u, baseline, name, member, values)
        if name == 'Swiftstriker':
            for fight in (sim, control):
                for unit in fight.units:
                    unit.next_action = 100
            for time, stacks in ((1.75, 0), (2, 1), (10, 5), (12, 5)):
                advance(sim, time)
                advance(control, time)
                for u, baseline, (_, _, member) in pairs:
                    expected = values[0] + member * stacks * values[1]
                    self.assertAlmostEqual(u.stat('as') - baseline.stat('as'), u.base_as * expected)

    def check_bonus(self, sim, u, baseline, name, member, values):
        def delta(key, expected):
            self.assertAlmostEqual(u.stat(key) - baseline.stat(key), expected, places=5,
                                   msg=f'{u.cid} {key}')

        if name == 'Arcanist':
            delta('ap', values[0] if member else values[1])
        elif name == 'Bodyguard':
            for stat in ('armor', 'mr'):
                delta(stat, values[0] if member else values[1])
        elif name == 'Choreographer':
            front = u.pos[0] in (2, 3, 4, 5)
            mult = 2 if member else 1
            received = 1.25 if 'DA_Choreographer19_Emblem' in u.items else 1
            shield = sum(s[1] for s in u.shields) - sum(s[1] for s in baseline.shields)
            self.assertAlmostEqual(shield, front * mult * values[0] * received)
            delta('amp', (not front) * mult * values[1])
        elif name == 'Frontman':
            flat, initial, after = values
            full = baseline.stat('max_hp') + flat
            self.assertAlmostEqual(u.stat('max_hp'), full + baseline.stat('max_hp') * member * initial)
            for _ in range(2):
                traits.on_cast(sim, u)
                self.assertAlmostEqual(u.stat('max_hp'), full + baseline.stat('max_hp') * member * after)
                self.assertAlmostEqual(u.hp, u.stat('max_hp'))
        elif name == 'GlitterBomb':
            hp, hp_step, speed, speed_step = values
            hype = u.initial_state['hype_level']
            delta('max_hp', member * (hp + hype * hp_step))
            delta('as', member * u.base_as * (speed + hype * speed_step))
        elif name in ('Juggernaut', 'Mosher'):
            for missing in (0, .75, .25, 0):
                u.hp = (1 - missing) * u.stat('max_hp')
                traits.on_tick(sim, u, sim.dt)
                if name == 'Juggernaut':
                    delta('durability', member * (values[0] * (1 - missing) + values[1] * missing))
                else:
                    delta('as', member * u.base_as * values[0] * (1 + missing))
                    delta('vamp', member * values[1] * (1 + missing))
        elif name == 'Renegade':
            for key, bonus in zip(('crit', 'crit_mult', 'durability'), values, strict=True):
                delta(key, member * bonus)
            self.assertEqual(u.traits_state.get('ability_crit', False), member)
        elif name == 'Virtuosos':
            delta('amp', member * values[0])
        elif name == 'Swiftstriker':
            delta('as', u.base_as * values[0])
        else:
            self.fail(name)


def breakpoint_case(name, tier, variant):
    def test(self):
        self.check_board(name, tier, variant)
    test.__name__ = f'test_{name.lower()}_{tier}_{variant}'
    return test


for trait, (_, breakpoints) in CASES.items():
    for threshold in breakpoints:
        for scenario in ('native', 'native_short', 'substitute', 'emblem_short', 'two_emblems'):
            method = breakpoint_case(trait, threshold, scenario)
            setattr(TraitThresholds, method.__name__, method)
    method = breakpoint_case(trait, max(breakpoints), 'split')
    setattr(TraitThresholds, method.__name__, method)
