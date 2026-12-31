"""Run with python -m unittest env.tests.test_combat. No third-party dependencies."""
import json,math,unittest
from env.combat.engine import Combat, CHAMPIONS, simulate, distance, neighbors
from env.combat.items import CATALOG, base_stats, CONSUMABLE_IDS, GU_FENG_SCROLLS

def spec(cid='DA_Sett19',star=1,items=None,pos=None):return {'champion':cid,'star':star,'items':items or [],'position':pos or [0,3]}

class CombatTests(unittest.TestCase):
    def test_senna_does_not_gain_amp_for_a_cast_landing_after_death(self):
        for marked in (False, True):
            with self.subTest(marked=marked):
                sim = Combat([[spec('DA_Senna19'), spec('DA_Jhin19', 2, pos=[1, 3])],
                              [spec('DA_Ashe19'), spec('DA_Taric19', 3, pos=[2, 2])]], traits=False)
                senna, ally, target, other = sim.units
                if marked:
                    sim.invoke(senna, 'on_cast', target)
                ally.next_action = target.next_action = other.next_action = 10
                senna.mana = senna.stat('max_mana')
                sim.step()
                self.assertEqual(senna.casts, 1)
                sim.damage(ally, target, 1000, 'true')
                self.assertFalse(target.alive)
                while sim.t < 1.4:
                    sim.step()
                self.assertEqual([e['target'] for e in sim.events if e['kind'] == 'cast_effect'], [target.uid])
                self.assertAlmostEqual(senna.stat('amp'), .08 if marked else 0.)
                self.assertNotIn('senna_mark:' + target.uid, senna.champion_state)

    def test_evelynn_checks_living_allies_before_each_hit(self):
        team = [spec('DA_Evelynn19')] + [spec('DA_Taric19', pos=[2, col]) for col in (0, 2, 4)]
        sim = Combat([team, [spec('DA_Ashe19')]], traits=False)
        eve, ally, _, _, attacker = sim.units
        for unit in sim.units:
            unit.next_action = 30
        self.assertAlmostEqual(eve.stat('durability'), .5)
        self.assertAlmostEqual(sim.damage(attacker, eve, 100, 'true'), 50)
        sim.step()
        sim.damage(attacker, ally, 10000, 'true')
        self.assertFalse(ally.alive)
        self.assertAlmostEqual(sim.damage(attacker, eve, 100, 'true'), 100)
        self.assertNotIn(eve, sim.nearest(attacker, for_attack=True))

    def test_evelynn_loses_durability_before_queued_hit_at_expiry(self):
        team = [spec('DA_Evelynn19')] + [spec('DA_Taric19', pos=[2, col]) for col in (0, 2, 4)]
        sim = Combat([team, [spec('DA_Ashe19')]], traits=False, max_time=15.1)
        eve, attacker = sim.units[0], sim.units[-1]
        for unit in sim.units:
            unit.next_action = 30
        hits = []
        for deadline in (14.95, 15):
            sim.later(deadline, lambda: hits.append(sim.damage(attacker, eve, 100, 'true')))
        sim.run()
        self.assertEqual(hits, [50, 100])
        self.assertIn(eve, sim.nearest(attacker, for_attack=True))

    def test_status_deadlines_match_simulation_precision(self):
        sim = Combat([[spec()], [spec()]], dt=.08, traits=False)
        target = sim.units[0]
        sim.t = .56
        sim.cc(target, 'weaken', 4)
        sim.cc(target, 'wound', 5, magnitude=.25)
        sim.cc(target, 'wound', 4, magnitude=.5)
        self.assertAlmostEqual(sim.status_strength(target, 'weaken', .1, 4.48), .1)
        self.assertAlmostEqual(sim.status_strength(target, 'wound', .33, 4.48), .5)
        self.assertEqual(sim.status_strength(target, 'weaken', .1, 4.56), 0)
        self.assertAlmostEqual(sim.status_strength(target, 'wound', .33, 4.56), .25)
        self.assertEqual(sim.status_strength(target, 'wound', .33, 5.56), 0)

    def test_delayed_ticks_lose_expired_damage_bonus_after_source_death(self):
        for dt in (.05, .24):
            with self.subTest(dt=dt):
                boards = [[spec('DA_Teemo19', items=['DA_StrikersFlail']), spec(pos=[1, 2])],
                          [spec('DA_Garen19', 3)]]
                sim = Combat(boards, dt=dt, max_time=6.5, traits=False)
                source, ally, target = sim.units
                for unit in sim.units:
                    unit.next_action = 10
                source.stats['crit'] = 1
                sim.damage(source, target, 10, label='attack')
                sim.invoke(source, 'on_attack', target)
                sim.later(1, lambda: sim.damage(target, source, 100000, 'true'))
                ticks = [e for e in sim.run()['events'] if e['kind'] == 'damage' and e['label'] == 'dot']
                self.assertFalse(source.alive)
                self.assertTrue(ally.alive)
                self.assertTrue(any(2 < e['t'] < 5 for e in ticks))
                self.assertTrue(any(e['t'] >= 5 for e in ticks))
                for tick in ticks:
                    expected = 1.15 if tick['t'] < 5 else 1.10
                    self.assertAlmostEqual(tick['calculation']['amplifier'], expected)

    def test_hex_geometry(self):
        for r in range(8):
            for c in range(7):
                for n in neighbors((r,c)):
                    self.assertEqual(distance((r,c),n),1)
                    self.assertIn((r,c),list(neighbors(n)))
    def test_determinism_and_terminal(self):
        boards=[[spec()],[spec('DA_Jax19')]]
        a=simulate(boards,seed=7);b=simulate(boards,seed=7)
        self.assertEqual(a,b);self.assertIn(a['winner'],(0,1));self.assertFalse(a['timed_out'])
        self.assertTrue(any(x['kind']=='damage' for x in a['events']))
        self.assertTrue(any(x['kind']=='cast' for x in a['events']))
    def test_all_champions_and_stars(self):
        for cid in CHAMPIONS:
            for star in (1,2,3):
                with self.subTest(cid=cid,star=star):
                    sim=Combat([[spec(cid,star)],[spec('DA_Alistar19',3)]],max_time=4,traits=False)
                    u=sim.units[0];u.mana=u.stat('max_mana')
                    target=sim.units[1]
                    # Exercise all hooks, even passive/late-game casts, directly.
                    u.module.on_cast(sim,u,target);u.module.on_attack(sim,u,target)
                    sim.run()
                    self.assertTrue(all(math.isfinite(v.hp) for v in sim.units))
                    self.assertTrue(all(v.hp>=0 for v in sim.units))
    def test_all_items(self):
        for cid,row in CATALOG.items():
            category=row.get('rich_category',row.get('category_source'))
            with self.subTest(item=cid):
                if category=='consumable' or cid in CONSUMABLE_IDS:
                    with self.assertRaises(ValueError):Combat([[spec(items=[cid])],[spec()]])
                else:
                    holder='DA_Bard19' if cid=='DA_Bard19_UniqueItem' else 'DA_Sett19'
                    if cid in GU_FENG_SCROLLS:holder='DA_Janna19'
                    sim=Combat([[spec(holder,items=[cid])],[spec('DA_Alistar19',3)]],max_time=4)
                    sim.units[0].mana=sim.units[0].stat('max_mana');sim.run()
                    self.assertTrue(all(math.isfinite(u.hp) for u in sim.units))
    def test_invalid_input(self):
        for boards in [[[spec(pos=[4,0])],[spec()]],[[spec(),spec()],[spec()]],[[spec(star=0)],[spec()]],[[spec(items=['not_an_item'])],[spec()]]]:
            with self.assertRaises(ValueError):Combat(boards)
        with self.assertRaises(ValueError):Combat([[spec()],[spec()]],dt=float('nan'))
    def test_shields_mitigation_and_healing(self):
        s=Combat([[spec()],[spec()]],traits=False);a,b=s.units
        a.stats.update(ad=100,crit=0,amp=0);b.stats.update(armor=100,durability=0)
        b.cid='dummy';before=b.hp;s.shield(b,20)
        self.assertAlmostEqual(s.damage(a,b,100,'physical',proc=False),50)
        self.assertAlmostEqual(b.hp,before-30)
        s.heal(b,100000);self.assertEqual(b.hp,b.stat('max_hp'))
    def test_movement_and_occupancy(self):
        s=Combat([[spec(pos=[3,0])],[spec('DA_Jax19',pos=[3,0])]],max_time=5)
        result=s.run();self.assertTrue(any(e['kind']=='move' for e in result['events']))
        for frame in result['snapshots']:
            positions=[tuple(u['position']) for u in frame['units'] if u['alive']]
            self.assertEqual(len(positions),len(set(positions)))
    def test_item_changes_outcome_stats(self):
        a=Combat([[spec()],[spec()]],traits=False)
        b=Combat([[spec(items=["Warmog's Armor"])],[spec()]],traits=False)
        self.assertGreater(b.units[0].hp,a.units[0].hp)
    def test_sona_cannot_attack_and_immunity_does_not_block_wound(self):
        sim=Combat([[spec('DA_Sona19')],[spec('DA_Alistar19',3)]],max_time=4,traits=False)
        sona=sim.units[0];sim.cc(sona,'stun',5);sim.cc(sona,'wound',5)
        self.assertNotIn('stun',sona.status);self.assertIn('wound',sona.status)
        sim.run();self.assertEqual(sona.attacks,0)
    def test_sunder_is_refreshed_not_stacked(self):
        sim=Combat([[spec(items=['DA_LastWhisper'])],[spec()]],traits=False)
        a,b=sim.units;b.cid='dummy';b.stats['armor']=100;a.stats.update(crit=0,amp=0)
        from env.combat import items
        items.on_damage(sim,a,b,10,'attack');items.on_damage(sim,a,b,10,'attack')
        self.assertEqual(b.stat('armor'),100)
        self.assertAlmostEqual(sim.damage(a,b,100,'physical',proc=False),100/1.7)
    def test_reference_comparison(self):
        from training.compare import compare
        replay={'snapshots':[{'t':0,'units':[{'id':'0:0','hp':90}]}]}
        result=compare(replay,{'snapshots':[{'t':0,'units':[{'id':'0:0','hp':100,'mana':None}]}]})
        self.assertEqual(result['mismatches'],1)
        self.assertEqual(result['comparisons'][0]['delta'],-10)
        with self.assertRaises(ValueError):compare(replay,{'snapshots':[{'t':10,'units':[]}]})
    def test_empty_boards_and_timeout(self):
        self.assertIsNone(simulate([[],[]])['winner'])
        self.assertEqual(simulate([[spec()],[]])['winner'],0)
        self.assertTrue(simulate([[spec()],[spec()]],max_time=.05)['timed_out'])

if __name__=='__main__':unittest.main()
