"""Reviewed Set19 reference conformance and explicit runtime assumptions."""
import hashlib
import json
from pathlib import Path
import unittest
from env.combat import timing, reference as reference_rules
from env.combat.engine import Combat, CHAMPIONS, Unit
from env.tests.test_combat import spec

from env.lib.paths import ROOT

class Set19ReferenceTests(unittest.TestCase):
    def fixture(self, champion='DA_Ziggs19', items=None):
        sim=Combat([[spec(champion,items=items)],[spec('DA_Alistar19',3)]],traits=False,dt=.01,max_time=10)
        a,b=sim.units
        b.next_action=1000;b.stats['max_hp']=1e9;b.hp=1e9
        a.stats.update(crit=0,mana_regen=0);a.mana=0
        return sim,a,b

    def test_source_hashes_and_explicit_set_scope(self):
        folder=ROOT.parent / 'data/rules/sources/reference'
        manifest=json.loads((folder/'manifest.data.json').read_text())
        self.assertEqual(manifest['target_set'],19)
        self.assertEqual(reference_rules.POLICY['set'],19)
        for name,row in manifest['sources'].items():
            self.assertEqual(hashlib.sha256((folder/name).read_bytes()).hexdigest(),row['sha256'])
            if name!='tftraits_board.html':
                self.assertIn('set 19',(folder/name).read_text().lower())

    def test_four_source_zero_health_values_have_fixed_runtime_overrides(self):
        for cid in reference_rules.POLICY['health_overrides']:
            self.assertEqual(CHAMPIONS[cid]['base_stats']['health'],0)
            for star,health in ((1,1000),(2,1800),(3,3240)):
                self.assertAlmostEqual(Unit(spec(cid,star),0,'test').stat('max_hp'),health)

    def test_cast_speed_endpoints_preserve_accepted_base_values(self):
        for cid,base_as,base,floor,fast in [('DA_Ziggs19',.7,.8,.4,1.4),('DA_Ashe19',.75,.333,.15,5)]:
            sim,a,_=self.fixture(cid)
            for speed,expected in ((base_as,base),(fast,floor),(.1,base)):
                a.stats['as']=speed
                self.assertAlmostEqual(a.module.PLAN['cast_seconds']*reference_rules.cast_scale(sim,a),expected)

    def test_actual_cast_scales_animation_and_effect_but_not_mana_lock(self):
        sim,a,_=self.fixture();a.stats['as']=1.4;a.mana=a.stat('max_mana')
        sim.step()
        state=a.kernel_state['cast_timing']
        self.assertAlmostEqual(a.next_action-sim.t,.4)
        self.assertAlmostEqual(a.mana_locked_until-sim.t,.8)
        self.assertAlmostEqual(timing.effect_delay(sim,a,state),a.module.PLAN.get('effect_seconds',.8)*.5)
        a.stats['as']=.7
        self.assertAlmostEqual(state['animation_scale'],.5)

    def test_other_casts_and_channels_do_not_inherit_scaling(self):
        sim,a,_=self.fixture('DA_Thresh19');a.stats['as']=5
        state=timing.begin_cast(sim,a)
        self.assertEqual(state['animation_scale'],1)
        self.assertEqual(a.next_action,4)

    def test_role_preference_only_breaks_equal_distance_for_basic_targets(self):
        sim,a,b=self.fixture()
        c=Unit(spec('DA_Jax19',pos=[1,2]),1,'1:1');d=Unit(spec('DA_Sett19',pos=[1,4]),1,'1:2')
        sim.units.extend([c,d]);a.pos=(3,3)
        b.pos=(4,3);c.pos=(3,4);d.pos=(3,2)
        b.definition['role_source']='Magic Assassin'
        c.definition['role_source']='Attack Fighter'
        d.definition['role_source']='Magic Tank'
        self.assertEqual([u.uid for u in sim.nearest(a,role_priority=True)],[d.uid,c.uid,b.uid])
        self.assertEqual(sim.nearest(a)[0],b)
        d.pos=(7,0)
        self.assertEqual(sim.nearest(a,role_priority=True)[0],c)

    def test_target_ties_use_geometry_then_estimated_size_after_role(self):
        from env.combat.engine import distance
        sim,a,b=self.fixture()
        c=Unit(spec('DA_Jax19',pos=[1,2]),1,'1:1');sim.units.append(c)
        a.pos=(3,3);b.pos=(3,5);c.pos=(4,4);b.star=1
        b.definition['role_source']=c.definition['role_source']='Magic Tank'
        self.assertEqual(distance(a.pos,b.pos),distance(a.pos,c.pos))
        self.assertEqual(sim.nearest(a,role_priority=True)[0],c)
        c.definition['role_source']='Attack Fighter'
        self.assertEqual(sim.nearest(a,role_priority=True)[0],b)
        c.definition['role_source']='Magic Tank';c.pos=(3,1)
        self.assertEqual(sim.nearest(a,role_priority=True)[0],b)
        c.star=3
        self.assertEqual(sim.nearest(a,role_priority=True)[0],c)
        c.star=1;c.kernel_state['targeting_radius_hex']=.4
        self.assertEqual(sim.nearest(a,role_priority=True)[0],c)
        c.pos=(3,0)
        self.assertEqual(sim.nearest(a,role_priority=True)[0],b)
        c.pos=(3,1);c.kernel_state['targeting_radius_hex']=float('nan')
        self.assertEqual(sim.nearest(a,role_priority=True)[0],b)
        self.assertEqual(sim.nearest(a)[0],b)

    def test_ranged_diagonal_reach_and_melee_boundary(self):
        from env.combat.engine import distance
        sim,senna,kennen=self.fixture('DA_Senna19')
        senna.pos=(7,5)
        kennen.pos=(4,1)
        self.assertEqual(distance(senna.pos,kennen.pos),5)
        self.assertEqual(senna.stat('range'),4)
        self.assertTrue(sim.attack_reaches(senna,senna.pos,kennen))
        kennen.star=1
        kennen.pos=(3,2)
        self.assertTrue(sim.attack_reaches(senna,senna.pos,kennen))
        self.assertAlmostEqual(sim.targeting_radius(kennen), .25)
        kennen.kernel_state['targeting_radius_hex']=.2
        self.assertFalse(sim.attack_reaches(senna,senna.pos,kennen))
        kennen.kernel_state['targeting_radius_hex']=.4
        self.assertTrue(sim.attack_reaches(senna,senna.pos,kennen))
        kennen.kernel_state['targeting_radius_hex']=float('nan')
        self.assertTrue(sim.attack_reaches(senna,senna.pos,kennen))
        kennen.pos=(3,1)
        self.assertFalse(sim.attack_reaches(senna,senna.pos,kennen))
        kennen.kernel_state['targeting_radius_hex']=10
        senna.stats['range']=1
        self.assertFalse(sim.attack_reaches(senna,senna.pos,kennen))
        kennen.pos=(7,4)
        self.assertTrue(sim.attack_reaches(senna,senna.pos,kennen))

    def test_post_move_retarget_preserves_an_incumbent_in_range(self):
        for in_range in (False,True):
            sim,a,b=self.fixture();c=Unit(spec('DA_Jax19',pos=[1,2]),1,'1:1');sim.units.append(c)
            c.next_action=1000;a.pos=(3,3);b.pos=(7,0);c.pos=(3,4)
            a.stats.update(range=1,max_mana=0);a.target=b.uid;a.action_kind='move'
            if in_range:b.pos=(4,3)
            sim.step()
            self.assertEqual(a.target,b.uid if in_range else c.uid)
            self.assertEqual(any(e.get('reason')=='after_move' for e in sim.events),not in_range)

    def test_overflow_restores_once_after_lock_and_discards_locked_gains(self):
        sim,a,_=self.fixture();a.stats['max_mana']=60;a.mana=50
        self.assertEqual(sim.gain_mana(a,20),10)
        self.assertEqual(a.kernel_state['mana_overflow_bank'],10)
        a.mana=0;timing.begin_cast(sim,a)
        self.assertEqual(sim.gain_mana(a,20),0)
        self.assertEqual(a.mana,0)
        sim.t=a.mana_locked_until;timing.refresh_mana_lock(sim,a)
        self.assertEqual(a.mana,10)
        timing.refresh_mana_lock(sim,a);self.assertEqual(a.mana,10)

    def test_damage_overflow_and_unrelated_later_gains_do_not_carry(self):
        sim,a,_=self.fixture();a.stats['max_mana']=60;a.mana=50
        sim.gain_mana(a,20,reason='tank_damage')
        self.assertEqual(a.mana,60);self.assertNotIn('mana_overflow_bank',a.kernel_state)
        sim.t=.01;sim.gain_mana(a,10)
        self.assertNotIn('mana_overflow_bank',a.kernel_state)

    def test_overflow_is_not_multiplied_twice(self):
        sim,a,_=self.fixture();a.stats['max_mana']=60;a.mana=50;a.items_state['mana_gain_multiplier']=2
        sim.gain_mana(a,10);a.mana=0;timing.begin_cast(sim,a)
        sim.t=a.mana_locked_until;timing.refresh_mana_lock(sim,a)
        self.assertEqual(a.mana,10)

    def test_same_attack_base_mana_and_shojin_share_overflow_trigger(self):
        sim,a,b=self.fixture('DA_Jax19',items=['DA_SpearOfShojin'])
        a.stats['max_mana']=40
        a.definition['role_source']='Attack Fighter'
        for i in range(3):
            sim.t=i+1.;sim.resolve_attack(a,b,a.attack_generation)
        self.assertEqual(a.mana,40)
        self.assertEqual(a.kernel_state['mana_overflow_bank'],5)
        a.mana=0;timing.begin_cast(sim,a);sim.t=a.mana_locked_until
        timing.refresh_mana_lock(sim,a);self.assertEqual(a.mana,5)

if __name__=='__main__':unittest.main()
