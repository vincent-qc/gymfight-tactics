"""Gymnasium decision-state interface, with replaceable opponents and action masks."""
from copy import deepcopy
import gymnasium as gym
from gymnasium import spaces
import numpy as np
from env.game.engine import Match
from env.game.bots import BaselinePolicy
from env.game.loot import BASIC_COMPONENTS
from env.game.observations import player_view, encode, observation_spaces, DEFAULT_NODES, DEFAULT_TEXT
from env.game.state import CHAMPION_IDS, ITEM_IDS, AUGMENT_IDS, RECIPES, REROLL_POOLS, IllegalAction

ACTIONS=[{'type':'end'},{'type':'reroll'},{'type':'buy_xp'},{'type':'lock'}]
ACTIONS +=[{'type':'buy','index':i}for i in range(5)]
ACTIONS +=[{'type':'sell','slot':i}for i in range(37)]
ACTIONS +=[{'type':'move','source':i,'target':j}for i in range(37)for j in range(37)if i!=j]
ACTIONS +=[{'type':'equip','item':i,'slot':j}for i in range(20)for j in range(37)]
ACTIONS +=[{'type':'combine','a':i,'b':j}for i in range(20)for j in range(i+1,20)]
ACTIONS +=[{'type':'choose_augment','index':i}for i in range(3)]
ACTIONS +=[{'type':'reroll_augment','index':i}for i in range(3)]
ACTIONS +=[{'type':'choose_carousel','index':i}for i in range(9)]
ACTIONS +=[{'type':'choose_item','index':i}for i in range(6)]
ACTIONS +=[{'type':'bias','index':j,'slot':i}for j in range(2)for i in range(37)]
ACTIONS +=[{'type':'instrument','index':j,'slot':i}for j in range(2)for i in range(28)]
ACTIONS +=[{'type':'record_side','side':i}for i in('A','B')]
DUMMY_AUGMENTS=('DA_Dummify','DA_TheTower','DA_ArmorStand','DA_Omelas','DA_Pinata')
ACTIONS +=[{'type':'place_dummy','augment':cid,'slot':i}for cid in DUMMY_AUGMENTS for i in range(28)]
CONSUMABLES=('remover','golden_remover','reforger','duplicator','lesser_duplicator','tiny_duplicator','stat_hp','stat_ad','stat_ap','stat_as','stat_armor','stat_regen','masterwork','lucky_chest','radiant_lucky_chest')
ACTIONS +=[{'type':'consumable','consumable':kind,'slot':i}for kind in CONSUMABLES for i in range(20 if kind=='reforger'else 37)]
# Preserve existing action IDs; larger carousel slots are appended.
ACTIONS +=[{'type':'choose_carousel','index':i}for i in range(9,13)]
ACTION_INDEX={tuple(sorted(a.items())):i for i,a in enumerate(ACTIONS)}
CHAMP_INDEX={cid:i+1 for i,cid in enumerate(CHAMPION_IDS)}
ITEM_INDEX={cid:i+1 for i,cid in enumerate(ITEM_IDS)}
AUGMENT_INDEX={cid:i+1 for i,cid in enumerate(AUGMENT_IDS)}
PROGRESS_KEYS=('interest_earned','rerolls','early_rerolls','damage','physical_damage','magic_damage','attacks','mana_spent','kills','bling','gifts','fan_cheers','hype_level','record_rounds','record_losses','pyramid_level','swift_attacks','damage_taken','mitigated','hype','hyperpop_casts','hyperpop_kills','collab_inspirations','captivate_seconds','malzahar_damage','xayah_damage','xayah_player_damage','xayah_interest','ensemble_members','level8_wins','level8_losses','pentakill_executions','player_damage','team_permanent_hp')
CHAMPION_STATE_KEYS=('permanent_ap_percent','permanent_health','fame','platinum','permanent_swords','takedowns','bling')
UNIT_COUNTER_KEYS=('unit_combats','takedowns_by_unit','interest_by_unit','permanent_health_by_unit')
BOOSTER_KEYS=('stat_hp','stat_ad','stat_ap','stat_as','stat_armor','stat_regen')
PHASES=('planning','augment','carousel','armory','waiting','combat','terminal')

