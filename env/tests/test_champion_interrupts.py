"""Attack cancellation, cast release and mana banking across the pinned roster."""
import math
import unittest
from collections import Counter

from env.combat import domain
from env.combat.engine import CHAMPIONS, Combat
from env.combat.timing import PROFILES
from env.game.engine import Match
from env.lib.hex import to_local
from env.tests.test_combat import spec


BLADES = 'DA_Artifact_NavoriFlickerblade'
PASSIVES = {'DA_Gnar19', 'DA_Jhin19', 'DA_Kennen19', 'DA_Olaf19', 'DA_Smeech19'}
# First observable result of releasing a spell on this two-target board. Some
# abilities only empower later attacks, so damage alone cannot verify release.
ATTACK_SPEED = {'Ashe': .5, 'Graves': 1.25, 'Kaisa': .15, 'Kayle': .8, 'TwistedFate': 1}
STATE = {'Nunu': ('disco_growth', 1), 'Swain': ('swain_demon', True),
         'Vayne': ('vayne_shots', 3), 'Yunara': ('orb', 1)}
PHYSICAL = set('''AkaliKDA Aphelios BaronNashor Briar Camille Draven Ezreal Garen Jinx KSante
                  Kayn LeeSin Lucian MissFortune Pyke Qiyana Renekton Samira Senna Sett Tristana
                  Varus Vi Viego Wukong Xayah Yasuo Yone Zeri'''.split())


def arena(cid, gear=(), dt=.025):
    team = [spec(cid, 2, list(gear)), spec('DA_Ashe19', pos=[3, 1])]
    sim = Combat([team, [spec('DA_Amumu19', 3), spec('DA_Taric19', 3, pos=[0, 4])]],
                 dt=dt, traits=False, stage=4, seed=46)
    for unit in sim.units[1:]:
        unit.next_action = 99
    actor, ally, first, other = sim.units
    actor.target = first.uid
    actor.mana = 0
    return sim, actor, ally, first, other


def advance(sim, until):
    if until > sim.max_time:
        raise ValueError('Test deadline exceeds the combat limit')
    while sim.t < until:
        sim.step()


def own(sim, kind):
    return [e for e in sim.events if e['kind'] == kind and e['source'] == '0:0']


def blade_stacks(sim):
    return [e['value'] for e in own(sim, 'buff')
            if e['rule_id'] == f'items.{BLADES}.on_attack_primary' and e['stat'] == 'as']


class QiyanaRingTests(unittest.TestCase):
    def duel(self, seed, star=1, dt=.05, **state):
        qiyana = dict(spec('DA_Qiyana19', star), state=state)
        sim = Combat([[qiyana], [spec('DA_Jax19')]], seed=seed, traits=False, dt=dt)
        actor, target = sim.units
        actor.next_action = target.next_action = 99
        return sim, actor, target

    def test_clock_changes_ring_during_windup_but_does_not_change_cast(self):
        for dt in (.05, .025):
            sim, actor, _ = self.duel(3, dt=dt)
            actor.hp = 200
            actor.next_action = 1.45
            actor.mana = 40
            advance(sim, 1.45)
            self.assertEqual(actor.champion_state['ring_color'], 'red')
            self.assertEqual(own(sim, 'cast')[0]['t'], 1.45)
            advance(sim, 1.5)
            self.assertEqual(actor.champion_state['ring_color'], 'green')
            advance(sim, 2)
            self.assertEqual(own(sim, 'damage')[0]['amount'], 192)
            self.assertEqual(actor.hp, 200)

    def test_phase_draws_are_local_and_use_star_specific_gold_chance(self):
        priors = domain.catalog(['DA_Qiyana19'])['DA_Qiyana19']
        self.assertEqual(priors['passive.ring_seconds'], domain.lognormal(1.5))
        for star, chance in ((1, .1), (2, .1), (3, .2)):
            self.assertEqual(priors[f'passive.gold_chance.{star - 1}'], domain.beta(chance))
            sim, actor, _ = self.duel(0, star)
            before = sim.rng.getstate()
            colors = Counter()
            for i in range(2000):
                sim.t = i * 1.5
                sim.invoke(actor, 'on_tick', sim.dt)
                colors[actor.champion_state['ring_color']] += 1
            self.assertEqual(sim.rng.getstate(), before)
            self.assertAlmostEqual(colors['gold'] / 2000, chance, delta=.03)
            for effect in ('red', 'green', 'blue'):
                self.assertAlmostEqual(colors[effect] / 2000, (1 - chance) / 3, delta=.04)

    def test_explicit_color_persists_and_blue_refunds_during_mana_lock(self):
        for color, damage, heal, refund in (
            ('red', 192, 0, 0), ('green', 160, 32, 0), ('blue', 160, 0, 10)
        ):
            sim, actor, _ = self.duel(2, ring_color=color)
            actor.hp = 200
            actor.next_action = 3
            actor.mana = 40
            advance(sim, 3.5)
            self.assertEqual(actor.champion_state['ring_color'], color)
            self.assertEqual(own(sim, 'damage')[0]['amount'], damage)
            self.assertEqual((actor.hp, actor.mana), (200 + heal, refund))
            self.assertGreater(actor.mana_locked_until, sim.t)
            self.assertEqual(sim.current_gold(0), 0)

    def test_gold_requires_release_and_settles_once(self):
        for interrupted in (False, True):
            game = Match(8)
            player = game.players[0]
            unit = game.acquire(player, 'DA_Qiyana19')
            game.move_piece(player, player.slots.index(unit), 3)
            before = player.gold
            sim = Combat([game.combat_board(player), [spec('DA_Jax19')]], seed=2, traits=False)
            actor, target = sim.units
            actor.mana = 40
            target.hp = 1
            target.next_action = 99
            sim.step()
            self.assertEqual(actor.champion_state['ring_color'], 'gold')
            self.assertEqual(sim.current_gold(0), before)
            if interrupted:
                sim.execute(target, actor)
            replay = sim.run()
            expected = before + int(not interrupted)
            self.assertEqual(sim.current_gold(0), expected)
            game.consume_combat(player, replay, 0, False)
            self.assertEqual(player.gold, expected)
            self.assertNotIn('gold_estimate', game.combat_board(player)[0]['state'])


