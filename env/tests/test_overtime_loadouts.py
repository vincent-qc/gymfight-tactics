"""Equipment interactions at every playable overtime stack, including queued hits."""
import unittest

from env.combat.engine import Combat
from env.tests.test_combat import spec
from env.tests.test_item_effects import fight
from env.tests.test_mechanics import advance


def duel(second, *items):
    sim = fight(*items)
    holder, enemy = sim.units
    holder.pos, enemy.pos = (3, 2), (3, 3)
    for unit in sim.units:
        unit.next_action = 100
        unit.stats['crit'] = 0
    sim.t = second
    return sim, holder, enemy


class OvertimeLoadouts(unittest.TestCase):
    def bramble_retaliation(self, t, radiant, ramp, sustain):
        suffix = 'Radiant' if radiant else ''
        sim, tank, attacker = duel(t, 'DA_BrambleVest'+suffix, 'DA_SteadfastHeart'+suffix)
        attacker.stats['mr'] = 50
        high, low, reduction, reflect = (.7, .9, .9, 200) if radiant else (.85, .95, .95, 100)
        hp = attacker.hp
        for fraction, factor in [(1, high), (.5, low)]:
            tank.hp = fraction*tank.stat('max_hp')
            before = tank.hp
            sim.damage(attacker, tank, 40, 'true', label='attack')
            self.assertAlmostEqual(before-tank.hp, 40*ramp*factor*reduction)
            # Only the first hit can retaliate during this cooldown.
            self.assertAlmostEqual(hp-attacker.hp, reflect*ramp/1.5)

    def bloodthirster_counterattack(self, t, radiant, ramp, sustain):
        sim, holder, enemy = duel(t, 'DA_BloodthirsterRadiant' if radiant else 'DA_Bloodthirster')
        scale = 2 if radiant else 1
        maximum = holder.hp
        holder.hp = .51*maximum
        sim.damage(enemy, holder, .02*maximum, 'true')
        self.assertAlmostEqual(holder.hp, maximum*(.51-.02*ramp))
        self.assertEqual(len(holder.shields), 1)
        expiry, amount = holder.shields[0]
        self.assertEqual(expiry, t+5)
        self.assertAlmostEqual(amount, .25*scale*maximum*sustain)
        sim.cc(holder, 'wound', 5, source=enemy)
        before = holder.hp
        sim.damage(holder, enemy, 100, 'true')
        self.assertAlmostEqual(holder.hp-before, 100*ramp*.35*scale*.67*sustain)
        if t+5 < 45:
            advance(sim, t+4.95)
            self.assertAlmostEqual(holder.shields[0][1], amount)
            sim.step()
            self.assertFalse(holder.shields)

    def gunblade_split_healing(self, t, radiant, ramp, sustain):
        item = 'DA_HextechGunbladeRadiant' if radiant else 'DA_HextechGunblade'
        sim = Combat([[spec(items=[item]), spec('DA_Taric19', pos=[0, 2])], [spec()]], traits=False)
        sim.t = t
        holder, ally, target = sim.units
        holder.hp, ally.hp = 400, 100
        sim.cc(ally, 'wound', 3, source=target)
        sim.shield(target, 20)
        hp = target.hp
        sim.damage(holder, target, 100, 'true')
        # Both heals include shield damage. Only the ally carries Wound.
        self.assertAlmostEqual(hp-target.hp, 100*ramp-20*sustain)
        effective = 100*ramp*sustain*(2 if radiant else 1)
        self.assertAlmostEqual(holder.hp, 400+.15*effective)
        self.assertAlmostEqual(ally.hp, 100+.2*effective*.67)

    def sterak_decay_with_vow(self, t, radiant, ramp, sustain):
        suffix = 'Radiant' if radiant else ''
        sim, holder, enemy = duel(t, 'DA_SteraksGage'+suffix, 'DA_ProtectorsVow'+suffix)
        fraction, duration, vow = (.8, 6, .5) if radiant else (.4, 4, .2)
        maximum = holder.hp
        # One packet crosses both thresholds. The shorter shield absorbs first.
        holder.hp = maximum*.61
        sim.damage(enemy, holder, maximum*.23/ramp, 'true')
        self.assertAlmostEqual(holder.hp, maximum*.38)
        sim.damage(enemy, holder, maximum*.02, 'true')
        advance(sim, t+.5)
        short, long = sorted(holder.shields)
        self.assertEqual((short[0], long[0]), (t+duration, t+45))
        self.assertAlmostEqual(short[1]/maximum, fraction*sustain*(1-.5/duration)-.02*ramp)
        self.assertAlmostEqual(long[1]/maximum, vow*sustain)
        self.assertAlmostEqual(holder.hp, maximum*.38)

    def red_buff_tick(self, t, radiant, ramp, sustain):
        sim, source, target = duel(t-1, 'DA_RedBuffRadiant' if radiant else 'DA_RedBuff')
        target.hp = 500
        sim.damage(source, target, 10, 'true', label='attack')
        hp = target.hp
        advance(sim, t-.05)
        self.assertAlmostEqual(target.hp, hp)
        sim.step()
        rate, amp = (.02, 1.06) if radiant else (.01, 1.03)
        self.assertAlmostEqual(hp-target.hp, target.stat('max_hp')*rate*amp*ramp)
        self.assertEqual(target.status['wound'], t+4)
        self.assertAlmostEqual(sim.heal(target, 100), 67*sustain)

    def ionic_spark_cast(self, t, radiant, ramp, sustain):
        sim, holder, caster = duel(t-.1, 'DA_IonicSparkRadiant' if radiant else 'DA_IonicSpark')
        caster.stats['mr'] = 100
        caster.mana = cost = caster.stat('max_mana')
        caster.next_action = t
        hp = caster.hp
        sim.step()  # establish the aura before the cast regardless of actor order
        self.assertEqual(caster.hp, hp)
        self.assertGreater(caster.status['shred'], t)
        sim.step()
        self.assertEqual(caster.casts, 1)
        self.assertAlmostEqual(hp-caster.hp, cost*(3 if radiant else 1.5)*ramp/1.7)


def boundary_case(check, second, radiant):
    def test(self):
        stacks = second-29
        check(self, second, radiant, 1.10**stacks, max(3, 10-stacks)/10)
    return test


for scenario in (
    OvertimeLoadouts.bramble_retaliation,
    OvertimeLoadouts.bloodthirster_counterattack,
    OvertimeLoadouts.gunblade_split_healing,
    OvertimeLoadouts.sterak_decay_with_vow,
    OvertimeLoadouts.red_buff_tick,
    OvertimeLoadouts.ionic_spark_cast,
):
    for tier in ('ordinary', 'radiant'):
        for second in range(30, 45):
            name = f'test_{scenario.__name__}_{tier}_{second}s'
            setattr(OvertimeLoadouts, name, boundary_case(scenario, second, tier == 'radiant'))
