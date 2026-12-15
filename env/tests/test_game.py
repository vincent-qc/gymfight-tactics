"""Match invariants and decision-state boundaries, independent of RL algorithms."""
from copy import deepcopy
import unittest
from env.game.engine import Match
from env.game.state import CHAMPIONS, SOURCE_TO_ID, IllegalAction, RECIPES
from env.game.augments import SUPPORTED

class GameTests(unittest.TestCase):
    def setUp(self):self.game=Match(7)
    def clear_player(self,p):
        for u in p.units+p.overflow_units:self.game.pool.put(u.champion,u.pool_copies)
        for cid in p.shop:
            if cid:self.game.pool.put(cid)
        p.slots=[None]*37;p.shop=[None]*5;p.overflow_units=[]
    def offered(self,p,cid,index=0):
        if p.shop[index]:self.game.pool.put(p.shop[index])
        self.assertTrue(self.game.pool.take(cid));p.shop[index]=cid
    def test_eight_players_and_shop_reservations_conserve_pool(self):
        self.assertEqual(len(self.game.players),8)
        self.assertTrue(self.game.pool.audit(self.game))
        p=self.game.players[0];p.gold=100;old=p.shop[:]
        self.game.reroll(p)
        self.assertEqual(p.gold,98);self.assertTrue(self.game.pool.audit(self.game))
    def test_purchase_is_an_immediate_bench_state(self):
        p=self.game.players[0];p.gold=100;cid=p.shop[0];before=self.game.round_index
        self.game.apply(0,{'type':'buy','index':0})
        self.assertTrue(any(u.champion==cid for _,u in p.bench))
        self.assertEqual(self.game.round_index,before);self.assertIsNone(p.shop[0]);self.assertTrue(self.game.pool.audit(self.game))
    def test_full_bench_third_copy_merges_atomically(self):
        p=self.game.players[0];self.clear_player(p);p.gold=100;cid=SOURCE_TO_ID['DA_Sett19']
        for _ in range(2):self.game.acquire(p,cid)
        for source in('DA_Gnar19','DA_Kayn19','DA_Kennen19','DA_Lillia19','DA_Neeko19','DA_Olaf19','DA_Taric19'):self.game.acquire(p,SOURCE_TO_ID[source])
        self.assertEqual(len(p.bench),9);self.offered(p,cid)
        self.game.apply(0,{'type':'buy','index':0})
        self.assertEqual(len(p.bench),8);merged=next(u for u in p.units if u.champion==cid)
        self.assertEqual(merged.star,2);self.assertEqual(merged.pool_copies,3);self.assertEqual(len(p.slots),37);self.assertTrue(self.game.pool.audit(self.game))
    def test_full_bench_failed_purchase_changes_nothing(self):
        p=self.game.players[0];self.clear_player(p);p.gold=100
        for source in('DA_Sett19','DA_Gnar19','DA_Kayn19','DA_Kennen19','DA_Lillia19','DA_Neeko19','DA_Olaf19','DA_Taric19','DA_Varus19'):self.game.acquire(p,SOURCE_TO_ID[source])
        self.offered(p,SOURCE_TO_ID['DA_Ziggs19']);before=p.snapshot(True);pool=dict(self.game.pool.available)
        with self.assertRaises(IllegalAction):self.game.apply(0,{'type':'buy','index':0})
        self.assertEqual(before,p.snapshot(True));self.assertEqual(pool,self.game.pool.available)
    def test_nine_copies_merge_and_selling_releases_all_nine(self):
        p=self.game.players[0];self.clear_player(p);cid=SOURCE_TO_ID['DA_Jax19']
        for _ in range(9):self.game.acquire(p,cid)
        unit=next(u for u in p.units if u.champion==cid)
        self.assertEqual(unit.star,3);self.assertEqual(unit.sell_value,17)
        slot=next(i for i,x in enumerate(p.slots)if x is unit);before=p.gold
        self.game.apply(0,{'type':'sell','slot':slot})
        self.assertEqual(p.gold,before+17);self.assertTrue(self.game.pool.audit(self.game))
    def test_xp_rollover_and_level_seven_hotfix(self):
        p=self.game.players[0];p.level=7;p.xp=0
        self.game.gain_xp(p,64);self.assertEqual((p.level,p.xp),(8,4))
    def test_carousel_does_not_add_extra_xp_or_gold(self):
        g=self.game;p=g.players[0];g.stage=2;g.round=4;before=(p.xp,p.level,p.gold)
        g.start_round();self.assertEqual(before,(p.xp,p.level,p.gold));self.assertEqual(g.phase,'carousel');self.assertTrue(g.pool.audit(g))
    def test_item_recipe_and_remover_are_settled_actions(self):
        p=self.game.players[0];u=p.slots[3];p.items=['DA_Component_BFSword','DA_Component_RecurveBow']
        target=RECIPES[tuple(sorted(p.items))]
        self.game.apply(0,{'type':'equip','item':0,'slot':3});self.game.apply(0,{'type':'equip','item':0,'slot':3})
        self.assertEqual(u.items,[target]);self.assertEqual(p.items,[])
        p.consumables['remover']=1;self.game.apply(0,{'type':'consumable','consumable':'remover','slot':3})
        self.assertEqual(u.items,[]);self.assertEqual(p.items,[target]);self.assertEqual(p.consumables['remover'],0)
    def test_duplicator_merges_and_preserves_pool(self):
        p=self.game.players[0];self.clear_player(p);cid=SOURCE_TO_ID['DA_Sett19']
        self.game.acquire(p,cid);self.game.acquire(p,cid);p.consumables['duplicator']=1
        self.game.apply(0,{'type':'consumable','consumable':'duplicator','slot':28})
        self.assertEqual(p.slots[28].star,2);self.assertTrue(self.game.pool.audit(self.game))
    def test_team_cap_and_no_scout_locks(self):
        p=self.game.players[0];u=self.game.acquire(p,SOURCE_TO_ID['DA_Gnar19'])
        self.assertFalse(self.game.can_move(p,28,4))
        p.augments=['DA_NoScoutNoPivot'];p.slots[3].rounds_fought=1
        with self.assertRaises(IllegalAction):self.game.apply(0,{'type':'sell','slot':3})
        self.assertFalse(self.game.can_move(p,3,29))
    def test_unlock_is_player_specific_and_rightmost_next_shop(self):
        g=self.game;p=g.players[0];self.clear_player(p)
        ziggs=SOURCE_TO_ID['DA_Ziggs19'];kobuko=SOURCE_TO_ID['DA_Kobuko19'];unit=g.acquire(p,ziggs,star=2)
        p.slots[3],p.slots[28]=unit,None;unit.items=['DA_Component_BFSword']
        g.check_unlocks(p,True)
        self.assertIn(kobuko,p.unlocked);self.assertNotIn(kobuko,g.players[1].unlocked)
        g.pool.refresh(g,p,True);self.assertEqual(p.shop[4],kobuko);self.assertTrue(g.pool.audit(g))
    def test_all_players_ending_resolves_combat_and_keeps_replay(self):
        g=self.game
        for p in g.players:g.apply(p.index,{'type':'end'})
        self.assertEqual(g.round_name,'1-3');self.assertEqual(g.phase,'planning');self.assertEqual(len(g.last_combats),8)
        self.assertEqual(g.last_combats[0]['round'],'1-2');self.assertTrue(g.last_combats[0]['replay']['snapshots'])
        self.assertTrue(g.pool.audit(g))
    def test_timers_count_combat_rounds_not_carousel(self):
        g=self.game;p=g.players[0];g.schedule(p,1,{'gold':12});before=p.gold
        g.stage=2;g.round=4;g.start_round();self.assertEqual(p.gold,before)
        g.combat_index+=1;g.stage=2;g.round=5;g.start_round()
        self.assertGreaterEqual(p.gold,before+12)
    def test_augment_selection_and_slot_reroll(self):
        g=self.game;g.stage=2;g.round=1;g.start_round();p=g.players[0]
        self.assertEqual(len(p.augment_offers),3);self.assertTrue(set(p.augment_offers)<=SUPPORTED)
        old=p.augment_offers[0];g.apply(0,{'type':'reroll_augment','index':0});self.assertNotEqual(p.augment_offers[0],old)
        with self.assertRaises(IllegalAction):g.apply(0,{'type':'reroll_augment','index':0})
        cid=p.augment_offers[0];g.apply(0,{'type':'choose_augment','index':0});self.assertIn(cid,p.augments)
    def test_seeded_clone_repeats_actions(self):
        clone=self.game.clone();p=self.game.players[0];q=clone.players[0];p.gold=q.gold=10
        self.game.apply(0,{'type':'reroll'});clone.apply(0,{'type':'reroll'})
        self.assertEqual(self.game.snapshot(omniscient=True),clone.snapshot(omniscient=True))
    def test_elimination_returns_owned_and_reserved_copies(self):
        g=self.game;p=g.players[0];p.hp=-1;before={x.index:100 for x in g.players}
        g.eliminate(before);self.assertEqual(p.placement,8);self.assertEqual(p.units,[]);self.assertTrue(p.final_board);self.assertTrue(g.pool.audit(g))
    def test_negative_action_index_is_rejected_without_mutation(self):
        before=self.game.snapshot(omniscient=True)
        with self.assertRaises(IllegalAction):self.game.apply(0,{'type':'sell','slot':-1})
        self.assertEqual(before,self.game.snapshot(omniscient=True))


