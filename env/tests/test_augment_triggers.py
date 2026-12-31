"""Boundary and eligibility checks for combat augment triggers on idle boards."""
import unittest

from env.combat import augments
from env.combat.engine import Combat, distance
from env.tests.test_combat import spec


KINDS = {
    "ascension", "baron", "clockwork", "corrosion", "drop", "espresso",
    "growing_ad", "heart", "light_sky", "pit", "river", "soul", "spirit",
    "viktor", "electro", "orbs", "seraphim", "hearts", "statues", "gunblade",
    "slay", "fighter_flight", "deathbringer",
}


class AugmentAreaTests(unittest.TestCase):
    def test_electrocharge_cooldown_includes_exactly_one_second(self):
        for pick in ("DA_ElectrochargeI", "DA_ElectrochargeII"):
            with self.subTest(pick=pick):
                sim = Combat([[spec("DA_Taric19", 3)], [spec("DA_Ashe19")]],
                             traits=False, dt=.01, augments=[[pick], []])
                holder, attacker = sim.units
                for t in (.28, .53, .78, 1.03, 1.28, 1.53, 1.78, 2.03):
                    sim.t = t
                    sim.resolve_attack(attacker, holder, attacker.attack_generation)
                self.assertEqual([e['t'] for e in sim.events if e.get('label') == 'augment'], [1.03, 2.03])

    def test_electrocharge_cannot_follow_a_takedown_dash(self):
        foes = [spec("DA_Ashe19"), spec("DA_Garen19", pos=[3, 0])]
        sim = Combat([[spec("DA_Taric19")], foes], traits=False,
                     augments=[["DA_ElectrochargeII", "DA_ChallengersGrace"], []])
        holder, attacker, backline = sim.units
        attacker.hp = 1
        for _ in range(4):
            sim.resolve_attack(attacker, holder, attacker.attack_generation)
        self.assertFalse(attacker.alive)
        self.assertEqual(distance(holder.pos, backline.pos), 1)
        self.assertEqual(backline.hp, backline.stat("max_hp"))

    def test_bramble_retaliation_stays_at_the_original_hex_after_a_dash(self):
        tank = spec("DA_Taric19", items=["DA_BrambleVest"])
        foes = [spec("DA_Ashe19"), spec("DA_Garen19", pos=[3, 0])]
        sim = Combat([[tank], foes], traits=False, augments=[["DA_ChallengersGrace"], []])
        holder, attacker, backline = sim.units
        attacker.hp = 1
        sim.resolve_attack(attacker, holder, attacker.attack_generation)
        self.assertFalse(attacker.alive)
        self.assertEqual(distance(holder.pos, backline.pos), 1)
        self.assertEqual(backline.hp, backline.stat("max_hp"))

    def test_takedown_dash_cannot_move_an_area_hit_in_progress(self):
        for name in ("Braum", "Katarina", "Kennen", "DrMundo", "Lillia", "Renekton"):
            for reverse in (False, True):
                with self.subTest(name=name, reverse=reverse):
                    team = [spec(f"DA_{name}19")]
                    picks = ["DA_ChallengersGrace"]
                    if name in ("Lillia", "Renekton"):
                        picks.append(f"DA_{name}19_HeroAugment")
                    if name == "Renekton":
                        team.append(spec("DA_Taric19", pos=[1, 3]))
                    foes = [spec("DA_Ashe19"), spec("DA_Garen19", 3, pos=[3, 0])]
                    if reverse:
                        foes.reverse()
                    sim = Combat([team, foes], traits=False, augments=[picks, []])
                    for unit in sim.units:
                        unit.next_action = 100
                    caster = sim.units[0]
                    near, far = sorted(sim.enemies(caster), key=lambda v: distance(caster.pos, v.pos))
                    near.hp = 1
                    if name == "Renekton":
                        sim.units[1].hp = 20  # Trigger the rescue dive.
                        sim.step()
                    elif name != "Kennen":
                        sim.invoke(caster, "on_cast", near)
                    if name in ("Kennen", "DrMundo"):
                        while sim.t < 1:
                            sim.step()
                    self.assertFalse(near.alive)
                    self.assertEqual(distance(caster.pos, far.pos), 1)
                    self.assertEqual(far.hp, far.stat("max_hp"))
                    self.assertNotIn("captivated", far.status)
                    self.assertNotIn("stun", far.status)
                    if name in ("Kennen", "DrMundo"):
                        while sim.t < 2:
                            sim.step()
                        self.assertLess(far.hp, far.stat("max_hp"))


