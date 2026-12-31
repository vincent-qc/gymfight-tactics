"""Sourced combat augment arithmetic, hook integration, and explicit-context boundaries."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import unittest
from env.combat.engine import Combat, simulate
from env.combat import augments
from env.tests.test_combat import spec

from env.lib.paths import ROOT

class AugmentTests(unittest.TestCase):
    def duel(self,left=(),right=(),champion='DA_Jax19'):
        return Combat([[spec(champion)],[spec('DA_Alistar19',3)]],traits=False,dt=.01,max_time=20,augments=[list(left),list(right)])

    def test_catalog_classification_and_pinned_source(self):
        self.assertEqual(len(augments.CATALOG),384)
        self.assertEqual(len(augments.COMBAT_IDS),123)
        self.assertNotIn('DA_CheatCode',augments.COMBAT_IDS)
        folder=ROOT.parent / 'data/rules/sources/augments';manifest=json.loads((folder/'manifest.data.json').read_text())
        self.assertEqual(manifest['set'],19)
        for name,row in manifest['sources'].items():self.assertEqual(hashlib.sha256((folder/name).read_bytes()).hexdigest(),row['sha256'])
        self.assertEqual(augments.CATALOG['DA_FocusedFire']['rule']['params'],{'initial':.1,'gain':.04,'period':5})

    def test_slay_only_strongest_pair_and_execute(self):
        sim=Combat([[spec('DA_Kaisa19'),spec('DA_Kaisa19',2,pos=[0,4]),spec('DA_Evelynn19',pos=[0,5])],
                    [spec()]],traits=False,augments=[['100% Chance of Slay'],[]])
        weak,strong,eve,target=sim.units
        augments.on_attack(sim,weak,target)
        self.assertAlmostEqual(eve.stat('crit'),.25)
        for _ in range(25):augments.on_attack(sim,strong,target)
        self.assertAlmostEqual(weak.stat('crit'),.25)
        self.assertAlmostEqual(strong.stat('crit'),1)
        self.assertAlmostEqual(eve.stat('crit'),1)
        target.hp=target.stat('max_hp')*.12
        augments.after_damage(sim,eve,target,1,'attack')
        self.assertTrue(target.alive)
        target.hp-=1
        augments.after_damage(sim,eve,target,1,'attack')
        self.assertFalse(target.alive)

    def test_no_augment_and_empty_selection_are_identical(self):
        b=[[spec()],[spec('DA_Jax19')]]
        self.assertEqual(simulate(b,seed=3,max_time=2),simulate(b,seed=3,max_time=2,augments=[[],[]]))

    def test_team_isolation_and_timed_stat_growth(self):
        s=self.duel(['Focused Fire']);a,b=s.units
        self.assertAlmostEqual(a.stat('ad'),a.base_ad*1.1)
        self.assertEqual(b.stat('ad'),b.base_ad)
        a.next_action=b.next_action=1000
        while s.t<5:s.step()
        self.assertAlmostEqual(a.stat('ad'),a.base_ad*1.14)

    def test_position_buffs_and_double_trouble(self):
        boards=[[spec(pos=[0,2]),spec(pos=[0,3])],[spec('DA_Alistar19',3)]]
        s=Combat(boards,traits=False,augments=[['Twin Guardians','Double Trouble'],[]])
        for a in s.units[:2]:
            self.assertAlmostEqual(a.stat('armor'),a.stats['armor'])
            self.assertAlmostEqual(a.stat('ad'),a.base_ad*1.3)
        base=Combat(boards,traits=False)
        self.assertAlmostEqual(s.units[0].hp-base.units[0].hp,130) # Sett source max-HP multiplier is 1.3.
        self.assertAlmostEqual(s.units[0].stat('armor')-base.units[0].stat('armor'),65)

    def test_celestial_only_credits_shield_actually_received_to_synthwave(self):
        for tier, cap in (("I", 200), ("II", 400), ("III", 1000)):
            with self.subTest(tier=tier):
                garen = spec("DA_Garen19", items=["DA_Crownguard"])
                sim = Combat([[garen], [spec()]], augments=[["DA_CelestialBlessing" + tier], []])
                holder, enemy = sim.units
                opening = sum(shield[1] for shield in holder.shields)
                sim.heal(holder, 50)
                sim.heal(holder, 2000)
                received = opening + cap
                self.assertAlmostEqual(sum(shield[1] for shield in holder.shields), received)
                self.assertAlmostEqual(holder.kernel_state["shielding_received"], received)
                self.assertAlmostEqual(sum(e["amount"] for e in sim.events if e["kind"] == "shield"), received)
                sim.damage(enemy, holder, received + .8 * holder.hp, "true")
                self.assertAlmostEqual(sum(s[1] for s in holder.shields), received * .4 * 1.2)

    def test_gunblade_second_heal_uses_the_same_targets_as_the_item(self):
        team = [spec("DA_Taric19", items=["DA_HextechGunblade"])] + [
            spec("DA_Taric19", pos=[0, col]) for col in (1, 2)]
        for pick in ("DA_ElectrochargeII", "DA_TheTower"):
            with self.subTest(pick=pick):
                sim = Combat([team, [spec("DA_Taric19")]], traits=False,
                             augments=[["Armed and Generous", pick], []])
                holder, low, other, attacker = sim.units[:4]
                low.hp, other.hp = 100, 200
                if pick == "DA_TheTower":
                    tower = sim.units[-1]
                    tower.hp = 1
                    sim.damage(holder, attacker, 100, "true")
                    self.assertEqual((tower.hp, low.hp, other.hp), (21, 115, 200))
                else:
                    before = attacker.hp
                    for _ in range(4):
                        sim.resolve_attack(attacker, holder, attacker.attack_generation)
                    dealt = before - attacker.hp
                    self.assertGreater(dealt, 0)
                    self.assertAlmostEqual(low.hp, 100 + .2 * dealt)
                    self.assertAlmostEqual(other.hp, 200 + .15 * dealt)

    def test_precision_and_celestial_overheal_cap(self):
        s=self.duel(['Jeweled Lotus','Celestial Blessing']);a,b=s.units
        self.assertAlmostEqual(a.stat('crit'),.4)
        self.assertTrue(a.kernel_state['augment_precision'])
        s.heal(a,100000)
        self.assertAlmostEqual(sum(x[1]for x in a.shields),200)
        s.heal(a,100000);self.assertAlmostEqual(sum(x[1]for x in a.shields),200)
        self.assertAlmostEqual(a.stat('vamp'),.12)

    def test_drop_stun_and_stage_scaled_electrocharge(self):
        s=self.duel(['The Drop','Arcane Viktor-y'],['Electrocharge']);a,b=s.units
        a.next_action=b.next_action=1000
        before=b.hp
        for _ in range(4):augments.on_attack(s,a,b)
        self.assertEqual(augments.state(b,'DA_ElectrochargeI')['attacks'],4)
        self.assertTrue(any(e['kind']=='damage'and e['source']==b.uid for e in s.events))
        while s.t<8:s.step()
        self.assertGreater(b.status.get('stun',0),s.t)
        while s.t<12:s.step()
        self.assertLess(b.hp,before)
        self.assertTrue(any(e['kind']=='damage'and e.get('label')=='augment'and e['source']==a.uid for e in s.events))

    def test_damage_redirect_and_dead_unit_final_position(self):
        s=self.duel([],['Sacrificial Dummy']);a,b,dummy=s.units
        before=b.hp;dummy_before=dummy.hp
        s.damage(a,b,100,'true',proc=False)
        self.assertEqual(b.hp,before)
        self.assertAlmostEqual(dummy_before-dummy.hp,40)
        pos=list(dummy.pos);s.damage(a,dummy,100000,'true',proc=False)
        self.assertFalse(dummy.alive)
        self.assertEqual(dummy.snapshot()['position'],pos)
        before=b.hp;s.damage(a,b,100,'true',proc=False);self.assertLess(b.hp,before)

    def test_redirect_scales_the_hit_once_before_dummy_durability(self):
        for kind in ('physical', 'true'):
            for time, amp, multiplier in ((0, .25, 1.25), (30, 0, 1.1), (34, .25, 1.25 * 1.1**5)):
                with self.subTest(kind=kind, time=time, amp=amp):
                    sim = self.duel([], ['Sacrificial Dummy'])
                    source, ally, dummy = sim.units
                    sim.t = time
                    source.stats['amp'] = amp
                    ally.stats['armor'] = 100
                    before = ally.hp, dummy.hp
                    sim.damage(source, ally, 100, kind, proc=False)
                    expected = (50 if kind == 'physical' else 100) * multiplier * .4
                    self.assertEqual(ally.hp, before[0])
                    self.assertAlmostEqual(before[1] - dummy.hp, expected)
                    self.assertAlmostEqual(source.damage, expected)

    def test_history_is_required_and_recorded_in_manifest(self):
        with self.assertRaisesRegex(ValueError,'rounds_fought'):self.duel(['Early Learnings'])
        selection={'id':'DA_EarlyLearnings','state':{'rounds_fought':2}}
        s=self.duel([selection],champion='DA_Sett19');a=s.units[0]
        self.assertAlmostEqual(a.stat('ad'),a.base_ad*1.1) # 1-cost gets double (3% + 2%).
        self.assertEqual(s.model_config['augments'][0][0]['state']['rounds_fought'],2)
        with self.assertRaises(ValueError):self.duel(['does-not-exist'])
        with self.assertRaises(ValueError):self.duel(['Focused Fire','Focused Fire'])

    def test_plot_armor_triggers_within_damage_sequence(self):
        s=self.duel([],['Plot Armor']);a,b=s.units;initial=b.stat('armor')
        s.damage(a,b,b.stat('max_hp')*.6,'true',proc=False)
        self.assertAlmostEqual(b.stat('armor'),initial+30)
        s.damage(a,b,1,'true',proc=False)
        self.assertAlmostEqual(b.stat('armor'),initial+30)

    def test_hero_variant_is_per_unit_and_never_mutates_shared_module(self):
        a={'max_mana':50,'starting_mana':50,'range':4,'cast_seconds':.5,'effect_seconds':.2,'damage_coefficient':200,'cast_growth':.1}
        selection={'id':'DA_Olaf19_HeroAugment','state':{'ability':a}}
        s=Combat([[spec('DA_Olaf19'),spec('DA_Olaf19',pos=[1,2])],[spec('DA_Alistar19',3)]],traits=False,augments=[[selection],[]])
        heroes=[u for u in s.units if u.kernel_state.get('augment_hero')]
        self.assertEqual(len(heroes),1);self.assertEqual(heroes[0].stat('range'),4)
        other=next(u for u in s.units[:2]if u is not heroes[0]);self.assertEqual(other.stat('range'),1)
        self.assertTrue(other.module.PLAN['passive_only'])
        s.step();self.assertEqual(heroes[0].casts,1)
        self.assertEqual(heroes[0].next_action,s.t+.5)

    def test_gunblade_second_target_and_spirit_periodic_healing(self):
        from env.combat.items import CATALOG as ITEMS
        boards=[[spec('DA_Jax19',items=['DA_HextechGunblade']),spec('DA_Sett19',pos=[0,2]),spec('DA_Sett19',pos=[1,2],items=['DA_SpiritVisage'])],[spec('DA_Alistar19',3)]]
        s=Combat(boards,traits=False,dt=.01,augments=[['Armed and Generous','Spirit Of Redemption'],[]])
        a,b,c,enemy=s.units
        from env.lib.hex import distance
        self.assertEqual(distance(b.pos,c.pos),1)  # Spirit's target must be adjacent.
        a.hp=a.stat('max_hp');b.hp=100;c.hp=200
        before=c.hp;s.damage(a,enemy,100,'true',proc=False)
        ratio=ITEMS['DA_HextechGunblade']['effects']['DamageToHealRatio']
        self.assertAlmostEqual(c.hp-before,100*ratio*.75*s.received_heal_shield_multiplier(c))
        for unit in s.units:unit.next_action=1000
        before=b.hp
        while s.t<5:s.step()
        self.assertGreater(b.hp,before)

    def test_benched_hero_does_not_require_an_unused_ability(self):
        sim=self.duel(['Axe Crescendo'])
        self.assertFalse(any(u.kernel_state.get('augment_hero') for u in sim.units))
        hero=self.duel(['Axe Crescendo'],champion='DA_Olaf19').units[0]
        self.assertEqual(hero.stat('range'),4)
        self.assertEqual(hero.stat('max_mana'),50)

    def test_statue_revives_as_a_new_tracked_actor(self):
        selection={'id':'DA_Classical19_CombatAugment','state':{'statue_health_fraction':.5}}
        sim=self.duel([selection]);ally,enemy=sim.units
        sim.damage(enemy,ally,100000,'true',proc=False)
        self.assertFalse(ally.alive)
        statue=sim.units[-1]
        self.assertTrue(statue.kernel_state['augment_statue'])
        self.assertEqual(statue.pos,ally.pos)
        self.assertAlmostEqual(statue.stat('max_hp'),ally.stat('max_hp')*.5)
        sim.damage(enemy,statue,100000,'true',proc=False)
        self.assertGreater(enemy.status.get('stun',0),sim.t)

    def test_every_combat_augment_runs_with_explicit_context(self):
        roster=['DA_Sett19','DA_Elise19','DA_Kennen19','DA_Lillia19','DA_Olaf19','DA_Annie19','DA_Renekton19','DA_Tibbers19']
        boards=[[{'champion':c,'position':[i//7,i%7]}for i,c in enumerate(roster)],[{'champion':'DA_Alistar19','star':3,'position':[0,3]}]]
        uids={f'0:{i}':2 for i in range(8)}
        ctx={'received_uids':['0:0'],'champion_uid':'0:0','unlockable_ids':roster,'level':6,'rounds_fought':3,'player_health':70,'trait':'DA_Heartsteel19','interest_earned':2,'combats_fought_by_unit':uids,'permanent_health_by_unit':uids,'gifts':50,'executions':1,'bling':30,'side':'A','takedowns':2,'partner_active_traits':['DA_Jazz19'],'manager_uids':['0:0'],'bias_uids':['0:0'],'takedowns_by_unit':uids,'dummy_health':1200,'statue_health_fraction':.5,'combats_remaining':3,
         'ability':{'max_mana':50,'starting_mana':0,'range':4,'cast_seconds':.5,'effect_seconds':.25,'damage_coefficient':200,'rescue_threshold':.5,'execute_threshold':.15,'true_damage_per_kill':10,'recast_threshold':.5,'cast_growth':.05,'tick_growth':.1}}
        for cid in sorted(augments.COMBAT_IDS):
         with self.subTest(augment=cid):
          b=boards if augments.CATALOG[cid]['rule']['kind']!='solo' else [[boards[0][0]],boards[1]]
          s=Combat(b,augments=[[{'id':cid,'state':ctx}],[]],max_time=2,traits=True)
          result=s.run();json.dumps(result,allow_nan=False)

if __name__=='__main__':unittest.main()
