"""Reconstruct full-game fights from the saved inputs at the viewer's frame rate."""
from collections import Counter
import json
import unittest

from env.combat.engine import simulate
from env.game.engine import Match
from env.game.state import ARTIFACTS, CHAMPIONS, SOURCE_TO_ID
from env.tests.test_artifact_edges import CARRY, FIGHTER, GRANTS, IDS, MAGE, TANK
from env.tests.test_lineup_settlement import SCENARIOS, field
from training.loadouts import FRONT, MAGIC, PHYSICAL


def build_role(cid):
    role = CHAMPIONS[cid]['role_source']
    if 'Tank' in role:
        return TANK
    if 'Fighter' in role or 'Assassin' in role:
        return FIGHTER
    return MAGE if 'Magic' in role else CARRY


def matchups():
    # Rotate among the comps that actually field each champion. The single
    # artifact holder distinguishes different builds of the same team.
    comps = {cid: [] for cid in CHAMPIONS}
    for name, (_, teams) in SCENARIOS.items():
        for side, (front, back, *_) in enumerate(teams):
            for unit in (front + ' ' + back).split():
                cid = SOURCE_TO_ID['DA_' + unit.rstrip('*') + '19']
                comps[cid].append((name, side))
    used = Counter()
    for i, cid in enumerate(sorted(comps)):
        role = build_role(cid)
        pool = [IDS[k] for k, (holder, *_) in GRANTS.items() if holder == role]
        artifact = pool[used[role] % len(pool)]
        used[role] += 1
        name, side = comps[cid][i % len(comps[cid])]
        yield cid, name, side, artifact, i


class ReplayAccounting(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if {case[3] for case in matchups()} != set(ARTIFACTS):
            raise AssertionError('Review role coverage for the artifact catalog')

    def ledger(self, replay):
        attacks, casts, damage, packets = Counter(), Counter(), Counter(), Counter()
        events = replay['events']
        cursor = 0
        for frame in replay['snapshots']:
            while cursor < len(events) and events[cursor]['t'] <= frame['t']:
                event = events[cursor]
                cursor += 1
                uid = event['source']
                if event['kind'] == 'attack':
                    attacks[uid] += 1
                elif event['kind'] == 'cast':
                    casts[uid] += 1
                elif event['kind'] == 'damage':
                    damage[uid] += event['amount'] + event.get('shield_damage', 0)
                    packets[uid] += 1
            for unit in frame['units']:
                uid = unit['id']
                context = (frame['t'], uid, unit['champion'])
                self.assertEqual((unit['attacks'], unit['casts']), (attacks[uid], casts[uid]), context)
                # HP and shield packets round to 4 places, totals to 3.
                self.assertAlmostEqual(unit['damage_dealt'], damage[uid],
                                       delta=.000501 + .0001 * packets[uid], msg=context)
        self.assertEqual(cursor, len(events))

    def reconstruct(self, cid, name, side, artifact, index):
        level, teams = SCENARIOS[name]
        game = Match(329 + level, snapshot_interval=2, domain_randomization=True)
        game.stage = max(2, level - 4)
        for i, team in enumerate(teams):
            field(game, game.players[i], level, team, flip=i == side)
        player = game.players[side]
        slot, unit = next((s, u) for s, u in player.board if u.champion == cid)
        role = build_role(cid)
        choices = {TANK: FRONT, MAGE: MAGIC, CARRY: PHYSICAL,
                   FIGHTER: ('Bloodthirster', 'TitansResolve', 'HandOfJustice', 'SteraksGage')}[role]
        unit.items = [] if level < 5 else ['DA_' + choices[index % len(choices)]]
        player.items.append(artifact)
        game.equip(player, len(player.items) - 1, slot)
        saved = game.fight(*game.players[:2])
        args = dict(saved['input'], seed=saved['seed'], **saved['model_manifest']['config'])
        args['snapshot_interval'] = .25
        replay = simulate(**json.loads(json.dumps(args, allow_nan=False)))
        self.assertFalse(replay['truncated'])
        self.assertGreater(len(replay['snapshots']), len(saved['snapshots']))
        for k in ('duration', 'team_outcomes', 'active_traits', 'domain_randomization', 'survivors'):
            self.assertEqual(saved[k], replay[k], k)
        self.assertEqual(len(saved['events']), len(replay['events']))
        for original, restored in zip(saved['events'], replay['events']):
            self.assertEqual(original, restored)
        by_time = {frame['t']: frame for frame in replay['snapshots']}
        for frame in saved['snapshots']:
            self.assertEqual(frame, by_time[frame['t']])
        holder, = [u for u in replay['snapshots'][0]['units'] if artifact in u['items']]
        self.assertEqual((holder['champion'], holder['team']), (cid, side))
        self.assertTrue(any(e['source'] == holder['id'] and e['kind'] in ('attack', 'cast', 'damage')
                            for e in replay['events']))
        self.ledger(replay)


def scenario(*args):
    def test(self):
        self.reconstruct(*args)
    return test


for setup in matchups():
    setattr(ReplayAccounting, f'test_{setup[0]}_{setup[1]}', scenario(*setup))
