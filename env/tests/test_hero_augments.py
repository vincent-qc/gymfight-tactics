"""Behavioral checks for researched hero variants; not claims of real-client equivalence."""
import unittest
from env.combat.engine import Combat, distance
from env.tests.test_combat import spec
from env.combat import augments
from env.combat.heroes import PROFILES, amount

class HeroAugmentTests(unittest.TestCase):
    def make(self,champion,augment,allies=(),enemies=None,state=None):
        selected={'id':augment,'state':state or {}}
        s=Combat([[spec(champion),*allies],enemies or [spec('DA_Alistar19',3)]],traits=False,dt=.01,max_time=20,augments=[[selected],[]])
        for u in s.units:u.next_action=1000;u.stats['crit']=0
        return s,s.units[0]

    def advance(self,s,seconds):
        end=s.t+seconds
        while s.t+1e-8<end:s.step()

    def test_all_seven_default_profiles_and_shared_module_isolation(self):
        for cid in sorted(augments.COMBAT_IDS):
            r=augments.CATALOG[cid]['rule']
            if r['kind']!='hero':continue
            with self.subTest(augment=cid):
                s,u=self.make(r['params']['champion'],cid)
                p=PROFILES[r['params']['mode']]
                self.assertEqual(u.base_hp,p['base_stats']['health'])
                self.assertEqual(u.base_ad,p['base_stats']['attack_damage'])
                self.assertEqual(u.stats['range'],p['base_stats']['attack_range'])
                self.assertLessEqual(u.mana,u.stat('max_mana'))
                if r['params']['mode']=='sett':self.assertEqual(u.stat('max_hp'),700)

    def test_olaf_cast_empowers_three_then_four_attacks_without_immediate_damage(self):
        s,u=self.make('DA_Olaf19','Axe Crescendo');enemy=s.units[-1];before=enemy.hp
        s.invoke(u,'on_cast',enemy)
        self.assertEqual(enemy.hp,before);self.assertEqual(u.kernel_state['augment_hero']['axes'],3)
        for _ in range(3):self.assertTrue(augments.basic_attack(s,u,enemy))
        self.assertFalse(augments.basic_attack(s,u,enemy));self.assertEqual(u.mana_locked_until,s.t)
        s.invoke(u,'on_cast',enemy);self.assertEqual(u.kernel_state['augment_hero']['axes'],4)
        self.assertAlmostEqual(amount(u,'damage'),165)
        self.assertFalse(s.invoke(u,'on_death'))

    def test_lillia_spin_applies_independent_sixteen_second_dust_stacks(self):
        s,u=self.make('DA_Lillia19',"Dancin' n' Prancin'");enemy=s.units[-1]
        self.assertEqual(u.mana, 0)
        self.assertAlmostEqual(u.stat('vamp'),.18)
        s.invoke(u,'on_cast',enemy)
        self.assertLessEqual(distance(u.pos,enemy.pos),1)
        self.assertEqual(len(enemy.kernel_state['dream_dust'][u.uid]),1)
        before=enemy.hp;self.advance(s,1)
        self.assertLess(enemy.hp,before)
        s.invoke(u,'on_cast',enemy)
        self.assertEqual(len(enemy.kernel_state['dream_dust'][u.uid]),2)
        self.assertAlmostEqual(amount(u,'dust_damage'),215)

    def test_elise_bite_kill_recasts_without_a_low_health_threshold(self):
        enemies=[spec('DA_Alistar19',3,pos=[0,3]),spec('DA_Alistar19',3,pos=[1,3])]
        s,u=self.make('DA_Elise19','Bite Marks',enemies=enemies);first,other=s.units[1:]
        first.hp=1;before=other.hp;s.invoke(u,'on_cast',first)
        self.assertFalse(first.alive);self.assertGreater(u.status.get('untargetable',0),s.t)
        self.advance(s,.9)
        self.assertLess(other.hp,before)
        raw=[e['calculation']['raw']for e in s.events if e['kind']=='damage'and e['source']==u.uid and e['target']==other.uid]
        self.assertAlmostEqual(raw[0],250*1.4*.7)

    def test_elise_recast_preserves_longer_zhonyas_protection(self):
        for proc_first in (True, False):
            with self.subTest(proc_first=proc_first):
                hero = spec('DA_Elise19', items=['DA_Artifact_ZhonyasParadox'])
                enemies = [spec('DA_Ashe19'), spec('DA_Ashe19', pos=[0, 4])]
                sim = Combat([[hero], enemies], traits=False, augments=[['Bite Marks'], []])
                elise, first, other = sim.units
                for unit in sim.units:
                    unit.next_action = 5
                first.hp = 1
                if proc_first:
                    sim.damage(other, elise, .8 * elise.hp, 'true')
                sim.invoke(elise, 'on_cast', first)
                if not proc_first:
                    sim.step()
                    sim.damage(other, elise, .8 * elise.hp, 'true')
                expiry = sim.t + 3
                self.assertEqual(elise.status['untargetable'], expiry)
                self.advance(sim, .9 - sim.t)
                self.assertLess(other.hp, other.stat('max_hp'))
                self.assertNotIn(elise, sim.nearest(other))
                self.advance(sim, expiry - sim.t)
                self.assertIn(elise, sim.nearest(other))

    def test_kennen_has_cast_storm_and_permanent_two_true_damage_per_kill(self):
        s,u=self.make('DA_Kennen19',"He's Electric",state={'kills_before':3});enemy=s.units[-1]
        h=u.kernel_state['augment_hero'];self.assertEqual(h['permanent_true_damage'],6)
        before=enemy.hp;self.advance(s,1);self.assertEqual(enemy.hp,before)
        s.invoke(u,'on_cast',enemy);self.advance(s,.2)
        self.assertTrue(any(e['kind']=='damage'and e['damage_type']=='true'and e['source']==u.uid for e in s.events))
        s.damage(u,enemy,100000,'true',proc=False);self.assertEqual(h['permanent_true_damage'],8)

    def test_annie_rides_with_invulnerability_and_four_ap_per_second(self):
        s,u=self.make('DA_Annie19',"Tibbers! I Can't See the Stage",allies=[spec('DA_Tibbers19',pos=[1,2])]);bear,enemy=s.units[1:]
        self.assertEqual(u.mana, 0)
        before=u.hp;self.assertEqual(s.damage(enemy,u,100000,'true',proc=False),0);self.assertEqual(u.hp,before)
        ap=u.stat('ap');self.advance(s,1);self.assertAlmostEqual(u.stat('ap'),ap+4)
        s.damage(enemy,bear,100000,'true',proc=False);self.advance(s,.01)
        self.assertLessEqual(u.status.get('invulnerable',0),s.t);self.assertLessEqual(u.status.get('untargetable',0),s.t)
        self.assertNotEqual(u.pos,bear.pos)

    def test_annie_cast_hits_at_most_two_additional_targets(self):
        enemies=[spec('DA_Alistar19',3,pos=[i//2,i%2+2])for i in range(4)]
        s,u=self.make('DA_Annie19',"Tibbers! I Can't See the Stage",enemies=enemies)
        s.invoke(u,'on_cast',s.units[1])
        hits=[e for e in s.events if e['kind']=='damage'and e['source']==u.uid]
        self.assertEqual(len(hits),3)
        self.assertEqual(sorted(e['calculation']['raw']for e in hits),[60,60,190])

    def test_renekton_rescues_below_sixty_percent_and_cast_has_six_hits(self):
        s,u=self.make('DA_Renekton19','Lifeguard on Duty',allies=[spec('DA_Sett19',pos=[1,2])]);ally,enemy=s.units[1:]
        self.advance(s,1);self.assertAlmostEqual(u.stat('ad'),u.base_ad*1.09)
        ally.hp=ally.stat('max_hp')*.59;self.advance(s,.01)
        self.assertFalse(u.kernel_state['augment_hero']['waiting']);self.assertGreater(sum(x[1]for x in ally.shields),0)
        u.next_action=1000;u.mana=0
        start=len(s.events);self.advance(s,1.01)
        hits=[e for e in s.events[start:]if e['kind']=='damage'and e['source']==u.uid and e['target']==enemy.uid and e.get('label')=='ability']
        self.assertEqual(len(hits),6)

    def test_dummy_after_last_champion_sale(self):
        from env.game.gym import DUMMY_AUGMENTS
        for team in (0, 1):
            for cid in DUMMY_AUGMENTS:
                with self.subTest(team=team, augment=cid):
                    boards, picks = [[], []], [[], []]
                    boards[1-team] = [spec()]
                    ctx = {'dummy_health': 500} if cid == 'DA_Dummify' else {}
                    if team:
                        ctx['position'] = [5, 1]
                    picks[team] = [dict(id=cid, state=ctx)]
                    sim = Combat(boards, augments=picks)
                    dummy, = sim.living(team)
                    self.assertEqual(dummy.pos, (5, 1) if team else (3, 3))
                    self.assertEqual(dummy.cid, 'AUGMENT_TrainingDummy')
                    self.assertFalse(sim.run()['truncated'])

    def test_source_backed_standard_dummy_stage_scaling(self):
        for stage,hp in [(2,650),(4,1170),(6,2106),(8,3042)]:
            s=Combat([[spec()],[spec('DA_Alistar19',3)]],traits=False,stage=stage,augments=[['Piñata'],[]])
            dummy=s.units[-1]
            self.assertEqual(dummy.base_hp,hp)
            self.assertEqual(dummy.items.count('DA_Component_GiantsBelt'),3)

    def test_orbs_use_nearest_fallback_outside_three_hexes(self):
        s=Combat([[spec('DA_Jax19',pos=[3,0])],[spec('DA_Alistar19',3,pos=[3,0])]],traits=False,augments=[['Healing Orbs'],[]]);u,v=s.units
        u.hp=100;s.damage(u,v,100000,'true',proc=False)
        self.assertEqual(u.hp,350)

    def test_glass_cannon_only_applies_to_the_back_row(self):
        s=Combat([[spec(pos=[3,2]),spec(pos=[2,3])],[spec('DA_Alistar19',3)]],traits=False,augments=[['Glass Cannon'],[]]);back,third=s.units[:2]
        self.assertAlmostEqual(back.hp/back.stat('max_hp'),.8);self.assertEqual(third.hp,third.stat('max_hp'))

    def test_group_hug_and_boxing_include_initial_summons_regardless_of_selection_order(self):
        s=Combat([[spec(pos=[0,2])],[spec('DA_Alistar19',3)]],traits=False,augments=[['Boxing Lessons','Group Hug','The Tower'],[]]);hero,enemy,dummy=s.units
        self.assertGreaterEqual(dummy.stat('armor'),7)
        self.assertGreaterEqual(dummy.stat('max_hp'),dummy.base_hp+30)

    def test_gathering_storm_only_adds_health_for_pentakill_executes(self):
        s,u=self.make('DA_Olaf19', 'DA_Pentakill19_GatheringStorm',state={'executions':0})
        target=s.units[-1];before=u.stat('max_hp')
        s.execute(u,target,label='pentakill_execute')
        self.assertEqual(u.stat('max_hp'),before+8)

if __name__=='__main__':unittest.main()
