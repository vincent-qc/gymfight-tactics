"""Board comparison boundaries and one real before/after behavior correction."""
from copy import deepcopy
import importlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from env.combat.engine import simulate
from training.compare import compare, validate_reference
from env.tests.test_combat import spec
from training.runner import ROOT, STORE, compare_previous, readiness, run, save, freeze


def replay(units, t=3.7):
    return {'snapshots': [{'t':t,'units':units}], 'truncated':False,
            'resolution':'elimination'}


def actor(uid='0:0', team=0, **values):
    return {'id':uid,'team':team,'champion':'DA_Sett19','alive':True,'hp':400,
            'mana':10,'shield':0,'position':[3,3],**values}


class BoardTrainerTests(unittest.TestCase):
    def test_arbitrary_timestamps_partial_counts_nulls_and_signed_errors(self):
        ref={'unit_map':{'sett':'0:0'},'snapshots':[{'t':3.7,
             'units':[{'id':'sett','hp':500,'mana':None}],
             'teams':{'0':{'count':{'min':1,'max':None},'champions':['DA_Sett19'],'partial':True}}}]}
        got=compare(replay([actor(),actor('0:1')]),ref)
        self.assertEqual(got['mismatches'],1)
        self.assertEqual(got['comparisons'][0]['delta'],-100)
        self.assertEqual(len(got['comparisons']),3)
        self.assertEqual(got['first_mismatch']['t'],3.7)

    def test_bounds_have_no_midpoint_penalty_and_missing_units_are_not_dead(self):
        ref={'snapshots':[{'t':3.7,'units':[{'id':'0:0','hp':{'min':300,'max':500}},{'id':'unmapped','alive':False}]}]}
        got=compare(replay([actor()]),ref)
        self.assertTrue(got['comparisons'][0]['equal'])
        self.assertFalse(got['comparisons'][1]['equal'])
        self.assertIsNone(got['comparisons'][1]['simulation'])

    def test_summons_count_as_actors_but_not_as_champion_roster(self):
        units=[actor(),actor('0:1',mechanics={'kernel':{'summon':True}})]
        ref={'snapshots':[{'t':3.7,'teams':{'0':{'count':2,'champions':['DA_Sett19']}}}]}
        self.assertEqual(compare(replay(units),ref)['mismatches'],0)
        ref['snapshots'][0]['teams']['0']['champions']=['DA_Sett19','DA_Sett19']
        self.assertEqual(compare(replay(units),ref)['mismatches'],1)

    def test_terminal_carry_forward_but_no_future_from_truncation(self):
        ref={'snapshots':[{'t':12.3,'teams':{'0':{'count':1}}}]}
        result=replay([actor()])
        self.assertEqual(compare(result,ref)['mismatches'],0)
        result.update(truncated=True,resolution='simulation_limit')
        with self.assertRaisesRegex(ValueError,'No aligned'):compare(result,ref)

    def test_invalid_labels_fail_instead_of_a_zero_loss(self):
        bad=[{'t':1,'teams':{'0':{'count':False}}},{'t':1,'units':[{'id':'0:0','hp':{'min':50,'max':10}}]},
             {'t':1,'units':[{'id':'0:0','mana':None}]},{'t':float('nan'),'teams':{'0':{'count':1}}},
             {'t':1,'units':[{'id':'0:0','position':[8,0]}]}]
        for frame in bad:
            with self.subTest(frame=frame),self.assertRaises(ValueError):validate_reference({'snapshots':[frame]})

    def test_before_after_rejects_changed_data_seeds_and_comparator(self):
        base={'method':'board_snapshots','comparison_sha256':'a','dataset_sha256':'b','seeds':[0],
              'baseline_sha256':'c','env_sha256':'d','summary':{'failed':0},
              'cases':[{'id':'fight','loss':1,'status':'compared'}]}
        candidate=deepcopy(base);candidate['cases'][0]['loss']=.5
        self.assertEqual(compare_previous(candidate,base)['status'],'improved')
        for key,value in [('dataset_sha256','new'),('seeds',[1]),('comparison_sha256','new')]:
            changed=deepcopy(candidate);changed[key]=value
            with self.assertRaises(ValueError):compare_previous(changed,base)

    def test_blocked_evidence_never_starts_a_worker(self):
        case={'schema_version':1,'id':'blocked','source':{'kind':'video','uri':'https://example.com','set':19},
              'boards':None,'modifiers':{'reviewed':False},'snapshots':[{'t':5,'teams':{'0':{'count':2}}}]}
        self.assertTrue(readiness(case))
        with tempfile.TemporaryDirectory() as tmp,patch('env.lib.process.execute') as execute:
            folder=Path(tmp);save(folder/'case.data.json',case)
            report=run([folder/'case.data.json'],folder/'run',seeds=[0])
            self.assertEqual(report['status'],'no_eligible_data')
            self.assertEqual(report['summary']['blocked'],1)
            self.assertIsNone(report['summary']['mean_loss']);execute.assert_not_called()

    def test_current_store_and_evidence_are_at_project_root(self):
        self.assertEqual(STORE, ROOT.parent/'data')
        self.assertTrue((STORE/'baseline/manifest.data.json').is_file())
        def strings(value):
            if isinstance(value,str):yield value
            elif isinstance(value,list):
                for item in value:yield from strings(item)
            elif isinstance(value,dict):
                for item in value.values():yield from strings(item)
        paths=list((STORE/'cases').glob('*.data.json'))+list((STORE/'evidence/annotations').glob('*.data.json'))
        receipt = STORE/'evidence/retired_media.data.json'
        retired = {row['path'] for row in json.loads(receipt.read_text())['files']} if receipt.exists() else set()
        for path in paths:
            for value in strings(json.loads(path.read_text())):
                self.assertFalse(value.startswith('experiments/'))
                self.assertFalse(value.startswith('/Users/'))
                if value.startswith('data/'):
                    target=(ROOT.parent/value).resolve()
                    self.assertTrue(target.is_relative_to(ROOT.parent/'data'))
                    if value.startswith('data/videos/') and not target.exists():
                        self.assertIn(value, retired)
                    else:
                        self.assertTrue(target.is_file(),value)

    def test_collection_interval_is_configurable_and_keeps_terminal_time(self):
        from training.collect import sample_times
        self.assertEqual(sample_times(12.3),[0,5,10,12.3])
        self.assertEqual(sample_times(3.5,1),[0,1,2,3,3.5])
        self.assertEqual(sample_times(5,2),[0,2,4,5])
        for interval in (0,-1,True,float('nan'),1e-300):
            with self.subTest(interval=interval),self.assertRaises(ValueError):sample_times(45,interval)

    def new_collection(self):
        return {'schema_version':2,'id':'new_collection','source':{'kind':'video','set':19,'uri':'https://example.com/game'},
                'collection':{'interval_seconds':2},'boards':[[spec()],[spec()]],
                'augments':{'0':[],'1':[]},'modifiers':{'reviewed':True,'unmodeled_effects':False},
                'snapshots':[{'t':2,'terminal':True,'units':[{'id':'0:0','alive':True,'position':[3,3]},
                                                                        {'id':'1:0','alive':False,'position':[4,3]}]}]}

    def test_midcombat_item_gain_is_blocked_before_worker_and_data_retained(self):
        from training.runner import item_additions
        case = self.new_collection()
        case['snapshots'][0]['units'][0]['items'] = ['DA_Component_NegatronCloak']
        frozen = deepcopy(case)
        self.assertEqual(item_additions(case), [{'t': 2, 'unit': '0:0', 'items': ['DA_Component_NegatronCloak']}])
        self.assertTrue(any('item-added' in reason for reason in readiness(case)))
        with tempfile.TemporaryDirectory() as tmp, patch('env.lib.process.execute') as execute:
            folder = Path(tmp)
            save(folder / 'case.data.json', case)
            report = run([folder / 'case.data.json'], folder / 'run', seeds=[0])
            self.assertEqual(report['summary']['blocked'], 1)
            execute.assert_not_called()
            self.assertEqual(json.loads((folder / 'case.data.json').read_text()), frozen)

    def test_item_added_tag_blocks_even_when_inventory_is_unknown(self):
        case = self.new_collection()
        case['tags'] = ['item-added']
        self.assertTrue(any('item-added' in reason for reason in readiness(case)))

    def test_unchanged_starting_items_unknown_inventory_and_removals_are_allowed(self):
        from training.runner import item_additions
        case = self.new_collection()
        case['boards'][0][0]['items'] = ['DA_Component_NegatronCloak']
        case['snapshots'][0]['units'][0]['items'] = ['DA_Component_NegatronCloak']
        self.assertEqual(readiness(case), [])
        case['snapshots'][0]['units'][0]['items'] = None
        self.assertEqual(item_additions(case), [])
        case['snapshots'][0]['units'][0]['items'] = []
        self.assertEqual(readiness(case), [])

    def test_new_collection_keeps_side_tags_and_flags_unsupported_augments(self):
        case=self.new_collection();self.assertEqual(readiness(case),[])
        case['augments']['1']=[{'id':'test_augment','name':'Observed augment','combat':True,'evidence':['icon.jpg']}]
        reasons=readiness(case)
        self.assertTrue(any('Team 1 combat augment is not simulated: test_augment' in reason for reason in reasons))
        self.assertEqual(case['augments']['1'][0]['combat'],True)
        case['augments']['1'][0]['combat']=False;self.assertEqual(readiness(case),[])
        case['augments']['1']=None;self.assertTrue(any('Team 1 augment selections are unknown' in x for x in readiness(case)))
        case.pop('augments')
        with self.assertRaisesRegex(ValueError,'sides 0 and 1'):readiness(case)

    def test_comparator_fingerprint_includes_shared_geometry(self):
        from training.runner import comparator_sha256
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'training').mkdir()
            (root / 'env/lib').mkdir(parents=True)
            scorer = root / 'training/compare.py'
            geometry = root / 'env/lib/hex.py'
            scorer.write_text('scorer-v1')
            geometry.write_text('geometry-v1')
            with patch('training.runner.PROJECT', root):
                before = comparator_sha256()
                geometry.write_text('geometry-v2')
                self.assertNotEqual(comparator_sha256(), before)
                before = comparator_sha256()
                scorer.write_text('scorer-v2')
                self.assertNotEqual(comparator_sha256(), before)

    def test_readiness_blocks_noncanonical_champion_before_worker(self):
        case = self.new_collection()
        case['boards'][0][0]['champion'] = 'DA_Seraphine19'
        self.assertTrue(any('canonical catalog ID' in reason for reason in readiness(case)))
        case['boards'][0][0]['champion'] = 'DA_Seraphine19_Indie'
        self.assertEqual(readiness(case), [])

    def test_readiness_checks_t0_global_against_local_with_actor_mapping(self):
        case = self.new_collection()
        case['unit_map'] = {'observed_sett': '0:0'}
        case['snapshots'].insert(0, {'t': 0, 'units': [
            {'id': 'observed_sett', 'position': [3, 3]},
            {'id': '1:0', 'position': [4, 3]}]})
        self.assertEqual(readiness(case), [])
        case['boards'][0][0]['position'] = [3, 3]
        self.assertTrue(any('t=0 global position' in reason for reason in readiness(case)))
        case['snapshots'][0]['units'][0]['position'] = None
        self.assertEqual(readiness(case), [])

    def test_readiness_rejects_global_coordinates_in_starting_board(self):
        case = self.new_collection()
        case['boards'][1][0]['position'] = [4, 3]
        self.assertTrue(any('local row 0..3' in reason for reason in readiness(case)))

    def test_supported_combat_augment_reaches_actual_frozen_worker(self):
        case=self.new_collection();case['source']['kind']='synthetic'
        case['boards'][0][0]['items']=['DA_ProtectorsVow']
        case['augments']['0']=[{'id':'DA_PromisedProtection','combat':True,'evidence':['icon.jpg']}]
        self.assertEqual(readiness(case),[])
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);save(folder/'case.data.json',case)
            report=run([folder/'case.data.json'],folder/'run',seeds=[0])
            self.assertEqual(report['status'],'compared')
            row=report['cases'][0]['runs'][0]
            result=json.loads(Path(row['replay']).read_text())
            self.assertEqual(result['augments'][0][0]['id'],'DA_PromisedProtection')
            self.assertTrue(any(e['rule_id'].startswith('augments.DA_PromisedProtection.') for e in result['events']))
        case['augments']['0'][0]['combat']=False
        self.assertTrue(any('classification conflicts' in reason for reason in readiness(case)))

    def test_supported_augment_missing_required_context_stays_blocked(self):
        from training.collect import combat_augments
        from env.combat.augments import CATALOG
        self.assertEqual(combat_augments({'schema_version':1,'augments':None}),[[],[]])
        cid=next(cid for cid,row in CATALOG.items() if row.get('rule',{}).get('requires')
                 and row['rule']['kind']!='hero')
        case=self.new_collection();case['augments']['0']=[{'id':cid,'combat':True}]
        self.assertTrue(any('requires state.' in reason for reason in readiness(case)))

    def test_new_collection_requires_all_tracks_and_terminal_positions(self):
        case=self.new_collection();self.assertEqual(readiness(case),[])
        case['snapshots'][0]['units'].pop()
        self.assertTrue(any('lacks tracked units' in x for x in readiness(case)))
        case=self.new_collection();case['snapshots'][0]['units'][1].pop('position')
        self.assertTrue(any('position or explicit null' in x for x in readiness(case)))
        case['snapshots'][0]['units'][1]['position']=None
        self.assertEqual(readiness(case),[])
        case['snapshots'][0]['terminal']=False
        self.assertTrue(any('terminal board' in x for x in readiness(case)))

    def test_neeko_requires_known_permanent_ap_without_inventing_zero(self):
        case = self.new_collection()
        case['boards'][1][0]['champion'] = 'DA_Neeko19'
        for value in [None, -1, True, float('nan'), float('inf')]:
            case['boards'][1][0]['state'] = {'permanent_ap_percent': value}
            self.assertTrue(any('Neeko requires known' in r for r in readiness(case)))
        for value in [0, .05]:
            case['boards'][1][0]['state'] = {'permanent_ap_percent': value}
            self.assertEqual(readiness(case), [])

    def test_explicit_collection_ineligibility_blocks_worker(self):
        case = self.new_collection()
        case['comparison'] = {'eligible': False, 'reasons': ['missing history']}
        frozen = deepcopy(case)
        with tempfile.TemporaryDirectory() as tmp, patch('env.lib.process.execute') as execute:
            folder = Path(tmp)
            save(folder / 'case.data.json', case)
            report = run([folder / 'case.data.json'], folder / 'run', seeds=[0])
            self.assertEqual(report['summary']['blocked'], 1)
            execute.assert_not_called()
        self.assertEqual(case, frozen)

    def test_dead_unit_position_is_compared_not_only_survivors(self):
        ref={'snapshots':[{'t':3.7,'units':[{'id':'1:0','alive':False,'position':[4,4]}]}]}
        got=compare(replay([actor('1:0',1,alive=False,position=[4,3])]),ref)
        self.assertEqual(got['mismatches'],1)
        self.assertEqual(got['first_mismatch']['field'],'position')
        self.assertEqual(got['first_mismatch']['error'],1)

    def test_real_worker_before_after_and_fixed_facts(self):
        # Synthetic evidence tests the trainer, not the real game's timing.
        ziggs=importlib.import_module('env.combat.champions.da_ziggs19')
        boards=[[{**spec('DA_Ziggs19'),'state':{'mana':50}}],[spec('DA_Alistar19',3)]]
        with patch.dict(ziggs.PLAN,{'effect_seconds':.2}):
            target=next(u for u in simulate(boards,seed=0,traits=False,max_time=.45,snapshot_interval=.05)['snapshots'][-1]['units'] if u['id']=='1:0')
        case={'schema_version':1,'id':'synthetic_correction','source':{'kind':'synthetic','uri':'test://board-comparison','set':19},
              'boards':boards,'config':{'traits':False,'max_time':2},
              'modifiers':{'reviewed':True,'combat_augments':False,'unmodeled_effects':False},
              'snapshots':[{'t':.45,'units':[{'id':'1:0','hp':target['hp']}]}]}
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);source=folder/'model/env'
            freeze(ROOT,folder/'model')
            save(folder/'case.data.json',case)
            before=run([folder/'case.data.json'],folder/'before',seeds=[0],source=source)
            self.assertEqual(before['status'],'compared')
            self.assertGreater(before['summary']['mean_loss'],0)
            path=source/'combat/champions/da_ziggs19.py';original=path.read_text()
            self.assertIn("'effect_seconds': 0.8",original)
            path.write_text(original.replace("'effect_seconds': 0.8","'effect_seconds': 0.2",1))
            after=run([folder/'case.data.json'],folder/'after',previous=folder/'before/report.data.json',seeds=[0],source=source)
            self.assertEqual(after['summary']['mean_loss'],0)
            self.assertEqual(after['before_after']['status'],'improved')
            self.assertIn('combat/champions/da_ziggs19.py',after['before_after']['changed_files'])
            self.assertIn("'effect_seconds': 0.8",(folder/'before/rules/env/combat/champions/da_ziggs19.py').read_text())
            self.assertIn('first_effect',[g['id']for g in after['cases'][0]['candidate_gaps']])
            path=source/'combat/champions/da_sona19.py';path.write_text(path.read_text().replace("{'health': 1000}","{'health': 1100}"))
            with self.assertRaisesRegex(ValueError,'fixed Set19 reference override'):
                run([folder/'case.data.json'],folder/'invalid',seeds=[0],source=source)

    def test_truncated_worker_is_a_failure_not_an_improvement(self):
        case={'schema_version':1,'id':'cutoff','source':{'kind':'synthetic','uri':'test://cutoff','set':19},
              'boards':[[spec()],[spec()]],'config':{'max_time':.1},
              'modifiers':{'reviewed':True,'combat_augments':False,'unmodeled_effects':False},
              'snapshots':[{'t':5,'teams':{'0':{'count':1}}}]}
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);save(folder/'case.data.json',case)
            report=run([folder/'case.data.json'],folder/'run',seeds=[0])
            self.assertEqual(report['status'],'failed')
            self.assertIsNone(report['summary']['mean_loss'])
            self.assertTrue(Path(report['cases'][0]['runs'][0]['execution']['log']).exists())


if __name__=='__main__':unittest.main()
