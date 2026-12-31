"""Checks for rule isolation, replay diagnostics, and candidate reproducibility."""
import importlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from unittest.mock import patch
from env.combat.engine import Combat, CHAMPIONS
from env.combat import items, traits
from env.combat.behavior import cast_plan, targets
from env.combat.state import make_state
from env.tests.test_combat import spec
from env.lib.version import model_manifest
from env.lib.paths import ROOT


class ArrangementTests(unittest.TestCase):
    def test_registered_rules_cover_catalogs(self):
        self.assertEqual(set(items.CATALOG), set(items.REGISTRY))
        self.assertEqual(set(traits.CATALOG), set(traits.REGISTRY))
        for cid, definition in CHAMPIONS.items():
            module = importlib.import_module(f"env.combat.champions.{definition['module']}")
            self.assertEqual(module.CHAMPION_ID, cid)
            for hook in ('on_start', 'on_cast', 'on_attack', 'on_tick',
                         'modify_incoming_damage', 'on_death', 'on_kill'):
                self.assertTrue(callable(getattr(module, hook)))
            for op in module.PLAN['cast'] + ([module.PLAN['passive']] if module.PLAN['passive'] else []):
                self.assertIn(op['scaling'], ('ap', 'ad_ratio', 'ad_percent', 'flat'))
                self.assertIsInstance(op['enabled'], bool)

    def test_mechanic_namespaces_and_input_are_independent(self):
        initial = {'foxfires': 9, 'mechanics': {'champion': {'stacks': [1]},
                   'items': {'stacks': 2}, 'traits': {'stacks': 3}}}
        state, flat = make_state(initial, {'foxfires': 'champion'})
        state['champion']['stacks'].append(4)
        self.assertEqual(initial['mechanics']['champion']['stacks'], [1])
        self.assertEqual(state['items']['stacks'], 2)
        self.assertEqual(state['traits']['stacks'], 3)
        flat['foxfires'] = 10
        self.assertEqual(state['champion']['foxfires'], 10)
        sim = Combat([[spec()], [spec()]], traits=False)
        owner = sim.units[0]
        owner.champion_state['private'] = 7
        sim.summon(owner, 'test')
        child = sim.units[-1]
        self.assertNotIn('private', child.champion_state)
        child.items_state['stacks'] = 5
        self.assertNotIn('stacks', owner.items_state)

    def test_orchestra_starts_with_independent_action_state(self):
        baron = spec('DA_BaronNashor19', items=['DA_Component_BFSword'])
        baron['state'] = {'private': 1}
        sim = Combat([[baron], [spec('DA_Alistar19', 3)]], traits=False)
        owner, target = sim.units
        owner.mana = 5
        owner.action_kind = 'cast'
        owner.target = target.uid
        owner.next_action = owner.attack_ready_at = 4
        owner.attack_generation = 7
        sim.invoke(owner, 'on_cast', target)
        children = sim.units[2:]
        self.assertEqual(len(children), 9)
        for child in children:
            self.assertEqual(child.mana, 0)
            self.assertIsNone(child.target)
            self.assertIsNone(child.action_kind)
            self.assertEqual((child.next_action, child.attack_ready_at), (sim.t, sim.t))
            self.assertEqual(child.attack_generation, 0)
            self.assertEqual(child.initial_items, [])
            self.assertEqual(child.initial_state, {})
            self.assertEqual(child.kernel_state['attack_limit'], 4)
        self.assertEqual(owner.attack_generation, 7)
        self.assertEqual(owner.initial_items, baron['items'])
        target.hp = target.stats['max_hp'] = 1e6
        owner.next_action = target.next_action = 100
        while sim.t < 25:
            sim.step()
        for child in children:
            self.assertEqual(child.attacks, 4)
            self.assertFalse(child.alive)
            self.assertAlmostEqual(child.stat('ad'), 35 * owner.stat('ad') / owner.base_ad)

    def test_attack_and_delayed_cast_causal_links(self):
        sim = Combat([[spec('DA_Jax19')], [spec('DA_Alistar19', 3)]], traits=False, max_time=3)
        sim.units[0].mana = sim.units[0].stat('max_mana')
        result = sim.run()
        events = result['events']
        self.assertEqual([e['id'] for e in events], list(range(len(events))))
        cast_damage = [e for e in events if e['kind'] == 'damage' and e['rule_id'].startswith('champions.DA_Jax19.')]
        self.assertTrue(cast_damage)
        for event in cast_damage:
            parent = events[event['parent_event_id']]
            self.assertEqual(parent['kind'], 'cast')
            self.assertEqual(parent['source'], event['source'])
            self.assertGreater(event['t'], parent['t'])
        attacks = [e for e in events if e['kind'] == 'damage' and e['label'] == 'attack']
        self.assertTrue(attacks)
        for event in attacks:
            self.assertEqual(events[event['parent_event_id']]['kind'], 'attack')
        for event in events:
            if event['parent_event_id'] is not None:
                self.assertLess(event['parent_event_id'], event['id'])

    def test_deferred_rule_restores_captured_context(self):
        sim = Combat([[spec()], [spec()]], traits=False)
        sim.later(.05, lambda: sim.emit('deferred'))
        with sim.rule('unrelated.rule', 0):
            sim.step()
            self.assertEqual(sim._rule_id, 'unrelated.rule')
        event = next(e for e in sim.events if e['kind'] == 'deferred')
        self.assertEqual(event['rule_id'], 'kernel.deferred')
        self.assertIsNone(event['parent_event_id'])

    def test_damage_trace_explains_mitigation_and_absorption(self):
        sim = Combat([[spec()], [spec()]], traits=False)
        a, b = sim.units
        a.stats.update(amp=0, crit=0)
        b.stats.update(armor=100, durability=0)
        sim.shield(b, 20)
        hp_before = b.hp
        lost = sim.damage(a, b, 100, 'physical', proc=False)
        event = sim.events[-1]
        self.assertEqual(lost, 50)
        calc = event['calculation']
        self.assertEqual(calc['raw'], 100)
        self.assertEqual(calc['resistance_multiplier'], .5)
        self.assertEqual(calc['shield_absorbed'], 20)
        self.assertEqual(calc['hp_after'], hp_before - 30)
        self.assertEqual(calc['overkill'], 0)
        sim.damage(a, b, 10000, 'true', proc=False)
        calc = next(e for e in reversed(sim.events) if e['kind'] == 'damage')['calculation']
        self.assertEqual(calc['resistance_multiplier'], 1)
        self.assertGreater(calc['overkill'], 0)

    def test_champion_damage_modifier_is_local_and_visible(self):
        sim = Combat([[spec()], [spec('DA_Kennen19')]], traits=False)
        a, b = sim.units
        with patch.object(b.module, 'modify_incoming_damage', lambda sim, unit, amount: amount - 13):
            sim.damage(a, b, 100, 'true', proc=False)
        calc = sim.events[-1]['calculation']
        self.assertEqual(calc['before_champion_rule'], 100)
        self.assertEqual(calc['after_champion_rule'], 87)
        self.assertEqual(calc['incoming_rule_id'], 'champions.DA_Kennen19.modify_incoming_damage')

    def test_item_holder_kill_hook_runs_once_and_has_ownership(self):
        sim = Combat([[spec(items=['DA_Deathblade', 'DA_Deathblade'])], [spec()]], traits=False)
        a, b = sim.units
        before = a.stat('ad')
        with patch.object(items.MODULES['DA_Deathblade'], 'on_kill_holder',
                          side_effect=lambda sim, unit, target: sim.buff(unit, 'ad', unit.base_ad * .1)) as handler:
            items.on_kill(sim, a, b)
        self.assertEqual(handler.call_count, 1)
        self.assertAlmostEqual(a.stat('ad') - before, a.base_ad * .1 * a.items_state.get('ad_multiplier',1))
        self.assertEqual(sim.events[-1]['rule_id'], 'items.DA_Deathblade.on_kill_holder')
        self.assertTrue(any(e['rule_id'] == 'items.DA_Deathblade.base_stats' for e in sim.events))

    def test_editable_scaling_and_condition_only_change_selected_operation(self):
        sim = Combat([[spec('DA_Jax19')], [spec('DA_Alistar19', 3)]], traits=False)
        u, target = sim.units
        op = deepcopy(u.module.PLAN['cast'][0])
        # Exercise scaling with a synthetic packet, independent of fitted coefficients.
        op['values'] = [200., 300., 480.]
        u.stats['ap'] = 200
        cast_plan(sim, u, target, {'cast': [op]})
        event = next(e for e in reversed(sim.events) if e['kind'] == 'damage')
        self.assertEqual(event['calculation']['raw'], 400)
        evaluation = next(e for e in sim.events if e['kind'] == 'rule_evaluation')
        op['values'][0] = 1
        self.assertEqual(evaluation['parameters']['values'][0], 200)
        op['enabled'] = False
        count = len(sim.events)
        cast_plan(sim, u, target, {'cast': [op]})
        self.assertEqual(len(sim.events), count)
        op.update(enabled=True, scaling='flat')
        cast_plan(sim, u, target, {'cast': [op]})
        self.assertEqual(next(e for e in reversed(sim.events) if e['kind']=='damage')['calculation']['raw'], 1)

    def test_area_origin_is_explicit(self):
        sim = Combat([[spec()], [spec(pos=[0, 0]), spec(pos=[3, 6])]], traits=False)
        u, near, far = sim.units
        u.pos = (3, 0)
        near.pos = (4, 0)
        far.pos = (7, 6)
        op = {'targets': 'area', 'radius': 1, 'origin': 'caster'}
        self.assertEqual(targets(sim, u, far, op), [near])
        op['origin'] = 'target'
        self.assertEqual(targets(sim, u, far, op), [far])
        op['origin'] = 'unknown'
        with self.assertRaises(ValueError):
            targets(sim, u, far, op)

    def test_snapshots_do_not_share_rule_state(self):
        sim = Combat([[spec()], [spec()]], traits=False)
        u = sim.units[0]
        u.champion_state['nested'] = {'hits': [1]}
        sim.capture()
        u.champion_state['nested']['hits'].append(2)
        self.assertEqual(sim.snapshots[-1]['units'][0]['mechanics']['champion']['nested']['hits'], [1])
        self.assertEqual(sim.snapshots[-1]['units'][0]['counters']['nested']['hits'], [1])

    def test_version_covers_rules_data_and_configuration(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)/'env'
            root.mkdir()
            (root.parent / 'data/rules').mkdir(parents=True)
            (root / 'rules.py').write_text('DAMAGE = 1\n')
            (root.parent / 'data/rules/stats.data.json').write_text('{"ad":1}')
            config = {'dt': .05}
            first = model_manifest(config, root)['sha256']
            nested = root.parent / 'data/runs/oldrules/env'
            nested.mkdir(parents=True)
            (nested / 'combat.py').write_text('STALE_RULE = 99\n')
            (root.parent / 'data/cases').mkdir()
            (root.parent / 'data/cases/observation.data.json').write_text('{"t":5}')
            self.assertEqual(first, model_manifest(config, root)['sha256'])
            (root / 'readme.md').write_text('documentation only')
            self.assertEqual(first, model_manifest(config, root)['sha256'])
            self.assertNotEqual(first, model_manifest({'dt': .1}, root)['sha256'])
            (root / 'rules.py').write_text('DAMAGE = 2\n')
            second = model_manifest(config, root)['sha256']
            self.assertNotEqual(first, second)
            (root.parent / 'data/rules/stats.data.json').write_text('{"ad":2}')
            self.assertNotEqual(second, model_manifest(config, root)['sha256'])
        sim = Combat([[spec()], [spec()]], traits=False, max_time=.05)
        result = sim.run()
        self.assertEqual(result['input']['boards'], [[spec()], [spec()]])
        self.assertEqual(result['model_sha256'], result['model_manifest']['sha256'])

    def test_replay_is_independent_of_python_hash_seed(self):
        script = """import json,hashlib
from pathlib import Path
from env.combat import simulate
boards=json.loads(Path('data/examples/teamfight.data.json').read_text())['boards']
r=simulate(boards,seed=5,max_time=1)
print(hashlib.sha256(json.dumps(r,sort_keys=True).encode()).hexdigest())
"""
        outputs = []
        for seed in ('0', '1', '22'):
            process = subprocess.run([sys.executable, '-c', script], cwd=ROOT.parent,
                env={**os.environ, 'PYTHONHASHSEED': seed, 'PYTHONDONTWRITEBYTECODE': '1'},
                capture_output=True, text=True, check=True, timeout=30)
            outputs.append(process.stdout)
        self.assertEqual(len(set(outputs)), 1)


if __name__ == '__main__':
    unittest.main()
