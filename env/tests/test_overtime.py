"""Rule-based overtime tests, independent of champion outcome predictions."""
import unittest
from env.combat.engine import Combat, simulate
from env.tests.test_combat import spec
from env.combat import overtime, timing

class OvertimeTests(unittest.TestCase):
    def setup_fight(self):
        sim=Combat([[spec('DA_Jax19')],[spec('DA_Jax19')]],traits=False)
        for u in sim.units:
            u.stats.update(armor=0,mr=0,crit=0,amp=0,durability=0,max_mana=0)
            u.next_action=1000
        return sim
    def test_ramp_boundaries_and_caps(self):
        self.assertEqual(overtime.state(29.999)['damage_multiplier'],1)
        self.assertAlmostEqual(overtime.state(30)['damage_multiplier'],1.1)
        self.assertAlmostEqual(overtime.state(31)['damage_multiplier'],1.21)
        self.assertAlmostEqual(overtime.state(35)['damage_multiplier'],1.771561)
        self.assertAlmostEqual(overtime.state(40)['damage_multiplier'],2.85311670611)
        self.assertAlmostEqual(overtime.state(36)['healing_shield_multiplier'],.3)
        self.assertAlmostEqual(overtime.state(44)['healing_shield_multiplier'],.3)
        self.assertFalse(overtime.state(37.999)['cc_immune'])
        self.assertTrue(overtime.state(38)['cc_immune'])
    def test_damage_heal_shield_and_wound(self):
        sim=self.setup_fight();a,b=sim.units
        sim.t=30
        self.assertAlmostEqual(sim.damage(a,b,100,'physical',proc=False),110)
        b.hp=100
        self.assertAlmostEqual(sim.heal(b,100),90)
        sim.shield(b,100);self.assertAlmostEqual(b.shields[-1][1],90)
        sim.t=36;b.hp=100
        self.assertAlmostEqual(sim.heal(b,100),30)
        sim.shield(b,100);self.assertAlmostEqual(b.shields[-1][1],30)
        sim.cc(b,'wound',5)
        self.assertAlmostEqual(sim.heal(b,100),20.1)
    def test_cc_reduction_immunity_and_existing_cc(self):
        sim=self.setup_fight();b=sim.units[1]
        sim.t=30;sim.cc(b,'stun',10)
        self.assertAlmostEqual(b.status['stun'],39)
        sim.t=38;sim.sync_overtime()
        self.assertNotIn('stun',b.status)
        sim.cc(b,'stun',10);self.assertNotIn('stun',b.status)
        sim.cc(b,'wound',10);self.assertIn('wound',b.status)
    def test_immunity_rescales_pending_attack_when_slow_is_removed(self):
        sim = self.setup_fight()
        unit, target = sim.units
        sim.t = 37.95
        sim.sync_overtime()
        sim.cc(unit, 'slow', 4, magnitude=.2)
        old_speed = sim.attack_speed(unit)
        timing.begin_attack(sim, unit, target)
        before = unit.next_action, unit.attack_ready_at, sim.queue[0][0]
        sim.step()
        self.assertNotIn('slow', unit.status)
        after = unit.next_action, unit.attack_ready_at, sim.queue[0][0]
        for old, new in zip(before, after):
            self.assertAlmostEqual(new, 38 + (old - 38) * old_speed / sim.attack_speed(unit))
        sim.step()
        self.assertEqual(unit.attacks, 1)

    def test_movement_and_attack_timer_speedup_not_cast(self):
        sim=self.setup_fight();a,b=sim.units
        sim.t=30;a.next_action=31;a.action_kind='attack';b.next_action=31;b.action_kind='cast'
        sim.sync_overtime()
        self.assertAlmostEqual(a.next_action,30+1/1.1)
        self.assertEqual(b.next_action,31)
        a.pos=(0,0);b.pos=(7,6);sim.move(a,b)
        self.assertAlmostEqual(a.next_action-30,.25/2.4)
    def test_no_placeholder_health_drain(self):
        sim=self.setup_fight();sim.t=29.95
        before=[u.hp for u in sim.units];sim.step()
        self.assertEqual(before,[u.hp for u in sim.units])
    def test_timeout_is_double_loss_at_45_and_no_late_packet(self):
        sim=self.setup_fight();sim.later(45,lambda:sim.damage(sim.units[0],sim.units[1],1e9,'true'))
        result=sim.run()
        self.assertEqual(result['duration'],45)
        self.assertEqual(result['team_outcomes'],['loss','loss'])
        self.assertIsNone(result['winner']);self.assertTrue(result['draw'])
        self.assertEqual(result['resolution'],'combat_timeout')
        self.assertFalse(result['truncated'])
        self.assertEqual(len(result['survivors']),2)
    def test_short_debug_limit_is_not_a_tft_double_loss(self):
        sim=self.setup_fight();sim.max_time=1
        result=sim.run();self.assertTrue(result['truncated'])
        self.assertFalse(result['draw']);self.assertEqual(result['team_outcomes'],[None,None])
    def test_long_limit_cannot_extend_game(self):
        sim=Combat([[spec()],[spec()]],max_time=180)
        self.assertEqual(sim.max_time,45)

if __name__=='__main__':unittest.main()
