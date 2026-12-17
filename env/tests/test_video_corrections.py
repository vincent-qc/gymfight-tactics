"""Confirmed rules identified in the K3soju clip; no winner-fitting stat changes."""
from copy import deepcopy
import unittest
from unittest.mock import patch
from env.combat.engine import Combat
from env.combat import items
from env.game.engine import Match
from env.tests.test_combat import spec

BLADE='DA_Artifact_GamblersBlade'


class LiveBankTests(unittest.TestCase):
    def fixture(self, bank=3, extras=()):
        unit=spec('DA_Gnar19',items=[BLADE]);unit['state']={'gold':bank}
        sim=Combat([[unit]+list(extras),[spec('DA_Alistar19',3)]],traits=False,max_time=3)
        return sim,sim.units[0]

    def test_live_increase_spending_and_cap_without_accumulation(self):
        sim,unit=self.fixture();base=unit.base_as
        self.assertAlmostEqual(unit.stat('as'),base*1.58)
        for bank,expected in [(8,1.63),(8,1.63),(100,1.85),(1,1.56),(0,1.55)]:
            sim.set_gold(0,bank);items.tick(sim,unit,.05)
            self.assertAlmostEqual(unit.stat('as'),base*expected)

    def test_scheduled_absolute_observations_reproduce_bank_changes(self):
        unit=spec('DA_Gnar19',items=[BLADE]);unit['state']={'gold':3,'gold_observations':[{'t':.1,'gold':8},{'t':.2,'gold':1}]}
        sim=Combat([[unit],[spec('DA_Alistar19',3)]],traits=False,max_time=1)
        for actor in sim.units:actor.next_action=999
        sim.step();self.assertEqual(sim.current_gold(0),3)
        sim.step();self.assertEqual(sim.current_gold(0),8)
        self.assertAlmostEqual(sim.units[0].stat('as'),sim.units[0].base_as*1.63)
        sim.step();sim.step();self.assertEqual(sim.current_gold(0),1)
        self.assertAlmostEqual(sim.units[0].stat('as'),sim.units[0].base_as*1.56)

    def test_generated_gold_is_shared_and_absolute_observation_does_not_double_count(self):
        sim,unit=self.fixture(extras=[spec('DA_Qiyana19',pos=[1,4])]);ally=sim.units[1]
        ally.champion_state['gold_estimate']=2
        items.tick(sim,unit,.05);self.assertEqual(sim.current_gold(0),5)
        self.assertAlmostEqual(unit.stat('as'),unit.base_as*1.60)
        sim.set_gold(0,8);self.assertEqual(sim.current_gold(0),8)
        ally.champion_state['gold_estimate']+=1
        self.assertEqual(sim.current_gold(0),9)
        ally.alive=False;self.assertEqual(sim.current_gold(0),9)
        self.assertEqual(sim.current_gold(1),0)

    def test_blade_proc_credits_bank_once_and_preserves_existing_payout_counter(self):
        sim,unit=self.fixture()
        with patch.object(sim.rng,'random',return_value=0):items.on_attack(sim,unit,sim.units[-1])
        self.assertEqual(unit.items_state['gold_estimate'],1)
        self.assertEqual(sim.current_gold(0),4)
        for _ in range(3):items.tick(sim,unit,.05)
        self.assertEqual(sim.current_gold(0),4)
        self.assertAlmostEqual(unit.stat('as'),unit.base_as*1.59)

    def test_generated_gold_still_pays_full_match_exactly_once(self):
        game=Match(23);p=game.players[0];before=p.gold
        replay={'events':[],'snapshots':[{'units':[{'id':'0:0','team':0,'alive':True,'mechanics':{
            'items':{'gold_estimate':1,'rules':{BLADE:{'bank_gold':9}}}}}]}]}
        game.consume_combat(p,replay,0,False)
        self.assertEqual(p.gold,before+1)

    def test_initial_generation_counters_are_not_credited_twice(self):
        unit=spec('DA_Gnar19',items=[BLADE]);unit['state']={'gold':8,'mechanics':{'items':{'gold_estimate':4}}}
        sim=Combat([[unit],[spec()]],traits=False)
        self.assertEqual(sim.current_gold(0),8)

    def test_invalid_bank_or_conflicting_team_inputs_are_rejected(self):
        for bad in (-1,True,float('nan'),float('inf')):
            with self.subTest(bank=bad),self.assertRaises(ValueError):self.fixture(bad)
        ally=spec(pos=[1,4]);ally['state']={'gold':9}
        with self.assertRaisesRegex(ValueError,'agree'):self.fixture(3,[ally])
        sim,_=self.fixture()
        with self.assertRaises(ValueError):sim.set_gold(True,4)
        with self.assertRaises(ValueError):sim.set_gold(0,-1)

    def test_conflicting_or_malformed_timeline_is_rejected(self):
        for timeline in ({},[{'t':1,'gold':3},{'t':1,'gold':5}],[{'t':-1,'gold':3}]):
            unit=spec('DA_Gnar19',items=[BLADE]);unit['state']={'gold':3,'gold_observations':timeline}
            with self.subTest(timeline=timeline),self.assertRaises(ValueError):Combat([[unit],[spec()]],traits=False)


