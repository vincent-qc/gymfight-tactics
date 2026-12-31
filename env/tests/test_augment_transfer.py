"""Match selection and deployment must preserve combat recipients across slot ordering."""
import unittest

from env.combat import augments
from env.combat.engine import Combat, Unit
from env.game.engine import Match
from env.game.state import Piece
from env.tests.test_augment_deltas import CHANGES, value
from env.tests import test_team_augments as checks
from training.loadouts import HEROES
from training.matchups import board


class AugmentTransfer(unittest.TestCase):
    def transfer(self, cid):
        game = Match(2)  # Heartsteel emblem for We Stick Together
        p = game.players[0]
        p.level = 7 if cid == 'DA_TheGoldenDragon' else 6
        p.rounds_fought = 4
        extra = 'DA_BoxingLessons' if cid != 'DA_BoxingLessons' else 'DA_TonsOfStatsI'
        for choice in (extra, cid):
            p.augment_offers = [choice]
            game.select_augment(p, 0)
        rule = augments.CATALOG[cid]['rule']
        state = p.augment_state[cid]
        p.hp = 80
        p.rounds_fought += 3
        p.progress.update(gifts=50, pentakill_executions=1, bling=30)
        # Put the first holder on the bench until the other champions are deployed.
        team = checks.lineup(cid, 6, False)
        p.slots[:28] = [None] * 28
        slots = []
        for i, spec in enumerate(team):
            row, col = spec['position']
            slots.append(row * 7 + col)
            unit = Unit(spec, 1, str(i))
            piece = Piece(f'holder{i}', unit.cid, unit.star, unit.items)
            if i == 0 and rule['kind'] == 'fourcing':
                piece = next(u for _, u in p.bench if u.uid == state['champion_uid'])
                piece.items = unit.items
            elif i == 0:
                p.slots[36] = piece
            else:
                p.slots[slots[i]] = piece
            if i == 0:
                holder = piece
                gear, holder.items = holder.items, []
        if rule['kind'] == 'dummy':
            p.progress['dummy_positions'] = {cid: 13}
        if 'bias_uids' in rule['requires']:
            p.progress['bias_uids'] = [holder.uid]
        for field in ('interest_by_unit', 'unit_combats', 'takedowns_by_unit'):
            state[field] = {f'holder{i}': i + 1 for i in range(len(team))}
        state['permanent_health_by_unit'] = {holder.uid: rule['params'].get('hp', 0)}
        state['takedowns'] = 2
        game.move_piece(p, p.slots.index(holder), slots[0])
        for item in gear:
            p.items.append(item)
            game.equip(p, len(p.items) - 1, slots[0])
        order = sorted(range(len(team)), key=slots.__getitem__)
        self.assertIs(p.board[order.index(0)][1], holder)
        # Double Up teammate history is supplied externally in base research mode.
        if 'received_uids' in rule['requires']:
            state['combat_context'] = {'received_uids': [f'1:{order.index(0)}']}
        if 'partner_active_traits' in rule['requires']:
            state['combat_context'] = {'partner_active_traits': ['DA_Jazz19']}
        picks = game.combat_augments(p, 1)
        self.assertEqual([pick['id'] for pick in picks], [extra, cid])
        enemy = board('Prodigy', size=6) if rule['kind'] == 'statues' else board('Jazz', size=5)
        teams = [enemy, game.combat_board(p)]
        active = Combat(teams, seed=77, stage=4, augments=[[], picks])
        self.assertNotIn(cid, active.augment_runtime[0])
        if cid[3:] in CHANGES:
            control = Combat(teams, seed=77, stage=4, augments=[[], picks[:1]])
            self.assertEqual(len(active.living(1)), len(order))
            stat, amounts, recipients = CHANGES[cid[3:]]
            for i, before, after in zip(order, control.living(1), active.living(1)):
                amount = amounts[i] if isinstance(amounts, tuple) else amounts
                self.assertAlmostEqual(value(after, stat) - value(before, stat),
                                       amount if i in recipients else 0, msg=after.uid)
        else:
            units = augments.units(active, 1)
            kind = rule['kind']
            if kind == 'dummy':
                dummy = active.living(1)[-1]
                self.assertEqual(dummy.pos, (5, 0))
                self.assertEqual(dummy.kernel_state['augment_dummy'], rule['params']['mode'])
            elif kind == 'lucky_gloves':
                gloves = units[order.index(0)]
                self.assertEqual(len(gloves.items), 3)
                self.assertLessEqual(set(gloves.items[1:]), set(augments.recommended(gloves)))
            elif kind == 'infinity_shield':
                self.assertEqual({i for i, u in zip(order, units) if u.shields}, {0, 1, 2})
            else:
                self.assertFalse(active.run()['truncated'])
                original = [units[order.index(i)] for i in range(len(order))]
                checks.TeamAugmentTests.check_effect(self, active, 1, cid, kind, original, picks[1]['state'])


for augment in sorted(augments.COMBAT_IDS - set(HEROES.values())):
    setattr(AugmentTransfer, 'test_' + augment, lambda self, cid=augment: self.transfer(cid))
