"""Offline repair invariants. No video files or model credentials required."""
import ast
from dataclasses import asdict
from pathlib import Path
from types import SimpleNamespace
import json
import tempfile
import unittest
from unittest.mock import patch

from training.repair.local import Effect, PROFILES, bounds, climb, focus
from training.repair.models import Model
from training.repair.panel import broadcast, load
from training.repair.replay import inputs
from training.repair.scores import brier, crps, disagreement, score
from training.repair.search import Search, ask, select
from training.runner import ROOT, save


class RepairTests(unittest.TestCase):
    def test_local_effect_preserves_all_other_plan_fields(self):
        for cid in ('DA_Gragas19', 'DA_Senna19'):
            source = (ROOT / 'combat/champions' / (PROFILES[cid]['module'] + '.py')).read_text()
            lo, base, hi = bounds(cid)
            self.assertEqual(Effect(cid, base).render(source), source)
            def plan(code):
                return ast.literal_eval(next(n.value for n in ast.parse(code).body
                                             if isinstance(n, ast.Assign) and n.targets[0].id == 'PLAN'))
            self.assertEqual(plan(Effect(cid, lo).render(source)), dict(plan(source), effect_seconds=lo))
            with self.assertRaises(ValueError):
                Effect(cid, hi + .01).render(source)
            with self.assertRaises(ValueError):
                Effect('DA_19_Ahri', .4).render(source)

    def test_local_search_ignores_sourced_hits_and_keeps_ties(self):
        cid = 'DA_Gragas19'
        train = {'fight': {'boards': [[{'champion': 'DA_19_Ahri'}], [{'champion': cid}]]}}
        self.assertEqual(focus(train, None), cid)
        for other in ('DA_19_Ahri', 'DA_Senna19'):
            with self.assertRaises(ValueError):
                focus(train, other)
        lo, base, _ = bounds(cid)
        self.assertEqual(climb(cid, 2, lambda m: 0), Effect(cid, base))
        self.assertAlmostEqual(climb(cid, 2, lambda m: m.effect_seconds).effect_seconds, lo)

    def test_compilation_is_bounded_and_preserves_current_baseline(self):
        engine = (ROOT / 'combat/engine.py').read_text()
        self.assertEqual(Model().render(engine), engine)
        for chase in ('range', 'constant', 'attack_period'):
            for order in ('shuffle', 'fast_first', 'short_first'):
                code = Model(chase, order, .15, .30).render(engine)
                compile(code, '<experiment>', 'exec')
                self.assertIn('retarget_before_chase', code)
                self.assertIn('u.next_action=self.t+0.3/', code)
        with self.assertRaises(ValueError):
            Model().render('different simulator')
        for kwargs in ({'order': 'unknown'}, {'step': 0}, {'delay': float('nan')}, {'delay': True}):
            with self.assertRaises(ValueError):
                Model(**kwargs)

    def test_distribution_scores_prefer_correct_probabilities(self):
        # Over two equally likely outcomes, always predicting left gets the
        # same raw disagreement but double the Brier loss of the correct model.
        for samples, total in [([0, 0], 2.), ([0, 1], 1.)]:
            self.assertEqual(sum(brier(samples, y) for y in [0, 1]), total)
        self.assertEqual(crps([0, 10], 5), 2.5)
        self.assertEqual(crps([2, 2, 2], 2), 0)
        self.assertEqual(brier([None, None], 0), 2)

    def test_measured_fields_and_unknown_winner(self):
        case = {'boards': [[{}], [{}]], 'snapshots': [
            {'t': 1., 'terminal': True, 'units': [
                {'id': '0:0', 'position': [1, 0], 'hp': {'min': 300}, 'alive': True, 'mana': None},
                {'id': '1:0', 'alive': None}]}]}
        replays = [{'snapshots': [{'t': 1., 'units': [
            {'id': '0:0', 'alive': True, 'position': [i, 0], 'hp': 350}]}], 'winner': 0} for i in (1, 2)]
        result = score(case, replays)
        self.assertEqual(result['by_field'], {'hp': 0., 'alive': 0., 'position': .5})
        self.assertIsNone(result['winner_brier'])
        self.assertEqual(result['first_mismatch'][1]['field'], 'position')

    def test_selection_sees_no_future_labels(self):
        raw = {'boards': [[], []], 'config': {'item_events': ['secret'], 'stage': 3, 'max_time': 11},
               'snapshots': ['secret'], 'source': {'uri': 'secret'}}
        self.assertEqual(inputs(raw, True), {'boards': [[], []], 'combat_tags': [[], []], 'config': {'stage': 3}})
        a, b = {'0:0': [[1], [1]]}, {'0:0': [[2], [2]]}
        self.assertEqual(disagreement([a, a]), 0)
        self.assertEqual(disagreement([a, b]), 1)
        class Forecast:
            def run(self, model, pool, opening):
                return {'low': a, 'high': a if model == Model() else b}
        selected, _ = select(Forecast(), {'low': {}, 'high': {}}, 1, True, 0)
        self.assertEqual(list(selected), ['high'])

    def test_broadcast_identity_and_holdout(self):
        self.assertEqual(broadcast('https://www.twitch.tv/videos/123?t=3s'), 'tv_123')
        self.assertEqual(broadcast('https://youtu.be/abc?t=1'), broadcast('https://youtube.com/watch?v=abc'))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'case.data.json'
            for uri, split in [('https://www.twitch.tv/videos/2954056092?t=1', 'train'),
                               ('https://example.org/foo', 'holdout')]:
                save(path, {'id': 'fight', 'source': {'uri': uri, 'split': split}})
                with self.assertRaisesRegex(ValueError, 'training broadcasts'):
                    load([path], ['tv_123'], 'midpoint')

    def test_agent_output_is_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            reply = {'proposals': [{'model': asdict(Model(order='fast_first')), 'reason': 'ordering'}]}
            with patch('training.repair.search.subprocess.run') as run:
                run.return_value.stdout = json.dumps(reply)
                models, _ = ask(out / 'adapter', {'limit': 1}, out, 0)
                self.assertEqual(models[0].order, 'fast_first')
                reply['proposals'][0]['model']['order'] = 'injected()'
                run.return_value.stdout = json.dumps(reply)
                with self.assertRaises(ValueError):
                    ask(out / 'adapter', {'limit': 1}, out, 1)

    def test_joint_search_beats_single_axis_and_keeps_paired_data(self):
        class Surface:
            def run(self, model, cases):
                loss = abs(model.delay - .4) + (model.chase != 'range')
                return {k: {'loss': loss, 'distribution': loss, 'first_mismatch': [None],
                            'winner_brier': None, 'winner_accuracy': None, 'mismatches': 0} for k in cases}
        with tempfile.TemporaryDirectory() as tmp:
            lab = Surface()
            lab.output = Path(tmp)
            for method, expected in [('frozen', 1.15), ('numerical', 1), ('structural', .15), ('gsim', 0)]:
                args = SimpleNamespace(method=method, width=2, beam=2, rounds=2, polls=1,
                                       agent=None, objective='loss')
                search = Search(lab, {'x': {}, 'y': {}}, args)
                self.assertAlmostEqual(search.objective(search.run()), expected)
                self.assertTrue(all(set(rows) == {'x', 'y'} for rows in search.rows.values()))

    def test_prior_never_imports_validation_or_changed_labels(self):
        from training.repair.prior import previous
        from training.runner import digest
        selected = {'old': {'t': 2}, 'new': {'t': 3}}
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            save(folder / 'training-index.data.json', {
                'env_sha256': 'abc', 'cases': {'old': digest(selected['old'])}})
            save(folder / 'ledger.data.json', [
                {'model': asdict(Model(delay=x)), 'rows': {'old': {'loss': x}}} for x in [.4, .2]])
            self.assertEqual(previous(folder, selected, 'abc', 'loss', 2), [Model(delay=.2)])
            with self.assertRaises(ValueError):
                previous(folder, selected, 'def', 'loss', 2)
            with self.assertRaises(ValueError):
                previous(folder, {'old': {'t': 1}}, 'abc', 'loss', 2)

    def test_sparse_capture_matches_reference_on_off_grid_and_terminal_times(self):
        from env import simulate
        from training.repair.worker import SparseCombat
        from training.compare import frame_at
        boards = [[{'champion': 'DA_Sett19', 'position': [3, 0]}],
                  [{'champion': 'DA_Ziggs19', 'position': [3, 0]}]]
        times = [.17, .525, 1.33]
        kwargs = dict(seed=5, max_time=3, snapshot_interval=.05, traits=False)
        full = simulate(boards, **kwargs)
        sparse = SparseCombat(boards, times=times, **kwargs).run()
        self.assertLess(len(sparse['snapshots']), len(full['snapshots']))
        self.assertEqual(sparse['events'], full['events'])
        self.assertEqual(sparse['snapshots'][-1], full['snapshots'][-1])
        for t in times:
            self.assertEqual(frame_at(sparse, t), frame_at(full, t))

    def test_paired_regressions_visible_even_if_mean_improves(self):
        from training.repair.scores import comparison
        def result(x):
            return {'loss': x, 'distribution': x, 'mismatches': 0,
                    'winner_brier': None, 'winner_accuracy': None}
        panel = comparison({'a': result(.5), 'b': result(.5)}, {'a': result(.2), 'b': result(.6)})
        self.assertLess(panel['after']['loss'], panel['before']['loss'])
        self.assertEqual(panel['loss'], {'improved': ['a'], 'regressed': ['b']})
        self.assertEqual(panel['winner_brier']['regressed'], [])

    def test_valid_case_panel_and_alias_deduplication(self):
        def case(cid, video):
            return {'id': cid, 'source': {'kind': 'video', 'uri': 'https://twitch.tv/videos/' + video,
                                          'round': '2-1', 'game_id': 'g' + video},
                    'config': {}, 'snapshots': []}
        first, other = case('first', '1'), case('other', '2')
        with tempfile.TemporaryDirectory() as tmp, patch('training.repair.panel.readiness', return_value=[]):
            path = Path(tmp) / 'cases.data.json'
            save(path, {'first': first, 'other': other})
            train, dev = load([path], ['tv_2'], 'midpoint')
            self.assertEqual(list(train), ['first'])
            self.assertEqual(list(dev), ['other'])
            dupe = case('dupe', '1')
            dupe['source']['uri'] += '?t=7s'
            save(path, {'first': first, 'other': other, 'dupe': dupe})
            with self.assertRaisesRegex(ValueError, 'duplicate'):
                load([path], ['tv_2'], 'midpoint')


