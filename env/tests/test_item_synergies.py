"""Combined ordinary and radiant effects through combat's hit and timer paths."""
import unittest

from env.combat.engine import Combat
from env.tests.test_combat import spec
from env.tests.test_item_effects import fight
from env.tests.test_mechanics import advance


def duel(*gear):
    sim = fight(*gear)
    for unit in sim.units:
        unit.next_action = 100
        unit.stats['crit'] = 0
    return sim, *sim.units


class ItemSynergyTests(unittest.TestCase):
    def test_mail_health_gain_refreshes_justice_before_retaliation(self):
        from itertools import permutations
        for gear in permutations(['DA_HandOfJustice', 'DA_BrambleVest', 'DA_Artifact_MogulsMail']):
            with self.subTest(gear=gear):
                sim = Combat([[spec('DA_Taric19', items=list(gear))], [spec('DA_Taric19')]], traits=False)
                holder, enemy = sim.units
                hp = holder.hp
                lost = sim.damage(enemy, holder, (hp / 2 + 1) / .95, 'true', label='attack')
                self.assertEqual(holder.stat('max_hp'), hp + 3)
                retaliation = enemy.stat('max_hp') - enemy.hp
                self.assertAlmostEqual(holder.hp, hp - lost + 3 + retaliation * .12)

    def test_bramble_uses_justice_omnivamp_after_the_triggering_hit(self):
        for suffix, vamp in [('', .12), ('Radiant', .25)]:
            gear = ['DA_HandOfJustice' + suffix, 'DA_BrambleVest']
            for order in (gear, gear[::-1]):
                for fraction, multiplier in [(.4, 1), (.6, 2)]:
                    with self.subTest(items=order, damage=fraction):
                        sim = Combat([[spec('DA_Taric19', items=order)], [spec('DA_Taric19', 2)]],
                                     traits=False)
                        holder, enemy = sim.units
                        hp = holder.hp
                        lost = sim.damage(enemy, holder, fraction * hp, 'true', label='attack')
                        retaliation = enemy.stat('max_hp') - enemy.hp
                        self.assertGreater(retaliation, 0)
                        self.assertAlmostEqual(holder.hp, hp - lost + retaliation * vamp * multiplier)

    def test_radiant_edge_heal_refreshes_justice_before_the_next_attack(self):
        for suffix in ('', 'Radiant'):
            gear = ['DA_HandOfJustice' + suffix, 'DA_EdgeOfNightRadiant']
            for order in (gear, gear[::-1]):
                with self.subTest(items=order):
                    sim = Combat([[spec('DA_Senna19', items=order)], [spec('DA_Taric19', 3)]])
                    holder, enemy = sim.units
                    holder.stats['crit'] = 0
                    full = [holder.stat(k) for k in ('ad', 'ap', 'vamp')]
                    sim.damage(enemy, holder, .7 * holder.hp, 'true')
                    self.assertEqual(holder.hp, holder.stat('max_hp'))
                    for key, value in zip(('ad', 'ap', 'vamp'), full):
                        self.assertAlmostEqual(holder.stat(key), value)
                    sim.resolve_attack(holder, enemy, holder.attack_generation)
                    hit, = [e for e in sim.events if e.get('label') == 'attack' and e['kind'] == 'damage']
                    self.assertAlmostEqual(hit['calculation']['raw'], full[0])

    def test_hatchet_loses_speed_as_missing_health_is_recovered(self):
        sim, holder, enemy = duel('DA_Artifact_HellfireHatchet')
        initial = holder.stat('as')
        sim.damage(enemy, holder, holder.hp * .4, 'true')
        bonus = holder.stat('as') - initial
        self.assertGreater(bonus, 0)
        sim.heal(holder, holder.stat('max_hp') * .2)
        self.assertAlmostEqual(holder.stat('as'), initial + bonus / 2)
        sim.heal(holder, holder.stat('max_hp'))
        self.assertAlmostEqual(holder.stat('as'), initial)

    def test_nashors_counts_critical_replacement_attacks_once(self):
        for champion in ('DA_Ashe19', 'DA_Graves19'):
            with self.subTest(champion=champion):
                gear = ['DA_NashorsTooth', 'DA_InfinityEdge']
                sim = Combat([[spec(champion, items=gear)], [spec('DA_Taric19', 3)]], traits=False)
                u, target = sim.units
                u.champion_state.update(empowered_attacks=2, replace_basic_attack=True,
                                        lulu_onhit_until=5, lulu_onhit_value=20)
                for crit in (1, 0):
                    u.stats['crit'] = crit
                    u.mana = 0
                    sim.resolve_attack(u, target, u.attack_generation)
                grants = [e['amount'] for e in sim.events
                          if e['kind'] == 'mana' and 'Nashors' in e['rule_id']]
                self.assertEqual(grants, [4, 2])

    def test_nashors_uses_attack_crit_despite_additional_damage(self):
        for suffix, base in [('', 2), ('Radiant', 4)]:
            tooth = 'DA_NashorsTooth' + suffix
            for extra in ('DA_Artifact_WitsEnd', 'DA_Artifact_TitanicHydra', None):
                orders = ([extra, tooth], [tooth, extra]) if extra else ([tooth],)
                for gear in orders:
                    with self.subTest(gear=gear):
                        sim = Combat([[spec('DA_Senna19', items=gear)], [spec('DA_Taric19', 3)]],
                                     traits=False)
                        u, target = sim.units
                        if not extra:
                            u.champion_state.update(lulu_onhit_until=5, lulu_onhit_value=20)
                        for crit in (1, 0):
                            u.stats['crit'] = crit
                            u.mana = 0
                            sim.resolve_attack(u, target, u.attack_generation)
                        grants = [e['amount'] for e in sim.events
                                  if e['kind'] == 'mana' and tooth in e['rule_id']]
                        self.assertEqual(grants, [base + 2, base])

    def test_crownguard_shields_use_all_opening_health_and_receiving_bonuses(self):
        for extra in ('DA_WarmogsArmor', 'DA_BrambleVest', 'DA_Artifact_TheIndomitable',
                      'DA_DragonsClaw', 'DA_CrownguardRadiant'):
            gear = ['DA_Crownguard', extra]
            for order in (gear, gear[::-1]):
                with self.subTest(order=order):
                    sim = Combat([[spec('DA_Senna19', items=order)], [spec()]], traits=False)
                    holder = sim.units[0]
                    fractions = [.2, .3] if extra == 'DA_CrownguardRadiant' else [.2]
                    multiplier = 1.7 if len(fractions) == 2 else 1.2
                    self.assertEqual(len(holder.shields), len(fractions))
                    for (end, shield), fraction in zip(sorted(holder.shields), fractions):
                        self.assertEqual(end, 8)
                        self.assertAlmostEqual(shield, holder.hp * fraction * multiplier)

    def test_conditional_amp_adds_to_existing_amp_and_weakening(self):
        for gear, base, tank, far in (
            (['DA_GiantSlayer'] * 2, .30, .30, 0),
            (['DA_GiantSlayer', 'DA_Artifact_SnipersFocus'], .15, .15, .40),
            (['DA_GiantSlayer_Radiant', 'DA_GiantSlayer', 'DA_Artifact_SnipersFocus'], .45, .45, .40),
        ):
            for enemy in ('DA_Taric19', 'DA_Ashe19'):
                sim = Combat([[spec('DA_Ashe19', items=gear)], [spec(enemy, 3)]], traits=False)
                source, target = sim.units
                source.pos = (3, 0)
                for weakened in (False, True):
                    if weakened:
                        sim.cc(source, 'weaken_amp', 5)
                    for distance in (3, 4):
                        with self.subTest(gear=gear, enemy=enemy, weakened=weakened, distance=distance):
                            target.pos = (3, distance)
                            bonus = (tank if enemy == 'DA_Taric19' else 0) + (far if distance >= 4 else 0)
                            dealt = sim.damage(source, target, 100, 'true', can_crit=False)
                            self.assertAlmostEqual(dealt, 100 * (1 + base + bonus - .1 * weakened))

    def test_flail_accepts_new_crit_on_stack_expiry(self):
        for suffix, gain in (('', .05), ('Radiant', .1)):
            with self.subTest(tier=suffix):
                sim, source, target = duel('DA_StrikersFlail' + suffix)
                initial = source.stat('amp')
                source.stats['crit'] = 1
                sim.t = .56
                for _ in range(5):
                    sim.damage(source, target, 1, 'true', label='attack')
                self.assertAlmostEqual(source.stat('amp'), initial + 4 * gain)
                sim.t = 5.56 - sim.dt
                sim.step()
                self.assertAlmostEqual(source.stat('amp'), initial)
                sim.damage(source, target, 1, 'true', label='attack')
                self.assertAlmostEqual(source.stat('amp'), initial + gain)

    def test_burn_refresh_cannot_steal_or_cancel_a_due_tick(self):
        for dt in (.05, .15, .24):
            for opening, refresh, count in [('RedBuffRadiant', 'Morellonomicon', 10),
                                            ('RedBuff', 'RedBuffRadiant', 5)]:
                for schedule_at in (0, 4.3):
                    with self.subTest(dt=dt, opening=opening, schedule_at=schedule_at):
                        attackers = [spec('DA_Jax19', items=['DA_' + opening]),
                                     spec('DA_Ashe19', items=['DA_' + refresh], pos=[2, 2])]
                        sim = Combat([attackers, [spec('DA_Taric19', 3)]], traits=False, dt=dt)
                        first, second, target = sim.units
                        for unit in sim.units:
                            unit.next_action = 20
                        sim.damage(first, target, 1)
                        advance(sim, schedule_at)
                        sim.later(5 - sim.t, lambda: sim.damage(second, target, 1))
                        advance(sim, 16)
                        owners = [e['source'] for e in sim.events if e.get('label') == 'burn']
                        self.assertEqual(owners, [first.uid] * 5 + [second.uid] * count)

    def test_refresh_just_before_expiry_shares_the_pending_burn_tick(self):
        for dt in (.05, .15, .24):
            with self.subTest(dt=dt):
                sim = Combat([[spec('DA_Jax19'), spec('DA_Ashe19', pos=[2, 2])],
                              [spec('DA_Taric19', 3)]], traits=False, dt=dt)
                first, second, target = sim.units
                for unit in sim.units:
                    unit.next_action = 20
                sim.apply_burn(first, target, .02, 5)
                sim.later(4.99, lambda: sim.apply_burn(second, target, .01, 10))
                advance(sim, 16)
                hits = [e for e in sim.events if e.get('label') == 'burn']
                self.assertEqual([e['source'] for e in hits], [first.uid] * 5 + [second.uid] * 10)
                for deadline, hit in enumerate(hits, 1):
                    self.assertLessEqual(deadline, hit['t'])
                    self.assertLess(hit['t'], deadline + dt)

    def test_overlapping_burns_keep_tick_deadlines_and_source(self):
        for dt in (.05, .03, .15, .24):
            with self.subTest(dt=dt):
                attackers = [spec('DA_Ashe19', items=['DA_RedBuffRadiant']),
                             spec('DA_Ashe19', items=['DA_Morellonomicon'], pos=[1, 4])]
                sim = Combat([attackers, [spec('DA_Garen19', 3)]], traits=False, dt=dt)
                strong, weak, target = sim.units
                for unit in sim.units:
                    unit.next_action = 20
                for source in (strong, weak):
                    sim.damage(source, target, 1, 'true', label='attack')
                advance(sim, 11.5)
                hits = [e for e in sim.events if e['kind'] == 'damage' and e['label'] == 'burn']
                self.assertEqual([e['source'] for e in hits], [strong.uid] * 5 + [weak.uid] * 5)
                for second, hit in enumerate(hits, 1):
                    self.assertGreaterEqual(hit['t'], second)
                    self.assertLess(hit['t'], second + dt)
                    rate = .02 if second <= 5 else .01
                    self.assertAlmostEqual(hit['calculation']['raw'], target.base_hp * rate)

    def test_sterak_decays_before_queued_damage_regardless_of_scheduling_order(self):
        for suffix, fraction, duration in [('', .4, 4), ('Radiant', .8, 6)]:
            for dt in (.05, .25):
                for delay in (0, 1 - dt):
                    with self.subTest(tier=suffix, dt=dt, delay=delay):
                        gear = ['DA_SteraksGage' + suffix]
                        sim = Combat([[spec('DA_Jax19')], [spec('DA_Taric19', items=gear)]],
                                     traits=False, dt=dt)
                        attacker, holder = sim.units
                        attacker.next_action = holder.next_action = 10
                        hp = holder.hp
                        sim.damage(attacker, holder, .45 * hp, 'true')
                        advance(sim, delay)
                        sim.later(1 - delay, lambda: sim.damage(attacker, holder, fraction * hp, 'true'))
                        advance(sim, 1)
                        self.assertAlmostEqual(holder.hp, .55 * hp - fraction * hp / duration)

    def test_threshold_shields_decay_and_expire_independently(self):
        for suffix, sterak, duration, blood, vow, vamp in [
            ('', .4, 4, .25, .2, .15),
            ('Radiant', .8, 6, .5, .5, .3),
        ]:
            with self.subTest(tier=suffix):
                sim, u, enemy = duel('DA_SteraksGage'+suffix, 'DA_Bloodthirster'+suffix,
                                     'DA_ProtectorsVow'+suffix)
                hp, initial = u.hp, u.stat('vamp')

                def shield_fraction():
                    return sum(amount for _, amount in u.shields) / hp

                sim.damage(enemy, u, .39*hp, 'true')
                self.assertFalse(u.shields)
                sim.damage(enemy, u, .22*hp, 'true')
                self.assertAlmostEqual(shield_fraction(), sterak+blood+vow)
                advance(sim, 1)
                self.assertAlmostEqual(shield_fraction(), sterak*(1-1/duration)+blood+vow)
                advance(sim, 6.1)
                self.assertAlmostEqual(shield_fraction(), vow)
                sim.damage(enemy, u, .1*hp, 'true')
                self.assertAlmostEqual(u.hp, .39*hp)
                self.assertAlmostEqual(shield_fraction(), vow-.1)
                self.assertAlmostEqual(u.stat('vamp'), initial+vamp)

    def test_crit_mana_is_per_hit_but_flail_amp_lasts_five_seconds(self):
        for suffix, mana, amp in [('', 7, .05), ('Radiant', 14, .1)]:
            with self.subTest(tier=suffix):
                sim, u, enemy = duel('DA_NashorsTooth'+suffix, 'DA_SpearOfShojin'+suffix,
                                     'DA_StrikersFlail'+suffix)
                control, tank, target = duel()
                initial = u.stat('amp')
                for crit in (0, 1, 0):
                    u.stats['crit'] = crit
                    u.mana = tank.mana = 0
                    sim.resolve_attack(u, enemy, u.attack_generation)
                    control.resolve_attack(tank, target, tank.attack_generation)
                    self.assertAlmostEqual(u.mana-tank.mana, mana+2*crit)
                    self.assertAlmostEqual(u.stat('amp'), initial+(u.attacks >= 2)*amp)
                advance(sim, 5.1)
                self.assertAlmostEqual(u.stat('amp'), initial)

    def test_kraken_caps_while_rageblade_and_archangel_keep_ticking(self):
        for suffix, ad, speed, tick, ap in [
            ('', .035, .15, .07, 20),
            ('Radiant', .07, .3, .16, 40),
        ]:
            with self.subTest(tier=suffix):
                kraken = 'DA_KrakensFury_Radiant' if suffix else 'DA_KrakensFury'
                sim, u, enemy = duel(kraken, 'DA_GuinsoosRageblade'+suffix,
                                     'DA_ArchangelsStaff'+suffix)
                enemy.hp = enemy.stats['max_hp'] = 100000
                base_speed = u.definition['base_stats']['attack_speed']
                start_ad, start_speed, start_ap = u.stat('ad'), u.stat('as'), u.stat('ap')
                for count in range(1, 17):
                    sim.resolve_attack(u, enemy, u.attack_generation)
                    self.assertAlmostEqual(u.stat('ad'), start_ad+min(15, count)*ad*u.base_ad)
                    self.assertAlmostEqual(u.stat('as'), start_speed+(count >= 15)*speed*base_speed)
                for second in (4, 5, 10):
                    advance(sim, second)
                    self.assertAlmostEqual(u.stat('as'), start_speed+(speed+second*tick)*base_speed)
                    self.assertAlmostEqual(u.stat('ap'), start_ap+(second//5)*ap)

    def test_bramble_retaliation_cooldown_and_steadfast_damage_reduction(self):
        for suffix, attack, high, low, reflect in [
            ('', .95, .85, .95, 100),
            ('Radiant', .9, .7, .9, 200),
        ]:
            with self.subTest(tier=suffix):
                sim, u, enemy = duel('DA_BrambleVest'+suffix, 'DA_SteadfastHeart'+suffix)
                enemy.pos, u.pos = (3, 2), (3, 3)
                enemy.stats['mr'] = 0
                start = enemy.hp
                self.assertAlmostEqual(sim.damage(enemy, u, 100, 'true'), 100*high)
                self.assertEqual(enemy.hp, start)
                for time, hits in [(0, 1), (1.9, 1), (2.1, 2)]:
                    advance(sim, time)
                    factor = high if time == 0 else low
                    dealt = sim.damage(enemy, u, 100, 'true', label='attack')
                    self.assertAlmostEqual(dealt, 100*factor*attack)
                    self.assertAlmostEqual(start-enemy.hp, hits*reflect)
                    u.hp = u.stat('max_hp')/2

    def test_wound_expires_between_visage_and_dragons_claw_heals(self):
        for visage, claw, missing, maximum in [
            ('DA_SpiritVisage', 'DA_DragonsClaw', .02, .025),
            ('DA_SpiritVisage_Radiant', 'DA_DragonsClawRadiant', .04, .05),
        ]:
            with self.subTest(item=visage):
                sim, u, enemy = duel(visage, claw)
                hp = u.stat('max_hp')
                u.hp = hp/2
                sim.cc(u, 'wound', 1.5)
                advance(sim, 1)
                first = .5 + .5*missing*.67
                self.assertAlmostEqual(u.hp/hp, first)
                # Claw's two-second heal was queued before Visage's second tick.
                advance(sim, 2)
                second = first + maximum
                self.assertAlmostEqual(u.hp/hp, second+(1-second)*missing)
