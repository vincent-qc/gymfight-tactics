"""AEC lifecycle and shared-engine equivalence, not a second game implementation."""
from copy import deepcopy
import unittest
import warnings
import numpy as np
from env.game.engine import Match
from env.game.observations import decode
from env.game.pettingzoo import TFTAECEnv, env


class PettingZooTests(unittest.TestCase):
    def world(self, **kwargs):
        result = TFTAECEnv(shuffle_seats=False, **kwargs)
        result.reset(seed=7)
        return result

    def test_reset_exposes_all_eight_players_without_autoplay(self):
        world = self.world()
        self.assertEqual(world.agents, ['player_'+str(i)for i in range(8)])
        self.assertEqual(world.agent_selection, 'player_0')
        self.assertEqual(world.game.snapshot(omniscient=True), Match(7).snapshot(omniscient=True))
        self.assertIsNone(world.reset(seed=7))
        self.assertEqual(world.game.round_name,'1-2')

    def test_one_action_per_seat_and_combat_after_last_ready(self):
        world = self.world()
        for i in range(8):
            self.assertEqual(world.agent_selection,'player_'+str(i))
            self.assertIsNone(world.step(world.action_id({'type':'end'})))
            if i<7:self.assertEqual(world.game.round_name,'1-2')
        self.assertEqual(world.game.round_name,'1-3')
        self.assertEqual(len(world.combat_replays()),8)
        self.assertEqual(world.agent_selection,'player_0')
        self.assertTrue(world.game.pool.audit(world.game))

    def test_shared_match_engine_has_identical_round_results(self):
        world=self.world();reference=Match(7)
        for index in range(8):
            world.step(world.action_id({'type':'end'}));reference.apply(index,{'type':'end'})
            self.assertEqual(world.game.snapshot(omniscient=True),reference.snapshot(omniscient=True))
        self.assertEqual(world.combat_replays(),reference.last_combats)

    def test_buy_settles_atomically_and_does_not_play_opponents(self):
        world=self.world();p=world.game.players[0];p.gold=100;cid=p.shop[0]
        before=deepcopy(world.game.players[1:])
        world.step(world.action_id({'type':'buy','index':0}))
        self.assertTrue(any(u.champion==cid for _,u in p.bench))
        self.assertIsNone(p.shop[0]);self.assertEqual(world.game.players[1:],before)
        self.assertEqual(world.agent_selection,'player_1')
        self.assertTrue(world.game.pool.audit(world.game))

    def test_masks_and_complete_observations_are_seat_specific(self):
        world=self.world()
        for agent in world.agents:
            observation=world.observe(agent)
            self.assertTrue(world.observation_space(agent).contains(observation))
            index=world.agent_name_mapping[agent]
            self.assertEqual(decode(observation)['decision']['viewer'],index)
            self.assertEqual(bool(observation['action_mask'].any()),agent=='player_0')
            self.assertIs(world.action_space(agent),world.action_space(agent))
        world.game.players[0].augment_state['private']={'pool':99}
        self.assertNotIn('augment_state',decode(world.observe('player_1'))['players'][0])

    def test_illegal_masked_action_penalizes_only_actor_without_game_mutation(self):
        world=self.world();before=world.game.snapshot(omniscient=True)
        world.step(world.action_id({'type':'sell','slot':0}))
        self.assertEqual(before,world.game.snapshot(omniscient=True))
        self.assertEqual(world.rewards['player_0'],-.01)
        self.assertTrue(all(world.rewards[a]==0 for a in world.agents if a!='player_0'))
        self.assertEqual(world.agent_selection,'player_1')

    def test_out_of_range_action_changes_nothing(self):
        world=self.world();before=world.game.snapshot(omniscient=True)
        with self.assertRaises(ValueError):world.step(world.action_space('player_0').n)
        self.assertEqual(world.steps,0);self.assertEqual(before,world.game.snapshot(omniscient=True))

    def test_round_budget_forces_ready_and_resets_for_every_seat(self):
        world=self.world(max_actions_per_round=1)
        for i in range(8):world.step(world.action_id({'type':'lock'}))
        self.assertEqual(world.game.round_name,'1-3')
        self.assertEqual(set(world.round_actions.values()),{0})
        self.assertTrue(world.infos['player_7']['forced_end'])

    def test_carousel_follows_hp_order_instead_of_normal_seat_order(self):
        world=self.world()
        for i,p in enumerate(world.game.players):p.hp=100-i*4
        world.game.stage=2;world.game.round=4;world.game.start_round()
        world.agent_selection=world._next_live_agent();world._update_infos()
        order=world.game.carousel_order[:]
        self.assertNotEqual(order[0],0)
        seen=[]
        for index in order:
            self.assertEqual(world.agent_selection,'player_'+str(index));seen.append(index)
            action=next(i for i,v in enumerate(world.action_masks())if v)
            world.step(action)
        self.assertEqual(seen,order);self.assertEqual(world.game.round_name,'2-5')
        self.assertTrue(world.game.pool.audit(world.game))

    def test_all_eight_augments_and_pending_armories_are_external_decisions(self):
        world=self.world()
        for p in world.game.players:p.gold=100
        world.game.stage=2;world.game.round=1;world.game.start_round()
        world.agent_selection=world._next_live_agent();world._update_infos()
        for _ in range(100):
            if not any(p.augment_offers or p.choices for p in world.game.players):break
            p=world.game.players[world.agent_name_mapping[world.agent_selection]]
            phase=world.game.action_phase(p)
            action={'type':'choose_augment','index':0}if phase=='augment'else {'type':'choose_item','index':0}if phase=='armory'else {'type':'end'}
            world.step(world.action_id(action))
        self.assertTrue(all(len(p.augments)==1 for p in world.game.players))
        self.assertFalse(any(p.choices for p in world.game.players))
        self.assertEqual(world.game.phase,'planning')
        self.assertTrue(world.game.pool.audit(world.game))

    def test_truncation_delivers_one_dead_turn_to_every_agent(self):
        world=self.world(max_steps=1);world.step(world.action_id({'type':'lock'}))
        self.assertTrue(all(world.truncations.values()))
        for _ in range(8):
            obs,reward,term,trunc,info=world.last()
            self.assertTrue(trunc);self.assertFalse(term);self.assertEqual(reward,0)
            self.assertFalse(obs['action_mask'].any())
            with self.assertRaises(ValueError):world.step(0)
            world.step(None)
        self.assertEqual(world.agents,[]);self.assertIsNone(world.agent_selection)
        with self.assertRaises(RuntimeError):world.step(None)

    def test_elimination_pays_once_and_survivors_keep_playing(self):
        world=self.world();world.game.players[1].hp=0
        world.game.eliminate({i:100 for i in range(8)})
        world.step(world.action_id({'type':'lock'}))
        self.assertEqual(world.agent_selection,'player_1')
        obs,reward,term,trunc,info=world.last()
        self.assertTrue(term);self.assertFalse(trunc);self.assertEqual(reward,-1)
        self.assertTrue(decode(obs)['players'][1]['final_board'])
        world.step(None);self.assertNotIn('player_1',world.agents)
        self.assertNotEqual(world.agent_selection,'player_1')
        world.step(world.action_id({'type':'lock'}))
        self.assertNotIn('player_1',world.rewards)

    def test_terminal_placement_rewards_are_delivered_for_all_seats(self):
        world=self.world()
        def finish(index,action):
            for p in world.game.players:p.placement=p.index+1
            world.game.finished=True;world.game.phase='terminal'
        world.game.apply=finish
        world.step(world.action_id({'type':'lock'}));rewards={}
        for agent in world.agent_iter():
            _,reward,term,trunc,_=world.last()
            self.assertTrue(term);self.assertFalse(trunc)
            rewards[agent]=reward;world.step(None)
        self.assertEqual(len(rewards),8)
        for index in range(8):self.assertEqual(rewards['player_'+str(index)],(4.5-index-1)/3.5)
        self.assertAlmostEqual(sum(rewards.values()),0)

    def test_seeded_turn_order_and_clone_restore(self):
        world=TFTAECEnv();world.reset(seed=13);saved=world.get_state()
        world.step(world.action_id({'type':'lock'}));first=world.get_state();obs=world.observe(world.agent_selection)
        world.set_state(saved);world.step(world.action_id({'type':'lock'}));second=world.get_state()
        self.assertEqual(first['fields']['agent_selection'],second['fields']['agent_selection'])
        self.assertEqual(first['fields']['game'].snapshot(omniscient=True),second['fields']['game'].snapshot(omniscient=True))
        for key,value in obs.items():np.testing.assert_array_equal(value,world.observe(world.agent_selection)[key])
        selected=world.agent_selection;state=world.get_state();sample=world.action_space(selected).sample()
        world.set_state(state);self.assertEqual(sample,world.action_space(selected).sample())

    def test_standard_pettingzoo_api_and_seed_checks(self):
        from pettingzoo.test import api_test,seed_test
        with warnings.catch_warnings():
            warnings.simplefilter('ignore',UserWarning)
            api_test(env(max_steps=40,max_actions_per_round=4),num_cycles=30)
            seed_test(lambda:env(max_steps=40,max_actions_per_round=4),num_cycles=30)

    def test_render_and_factory_keep_gym_interface_intact(self):
        from env.game.gym import TFTEnv
        world=env(render_mode='ansi');world.reset(seed=9)
        self.assertIn('Set19',world.render());world.close()
        single=TFTEnv();observation,info=single.reset(seed=9)
        self.assertTrue(single.observation_space.contains(observation))


if __name__=='__main__':unittest.main()