class EndingBoardTests(unittest.TestCase):
    def setUp(self):
        self.units = [{'id': '0:0', 'alive': True, 'position': [2, 2]},
                      {'id': '1:0', 'alive': False, 'position': [3, 2]}]
        self.case = {'boards': [[{}], [{}]], 'snapshots': [
            {'terminal': True, 't': 2, 'units': self.units}]}

    def test_resolution_independent_of_duration_and_death_positions(self):
        from training.repair.scores import score
        final = [self.units[0], dict(self.units[1], position=[0, 0])]
        earlier = [self.units[0], dict(self.units[1], alive=True)]
        replay = {'snapshots': [{'t': 2, 'units': earlier}, {'t': 3, 'units': final}], 'winner': 0}
        result = score(self.case, [replay])
        self.assertGreater(result['loss'], 0)
        self.assertEqual(result['ending'], 0)
        self.assertEqual(result['exact_board'], 1)
        self.assertEqual(result['exact_survivors'], 1)

    def test_missing_extra_and_wrong_positions(self):
        from training.repair.scores import ending
        def result(*units):
            return ending(self.case, {'snapshots': [{'units': units}]})
        alive, dead = self.units
        moved = result(dict(alive, position=[2, 3]), dead)
        self.assertEqual((moved['exact_survivors'], moved['exact_board']), (1, 0))
        extra = result(alive, dead, dict(alive, id='0:1'))
        self.assertGreater(extra['ending'], moved['ending'])
        self.assertEqual(extra['extra'], ['0:1'])
        swapped = result(dict(alive, alive=False), dict(dead, alive=True))
        self.assertEqual(swapped['missing'], ['0:0'])
        self.assertEqual(swapped['survivor_errors'], 2)
        self.assertEqual(swapped['ending'], 1.)

    def test_unknowns_mapping_and_truncation(self):
        from training.repair.scores import ending
        replay = {'snapshots': [{'units': [dict(u) for u in self.units]}]}
        self.units[0].update(id='left', position=None)
        self.case['unit_map'] = {'left': '0:0'}
        self.assertEqual(ending(self.case, replay)['ending'], 0.)
        self.assertEqual(ending(self.case, dict(replay, truncated=True))['ending'], 1.)
        self.units[0]['alive'] = None
        self.assertIsNone(ending(self.case, replay))
