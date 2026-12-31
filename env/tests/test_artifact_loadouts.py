"""Three-slot builds, shield conversion and health gains on the damage boundary."""
import unittest

from env.combat import items
from env.combat.engine import Combat
from env.tests.test_combat import spec
from training.loadouts import ART


# Pinned flat bonuses before equipment multipliers.
HEALTH = dict(AegisOfDawn=400, AegisOfDusk=400, ForbiddenIdol=500, HorizonFocus=250,
              Hullcrusher=500, InfinityForce=300, LightshieldCrest=0, MogulsMail=300,
              TheIndomitable=500, VoidGauntlet=300, TalismanOfAscension=450)
POWER = dict(BlightingJewel=20, CappaJuice=25, Dawncore=20, EternalPact=35,
             LichBane=55, LudensTempest=55, Manazane=15, SeekersArmguard=25,
             StatikkShiv=25, ZhonyasParadox=25)
SPEED = dict(GamblersBlade=.55, Mittens=.65, NavoriFlickerblade=.20,
             RapidFireCannon=.55, WitsEnd=.25)
# Fractional attack damage and omnivamp.
DRAIN = dict(DeathsDefiance=(.25, .25), Fishbones=(.35, 0), GoldCollector=(.35, 0),
             SilvermereDawn=(1.5, .3), SnipersFocus=(.2, 0))
CLEAVE = dict(HellfireHatchet=400, TitanicHydra=300)


def arena(champion, gear):
    sim = Combat([[spec('DA_' + champion + '19', 2, gear), spec(pos=[3, 0])],
                  [spec(star=3), spec(pos=[0, 2])]], traits=False, stage=5, seed=17)
    for unit in sim.units:
        unit.next_action = 45
    return sim


def advance(sim, until):
    while sim.t < until:
        sim.step()


class ArtifactLoadouts(unittest.TestCase):
    def check_build(self, cid, name):
        if name in HEALTH:
            champion, pair, check = 'Amumu', ['WarmogsArmorRadiant', 'ProtectorsVow'], self.shield
        elif name in POWER:
            champion, pair, check = 'Lux', ['RabadonsDeathcap', 'JeweledGauntletRadiant'], self.spell
        elif name in SPEED:
            champion, pair, check = 'Vayne', ['GuinsoosRageblade', 'RedBuffRadiant'], self.speed
        elif name in DRAIN:
            champion, pair, check = 'Olaf', ['Deathblade', 'BloodthirsterRadiant'], self.drain
        else:
            champion, pair, check = 'Sett', ['WarmogsArmorRadiant', 'Deathblade'], self.cleave
        gear = ['DA_' + item for item in pair]
        control = arena(champion, gear)
        for order in ([cid, *gear], [*reversed(gear), cid]):
            with self.subTest(order=order):
                check(name, arena(champion, order), control.units[0])

    def shield(self, name, sim, plain):
        u, _, enemy, _ = sim.units
        percent = .36 + (.15 if name == 'TheIndomitable' else 0)
        total = plain.base_hp * (1 + percent) + 1300 + HEALTH[name]
        self.assertAlmostEqual(u.stat('max_hp'), total)
        self.assertAlmostEqual(u.hp, total)
        # Vow only fires below 40%. Idol converts half the shield to flat health.
        u.hp = .41 * total
        sim.damage(enemy, u, .005 * total, 'true')
        self.assertFalse(u.shields)
        previous_hp_cap = u.stat('max_hp')
        sim.damage(enemy, u, .02 * total, 'true')
        if name == 'MogulsMail':
            # Simulator assumption: same-hit effects dispatch in slot order.
            # Vow sees the second stack only when Mail fires first.
            current_hp_cap = u.stat('max_hp')
            self.assertAlmostEqual(previous_hp_cap - total, 3)
            self.assertAlmostEqual(current_hp_cap - previous_hp_cap, 3)
            total = current_hp_cap if u.items[0] == 'DA_Artifact_MogulsMail' else previous_hp_cap
        vow = total * (.1 if name == 'ForbiddenIdol' else .2)
        self.assertAlmostEqual(sum(s[1] for s in u.shields), vow)
        if name == 'LightshieldCrest':
            advance(sim, 3)
            defenses = plain.stat('armor') + plain.stat('mr') + 110
            self.assertAlmostEqual(sum(s[1] for s in u.shields), vow + .7 * defenses)
        if name == 'ForbiddenIdol':
            self.assertAlmostEqual(u.stat('max_hp'), total + .1 * total)

    def spell(self, name, sim, plain):
        u, ally, target, _ = sim.units
        ap = plain.stat('ap') + POWER[name] * 1.15
        self.assertAlmostEqual(u.stat('ap'), ap)
        # Radiant Gauntlet brings Lux to guaranteed spell crit.
        self.assertAlmostEqual(sim.damage(u, target, u.stat('ap'), 'true'), ap * 1.4)
        if name == 'EternalPact':
            advance(sim, 6)
            self.assertAlmostEqual(sum(s[1] for s in ally.shields), 2 * ap)
        if name == 'StatikkShiv':
            u.attacks = 3
            items.on_attack(sim, u, target)
            hits = [e['calculation']['raw'] for e in sim.events
                    if e['kind'] == 'damage' and e['label'] == 'item']
            self.assertEqual(len(hits), 2)
            for hit in hits:
                self.assertAlmostEqual(hit, 15 + .35 * ap)

    def speed(self, name, sim, plain):
        u = sim.units[0]
        initial = plain.base_as * (1 + .1 + .8 + SPEED[name])
        self.assertAlmostEqual(sim.attack_speed(u), initial)
        for second in (1, 2, 3):
            advance(sim, second)
            self.assertAlmostEqual(sim.attack_speed(u), initial + second * .07 * plain.base_as)

    def drain(self, name, sim, plain):
        u, _, target, _ = sim.units
        ad, vamp = DRAIN[name]
        expected = plain.stat('ad') + plain.base_ad * ad * 1.15
        self.assertAlmostEqual(u.stat('ad'), expected)
        u.hp *= .65
        before = u.hp
        dealt = sim.damage(u, target, u.stat('ad'), 'physical', label='attack', can_crit=False)
        self.assertGreater(dealt, 0)
        self.assertAlmostEqual(u.hp - before, dealt * (.4 + vamp))

    def cleave(self, name, sim, plain):
        u, _, target, _ = sim.units
        hp = plain.stat('max_hp') + CLEAVE[name] * 1.3  # Sett
        self.assertAlmostEqual(u.stat('max_hp'), hp)
        items.on_attack(sim, u, target)
        hits = [e['calculation']['raw'] for e in sim.events
                if e['kind'] == 'damage' and e['label'] == 'item']
        expected = .03 * hp if name == 'HellfireHatchet' else .02 * hp + .04 * u.stat('ad')
        self.assertTrue(hits)
        for hit in hits:
            self.assertAlmostEqual(hit, expected)


