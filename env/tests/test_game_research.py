"""Evidence-driven economy corrections and their atomic game/combat boundaries."""
import unittest
from copy import deepcopy
from env.game.engine import Match
from env.game.state import SOURCE_TO_ID, CHAMPIONS
from env.game.loot import BASIC_COMPONENTS, TABLES
from env.game.research_rules import FACTS

class ResearchGameTests(unittest.TestCase):
    def select(self,cid,seed=23):
        m=Match(seed);p=m.players[0];p.gold=100;p.augment_offers=[cid];m.phase='augment';m.apply(0,{'type':'choose_augment','index':0});return m,p
    def replay(self,won=True,ratio=0):
        return {'winner':0 if won else 1,'events':[],'snapshots':[{'units':[{'id':'1:0','team':1,'hp':ratio*1000,'max_hp':1000,'alive':ratio>0}]}]}
    def test_lobby_uses_one_shared_orb_quality_plan(self):
        m=Match(8);m.stage=2;m.round=7;seen={p.index:[]for p in m.players}
        m.open_orb=lambda p,kind,*args,**kwargs:seen[p.index].append(kind)
        for p in m.players:m.stage_loot(p,self.replay())
        self.assertTrue(seen[0]);self.assertTrue(all(x==seen[0]for x in seen.values()))
    def test_component_totals_respect_published_lobby_bounds(self):
        for seed in range(100):
            m=Match(seed);total=sum(row.count('component')for row in m.loot_plan.values())
            self.assertTrue(11<=total<=15,(seed,total))
    def test_bonus_gifts_pity_and_stage_two_chain_limit(self):
        m=Match(8);p=m.players[0];p.augments=['DA_BonusGift'];p.augment_state['DA_BonusGift']={};m.stage=2;seen=[]
        m.weighted_reward=lambda p,rows,source:seen.append(source);m.rng.random=lambda:.99
        for _ in range(4):m.open_orb(p,'silver')
        self.assertEqual(len(seen),5)
        seen.clear();m.rng.random=lambda:0;m.open_orb(p,'silver');self.assertEqual(len(seen),3)
    def test_component_drops_do_not_repeat_in_stage_one(self):
        m=Match(8);p=m.players[0];items=list(p.items)
        for _ in range(7):items.append(m.component_drop(p))
        self.assertEqual(set(items),set(BASIC_COMPONENTS));self.assertEqual(len(items),8)
    def test_lost_pve_rewards_carry_into_next_win(self):
        m=Match(8);p=m.players[0];m.stage=2;m.round=7;seen=[];m.open_orb=lambda p,k:seen.append(k)
        m.stage_loot(p,self.replay(False,.7));self.assertEqual(seen,[]);pending=list(p.progress['pending_pve_orbs'])
        m.stage=3;m.stage_loot(p,self.replay());self.assertEqual(seen,pending+m.loot_plan[3]);self.assertEqual(p.progress['pending_pve_orbs'],[])
    def test_epic_monster_threshold_loot_survives_losing(self):
        m=Match(8);p=m.players[0];m.stage=5;m.round=7;seen=[];m.open_orb=lambda p,k:seen.append(k)
        m.stage_loot(p,self.replay(False,.2));self.assertEqual(seen,['silver','blue'])
        seen.clear();m.stage_loot(p,self.replay());self.assertEqual(seen,['silver','blue','completed_anvil'])
    def test_masterwork_upgrades_chosen_item_and_returns_it_to_inventory(self):
        m=Match(8);p=m.players[0];u=p.slots[3];u.items=['DA_InfinityEdge'];p.consumables['masterwork']=1
        m.apply(0,{'type':'consumable','consumable':'masterwork','slot':3});self.assertEqual(m.action_phase(p),'armory');self.assertEqual(u.items,['DA_InfinityEdge'])
        m.apply(0,{'type':'choose_item','index':0});self.assertEqual(u.items,[]);self.assertIn(m.radiant('DA_InfinityEdge'),p.items);self.assertEqual(p.consumables['masterwork'],0)
    def test_stat_boosters_include_both_resistances_and_mana_regeneration(self):
        from env.combat.engine import Combat
        m,p=self.select('DA_StatsOnStats');m.phase='planning';p.consumables.update(stat_armor=1,stat_regen=1)
        for key in('stat_armor','stat_regen'):m.apply(0,{'type':'consumable','consumable':key,'slot':3})
        board=m.combat_board(p);plain=deepcopy(board);plain[0]['state'].pop('permanent_bonuses')
        enemy=[{'champion':SOURCE_TO_ID['DA_Sett19'],'position':[0,3]}]
        a=Combat([board,enemy],traits=False).units[0];b=Combat([plain,enemy],traits=False).units[0]
        self.assertEqual((a.stat('armor')-b.stat('armor'),a.stat('mr')-b.stat('mr'),a.stat('mana_regen')-b.stat('mana_regen')),(10,10,1))
    def test_cheat_code_is_actual_stage_sequence_and_pays_published_reward(self):
        m,p=self.select('DA_CheatCodePrismatic');s=p.augment_state['DA_CheatCodePrismatic'];before=(p.gold,len(p.items))
        self.assertEqual(s['code'],['buy','buy_xp','reroll','sell'])
        for action in s['code']:m.sourced_cheat_action(p,{'type':action})
        self.assertTrue(s['paid']);self.assertEqual((p.gold,len(p.items)),(before[0]+6,before[1]+1))
        m.sourced_cheat_action(p,{'type':'sell'});self.assertEqual(p.gold,before[0]+6)
    def test_all_long_codes_fit_numeric_gym_observation(self):
        from env.game.gym import TFTEnv
        e=TFTEnv();e.reset(seed=8);p=e.game.players[0];p.augments=['DA_CheatCode'];p.augment_state={'DA_CheatCode':{}};e.game.stage=5;e.game.set_cheat_code(p,'DA_CheatCode')
        obs=e.observe();self.assertTrue(e.observation_space.contains(obs));self.assertGreaterEqual(sum(obs['cheat_codes'][0]>0),10)
    def test_shrooms_raise_max_health_and_cap_huge_results(self):
        m=Match(8);p=m.players[0];p.augments=['DA_BundleOShroomsGold'];p.augment_state['DA_BundleOShroomsGold']={}
        m.rng.random=lambda:0;m.rng.randrange=lambda n:2
        m.researched_select(p,'DA_BundleOShroomsGold');self.assertEqual((p.hp,p.max_hp),(139,139))
    def test_all_published_orb_egg_and_pack_tokens_execute_and_conserve_pool(self):
        groups=list(TABLES['orbs'].values())+[TABLES['golden_egg']]+list(TABLES['booster_packs'].values())+list(TABLES['booster_box'].values())
        for rows in groups:
            for row in rows:
                m=Match(8);p=m.players[0]
                for token in row['tokens']:m.reward_token(p,token)
                self.assertTrue(m.pool.audit(m),row)
    def test_starred_pack_grants_a_real_upgraded_piece(self):
        m=Match(8);p=m.players[0];m.reward_token(p,'random 2-cost 2-star champion')
        self.assertTrue(any(u.star==2 and u.cost==2 and u.pool_copies==3 for u in p.units+p.overflow_units));self.assertTrue(m.pool.audit(m))
    def test_source_import_reproduces_checked_in_tables(self):
        from env.game.import_research import parse
        self.assertEqual(parse(),TABLES)
    def test_prismatic_initial_bundle_uses_named_champions(self):
        m,p=self.select('DA_19_HeartsteelPrismaticTour')
        sources={CHAMPIONS[u.champion]['source_id']for u in p.units+p.overflow_units}
        self.assertTrue(set(FACTS['prismatic_initial_champions']['Heartsteel'])<=sources);self.assertEqual(p.consumables['lucky_chest'],1);self.assertEqual(p.gold,107)
    def test_heartsteel_quest_does_not_use_ineligible_or_preselection_damage(self):
        m,p=self.select('DA_19_HeartsteelPrismaticTour');p.progress.update(physical_damage=1e7,magic_damage=1e7,mitigated=1e7)
        self.assertFalse(m.quest_complete(p,'DA_19_HeartsteelPrismaticTour',True))
        s=p.augment_state['DA_19_HeartsteelPrismaticTour'];s['metrics']={k:v for k,v in FACTS['heartsteel_quest'].items()if k in('physical_damage','magic_damage','mitigated','healed')}
        s['metrics']['healed']-=1;self.assertFalse(m.quest_complete(p,'DA_19_HeartsteelPrismaticTour',True));s['metrics']['healed']+=1
        self.assertTrue(m.quest_complete(p,'DA_19_HeartsteelPrismaticTour',True))
    def test_magic_roll_health_applies_to_future_purchases(self):
        m=Match(8);p=m.players[0];rolls=iter([1,2,3]);m.rng.randint=lambda a,b:next(rolls)
        m.sourced_dice_reward(p,'DA_MagicRoll',3);self.assertEqual(p.progress['team_permanent_hp'],250)
        unit=m.acquire(p,SOURCE_TO_ID['DA_Jax19']);slot=next(i for i,u in enumerate(p.slots)if u is unit);p.level=8;m.move_piece(p,slot,4)
        self.assertTrue(all(u['state']['permanent_bonuses']['max_hp']==250 for u in m.combat_board(p)))
    def test_heartsteel_metrics_count_only_eligible_members_and_fights(self):
        m,p=self.select('DA_19_HeartsteelPrismaticTour');cid='DA_19_HeartsteelPrismaticTour'
        for u in p.units:m.pool.put(u.champion,u.pool_copies)
        p.slots=[None]*37
        members=[key for key,row in CHAMPIONS.items()if 'DA_Heartsteel19'in row['traits']][:7]
        for i,key in enumerate(members):
            u=m.acquire(p,key);slot=next(j for j,x in enumerate(p.slots)if x is u);p.slots[i],p.slots[slot]=u,None
        other=m.acquire(p,SOURCE_TO_ID['DA_Jax19']);slot=next(j for j,x in enumerate(p.slots)if x is other);p.slots[7],p.slots[slot]=other,None
        replay={'events':[{'kind':'damage','source':'0:0','target':'1:0','damage_type':'physical','amount':400},{'kind':'damage','source':'0:7','target':'1:0','damage_type':'physical','amount':900},{'kind':'damage','source':'1:0','target':'0:0','calculation':{'pre_mitigation':100,'before_champion_rule':60}},{'kind':'heal','source':'0:0','target':'0:0','amount':25}]}
        m.quest_combat(p,replay,0);metrics=p.augment_state[cid]['metrics'];self.assertEqual((metrics['physical_damage'],metrics['mitigated'],metrics['healed']),(400,40,25))
        p.slots[28],p.slots[6]=p.slots[6],None;m.quest_combat(p,replay,0);self.assertEqual(metrics['physical_damage'],400)
    def test_stage_five_carousel_can_offer_full_items(self):
        from env.game.state import COMPLETED
        m=Match(8);m.stage=5;m.rng.choices=lambda population,*args,**kwargs:[population[0]]
        items=m.carousel_items();self.assertEqual(len(items),9);self.assertTrue(all(i in COMPLETED for i in items))
    def test_dummy_uses_current_published_resistances(self):
        from env.combat.engine import Combat
        c=Combat([[{'champion':SOURCE_TO_ID['DA_Sett19'],'position':[0,3]}],[{'champion':SOURCE_TO_ID['DA_Sett19'],'position':[0,3]}]],augments=[['The Tower'],[]],traits=False)
        dummy=next(u for u in c.units if u.kernel_state.get('augment_dummy'))
        self.assertEqual((dummy.stat('armor'),dummy.stat('mr')),(30,30))

if __name__=='__main__':unittest.main()