class GameTraitTests(unittest.TestCase):
    setUp=GameTests.setUp
    clear_player=GameTests.clear_player
    def field(self,ids,stars=None):
        p=self.game.players[0];self.clear_player(p);p.level=8
        for i,source in enumerate(ids):
            u=self.game.acquire(p,SOURCE_TO_ID[source],star=(stars or [1]*len(ids))[i]);slot=next(j for j,x in enumerate(p.slots)if x is u);p.slots[i],p.slots[slot]=u,None
        return p
    def replay(self,p,events=(),trait_states=None):
        states=trait_states or [{}for _ in p.board]
        return {'events':list(events),'snapshots':[{'t':5,'units':[{'id':f'0:{i}','mechanics':{'traits':state}}for i,state in enumerate(states)]}]}
    def test_true_damage_progresses_and_offers_cashout(self):
        p=self.field(['DA_Kennen19','DA_Qiyana19','DA_Senna19']);m=self.game
        events=[{'kind':'death','source':'0:0','target':'1:0','t':1}]
        m.trait_progression(p,self.replay(p,events),0,True)
        self.assertEqual(p.progress['bling'],17)
        p.progress['true_damage_side']='B'
        m.trait_progression(p,self.replay(p),0,False);m.trait_progression(p,self.replay(p),0,False);m.trait_progression(p,self.replay(p),0,False)
        self.assertEqual(p.progress['bling'],101);self.assertEqual(p.choices[0]['kind'],'cashout')
        m.choose_item(p,1);self.assertEqual(p.progress['bling'],101)
        p.choices.append({'kind':'cashout','options':['cash_out','keep_rising']});m.choose_item(p,0)
        self.assertEqual(p.progress['bling'],0);self.assertTrue(m.pool.audit(m))
    def test_hype_rewards_and_persistent_level(self):
        p=self.field(['DA_Ziggs19','DA_Kobuko19'],[2,2]);m=self.game;before=p.gold
        m.trait_progression(p,self.replay(p),0,True)
        self.assertEqual(p.progress['hype'],12);self.assertEqual(p.progress['hype_level'],1);self.assertEqual(p.gold,before+1)
        m.trait_progression(p,self.replay(p),0,False)
        self.assertEqual(p.progress['hype'],24);self.assertEqual(p.consumables['tiny_duplicator'],1)
    def test_collab_roster_does_not_mutate_static_champion_traits(self):
        from env.combat.engine import Combat
        m=self.game;cid=m.collab_roster[0];before=list(CHAMPIONS[cid]['traits'])
        unit=Combat([[{'champion':cid,'position':[0,3],'state':{'additional_traits':['DA_Collab19']}}],[{'champion':SOURCE_TO_ID['DA_Sett19'],'position':[0,3]}]],traits=False).units[0]
        self.assertIn('DA_Collab19',unit.definition['traits']);self.assertEqual(CHAMPIONS[cid]['traits'],before)
    def test_collab_seven_inspirations_grants_a_physical_copy(self):
        ids=[CHAMPIONS[c]['source_id']for c in self.game.collab_roster[:3]];p=self.field(ids);m=self.game
        before=sum(u.copies for u in p.units);replay=self.replay(p,trait_states=[{'DA_Collab19':{'inspirations':3}},{'DA_Collab19':{'inspirations':4}},{}])
        m.trait_progression(p,replay,0,True)
        self.assertEqual(p.progress['collab_inspirations'],7);self.assertEqual(sum(u.copies for u in p.units),before+1);self.assertTrue(m.pool.audit(m))
    def test_published_hype_bonus_is_not_dropped(self):
        from env.game.traits import TABLES
        row=next(r for r in TABLES['hyperpop-rewards']if r['level']==7)
        self.assertEqual(row['rewards'][0]['tokens'],['component','2 gold','2× Item Remover'])


