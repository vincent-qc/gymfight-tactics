"""Cross-holder item effects during combat, including nested death triggers."""
import unittest

from env.combat import items
from env.combat.engine import Combat
from env.tests.test_artifact_edges import IDS, MAGE, TANK, advance, hits
from env.tests.test_combat import spec


def duel(left, right):
    sim = Combat([left, right], stage=4, traits=False)
    for unit in sim.units:
        unit.next_action = 45
    return sim, *sim.units


class ArtifactDynamics(unittest.TestCase):
    def test_hatchet_uses_new_max_health_immediately_after_mail_stacks(self):
        gear = [IDS['HellfireHatchet'], IDS['MogulsMail']]
        for order in (gear, gear[::-1]):
            with self.subTest(items=order):
                sim, holder, enemy = duel([spec('DA_Taric19', items=order)], [spec()])
                before = holder.stat('max_hp')
                sim.damage(enemy, holder, 500, 'true')
                self.assertEqual(holder.stat('max_hp'), before + 3)
                self.assertAlmostEqual(holder.stat('as'), holder.base_as * (1 + 1.5 * 500 / (before + 3)))

    def test_dusk_uses_one_resistance_total_for_the_whole_pulse(self):
        for paired in (False, True):
            for cols in ((3, 4), (4, 3)):
                with self.subTest(paired=paired, columns=cols):
                    gear = [IDS['AegisOfDusk']] + ([IDS['AegisOfDawn']] if paired else [])
                    enemies = [spec(TANK, pos=[0, c]) for c in cols] + [spec(TANK, pos=[2, 3])]
                    sim, holder, first, second, far = duel([spec(TANK, items=gear)], enemies)
                    before = holder.stat('mr')
                    second.stats['mr'] = 1
                    advance(sim, 1.25 if paired else 2.5)
                    self.assertEqual(holder.stat('mr'), before + 4)
                    self.assertEqual(second.stat('mr'), 0)
                    self.assertEqual(first.stat('mr'), far.stat('mr') - 3)
                    self.assertCountEqual(hits(sim), [(v.uid, 'magic', (before + 4) * .18)
                                                     for v in (first, second)])

    def test_wits_end_heals_a_living_holder_but_not_its_death_blast(self):
        sim, owner, enemy = duel([spec(TANK, 2, [IDS['VoidGauntlet'], IDS['WitsEnd']])],
                                 [spec(TANK, 2)])
        owner.hp -= 200
        damage = sim.damage(owner, enemy, 100, 'magic')
        sim.damage(enemy, owner, 9999, 'true')
        self.assertFalse(owner.alive)
        self.assertEqual(hits(sim), [(enemy.uid, 'magic', .3 * owner.stat('max_hp'))])
        heals = [e['amount'] for e in sim.events if e['kind'] == 'heal' and e['target'] == owner.uid]
        self.assertEqual(heals, [round(damage * .25, 4)])

    def test_bramble_retaliation_does_not_split_blast_with_fallen_defender(self):
        for hp in (1, 1000):
            with self.subTest(defender_hp=hp):
                sim, attacker, thorn, mage = duel(
                    [spec(TANK, 2, [IDS['VoidGauntlet']])],
                    [spec(TANK, 2, ['DA_BrambleVest']), spec(MAGE, pos=[1, 3])])
                attacker.pos, thorn.pos, mage.pos = (3, 2), (3, 3), (3, 4)
                attacker.hp, thorn.hp = 1, hp
                sim.damage(attacker, thorn, 100, 'true', label='attack')
                targets = [mage] if hp == 1 else [thorn, mage]
                share = .3 * attacker.stat('max_hp') / len(targets)
                self.assertEqual(hits(sim), [(attacker.uid, 'magic', 100)] +
                                 [(v.uid, 'magic', share) for v in targets])
                self.assertFalse(attacker.alive)
                self.assertEqual(thorn.alive, hp > 1)

    def test_opposing_void_blasts_resolve_each_death_once(self):
        def team():
            return [spec(TANK, 2, [IDS['VoidGauntlet']]),
                    spec(MAGE, items=[IDS['EternalPact'], IDS['SeekersArmguard']], pos=[3, 0])]

        sim, a, b, c, d = duel(team(), team())
        ap = b.stat('ap')
        a.hp = c.hp = 1
        sim.damage(d, a, 100, 'true')
        self.assertCountEqual([e['target'] for e in sim.events if e['kind'] == 'death'],
                              [a.uid, c.uid])
        # The return blast has no living target within four hexes.
        self.assertEqual(hits(sim), [(c.uid, 'magic', .3 * a.stat('max_hp'))])
        # Both lose a pact partner. Only the initiating mage earns a takedown.
        self.assertTrue(b.alive and d.alive)
        self.assertEqual(b.stat('ap'), ap + 40)
        self.assertEqual(d.stat('ap'), ap + 40 + 20)

    def test_return_blast_hits_only_living_neighbor_and_triggers_crest(self):
        sim, first, crest, idol, second, enemy = duel(
            [spec(TANK, 2, [IDS['VoidGauntlet']]),
             spec(MAGE, items=[IDS['LightshieldCrest']], pos=[1, 3]),
             spec(MAGE, items=[IDS['ForbiddenIdol']], pos=[3, 0])],
            [spec(TANK, 2, [IDS['VoidGauntlet']]), spec(MAGE, pos=[3, 0])])
        first.hp = second.hp = crest.hp = 1
        hp = idol.hp
        half = .7 * (crest.stat('armor') + crest.stat('mr')) / 2
        sim.damage(enemy, first, 100, 'true')
        self.assertEqual(hits(sim), [(second.uid, 'magic', .3 * first.stat('max_hp')),
                                     (crest.uid, 'magic', .3 * second.stat('max_hp'))])
        self.assertCountEqual([e['target'] for e in sim.events if e['kind'] == 'death'],
                              [first.uid, second.uid, crest.uid])
        self.assertFalse(first.shields)
        self.assertEqual(idol.shields, [[5, half]])
        self.assertAlmostEqual(idol.hp, hp + half)

    def test_crest_death_shield_converts_only_for_idol_ally(self):
        sim, crest, idol, plain, enemy = duel(
            [spec(TANK, items=[IDS['LightshieldCrest']]),
             spec(MAGE, items=[IDS['ForbiddenIdol']], pos=[2, 0]),
             spec(MAGE, pos=[2, 6])], [spec()])
        full = .7 * (crest.stat('armor') + crest.stat('mr'))
        hp, plain_hp = idol.hp, plain.hp
        sim.damage(enemy, crest, 9999, 'true')
        self.assertEqual(plain.shields, [[5, full]])
        self.assertEqual(idol.shields, [[5, full / 2]])
        advance(sim, 6)
        self.assertFalse(plain.shields or idol.shields)
        self.assertEqual(plain.stat('max_hp'), plain_hp)
        self.assertAlmostEqual(idol.hp, hp + full / 2)
        self.assertAlmostEqual(idol.stat('max_hp'), hp + full / 2)

    def test_silvermere_focus_against_temporary_and_permanent_immunity(self):
        sim, attacker, temporary, permanent = duel(
            [spec(TANK, items=[IDS['SilvermereDawn'], IDS['HorizonFocus']])],
            [spec(TANK, items=['DA_Quicksilver']),
             spec(TANK, items=[IDS['SilvermereDawn']], pos=[2, 3])])
        for t in (17, 19):
            advance(sim, t)
            for target in (temporary, permanent):
                items.on_attack(sim, attacker, target)
            self.assertNotIn('stun', permanent.status)
            if t == 17:
                self.assertNotIn('stun', temporary.status)
                self.assertFalse(hits(sim))
        self.assertAlmostEqual(temporary.status['stun'], sim.t + .8)
        self.assertEqual(hits(sim), [(temporary.uid, 'magic', .3 * temporary.stat('max_hp'))])

    def test_mittens_blocks_morello_burn_but_jewel_still_shreds(self):
        sim, caster, protected, plain = duel(
            [spec(MAGE, items=['DA_Morellonomicon', IDS['BlightingJewel']])],
            [spec(TANK, items=[IDS['Mittens']]), spec(TANK, pos=[2, 3])])
        for target in (protected, plain):
            mr = target.stat('mr')
            sim.damage(caster, target, 50, 'magic', label='ability')
            self.assertEqual(target.stat('mr'), mr - 2)
        self.assertNotIn('wound', protected.status)
        self.assertIn('wound', plain.status)
        before = protected.hp, plain.hp
        advance(sim, 2.1)
        self.assertEqual(protected.hp, before[0])
        self.assertAlmostEqual(before[1] - plain.hp, .02 * plain.stat('max_hp'))

    def test_only_bound_cast_funds_dawncore_cast(self):
        sim, mage, bound, other, _ = duel(
            [spec(MAGE, items=[IDS['EternalPact'], IDS['Dawncore']]),
             spec(TANK, 2, pos=[1, 3]), spec(TANK, pos=[1, 4])], [spec()])
        cost = mage.stat('max_mana')
        mage.mana = cost - 10
        for ally in (other, bound):
            ally.mana = ally.stat('max_mana')
            ally.next_action = 0
            sim.step()
            self.assertEqual(ally.casts, 1)
            if ally is other:
                self.assertAlmostEqual(mage.mana, cost - 10 + mage.stat('mana_regen') * sim.dt)
        self.assertEqual(mage.mana, cost)
        mage.next_action = 0
        sim.step()
        self.assertEqual(mage.casts, 1)
        self.assertAlmostEqual(mage.stat('max_mana'), cost * .95)