class ChampionInterrupts(unittest.TestCase):
    def test_mirrored_dash_landings(self):
        # Both front-row cells (0, 3) and (0, 4) are one step away.
        # Only the former puts Taric inside Rakan's feather radius.
        for name in ('Nunu', 'Rakan', 'Taliyah', 'Yasuo', 'Qiyana', 'Nidalee', 'Zac'):
            for side in (0, 1):
                with self.subTest(champion=name, side=side):
                    enemies = [spec('DA_Amumu19', 3)]
                    if name == 'Rakan':
                        enemies.append(spec('DA_Taric19', 3, pos=[0, 5]))
                    boards = [enemies]
                    boards.insert(side, [spec(f'DA_{name}19', 2, pos=[1, 3])])
                    sim = Combat(boards, dt=.025, traits=False, stage=4, seed=46)
                    actor, = sim.living(side)
                    targets = sim.living(1 - side)
                    for unit in targets:
                        unit.next_action = 99
                    actor.target = targets[0].uid
                    actor.mana = actor.stat('max_mana')
                    if name == 'Taliyah':
                        actor.casts = 2
                    if name == 'Nidalee':
                        actor.champion_state['form'] = 'cougar'
                    sim.step()
                    actor.next_action = 99
                    advance(sim, 2.2)
                    events = [e for e in sim.events if e['source'] == actor.uid]
                    self.assertTrue(any(e['kind'] == 'cast_effect' for e in events))
                    if name == 'Rakan':
                        hits = [e['target'] for e in events if e['kind'] == 'damage']
                        self.assertEqual([hits.count(u.uid) for u in targets], [4, 4])
                    self.assertEqual(to_local(side, actor.pos), (0, 3))

    def windup(self, cid):
        # One target is lost during windup, or the attacker suffers a brief
        # disarm that ends before launch. Neither should pay an on-hit bonus.
        for removed in (True, False):
            with self.subTest(target_removed=removed):
                sim, actor, ally, first, other = arena(cid, [BLADES])
                sim.step()
                start, = own(sim, 'attack_start')
                fraction = PROFILES[cid]['cast']['attackLaunchFraction']
                self.assertAlmostEqual(start['launch_delay'], fraction / sim.attack_speed(actor))
                self.assertGreater(start['launch_delay'], 0)
                if removed:
                    sim.execute(ally, first)
                else:
                    self.assertTrue(sim.cc(actor, 'disarm', start['launch_delay'] / 2, source=first))
                advance(sim, start['t'] + start['launch_delay'])
                self.assertFalse(own(sim, 'attack'))
                self.assertFalse(blade_stacks(sim))
                self.assertFalse([e for e in own(sim, 'mana') if e.get('reason') == 'attack'])
                advance(sim, start['t'] + start['attack_period'] + sim.dt)
                retry = own(sim, 'attack_start')[-1]
                self.assertGreater(retry['id'], start['id'])
                advance(sim, retry['t'] + retry['launch_delay'])
                attack, = own(sim, 'attack')
                self.assertEqual(attack['parent_event_id'], retry['id'])
                self.assertEqual(attack['target'], (other if removed else first).uid)
                self.assertEqual(blade_stacks(sim), [.04 * actor.base_as])

    def test_overtime_rescales_pending_attack(self):
        # At .8 AS the 93% windup spans both the 30s and 31s speed increases.
        # Without rescaling, the second windup cancels the first at 31.10.
        for dt in (.05, .025):
            for status in (None, 'stun', 'disarm'):
                with self.subTest(dt=dt, status=status):
                    sim, actor, _, target, _ = arena('DA_TwistedFate19', dt=dt)
                    sim.t = 29.95 - dt
                    advance(sim, 30.95)
                    start, = own(sim, 'attack_start')
                    self.assertAlmostEqual(start['t'], 29.95)
                    if status:
                        self.assertTrue(sim.cc(actor, status, .05, source=target))
                        self.assertLess(actor.status[status], 31)
                    advance(sim, 31.3)
                    _, retry = own(sim, 'attack_start')
                    self.assertAlmostEqual(retry['t'], 31.1)
                    launches = [(e['t'], e['parent_event_id']) for e in own(sim, 'attack')]
                    self.assertEqual(launches, [] if status else [(31 + dt, start['id'])])

    def test_attack_Jhin_instant_launch_survives_later_disarm(self):
        sim, jhin, _, first, _ = arena('DA_Jhin19', [BLADES])
        sim.step()
        self.assertEqual(own(sim, 'attack_start')[0]['launch_delay'], 0)
        self.assertEqual(own(sim, 'attack')[0]['target'], first.uid)
        sim.cc(jhin, 'disarm', 3)
        advance(sim, 2.9)
        self.assertEqual(jhin.attacks, 1)
        self.assertEqual(blade_stacks(sim), [.04 * jhin.base_as])
        self.assertEqual(jhin.champion_state['violins'], 1)

    def pulse(self, cid, t):
        sim, actor, _, first, other = arena(cid, [BLADES])
        advance(sim, t - sim.dt)
        self.assertFalse(own(sim, 'damage'))
        advance(sim, t)
        self.assertFalse(own(sim, 'attack_start'))
        self.assertFalse(blade_stacks(sim))
        self.assertCountEqual([e['target'] for e in own(sim, 'damage') if e['label'] == 'passive'],
                              [first.uid, other.uid])
        return sim, actor

    def test_attack_Nunu_roll_is_not_a_basic_attack(self):
        _, nunu = self.pulse('DA_Nunu19', 1)
        self.assertAlmostEqual(nunu.mana, 10)

    def test_attack_Sona_pulse_is_not_a_basic_attack(self):
        sim, sona = self.pulse('DA_Sona19', 3)
        self.assertEqual(sona.mana, 30)
        self.assertEqual(len(own(sim, 'shield')), 1)

    def check_spell(self, sim, actor, cast, interrupted):
        name = actor.definition['source_id'][3:-2]
        events = [e for e in sim.events if e['parent_event_id'] == cast['id']]
        if name in STATE:
            key, expected = STATE[name]
            self.assertEqual(actor.champion_state.get(key), None if interrupted else expected)
        elif name in ATTACK_SPEED:
            gains = [e['value'] for e in events if e.get('stat') == 'as' and e['source'] == actor.uid]
            self.assertEqual(len(gains), int(not interrupted))
            if gains:
                self.assertAlmostEqual(gains[0], actor.base_as * ATTACK_SPEED[name])
        elif name == 'Lulu':
            self.assertEqual(any(e.get('stat') == 'as' and e['value'] > 0 for e in events), not interrupted)
        elif name in ('Kobuko', 'Gragas', 'Thresh', 'Shyvana', 'Taric', 'Tibbers'):
            kind = 'heal' if name in ('Kobuko', 'Gragas', 'Thresh') else 'shield'
            self.assertEqual(any(e['kind'] == kind and e['amount'] > 0 for e in events), not interrupted)
        else:
            damage_type = 'physical' if name in PHYSICAL else 'magic'
            packets = [e for e in events if e['kind'] == 'damage' and e['source'] == actor.uid
                       and e['damage_type'] == damage_type and e['amount'] > 0]
            self.assertEqual(bool(packets), not interrupted)

    def release(self, cid):
        for interrupted in (False, True):
            with self.subTest(caster_dies=interrupted):
                sim, actor, _, first, _ = arena(cid)
                actor.hp *= .75  # Healing spells must have real missing health to restore.
                cost = actor.stat('max_mana')
                actor.mana = cost - 3
                self.assertEqual(sim.gain_mana(actor, 8), 3)
                sim.step()
                cast, = own(sim, 'cast')
                self.assertEqual(cast['mana_spent'], cost)
                lock = PROFILES[cid]['cast']['lockSeconds']
                self.assertAlmostEqual(actor.mana_locked_until, cast['t'] + lock)
                if lock:
                    self.assertEqual(sim.gain_mana(actor, 20), 0)
                # Isolate the already queued spell from the next basic attack.
                actor.next_action = 99
                if interrupted:
                    sim.execute(first, actor)
                advance(sim, min(10, max(4, lock + .1)))
                self.check_spell(sim, actor, cast, interrupted)
                effects = own(sim, 'cast_effect')
                restored = [e for e in own(sim, 'mana') if e.get('reason') == 'overflow_restore']
                if interrupted:
                    self.assertFalse(effects)
                    self.assertFalse(restored)
                    continue
                effect, = effects
                self.assertEqual(effect['parent_event_id'], cast['id'])
                self.assertEqual(effect['target'], first.uid)
                delay = PROFILES[cid]['cast']['hitSeconds']
                if delay is not None:
                    ticks = max(1, math.ceil(delay / sim.dt - 1e-8))
                    self.assertAlmostEqual(effect['t'], cast['t'] + ticks * sim.dt)
                if cid == 'DA_Mordekaiser19':  # 60s lock exceeds combat duration.
                    self.assertFalse(restored)
                else:
                    refund, = restored
                    self.assertEqual(refund['amount'], 5)
                    self.assertGreaterEqual(refund['t'], actor.mana_locked_until - 1e-8)

    def test_passive_Gnar_disarm_delays_third_stack(self):
        sim, gnar, _, first, _ = arena('DA_Gnar19')
        gnar.mana = gnar.stat('max_mana')
        for _ in range(2):
            sim.resolve_attack(gnar, first, gnar.attack_generation)
        speed = gnar.stat('as')
        sim.cc(gnar, 'disarm', .5)
        advance(sim, .475)
        self.assertEqual(gnar.stat('as'), speed)
        advance(sim, 1.5)
        self.assertEqual(gnar.casts, 0)
        self.assertEqual(gnar.attacks, 3)
        self.assertAlmostEqual(gnar.stat('as') - speed, .09 * gnar.base_as)

    def test_passive_Jhin_fourth_hit_after_stun(self):
        sim, jhin, _, first, _ = arena('DA_Jhin19')
        jhin.mana = jhin.stat('max_mana')
        for _ in range(3):
            sim.resolve_attack(jhin, first, jhin.attack_generation)
        sim.cc(jhin, 'stun', .5)
        advance(sim, .475)
        self.assertEqual(jhin.champion_state['violins'], 3)
        advance(sim, .5)
        self.assertEqual(jhin.casts, 0)
        self.assertEqual(jhin.champion_state['sequences'], 1)
        self.assertEqual(jhin.champion_state['violins'], 0)

    def test_passive_Kennen_stun_does_not_stop_zaps(self):
        sim, kennen, _, _, _ = arena('DA_Kennen19')
        sim.cc(kennen, 'stun', 2.5)
        advance(sim, 2.25)
        self.assertEqual((kennen.attacks, kennen.casts), (0, 0))
        self.assertEqual([e['t'] for e in own(sim, 'damage')], [1, 1, 2, 2])

    def test_passive_Olaf_revives_once_while_stunned(self):
        sim, olaf, _, first, _ = arena('DA_Olaf19')
        sim.cc(olaf, 'stun', 2)
        sim.execute(first, olaf)
        self.assertAlmostEqual(olaf.hp, 130)
        advance(sim, 1)
        self.assertAlmostEqual(olaf.hp, olaf.stat('max_hp'))
        self.assertFalse(own(sim, 'attack'))
        sim.execute(first, olaf)
        self.assertFalse(olaf.alive)
        self.assertEqual(len(own(sim, 'revive')), 1)

    def test_passive_Smeech_beat_waits_for_stun_release(self):
        sim, smeech, _, _, _ = arena('DA_Smeech19')
        smeech.mana = smeech.stat('max_mana')
        sim.cc(smeech, 'stun', 4.25)
        advance(sim, 4.225)
        self.assertEqual(smeech.casts, 0)
        advance(sim, 4.5)
        self.assertEqual([e['t'] for e in own(sim, 'cast')], [4.25])
        self.assertTrue(smeech.shields)


for champion in sorted(CHAMPIONS):
    if champion not in {'DA_Sona19', 'DA_Nunu19', 'DA_Jhin19'}:
        setattr(ChampionInterrupts, 'test_attack_' + champion, lambda self, cid=champion: self.windup(cid))
    if champion not in PASSIVES:
        setattr(ChampionInterrupts, 'test_release_' + champion, lambda self, cid=champion: self.release(cid))