class TFTEnv(gym.Env):
    """One learning seat and seven baseline/learned opponents over the same eight-player engine.

    step(action) resolves all merges/triggers, then returns a decision state. Ending
    planning runs combat synchronously; no combat-tick or animation actions exist.
    """
    metadata={'render_modes':['ansi'],'render_fps':1}
    def __init__(self,player=0,opponents=None,render_mode=None,max_steps=3000,max_actions_per_round=64,snapshot_interval=5.,combat_backend=None,max_observation_nodes=DEFAULT_NODES,max_observation_text=DEFAULT_TEXT,domain_randomization=True):
        if not 0<=player<8:raise ValueError('Learning player must be0..7')
        self.player=player;self.opponents=opponents or {};self.render_mode=render_mode;self.max_steps=max_steps;self.max_actions_per_round=max_actions_per_round
        self.domain_randomization=domain_randomization
        self.snapshot_interval=snapshot_interval;self.combat_backend=combat_backend;self.baseline=BaselinePolicy();self.game=None;self.steps=0;self.round_actions=0
        self.max_observation_nodes=max_observation_nodes;self.max_observation_text=max_observation_text
        if max_observation_nodes<1 or max_observation_text<1:raise ValueError("Observation capacities must be positive")
        self.action_space=spaces.Discrete(len(ACTIONS))
        self.observation_space=spaces.Dict({
          **observation_spaces(max_observation_nodes,max_observation_text),
          'augment_unit_counters':spaces.Box(0,1e12,(3,37,len(UNIT_COUNTER_KEYS)),np.float64),
          'booster_pool':spaces.Box(0,1e12,(3,len(BOOSTER_KEYS)),np.float64),
          'component_bag':spaces.Box(0,1e12,(len(BASIC_COMPONENTS),),np.float64),
          'cheat_code_history':spaces.MultiDiscrete(np.full((3,12),5)),
          'unlock_weights':spaces.Box(0,1,(len(CHAMPION_IDS),),np.float32),
          'augment_rerolls':spaces.MultiBinary(3),
          'matchup_history':spaces.MultiDiscrete(np.full((8,4),9)),
          'ghost_counts':spaces.Box(0,1e9,(8,),np.float32),
          'carousel_order':spaces.MultiDiscrete([9]*8),
          'decision_budget':spaces.Box(0,1e12,(2,),np.float64),
          'players':spaces.Box(-1e9,1e9,(8,11),np.float32),
          'units':spaces.Box(0,1e9,(8,37,9),np.float32),
          'champion_state':spaces.Box(0,1e12,(8,37,len(CHAMPION_STATE_KEYS)),np.float32),
          'consumables':spaces.Box(0,1e9,(len(CONSUMABLES),),np.float32),
          'shop':spaces.MultiDiscrete([len(CHAMPION_IDS)+1]*5),
          'items':spaces.MultiDiscrete([len(ITEM_IDS)+1]*20),
          'augments':spaces.MultiDiscrete(np.full((8,3),len(AUGMENT_IDS)+1)),
          'choice_kind':spaces.Discrete(3),
          'armory_champions':spaces.MultiDiscrete([len(CHAMPION_IDS)+1]*5),
          'collab_roster':spaces.MultiBinary(len(CHAMPION_IDS)),
          'offers':spaces.MultiDiscrete([len(AUGMENT_IDS)+1]*3),
          'armory':spaces.MultiDiscrete([len(ITEM_IDS)+1]*5),
          'carousel':spaces.Box(0,max(len(CHAMPION_IDS),len(ITEM_IDS))+1,(13,2),np.int64),
          'context':spaces.Box(0,1e9,(10,),np.float32),
          'augment_state':spaces.Box(0,1e12,(3,16),np.float32),
          'cheat_codes':spaces.MultiDiscrete(np.full((3,12),5)),
          'fansign_positions':spaces.MultiDiscrete([29]*3),
          'quest_metrics':spaces.Box(0,1e12,(3,7),np.float32),
          'quest_signatures':spaces.MultiBinary((3,len(CHAMPION_IDS))),
          'persistent_bonuses':spaces.Box(0,1e9,(37,9),np.float32),
          'progress':spaces.Box(0,1e12,(len(PROGRESS_KEYS),),np.float32),
          'unlocked':spaces.MultiBinary(len(CHAMPION_IDS)),
          'special_hexes':spaces.MultiBinary((2,28)),
          'dummy_positions':spaces.MultiDiscrete([29]*len(DUMMY_AUGMENTS)),
          'instrument_positions':spaces.MultiDiscrete([29,29]),
          'bias_slots':spaces.MultiDiscrete([38,38]),
          'action_mask':spaces.MultiBinary(len(ACTIONS))})
    def reset(self,*,seed=None,options=None):
        super().reset(seed=seed)
        actual_seed=int(seed)if seed is not None else int(self.np_random.integers(0,2**31))
        self.game=Match(actual_seed,combat_backend=self.combat_backend,snapshot_interval=self.snapshot_interval,domain_randomization=self.domain_randomization);self.steps=0;self.round_actions=0;self._done=False
        self._autoplay();return self.observe(),self.info()
    def action_id(self,action):return ACTION_INDEX[tuple(sorted(action.items()))]
    def action_masks(self,player=None):
        index=self.player if player is None else player;p=self.game.players[index];phase=self.game.action_phase(p);mask=np.zeros(len(ACTIONS),dtype=np.int8)
        for k,a in enumerate(ACTIONS):
            kind=a['type'];valid=False
            if phase=='armory':
                if kind=='choose_item':
                    choice=p.choices[0];valid=a['index']<len(choice['options'])or a['index']==5 and choice['kind']=='shop'
                    if valid and choice['kind']=='shop'and a['index']!=5:
                        champion=choice['options'][a['index']];valid=p.gold>=choice['cost']and(any(u is None for u in p.slots[28:])or sum(u.champion==champion and u.star==2 for u in p.units)>=2)
            elif phase=='augment':valid=kind in('choose_augment','reroll_augment')and a['index']<len(p.augment_offers)and(kind=='choose_augment'or a['index']not in p.augment_rerolled)
            elif phase=='carousel':valid=kind=='choose_carousel'and a['index']<len(self.game.carousel)and self.game.carousel[a['index']]is not None
            elif phase=='planning':
                if kind=='lock':valid=True
                elif kind=='end':valid=self.game.can_end(p)
                elif kind=='buy':valid=not self.game.shop_disabled(p)and self.game.can_buy(p,a['index'])
                elif kind=='buy_xp':valid=p.level<10 and p.gold>=self.game.xp_price(p)
                elif kind=='reroll':valid=not self.game.shop_disabled(p)and(p.gold>=2 or p.free_rerolls>0)
                elif kind=='sell':valid=p.slots[a['slot']]is not None and not('DA_NoScoutNoPivot'in p.augments and p.slots[a['slot']].rounds_fought)
                elif kind=='move':valid=self.game.can_move(p,a['source'],a['target'])
                elif kind=='equip':valid=a['item']<len(p.items)and self.game.can_equip(p.slots[a['slot']],p.items[a['item']])
                elif kind=='combine':valid=a['b']<len(p.items)and tuple(sorted((p.items[a['a']],p.items[a['b']])))in RECIPES
                elif kind=='place_dummy':
                    cid=a['augment'];slot=a['slot'];valid=cid in p.augments and p.slots[slot]is None and slot not in {v for k,v in p.progress.get('dummy_positions',{}).items()if k!=cid}
                elif kind=='consumable':
                    key=a['consumable'];slot=a['slot']
                    if key=='reforger':valid=slot<len(p.items)and p.items[slot] in REROLL_POOLS and p.consumables.get(key,0)>0
                    elif key=='masterwork':
                        from env.game.state import COMPLETED
                        unit=p.slots[slot];valid=bool(unit and any(i in COMPLETED for i in unit.items)and p.consumables.get(key,0)>0)
                    elif key in('lucky_chest','radiant_lucky_chest'):valid=bool(p.slots[slot]and not p.slots[slot].items and p.consumables.get(key,0)>0)
                    elif key.startswith('stat_'):valid=p.slots[slot]is not None and p.consumables.get(key,0)>0
                    elif 'duplicator'in key:valid=self.game.can_duplicate(p,slot,key)
                    else:valid=p.slots[slot]is not None and bool(p.slots[slot].items)and p.consumables.get(key,0)>0
                elif kind=='bias':
                    variables=self.game.trait_variables(p,'DA_Heartsteel19');count=int(variables.get('NumBiases',0))if variables else 0
                    valid=a['index']<count and p.slots[a['slot']]is not None and 'DA_Heartsteel19'in self.game.unit_traits(p.slots[a['slot']])
                elif kind=='instrument':
                    count=self.game.active_traits(p).get('DA_OceanSong19',0);limit=2 if count>=5 else 1 if count>=3 else 0
                    valid=a['index']<limit and p.slots[a['slot']]is None and a['slot']not in p.progress.get('dummy_positions',{}).values()
                elif kind=='record_side':valid=True
            mask[k]=int(valid)
        if not mask.any():mask[0]=1
        return mask
    def observe(self,player=None):
        viewer=self.player if player is None else player;g=self.game;p=g.players[viewer]
        players=np.zeros((8,11),np.float32);units=np.zeros((8,37,9),np.float32);augs=np.zeros((8,3),np.int64);champion_states=np.zeros((8,37,len(CHAMPION_STATE_KEYS)),np.float32)
        for other in g.players:
            players[other.index]=[max(-1e9,other.hp),other.level,other.streak,other.placement,other.ready,len(other.board),other.gold if other.index==viewer else -1,other.xp if other.index==viewer else -1,len(other.bench),len(other.items)if other.index==viewer else -1,other.max_hp]
            for slot,u in enumerate(other.slots):
                if u:units[other.index,slot]=[CHAMP_INDEX[u.champion],u.star,*([ITEM_INDEX.get(i,0)for i in u.items]+[0]*3)[:3],u.kills,u.rounds_fought,u.permanent_health,u.state.get('permanent_ap_percent',0)]
            for slot,unit in enumerate(other.slots):
                if unit:champion_states[other.index,slot]=[unit.state.get(key,0)for key in CHAMPION_STATE_KEYS]
            for i,cid in enumerate(other.augments[:3]):augs[other.index,i]=AUGMENT_INDEX[cid]
        shop=np.array([CHAMP_INDEX.get(c,0)for c in p.shop],np.int64)
        items=np.array(([ITEM_INDEX.get(i,0)for i in p.items]+[0]*20)[:20],np.int64)
        offers=np.array(([AUGMENT_INDEX[x]for x in p.augment_offers]+[0]*3)[:3],np.int64)
        armory=np.array(([ITEM_INDEX.get(x,0)for x in p.choices[0]['options']]if p.choices else [])+[0]*5,np.int64)[:5]
        carousel=np.zeros((13,2),np.int64)
        for i,entry in enumerate(g.carousel):
            if entry:carousel[i]=[CHAMP_INDEX.get(entry['champion'],0),ITEM_INDEX.get(entry['item'],0)]
        augmentation=np.zeros((3,16),np.float32);bonus_values=np.zeros((37,9),np.float32);codes_obs=np.zeros((3,12),np.int64);metrics=np.zeros((3,7),np.float32);signatures=np.zeros((3,len(CHAMPION_IDS)),np.int8);fansigns=np.full(3,28,np.int64)
        for i,cid in enumerate(p.augments[:3]):
            state=p.augment_state[cid];keys=('selected_fights','combats_remaining','remaining','consumed','paid','stages','next','quest_progress','complete','position','target','value','manager_gold')
            augmentation[i,:13]=[float(state.get(key,0))if type(state.get(key,0))in(int,float,bool)else 0 for key in keys]
            code_ids={'buy':1,'reroll':2,'buy_xp':3,'sell':4}
            code=[code_ids[x]for x in state.get('code',[])][:12];codes_obs[i,:len(code)]=code
            augmentation[i,13:]=[len(code),state.get('code_stage',0),len(state.get('signatures',[]))]
            fansigns[i]=state.get('fansign_hex',28)
            values=state.get('metrics',{});metrics[i]=[values.get(k,0)for k in('physical_damage','magic_damage','mitigated','healed')]+[state.get('lightbringer_kills',0),state.get('target',0),len(state.get('pattern',[]))]
            signatures[i]=[cid in state.get('signatures',[])for cid in CHAMPION_IDS]
        for slot,unit in enumerate(p.slots):
            if unit:bonus_values[slot]=[unit.state.get('permanent_bonuses',{}).get(key,0)for key in('max_hp','hp_pct','ad_pct','ap','as_pct','armor','mr','crit','mana_regen')]
        phase=g.action_phase(p);hexes=np.zeros((2,28),np.int8)
        for i,key in enumerate(('manager_hexes','beach_hexes')):
            for slot in p.progress.get(key,[]):hexes[i,slot]=1
        bias=next((i for i,u in enumerate(p.slots)if u and u.uid==p.progress.get('bias_uid')),37)
        details=encode(self.player_view(viewer),self.max_observation_nodes,self.max_observation_text)
        unit_counters=np.zeros((3,37,len(UNIT_COUNTER_KEYS)),np.float64);boosters=np.zeros((3,len(BOOSTER_KEYS)),np.float64);code_history=np.zeros((3,12),np.int64)
        code_ids={'buy':1,'reroll':2,'buy_xp':3,'sell':4}
        for index,cid in enumerate(p.augments[:3]):
            state=p.augment_state.get(cid,{})
            boosters[index]=[state.get('booster_pool',{}).get(key,0)for key in BOOSTER_KEYS]
            recent=[code_ids[x]for x in state.get('code_history',[])][-12:];code_history[index,:len(recent)]=recent
            for slot,unit in enumerate(p.slots):
                if unit:unit_counters[index,slot]=[state.get(key,{}).get(unit.uid,0)for key in UNIT_COUNTER_KEYS]
        mm=getattr(g,'matchmaking_state',{});history=np.full((8,4),8,np.int64)
        for index,opponents in mm.get('real_history',{}).items():
            recent=opponents[-4:];history[index,:len(recent)]=recent
        return {**details,'augment_unit_counters':unit_counters,'booster_pool':boosters,'component_bag':np.array([p.progress.get('component_bag',{}).get(cid,0)for cid in BASIC_COMPONENTS],np.float64),'cheat_code_history':code_history,'unlock_weights':np.array([p.unlock_weights.get(cid,1.)for cid in CHAMPION_IDS],np.float32),'augment_rerolls':np.array([i in p.augment_rerolled for i in range(3)],np.int8),'matchup_history':history,'ghost_counts':np.array([mm.get('ghost_counts',{}).get(i,0)for i in range(8)],np.float32),'carousel_order':np.array((g.carousel_order+[8]*8)[:8],np.int64),'decision_budget':np.array([max(0,self.max_steps-self.steps),max(0,self.max_actions_per_round-self.round_actions)],np.float64),'cheat_codes':codes_obs,'fansign_positions':fansigns,'quest_metrics':metrics,'quest_signatures':signatures,'champion_state':champion_states,'instrument_positions':np.array(p.progress.get('instrument_hexes',[28,28]),np.int64),'bias_slots':np.array([next((i for i,u in enumerate(p.slots)if u and u.uid==uid),37)for uid in(p.progress.get('bias_uids',[p.progress.get('bias_uid')])+[None,None])[:2]],np.int64),'augment_state':augmentation,'persistent_bonuses':bonus_values,'armory_champions':np.array(([CHAMP_INDEX.get(x,0)for x in p.choices[0]['options']]if p.choices and p.choices[0]['kind']=='shop'else [])+[0]*5,np.int64)[:5],'choice_kind':(2 if p.choices[0]['kind']=='shop'else 1 if p.choices[0]['kind']=='cashout'else 0)if p.choices else 0,'collab_roster':np.array([cid in g.collab_roster for cid in CHAMPION_IDS],np.int8),'dummy_positions':np.array([p.progress.get('dummy_positions',{}).get(cid,28)for cid in DUMMY_AUGMENTS],np.int64),'consumables':np.array([p.consumables.get(k,0)for k in CONSUMABLES],np.float32),'players':players,'units':units,'shop':shop,'items':items,'augments':augs,'offers':offers,'armory':armory,'carousel':carousel,'context':np.array([g.stage,g.round,PHASES.index(phase),viewer,g.round_index,self.round_actions,p.free_rerolls,p.locked,self.game.team_cap(p),bias],np.float32),'progress':np.array([p.progress.get(k,0)for k in PROGRESS_KEYS],np.float32),'unlocked':np.array([cid in p.unlocked for cid in CHAMPION_IDS],np.int8),'special_hexes':hexes,'action_mask':self.action_masks(viewer)}
    def player_view(self,player=None):
        viewer=self.player if player is None else player
        return player_view(self.game,viewer,steps=self.steps,round_actions=self.round_actions,
                           max_steps=self.max_steps,max_actions=self.max_actions_per_round)
    def _autoplay(self):
        # Resolve other seats until the learner has another decision. Never step combat time.
        for _ in range(1000):
            phase=self.game.action_phase(self.game.players[self.player])
            if phase not in('waiting','terminal'):return
            if self.game.finished or not self.game.players[self.player].alive:return
            changed=False
            for p in self.game.living_players:
                if p.index==self.player:continue
                mode=self.game.action_phase(p)
                if mode in('waiting','terminal'):continue
                self._opponent_turn(p.index);changed=True
                if self.game.action_phase(self.game.players[self.player])not in('waiting','terminal'):return
            if not changed:raise RuntimeError('No player can advance the game')
        raise RuntimeError('Opponent policies failed to reach a decision state')
    def _opponent_turn(self,index):
        policy=self.opponents.get(index)
        if policy:
            for _ in range(self.max_actions_per_round):
                if self.game.action_phase(self.game.players[index])in('waiting','terminal'):return
                action=int(policy(self.observe(index),self.action_masks(index).astype(bool)))
                if not self.action_masks(index)[action]:raise IllegalAction('Opponent policy chose a masked action')
                self.game.apply(index,deepcopy(ACTIONS[action]))
            if self.game.action_phase(self.game.players[index])=='planning':self.game.apply(index,{'type':'end'})
        elif self.game.action_phase(self.game.players[index])=='planning':self.baseline.plan(self.game,index)
        else:self.game.apply(index,self.baseline.choose(self.game,index))
    def step(self,action):
        if self._done:raise RuntimeError('Call reset after episode termination')
        if not self.action_space.contains(action):raise ValueError('Action outside action space')
        self.steps+=1;before=self.game.round_index;reward=0.;illegal=None;forced=False
        if not self.action_masks()[int(action)]:reward=-.01;illegal='masked action'
        else:
            self.game.apply(self.player,deepcopy(ACTIONS[int(action)]));self.round_actions+=1
            p=self.game.players[self.player]
            if self.round_actions>=self.max_actions_per_round and self.game.action_phase(p)=='planning'and self.game.can_end(p):
                self.game.apply(self.player,{'type':'end'});forced=True
            self._autoplay()
        if self.game.round_index!=before:self.round_actions=0
        p=self.game.players[self.player];terminated=p.placement>0 or self.game.finished;truncated=self.steps>=self.max_steps and not terminated
        if terminated:reward+=(4.5-p.placement)/3.5
        self._done=terminated or truncated
        return self.observe(),float(reward),bool(terminated),bool(truncated),self.info(illegal=illegal,forced_end=forced)
    def info(self,**extra):
        p=self.game.players[self.player]
        return {'round':self.game.round_name,'phase':self.game.action_phase(p),'placement':p.placement,'state':self.game.snapshot(self.player),'combat_round':self.game.last_combats[0].get('round')if self.game.last_combats else None,**extra}
    def combat_replays(self):return deepcopy(self.game.last_combats)
    def get_state(self):return deepcopy((self.game,self.steps,self.round_actions,self._done,self.np_random.bit_generator.state))
    def set_state(self,state):
        self.game,self.steps,self.round_actions,self._done,rng=deepcopy(state);self.np_random.bit_generator.state=rng
    def render(self):
        return '\n'.join([f'Set19 {self.game.round_name} {self.game.phase}']+[f'P{p.index}: hp={p.hp} gold={p.gold} lvl={p.level} board={len(p.board)} place={p.placement or "-"}'for p in self.game.players])
    def close(self):pass

if 'tft-set19-v0'not in gym.registry:gym.register('tft-set19-v0',entry_point='env.game.gym:TFTEnv')
