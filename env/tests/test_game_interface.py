"""Scheduling fairness and complete, nonprivileged Gym mechanics observations."""
from collections import Counter
from copy import deepcopy
import unittest
import numpy as np
from env.game.engine import Match
from env.game.gym import TFTEnv
from env.game.observations import canonical, encode, decode
from env.game.state import CHAMPION_IDS


class MatchmakingTests(unittest.TestCase):
    def lobby(self, size, seed=13):
        game = Match(seed)
        for p in game.players[size:]: p.placement = 8 - p.index
        return game

    def assert_round(self, game, size, previous_ghost=None):
        rows = game.pairings()
        owners = []
        real = set()
        ghost = None
        for a, b, is_ghost in rows:
            self.assertNotEqual(a, b)
            self.assertTrue(game.players[a].alive and game.players[b].alive)
            owners.append(a)
            if is_ghost: ghost = a
            else:
                owners.append(b); real.add(frozenset((a,b)))
        self.assertEqual(sorted(owners), list(range(size)))
        self.assertEqual(sum(row[2] for row in rows), size % 2)
        if ghost is not None: self.assertNotEqual(ghost, previous_ghost)
        return ghost, real

    def test_all_lobby_sizes_have_exactly_one_fight_per_living_seat(self):
        for size in range(2,9):
            game = self.lobby(size)
            ghost = None; previous = set()
            for _ in range(24):
                ghost, real = self.assert_round(game,size,ghost)
                if size > 2: self.assertFalse(previous & real)
                previous = real

    def test_eight_players_exclude_previous_four_when_feasible(self):
        game=self.lobby(8); history={i:[] for i in range(8)}
        for _ in range(30):
            before=len(game.events);rows=game.pairings()
            relaxed=any(e['kind']=='matchmaking_relaxed'for e in game.events[before:])
            for a,b,_ in rows:
                if not relaxed:
                    self.assertNotIn(b,history[a][-4:]);self.assertNotIn(a,history[b][-4:])
                history[a].append(b);history[b].append(a)

    def test_four_players_round_robin_and_no_boundary_rematch(self):
        game=self.lobby(4);previous=set()
        for _ in range(10):
            seen=Counter()
            for _ in range(3):
                _,real=self.assert_round(game,4)
                self.assertFalse(real & previous);previous=real
                seen.update(real)
            self.assertEqual(len(seen),6);self.assertEqual(set(seen.values()),{1})

    def test_three_players_rotate_ghost_and_alternate_donors(self):
        game=self.lobby(3);previous=None;donors={}
        for _ in range(8):
            recipients=[]
            for _ in range(3):
                previous,_=self.assert_round(game,3,previous);recipients.append(previous)
                donor=game.matchmaking_state['ghost_donors'][previous]
                self.assertNotEqual(donors.get(previous),donor);donors[previous]=donor
            self.assertEqual(sorted(recipients),[0,1,2])

    def test_odd_lobbies_do_not_starve_ghost_assignments(self):
        for size in (5,7):
            game=self.lobby(size);previous=None
            for _ in range(size*10):previous,_=self.assert_round(game,size,previous)
            counts=[game.matchmaking_state['ghost_counts'][i]for i in range(size)]
            self.assertLessEqual(max(counts)-min(counts),2)

    def test_ghost_uses_starting_board_and_does_not_apply_extra_owner_outcome(self):
        game=self.lobby(7);game.stage=2;game.round=2;outcomes=[];donor_health=[]
        def fight(first,second,ghost=False):
            if ghost:donor_health.append(second.hp)
            return {}
        def outcome(player,replay,side,before,opponent):
            outcomes.append(player.index);player.hp-=1
        game.fight=fight;game.apply_outcome=outcome
        game.resolve_round()
        self.assertEqual(Counter(outcomes),Counter(range(7)))
        self.assertEqual(donor_health,[100])
        self.assertEqual([p.hp for p in game.living_players],[99]*7)

    def test_eliminations_rebuild_cycles_and_clone_preserves_scheduler(self):
        game=self.lobby(8)
        for size in (8,7,6,5,4,3,2):
            for p in game.players[size:]:p.placement=8-p.index
            clone=game.clone()
            self.assertEqual(game.pairings(),clone.pairings())
            self.assertEqual(game.matchmaking_state,clone.matchmaking_state)