for artifact in sorted(ART):
    suffix = artifact.rsplit('_', 1)[1]
    setattr(ArtifactLoadouts, 'test_' + suffix,
            lambda self, cid=artifact, name=suffix: self.check_build(cid, name))


class ItemSurvivalTests(unittest.TestCase):
    def test_sett_gains_amplified_health_without_erasing_damage(self):
        for artifact, gain in [('MogulsMail', 3), ('ForbiddenIdol', 50)]:
            with self.subTest(artifact=artifact):
                sim = arena('Sett', ['DA_Artifact_' + artifact])
                holder, _, enemy, _ = sim.units
                before = holder.hp
                sim.damage(enemy, holder, 100, 'true')
                if artifact == 'ForbiddenIdol':
                    sim.shield(holder, 100)
                    self.assertAlmostEqual(sum(s[1] for s in holder.shields), 50)
                self.assertAlmostEqual(holder.stat('max_hp'), before + gain * 1.3)
                self.assertAlmostEqual(holder.hp, holder.stat('max_hp') - 100)

    def test_mail_does_not_prevent_crest_death_shield(self):
        for remaining in (1, 0, -10000):
            with self.subTest(remaining=remaining):
                sim = arena('Amumu', ['DA_Artifact_MogulsMail', 'DA_Artifact_LightshieldCrest'])
                u, ally, enemy, _ = sim.units
                for _ in range(4):
                    sim.damage(enemy, u, 1, 'true')
                sim.damage(enemy, u, u.hp - remaining, 'true')
                self.assertEqual(u.hp, 4 if remaining > 0 else 0)
                self.assertEqual(u.alive, remaining > 0)
                self.assertEqual(len(ally.shields), int(remaining <= 0))

    def test_mail_preserves_olafs_single_revive(self):
        sim = arena('Olaf', ['DA_Artifact_MogulsMail'])
        u, _, enemy, _ = sim.units
        sim.damage(enemy, u, u.hp, 'true')
        self.assertTrue(u.alive)
        self.assertEqual(u.hp, u.stat('max_hp'))
        sim.damage(enemy, u, u.hp, 'true')
        self.assertFalse(u.alive)
        self.assertEqual([e['kind'] for e in sim.events if e['kind'] in ('revive', 'death')],
                         ['revive', 'death'])

    def test_idol_converts_threshold_shields_without_reviving(self):
        for name, ratio in [('ProtectorsVow', .2), ('SteraksGage', .4), ('Bloodthirster', .25),
                            ('ProtectorsVowRadiant', .5), ('SteraksGageRadiant', .8),
                            ('BloodthirsterRadiant', .5)]:
            for remaining in (1, 0, -10000):
                with self.subTest(name=name, remaining=remaining):
                    sim = arena('Ashe', ['DA_Artifact_ForbiddenIdol', 'DA_' + name])
                    u, _, enemy, _ = sim.units
                    half = u.hp * ratio / 2
                    sim.damage(enemy, u, u.hp - remaining, 'true')
                    self.assertEqual(u.alive, remaining > 0)
                    self.assertAlmostEqual(u.hp, 1 + half if remaining > 0 else 0)
                    if remaining > 0:
                        self.assertAlmostEqual(sum(s[1] for s in u.shields), half)

    def test_titans_last_stack_only_restores_health_on_nonlethal_hit(self):
        for name, ratio in [('DA_TitansResolve', .15), ('DA_TitansResolve_Radiant', .3)]:
            for remaining in (1, 0, -10000):
                with self.subTest(name=name, remaining=remaining):
                    sim = arena('Ashe', [name])
                    u, _, enemy, _ = sim.units
                    bonus = u.hp * ratio
                    for _ in range(24):
                        sim.damage(enemy, u, 1, 'true')
                    sim.damage(enemy, u, u.hp - remaining, 'true')
                    self.assertEqual(u.alive, remaining > 0)
                    self.assertAlmostEqual(u.hp, 1 + bonus if remaining > 0 else 0)

    def test_steraks_decay_preserves_damage_at_different_time_steps(self):
        for dt in (.025, .05, .1, .25):
            with self.subTest(dt=dt):
                gear = ['DA_Artifact_ForbiddenIdol', 'DA_SteraksGage']
                sim = Combat([[spec('DA_Taric19', items=gear)], [spec()]], traits=False, dt=dt)
                holder, enemy = sim.units
                holder.next_action = enemy.next_action = 5
                sim.damage(enemy, holder, holder.hp / 2, 'true')
                self.assertEqual(holder.shields, [[4, 300]])
                sim.step()
                self.assertAlmostEqual(holder.shields[0][1], 300 * (1 - dt / 4))
                advance(sim, 1)
                sim.damage(enemy, holder, 40, 'true')
                advance(sim, 2)
                self.assertAlmostEqual(holder.shields[0][1], 150 - 40)
                advance(sim, 4)
                self.assertFalse(holder.shields)

    def test_steraks_decay_uses_the_shield_left_after_conversion(self):
        for name, duration, ratio in [('DA_SteraksGage', 4, .4), ('DA_SteraksGageRadiant', 6, .8)]:
            idol = 'DA_Artifact_ForbiddenIdol'
            for gear in ([name], [name, idol], [idol, name]):
                with self.subTest(gear=gear):
                    sim = arena('Amumu', gear)
                    u, _, enemy, _ = sim.units
                    initial = u.hp * ratio * (.5 if idol in gear else 1)
                    sim.damage(enemy, u, u.hp / 2, 'true')
                    for quarter in range(4):
                        advance(sim, duration * quarter / 4)
                        self.assertAlmostEqual(sum(s[1] for s in u.shields), initial * (1 - quarter / 4))
                    advance(sim, duration)
                    self.assertFalse(u.shields)


class RetaliationTests(unittest.TestCase):
    def test_retaliation_can_heal_a_survivor_but_cannot_undo_a_lethal_hit(self):
        for health in (1, 400):
            with self.subTest(health=health):
                holder = spec('DA_Senna19', items=['DA_BrambleVest', 'DA_Bloodthirster'])
                sim = Combat([[holder], [spec('DA_Camille19', 3)]], traits=False)
                defender, attacker = sim.units
                defender.hp = health
                sim.damage(attacker, defender, 100, 'true', label='attack', can_crit=False)
                self.assertLess(attacker.hp, attacker.stat('max_hp'))
                if health == 1:
                    self.assertFalse(defender.alive)
                    self.assertEqual(defender.hp, 0)
                else:
                    hit = next(e for e in sim.events if e['kind'] == 'damage' and e['target'] == defender.uid)
                    self.assertGreater(defender.hp, hit['calculation']['hp_after'])