class AugmentTriggers(unittest.TestCase):
    def board(self, names=("Ashe",), enemies=1, item=None, **state):
        team = [spec(f"DA_{name}19", pos=[0, i]) for i, name in enumerate(names)]
        if item:
            team[0]["items"] = ["DA_" + item]
        opponents = [spec("DA_Ashe19", pos=[0, i]) for i in range(enemies)]
        pick = {"id": self.cid, "state": state}
        self.sim = Combat([team, opponents], traits=False, dt=.1, stage=3, augments=[[pick], []])
        for unit in self.sim.units:
            unit.next_action = 1000
            unit.stats["crit"] = 0
        return self.sim.units

    def at(self, second):
        while self.sim.t < second:
            self.sim.step()

    def procs(self):
        return [e for e in self.sim.events if e["kind"] == "damage" and e["label"] == "augment"]

    def delayed(self, stat, change, time=12):
        owner, enemy = self.board()
        initial = owner.stat(stat)
        enemy_start = enemy.stat(stat)
        self.at(time - .1)
        self.assertEqual(owner.stat(stat), initial)
        for t in (time, time + 1):
            self.at(t)
            self.assertAlmostEqual(owner.stat(stat), initial + change(owner))
            self.assertEqual(enemy.stat(stat), enemy_start)

    def ascension(self):
        self.delayed("amp", lambda u: {"DA_Ascension": .35, "DA_PartialAscension": .2}[self.cid])

    def espresso(self):
        self.delayed("as", lambda u: .2 * u.base_as)

    def river(self):
        self.delayed("mana_regen", lambda u: 2)

    def baron(self):
        owner, enemy = self.board()
        for t, ticks in ((8.9, 0), (9, 1), (10, 2)):
            self.at(t)
            self.assertAlmostEqual(owner.stat("ad"), owner.base_ad * (1 + .04 * ticks))
            self.assertEqual(owner.stat("ap"), enemy.stat("ap") + 4 * ticks)

    def clockwork(self):
        owner, enemy = self.board()
        for t, ticks in ((2.9, 0), (3, 1), (6, 2)):
            self.at(t)
            self.assertAlmostEqual(owner.stat("as"), enemy.stat("as") * (1 + ticks * .12))

    def growing_ad(self):
        owner, enemy = self.board()
        for t, bonus in ((4.9, .1), (5, .14), (10, .18)):
            self.at(t)
            self.assertAlmostEqual(owner.stat("ad"), enemy.stat("ad") * (1 + bonus))

    def corrosion(self):
        owner, first, second = self.board(enemies=2)
        first.pos, second.pos = (5, 0), (6, 0)
        self.at(2)
        for stat in ("armor", "mr"):
            self.assertEqual(first.stat(stat), owner.stat(stat) - 3)
            self.assertEqual(second.stat(stat), owner.stat(stat))
        first.pos, second.pos = second.pos, first.pos
        self.at(4)
        for stat in ("armor", "mr"):
            self.assertEqual(first.stat(stat), second.stat(stat))

    def drop(self):
        owner, enemy = self.board()
        heal, hurt = {"DA_TheDrop": (.12, .08), "DA_TheDropGold": (.16, .12)}[self.cid]
        owner.hp /= 2
        hp = owner.hp
        self.at(11.9)
        self.assertEqual((owner.hp, enemy.hp), (hp, hp * 2))
        self.at(12)
        self.assertAlmostEqual(owner.hp, hp * (1 + 2 * heal))
        self.assertAlmostEqual(enemy.hp, hp * 2 * (1 - hurt))
        self.assertEqual([e["damage_type"] for e in self.procs()], ["true"])

    def heart(self):
        holder, former, enemy = self.board(("Ashe", "Ashe"), item="SteadfastHeart",
                                           permanent_health_by_unit={"0:0": 0, "0:1": 36})
        hp = holder.stat("max_hp")
        self.at(9.9)
        self.assertEqual(holder.stat("max_hp"), hp)
        self.at(10)
        self.assertEqual(holder.stat("max_hp"), hp + 18)
        self.assertEqual(former.stat("max_hp"), enemy.stat("max_hp") + 36)

    def light_sky(self):
        first, second, *targets = self.board(("Lux", "Jinx"), enemies=4)
        targets[1].hp /= 2
        self.at(3)
        hits = self.procs()
        self.assertCountEqual([e["target"] for e in hits], [targets[i].uid for i in (0, 2, 3)])
        for event in hits:
            self.assertAlmostEqual(event["calculation"]["raw"], targets[0].stat("max_hp") * .07)

    def pit(self):
        owner, enemy = self.board()
        owner.pos = (2, 0)
        self.at(.6)
        owner.pos = (1, 0)
        self.at(2)
        self.assertEqual(owner.stat("ap"), 100)
        owner.pos = (5, 0)
        self.at(2.4)
        self.assertEqual(owner.stat("ap"), 102.5)
        self.assertEqual(enemy.stat("ap"), 100)

    def soul(self):
        owner, enemy = self.board()
        self.at(9.9)
        augments.after_damage(self.sim, owner, enemy, 100, "attack")
        self.assertFalse(self.procs())
        self.at(10)
        augments.after_damage(self.sim, owner, enemy, 100, "attack")
        self.assertEqual([(e["amount"], e["damage_type"]) for e in self.procs()], [(10, "true")])
        self.at(12)
        self.assertEqual(owner.stat("ap"), 115)

    def spirit(self):
        holder, near, far, _ = self.board(("Ashe",) * 3, item="SpiritVisage")
        near.hp -= 200
        far.hp -= 200
        self.at(5)
        self.assertEqual(near.hp - far.hp, 16)
        self.at(10)
        self.assertAlmostEqual(near.hp - far.hp, 16 + 184 * .08)

    def viktor(self):
        owner, enemy = self.board()
        for t in (8, 18):
            self.at(t - .1)
            self.assertLessEqual(enemy.status.get("stun", 0), self.sim.t)
            self.at(t)
            self.assertEqual(enemy.status["stun"], t + 1.5)
            self.assertNotIn("stun", owner.status)

    def electro(self):
        owner, attacker, far = self.board(enemies=2)
        attacker.pos, far.pos = (3, 1), (3, 2)
        raw = {"DA_ElectrochargeI": 60, "DA_ElectrochargeII": 85}[self.cid]
        for t, attacks, expected in ((0, 3, 0), (0, 1, 1), (.9, 4, 1), (1, 4, 2)):
            self.at(t)
            for _ in range(attacks):
                augments.on_attack(self.sim, attacker, owner)
            self.assertEqual([(e["target"], e["calculation"]["raw"]) for e in self.procs()],
                             [(attacker.uid, raw)] * expected)

    def orbs(self):
        close, edge, outside, victim = self.board(("Ashe", "Alistar", "Ashe"))
        victim.pos, close.pos, edge.pos, outside.pos = (3, 0), (3, 1), (3, 3), (3, 4)
        close.hp, edge.hp, outside.hp = 200, 20, 1
        self.sim.execute(close, victim)
        heal = {"DA_HealingOrbsI": 250, "DA_HealingOrbsII": 575}[self.cid]
        self.assertEqual((close.hp, edge.hp, outside.hp), (200, 20 + heal, 1))

    def seraphim(self):
        holder, other, _ = self.board(("Ashe", "Ashe"), item="ArchangelsStaff")
        regen = holder.stat("mana_regen")
        control = other.stat("mana_regen")
        for ap, gain in ((109, 0), (110, 2), (130, 2), (109, 0)):
            holder.stats["ap"] = other.stats["ap"] = ap
            self.sim.step()
            self.assertEqual(holder.stat("mana_regen"), regen + gain)
            self.assertEqual(other.stat("mana_regen"), control)

    def hearts(self):
        first, second, other, _ = self.board(("Lux", "Jinx", "Ashe"))
        augments.on_cast(self.sim, other, 100)
        augments.on_cast(self.sim, first, 649)
        self.assertFalse(first.shields)
        augments.on_cast(self.sim, second, 651)
        for member in (first, second):
            self.assertEqual(member.shields, [[6, member.stat("max_hp") * .1]] * 2)
        self.assertFalse(other.shields)

    def statues(self):
        *team, enemy = self.board(("Ashe",) * 4, statue_health_fraction=.5)
        for victim in team:
            self.sim.execute(enemy, victim)
        statues = [u for u in self.sim.units if u.kernel_state.get("augment_statue")]
        self.assertEqual(len(statues), 3)
        self.assertEqual(statues[0].stat("max_hp"), team[0].stat("max_hp") / 2)
        enemy.pos = (2, 0)
        self.sim.execute(enemy, statues[0])
        self.assertEqual(enemy.status["stun"], 4)
        self.assertEqual(enemy.status["captivated"], 4)

    def gunblade(self):
        holder, low, middle, enemy = self.board(("Ashe",) * 3, item="HextechGunblade")
        low.hp, middle.hp = 10, 100
        augments.after_damage(self.sim, holder, enemy, 100, "augment")
        self.assertEqual(middle.hp, 100)
        self.sim.damage(holder, enemy, 100, "true", label="ability")
        self.assertEqual((low.hp, middle.hp), (30, 115))

    def slay(self):
        second, first, eve, enemy = self.board(("Kaisa", "Kaisa", "Evelynn"), item="SteadfastHeart")
        augments.on_attack(self.sim, first, enemy)
        self.assertEqual(eve.stat("crit"), 0)
        augments.on_attack(self.sim, second, enemy)
        self.assertEqual([u.stat("crit") for u in (first, second, eve)], [0, .03, .03])
        enemy.hp = .11 * enemy.stat("max_hp")
        for crit in (.99, 1):
            eve.stats["crit"] = crit
            augments.after_damage(self.sim, eve, enemy, 1, "ability")
            self.assertEqual(enemy.alive, crit < 1)

    def fighter_flight(self):
        fighter, ranged, _ = self.board(("Briar", "Ashe"))
        gain = {"DA_FighterFlight": .1, "DA_FighterFlightII": .18}[self.cid]
        for fraction, mult in ((.5, 1), (.49, 2), (.4, 2), (.6, 1)):
            fighter.hp = fighter.stat("max_hp") * fraction
            self.sim.step()
            self.assertAlmostEqual(fighter.stat("as"), fighter.base_as * (1 + mult * gain))
            self.assertAlmostEqual(fighter.items_state["move_speed_multiplier"], 1 + mult * .2)
            self.assertEqual(ranged.stat("as"), ranged.base_as)

    def deathbringer(self):
        member, other, first, second = self.board(("Camille", "Ashe"), enemies=2, takedowns=1)
        runtime = self.sim.augment_runtime[0][self.cid]
        self.sim.execute(other, first)
        self.assertEqual(runtime["takedowns"], 1)
        self.sim.execute(member, second)
        self.assertEqual(runtime["takedowns"], 2)