class GameBoundaryTests(unittest.TestCase):
    def select(self,cid):
        m=Match(23);p=m.players[0];p.gold=100;p.augment_offers=[cid];m.phase='augment';m.apply(0,{'type':'choose_augment','index':0});return m,p
    def test_special_shop_reserves_three_copies_per_offer_and_refunds_unused(self):
        m,p=self.select('DA_GoodFOURtune');choice=p.choices[0];self.assertEqual(sum(choice['reserved'].values()),15);self.assertTrue(m.pool.audit(m))
        cid=choice['options'][0];before=p.gold;m.choose_item(p,0)
        self.assertEqual(p.gold,before-12);self.assertTrue(any(u.champion==cid and u.star==2 for u in p.units));self.assertTrue(m.pool.audit(m))
    def test_special_shop_can_be_skipped_without_losing_copies(self):
        m,p=self.select('DA_GoodFOURtune');before=p.gold;m.choose_item(p,5)
        self.assertEqual(p.gold,before);self.assertEqual(p.choices,[]);self.assertTrue(m.pool.audit(m))
    def test_component_buffet_choice_does_not_reopen_itself(self):
        m,p=self.select('DA_ComponentBuffet');self.assertEqual(len(p.choices),1)
        m.choose_item(p,0);self.assertEqual(p.choices,[]);self.assertTrue(p.items)
    def test_dummies_do_not_give_their_items_to_the_player(self):
        for cid in('DA_ArmorStand','DA_Pinata'):
            m=Match(23);p=m.players[0];before=list(p.items);p.augment_offers=[cid];m.phase='augment';m.apply(0,{'type':'choose_augment','index':0})
            self.assertEqual(p.items,before)
    def test_caretaker_initial_grant_is_exactly_one_unit(self):
        m=Match(23);p=m.players[0];before=sum(u.copies for u in p.units);p.augment_offers=['DA_CaretakersAlly'];m.phase='augment';m.apply(0,{'type':'choose_augment','index':0})
        self.assertEqual(sum(u.copies for u in p.units),before+1)
    def test_stat_booster_persists_through_combat_input(self):
        from env.combat.engine import Combat
        m,p=self.select('DA_StatsOnStats');unit=p.slots[3];p.consumables['stat_ad']=1;m.phase='planning'
        m.apply(0,{'type':'consumable','consumable':'stat_ad','slot':3})
        board=m.combat_board(p);enemy=[{'champion':SOURCE_TO_ID['DA_Sett19'],'position':[0,3]}]
        without=deepcopy(board);without[0]['state'].pop('permanent_bonuses')
        a=Combat([board,enemy],traits=False).units[0];b=Combat([without,enemy],traits=False).units[0]
        self.assertAlmostEqual(a.stat('ad')-b.stat('ad'),a.base_ad*.08)
    def test_combat_generated_gold_is_paid_once_across_namespaces(self):
        m=Match(23);p=m.players[0];before=p.gold
        replay={'events':[],'snapshots':[{'units':[{'id':'0:0','team':0,'alive':True,'champion':p.slots[3].champion,'mechanics':{'items':{'gold_estimate':2},'traits':{'gold_estimate':3},'champion':{'gold':100,'gold_generated':1,'gold_estimate':1}}}]}]}
        m.consume_combat(p,replay,0,False);self.assertEqual(p.gold,before+7)
        m.trait_progression(p,replay,0,True);self.assertEqual(p.gold,before+7)
    def test_hype_and_viego_permanent_state_cross_combat_boundary(self):
        m=Match(23);p=m.players[0];p.progress['hype']=99
        self.assertEqual(m.combat_board(p)[0]['state']['hyperpop_hype'],99)
        replay={'events':[],'snapshots':[{'units':[{'id':'0:0','team':0,'alive':True,'champion':p.slots[3].champion,'mechanics':{'champion':{'permanent_swords':2,'takedowns':19,'viego_takedown:1:0':True}}}]}]}
        m.consume_combat(p,replay,0);state=m.combat_board(p)[0]['state']
        self.assertEqual((state['permanent_swords'],state['takedowns']),(2,19));self.assertNotIn('viego_takedown:1:0',state)
    def test_prismatic_tiers_require_completed_quest(self):
        m=Match(23);p=m.players[0]
        for u in p.units:m.pool.put(u.champion,u.pool_copies)
        p.slots=[None]*37;p.level=10
        ids=[cid for cid,row in CHAMPIONS.items()if 'DA_Heartsteel19'in row['traits']][:7]
        for i,cid in enumerate(ids):
            u=m.acquire(p,cid);slot=next(j for j,x in enumerate(p.slots)if x is u);p.slots[i],p.slots[slot]=u,None
        from env.combat.traits import RESEARCH
        index=m.trait_effect_index(p,'DA_Heartsteel19');self.assertNotEqual(RESEARCH['DA_Heartsteel19']['effects'][index]['style'],6)
        p.progress['prismatic_completed']=['DA_Heartsteel19'];index=m.trait_effect_index(p,'DA_Heartsteel19')
        # Same-threshold prismatic selection must prefer the explicit style6 row.
        self.assertEqual(RESEARCH['DA_Heartsteel19']['effects'][index]['style'],6)