class ZoeCollisionTests(unittest.TestCase):
    def fixture(self):
        sim=Combat([[spec('DA_Zoe19')],[spec('DA_Elise19'),spec('DA_Gnar19',pos=[3,0])]],traits=False)
        caster,blocker,rear=sim.units
        caster.pos=(7,3);blocker.pos=(5,3);rear.pos=(1,3)
        caster.stats.update(ap=100,crit=0,amp=0)
        for unit in(blocker,rear):
            unit.stats.update(max_hp=5000,mr=0,durability=0);unit.hp=5000
        return sim,caster,blocker,rear

    def test_near_blocker_intercepts_spell_aimed_at_rear_unit(self):
        sim,caster,blocker,rear=self.fixture()
        sim.invoke(caster,'on_cast',rear)
        self.assertEqual(blocker.hp,4530);self.assertEqual(rear.hp,5000)
        event=next(e for e in sim.events if e['kind']=='projectile_collision')
        self.assertEqual(event['target'],blocker.uid);self.assertEqual(event['aimed_target'],rear.uid)

    def test_off_path_unit_does_not_intercept(self):
        sim,caster,blocker,rear=self.fixture();blocker.pos=(5,6)
        sim.invoke(caster,'on_cast',rear)
        self.assertEqual(blocker.hp,5000);self.assertEqual(rear.hp,4530)

    def test_untargetable_blocker_does_not_intercept(self):
        sim,caster,blocker,rear=self.fixture();blocker.status['untargetable']=10
        sim.invoke(caster,'on_cast',rear)
        self.assertEqual(blocker.hp,5000);self.assertEqual(rear.hp,4530)

    def test_first_intersection_is_used_even_with_multiple_blockers(self):
        sim,caster,blocker,rear=self.fixture();rear.pos=(3,3)
        sim.invoke(caster,'on_cast',rear)
        self.assertEqual(blocker.hp,4530);self.assertEqual(rear.hp,5000)

    def test_shielded_blocker_still_intercepts_without_hurting_rear(self):
        sim,caster,blocker,rear=self.fixture();sim.shield(blocker,1000)
        sim.invoke(caster,'on_cast',rear)
        self.assertEqual(blocker.hp,5000);self.assertEqual(rear.hp,5000)
        self.assertEqual(sum(s[1]for s in blocker.shields),530)

    def test_recorded_early_board_frontliner_intercepts_before_gnar(self):
        sim=Combat([[spec('DA_Gnar19',pos=[3,0]),spec('DA_Elise19',2),spec('DA_Sett19',pos=[2,3])],
                    [spec('DA_Zoe19',pos=[3,1])]],traits=False)
        gnar,elise,sett,zoe=sim.units
        gnar.pos=(0,1);sett.pos=(3,2);before={u.uid:u.hp for u in sim.units}
        sim.invoke(zoe,'on_cast',elise)
        self.assertLess(elise.hp,before[elise.uid]);self.assertEqual(gnar.hp,before[gnar.uid])


if __name__=='__main__':unittest.main()