class ObservationTests(unittest.TestCase):
    def test_tree_roundtrip_preserves_types_unicode_bigints_and_empty_values(self):
        view={'bool':True,'null':None,'int':7,'float':-1.25,'big':2**80,
              'nested':{'long key':'你好','empty':[],'object':{},'values':[1,False,None]}}
        self.assertEqual(decode(encode(view)),canonical(view))

    def test_complete_view_includes_nested_mechanics_and_all_pending_choices(self):
        env=TFTEnv();env.reset(seed=9);p=env.game.players[0];unit=p.slots[3]
        cid=CHAMPION_IDS[0];p.unlock_weights[cid]=.512;p.unlock_queue=[cid]
        p.augment_rerolled={1};p.choices=[{'kind':'item','options':['a','b'],'source':'first'},
                                       {'kind':'item','options':['c'],'source':'second'}]
        p.progress['scheduled']=[{'at':12,'reward':{'gold':17}}]
        p.augment_state['nested_future_extension']={'booster_pool':{'stat_hp':3},
                                                  'unit_combats':{unit.uid:4},'record':[True,False]}
        p.consumables['unlisted_future_consumable']=2
        p.overflow_items=['DA_Component_BFSword'];unit.state['new_mechanic']={'stacks':7}
        observation=env.observe();view=decode(observation)
        self.assertEqual(view,env.player_view())
        self.assertTrue(env.observation_space.contains(observation))
        self.assertEqual(view['players'][0]['augment_state'],p.augment_state)
        self.assertEqual(len(view['players'][0]['choices']),2)
        self.assertEqual(view['players'][0]['unlock_queue'],[cid])
        self.assertEqual(observation['augment_rerolls'].tolist(),[0,1,0])
        self.assertAlmostEqual(observation['unlock_weights'][0],.512,places=6)

    def test_specialized_counters_have_direct_numeric_channels(self):
        env=TFTEnv();env.reset(seed=3);p=env.game.players[0];uid=p.slots[3].uid
        p.augments=['DA_StatsOnStats'];p.augment_state={'DA_StatsOnStats':{
            'booster_pool':{'stat_hp':3,'stat_regen':2},'unit_combats':{uid:9},
            'interest_by_unit':{uid:17},'code_history':['sell','buy','reroll']}}
        obs=env.observe()
        self.assertEqual(obs['booster_pool'][0,0],3)
        self.assertEqual(obs['booster_pool'][0,5],2)
        self.assertEqual(obs['augment_unit_counters'][0,3,0],9)
        self.assertEqual(obs['augment_unit_counters'][0,3,2],17)
        self.assertEqual(obs['cheat_code_history'][0,:3].tolist(),[4,1,2])
        self.assertTrue(env.observation_space.contains(obs))

    def test_hidden_opponent_data_and_future_randomness_do_not_leak(self):
        env=TFTEnv();env.reset(seed=11);before=env.observe();other=env.game.players[1]
        other.gold+=900;other.xp+=1;other.shop=[None]*5
        other.augment_state['private']={'booster_pool':999};other.items=[]
        other.progress['private_reward']={'gold':999}
        env.game.seed=123456;env.game.rng.random();env.game.loot_plan={};env.game.augment_pattern=[]
        after=env.observe()
        for key in before:np.testing.assert_array_equal(before[key],after[key],err_msg=key)
        view=decode(after)
        self.assertNotIn('seed',view);self.assertNotIn('pool',view['match'])
        for key in('gold','shop','xp','items','augment_state','unlocked'):
            self.assertNotIn(key,view['players'][1])

    def test_public_changes_and_persistent_opponent_buffs_are_visible(self):
        env=TFTEnv();env.reset(seed=11)
        env.game.players[1].slots[3].state['permanent_bonuses']={'armor':7}
        env.game.players[1].progress['instrument_hexes']=[4,5]
        view=decode(env.observe())
        self.assertEqual(view['players'][1]['slots'][3]['state']['permanent_bonuses']['armor'],7)
        self.assertEqual(view['players'][1]['public_progress']['instrument_hexes'],[4,5])

    def test_every_seat_view_and_read_only_observation(self):
        env=TFTEnv();env.reset(seed=17);before=deepcopy(env.game.__dict__);rng=env.game.rng.getstate()
        for i in range(8):
            observation=env.observe(i)
            self.assertEqual(decode(observation),env.player_view(i))
            self.assertTrue(env.observation_space.contains(observation))
        self.assertEqual(rng,env.game.rng.getstate())
        self.assertEqual(before['players'],env.game.players)

    def test_capacity_overflow_fails_explicitly_instead_of_truncating(self):
        with self.assertRaisesRegex(ValueError,'max_observation_nodes'):encode([1,2],1)
        with self.assertRaisesRegex(ValueError,'max_observation_text'):encode('abc',10,2)

    def test_single_augment_offer_has_only_one_valid_selection(self):
        env=TFTEnv();env.reset(seed=3);env.game.phase='augment';p=env.game.players[0]
        p.augment_offers=['DA_LevelUp'];mask=env.action_masks()
        for index in range(3):
            self.assertEqual(bool(mask[env.action_id({'type':'choose_augment','index':index})]),index==0)

    def test_restoring_state_reproduces_new_observation_channels(self):
        env=TFTEnv();env.reset(seed=6);env.game.pairings();saved=env.get_state()
        first=env.step(1);env.set_state(saved);second=env.step(1)
        for key in first[0]:np.testing.assert_array_equal(first[0][key],second[0][key],err_msg=key)


if __name__=='__main__':unittest.main()