try:
    import gymnasium
    from env.game.gym import TFTEnv
except ImportError:TFTEnv=None

@unittest.skipIf(TFTEnv is None,'Install env/game/requirements.txt for Gymnasium checks')
class GymTests(unittest.TestCase):
    def test_standard_checker_and_atomic_combat_step(self):
        from gymnasium.utils.env_checker import check_env
        e=TFTEnv();check_env(e,skip_render_check=True)
        e.reset(seed=5);obs,reward,done,truncated,info=e.step(0)
        self.assertEqual(info['round'],'1-3');self.assertTrue(e.observation_space.contains(obs));self.assertEqual(reward,0);self.assertFalse(done or truncated)
    def test_snapshot_restore_and_action_mask_no_mutation(self):
        e=TFTEnv();e.reset(seed=4);state=e.get_state();before=e.game.snapshot(omniscient=True)
        e.action_masks();self.assertEqual(before,e.game.snapshot(omniscient=True))
        first=e.step(1);e.set_state(state);second=e.step(1)
        import numpy as np
        for key in first[0]:self.assertTrue(np.array_equal(first[0][key],second[0][key]),key)
        self.assertEqual(first[1:4],second[1:4])
    def test_invalid_masked_action_does_not_advance_game(self):
        e=TFTEnv();e.reset(seed=1);mask=e.action_masks();bad=next(i for i,v in enumerate(mask)if not v);before=e.game.snapshot(omniscient=True)
        obs,reward,done,truncated,info=e.step(bad)
        self.assertEqual(before,e.game.snapshot(omniscient=True));self.assertEqual(reward,-.01);self.assertTrue(info['illegal'])

if __name__=='__main__':unittest.main()