class AugmentTimingTests(unittest.TestCase):
    def test_deathbringer_counts_a_rock_assist_once_on_the_final_kill(self):
        cid = "DA_DemonVision19_Deathbringer"
        for side in (0, 1):
            for mode in ("direct", "delayed", "kill", "none"):
                with self.subTest(side=side, mode=mode):
                    team = [spec("DA_Camille19"), spec("DA_Ashe19", pos=[0, 2])]
                    boards = [team, [spec("DA_Taric19")]]
                    picks = [[dict(id=cid, state={"takedowns": 1})], []]
                    sim = Combat(boards if side == 0 else boards[::-1],
                                 augments=picks if side == 0 else picks[::-1])
                    rock, ally = sim.living(side)
                    victim, = sim.living(1 - side)
                    for unit in sim.units:
                        unit.next_action = 10
                    if mode == "direct":
                        sim.damage(rock, victim, 10, "true")
                        sim.damage(rock, victim, 10, "true")
                    if mode == "delayed":
                        sim.dot(rock, victim, 10, 1, "true")
                    killer = rock if mode == "kill" else ally
                    sim.later(1.1, lambda: sim.damage(killer, victim, 5000, "true"))
                    runtime = sim.run()["augment_state"][side][cid]
                    self.assertEqual(runtime["takedowns"], 1 if mode == "none" else 2)

    def test_seraphim_pays_regen_on_the_current_ap_threshold(self):
        for staff, base in (("DA_ArchangelsStaff", 1), ("DA_ArchangelsStaffRadiant", 2)):
            with self.subTest(item=staff):
                sim = Combat([[spec("DA_Ashe19", items=[staff])], [spec()]], traits=False,
                             dt=.1, augments=[["DA_SeraphimsStaff"], []])
                holder, enemy = sim.units
                holder.next_action = enemy.next_action = 10
                for ap, bonus in ((130, 2), (109, 0), (110, 2), (110, 2), (109, 0)):
                    holder.stats["ap"] = ap
                    before = holder.mana
                    sim.step()
                    self.assertAlmostEqual(holder.mana - before, (base + bonus) * sim.dt)


def trigger_test(cid, kind):
    def test(self):
        self.cid = cid
        getattr(self, kind)()
    return test


for cid in sorted(augments.COMBAT_IDS):
    kind = augments.CATALOG[cid]["rule"]["kind"]
    if kind in KINDS:
        setattr(AugmentTriggers, "test_" + cid, trigger_test(cid, kind))
