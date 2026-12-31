"""Seeded eight-player TFT match. All actions end at settled decision states."""
from copy import deepcopy
from collections import Counter
from pathlib import Path
import itertools,json,random
from env.game.state import RULES, Player, IllegalAction, CHAMPIONS, ITEMS, COMPONENTS, RECIPES, AUGMENTS, SOURCE_TO_ID
from env.game.market import SharedPool
from env.game.carousel import Carousel
from env.game.loot import Loot, BASIC_COMPONENTS
from env.game.inventory import Inventory
from env.game.unlocks import Unlocks, UNLOCKS
from env.game.augments import GameAugments, SUPPORTED
from env.game.combat import CombatAdapter
from env.game.traits import GameTraits
from env.game.followers import grant_follower
from env.combat.engine import simulate
from env.combat.traits import RESEARCH, EMBLEMS, CATALOG as TRAIT_CATALOG, INDIE, seraphine_form

class Match(Inventory,Unlocks,GameAugments,CombatAdapter,GameTraits,Loot,Carousel):
    def __init__(self,seed=0,combat_backend=None,snapshot_interval=5.,domain_randomization=True):
        if type(domain_randomization) is not bool:raise ValueError('domain_randomization must be a boolean')
        self.domain_randomization=domain_randomization
        self.seed=seed;self.rng=random.Random(seed);self.combat_backend=combat_backend or simulate;self.snapshot_interval=snapshot_interval
        self.players=[Player(i)for i in range(8)];self.pool=SharedPool();self.unlocks=UNLOCKS;self.emblem_traits=EMBLEMS;self.trait_catalog=TRAIT_CATALOG
        self.collab_roster=self.choose_collab_roster()
        self.serial=0;self.round_index=0;self.combat_index=0;self.stage=1;self.round=2;self.phase='planning';self.events=[];self.last_combats=[];self.carousel=[];self.carousel_order=[];self.finished=False
        self.initialize_loot()
        self.augment_pattern=self.rng.choices(RULES['augment_patterns'],[x[3]for x in RULES['augment_patterns']])[0][:3]
        for p in self.players:
            p.progress.update(manager_hexes=self.rng.sample(range(28),1),instrument_hexes=[9,11],beach_hexes=[],true_damage_side='A')
            candidates=[cid for cid,row in CHAMPIONS.items()if row['cost']==1 and cid not in self.unlocks]
            u=self.acquire(p,self.rng.choice(candidates),grant=True);slot=next(i for i,x in enumerate(p.slots)if x is u);p.slots[3],p.slots[slot]=u,None
            item=self.rng.choice(BASIC_COMPONENTS);self.add_item(p,item)
            p.progress['component_bag']=dict.fromkeys(BASIC_COMPONENTS,1);p.progress['component_bag'][item]=0
        self.start_round(initial=True)
    @property
    def round_name(self):return f'{self.stage}-{self.round}'
    @property
    def living_players(self):return [p for p in self.players if p.alive]
    def emit(self,kind,**data):self.events.append({'kind':kind,'round':self.round_name,**data})
    def active_traits(self,p,nonunique=False):
        counts=Counter()
        for cid in {u.champion for _,u in p.board}:
            members=[u for _,u in p.board if u.champion==cid];traits=set().union(*(self.unit_traits(u)for u in members))
            for u in members:
                for item in u.items:traits.update(EMBLEMS.get(item,()))
            for tid in traits:counts[tid]+=max(u.star for u in members if tid in self.unit_traits(u))if tid=='DA_KDA19'else 1
        if INDIE in counts:
            counts[seraphine_form(len(self.three_star_champions(p)))] = counts.pop(INDIE)
        return {tid:n for tid,n in counts.items()if tid in RESEARCH and any(e['minUnits']<=n for e in RESEARCH[tid]['effects'])and(not nonunique or not RESEARCH[tid].get('unique'))}
    def gain_xp(self,p,n):
        if n<=0 or p.level>=10:return
        p.xp+=n
        while p.level<10 and p.xp>=RULES['xp_to_next'][str(p.level)]:
            p.xp-=RULES['xp_to_next'][str(p.level)];p.level+=1;self.emit('level',player=p.index,level=p.level);self.on_level(p)
        if p.level==10:p.xp=0
    def xp_price(self,p):return 3 if 'DA_UpwardMobility'in p.augments else 4
    def shop_disabled(self,p):return self.combat_index<p.augment_state.get('DA_TimeSkip',{}).get('disabled_until',0)
    def buy_xp(self,p):
        price=self.xp_price(p)
        if p.gold<price or p.level>=10:raise IllegalAction('Cannot buy XP')
        p.gold-=price;self.gain_xp(p,6 if 'DA_LevelUp'in p.augments else 4)
    def reroll(self,p):
        if self.shop_disabled(p):raise IllegalAction('Shop is disabled')
        if p.free_rerolls:p.free_rerolls-=1
        elif p.gold>=2:p.gold-=2
        else:raise IllegalAction('Not enough gold to reroll')
        self.pool.refresh(self,p,force=True);p.add_progress('rerolls',1)
        if self.stage==1 or self.stage==2 and self.round<4:p.add_progress('early_rerolls',1)
        if 'DA_PrismaticTicket'in p.augments and self.rng.random()<.45:p.free_rerolls+=1
        self.check_unlocks(p);self.emit('reroll',player=p.index)
    def action_phase(self,p):
        if not p.alive:return 'terminal'
        if p.choices:return 'armory'
        if self.phase=='augment':return 'augment'if p.augment_offers else 'waiting'
        if self.phase=='carousel':return 'carousel'if self.carousel_order and self.carousel_order[0]==p.index else 'waiting'
        return 'waiting'if p.ready else 'planning'
    def apply(self,player,action):
        if not isinstance(action,dict):raise IllegalAction('Action must be a mapping')
        bounds={'index':13,'slot':37,'source':37,'target':37,'item':20,'a':20,'b':20}
        for key,upper in bounds.items():
            if key in action and(type(action[key])is not int or not 0<=action[key]<upper):raise IllegalAction('Invalid action index '+key)
        if type(player)is not int or not 0<=player<8:raise IllegalAction('Invalid player')
        p=self.players[player];phase=self.action_phase(p);kind=action.get('type')
        if phase=='armory':
            if kind!='choose_item':raise IllegalAction('Choose the pending armory item first')
            self.choose_item(p,action['index']);return
        if phase=='augment':
            if kind=='choose_augment':self.select_augment(p,action['index'])
            elif kind=='reroll_augment':self.reroll_augment(p,action['index'])
            else:raise IllegalAction('Choose or reroll an augment')
            if p.hp<=0:self.eliminate({x.index:x.hp for x in self.players})
            if all(not x.augment_offers for x in self.living_players):self.phase='planning'
            return
        if phase=='carousel':
            if kind!='choose_carousel':raise IllegalAction('Choose a carousel unit')
            self.pick_carousel(p,action['index']);return
        if phase!='planning':raise IllegalAction('Player has no decision in this phase')
        if kind=='buy':
            if self.shop_disabled(p):raise IllegalAction('Shop is disabled')
            self.buy(p,action['index'])
        elif kind=='sell':self.sell(p,action['slot'])
        elif kind=='move':self.move_piece(p,action['source'],action['target'])
        elif kind=='equip':self.equip(p,action['item'],action['slot'])
        elif kind=='consumable':self.use_consumable(p,action['consumable'],action['slot'])
        elif kind=='combine':self.combine_items(p,action['a'],action['b'])
        elif kind=='reroll':self.reroll(p)
        elif kind=='buy_xp':self.buy_xp(p)
        elif kind=='lock':p.locked=not p.locked
        elif kind=='bias':
            u=p.slots[action['slot']]
            if not u or 'DA_Heartsteel19'not in self.unit_traits(u):raise IllegalAction('Bias must be a Heartsteel champion')
            v=self.trait_variables(p,'DA_Heartsteel19');count=int(v.get('NumBiases',0))if v else 0;index=action.get('index',0)
            if index>=count:raise IllegalAction('This Heartsteel breakpoint has no such Bias slot')
            biases=list(p.progress.get('bias_uids',[p.progress.get('bias_uid')]))
            while len(biases)<2:biases.append(None)
            biases[index]=u.uid;p.progress['bias_uids']=biases;p.progress['bias_uid']=biases[0]
        elif kind=='instrument':
            index=action['index'];slot=action['slot'];count=self.active_traits(p).get('DA_OceanSong19',0)
            limit=2 if count>=5 else 1 if count>=3 else 0
            if index>=limit or slot>=28 or p.slots[slot]is not None or slot in p.progress.get('dummy_positions',{}).values():raise IllegalAction('Invalid instrument position')
            positions=p.progress.setdefault('instrument_hexes',[9,11]);positions[index]=slot
        elif kind=='place_dummy':
            cid=action.get('augment');slot=action['slot']
            if cid not in p.augments or AUGMENTS[cid].get('rule',{}).get('kind')!='dummy' or slot>=28 or p.slots[slot]is not None:raise IllegalAction('Invalid dummy position')
            others={v for k,v in p.progress.get('dummy_positions',{}).items()if k!=cid}
            if slot in others:raise IllegalAction('Dummy hex is occupied')
            p.progress.setdefault('dummy_positions',{})[cid]=slot
        elif kind=='record_side':
            if action.get('side')not in('A','B'):raise IllegalAction('Unknown record side')
            p.progress['true_damage_side']=action['side']
        elif kind=='end':
            if not self.can_end(p):raise IllegalAction('Over team cap and no bench space')
            self.prepare_board(p)
            if p.choices:return
            p.ready=True
            if all(x.ready for x in self.living_players):self.resolve_round()
            return
        else:raise IllegalAction('Unknown game action '+str(kind))
        self.special_action(p,action);self.settle(p);self.check_unlocks(p)
    def start_round(self,initial=False,new_stage=False):
        for p in self.living_players:
            p.ready=False;p.bought_last_round=p.bought_this_round;p.bought_this_round=False
            if not initial and not(self.stage>=2 and self.round==4):self.gain_xp(p,2)
            if self.stage==1:base=2 if self.round in(2,3)else 3
            else:base=4 if(self.stage,self.round)==(2,1)else 5
            # Carousel is a decision-only interlude, not an extra economy payout.
            if not(self.stage>=2 and self.round==4):
                cap=10 if 'DA_HedgeFund'in p.augments else 7 if 'DA_InvestmentStrategy'in p.augments else 5
                interest=0 if any(k in p.augments for k in('DA_GoingLong','DA_Hustler'))else min(cap,p.gold//10)
                p.gold+=base+interest+self.streak_gold(p.streak)
                if self.stage > 1 and self.round != 7:
                    if 'DA_Hustler' in p.augments:p.gold += 3
                    if 'DA_LateGameScaling' in p.augments:self.gain_xp(p, 2)
                if any(CHAMPIONS[u.champion]['source_id']=='DA_Xayah19'for _,u in p.board):p.add_progress('xayah_interest',interest)
                p.add_progress('interest_earned',interest)
                for capital in('DA_CapitalGainsI','DA_CapitalGainsII'):
                    if capital in p.augments and not p.augment_state[capital].get('paid'):
                        state=p.augment_state[capital];state['stored_interest']=state.get('stored_interest',0)+interest
                for cid in('DA_InvestmentStrategy','DA_InvestmentStrategyI'):
                    if cid in p.augments:
                        mapping=p.augment_state[cid].setdefault('interest_by_unit',{})
                        for u in p.units:mapping[u.uid]=mapping.get(u.uid,0)+interest
                if not initial:self.round_augments(p,new_stage)
                if p.progress.pop('seraphine_gift_pending', False):
                    grant_follower(self, p)
                if not self.shop_disabled(p):self.pool.refresh(self,p)
            self.check_unlocks(p)
        if self.stage>=2 and self.round==4:self.setup_carousel();return
        if [self.stage,self.round]in RULES['augment_rounds']:
            self.phase='augment';pick=RULES['augment_rounds'].index([self.stage,self.round])
            for p in self.living_players:
                tier=int(self.augment_pattern[pick])
                for modifier,delta in [('DA_AugmentedPower',1),('DA_AdvancedLoan',-1),('DA_AdvancedLoanPlus',-1)]:
                    if modifier in p.augments and not p.augment_state[modifier].get('next_applied'):
                        tier+=delta;p.augment_state[modifier]['next_applied']=True
                tier=max(1,min(3,tier))
                p.augment_offers=[]
                for _ in range(3):p.augment_offers.append(self.offer_augment(p,max(1,tier),p.augment_offers))
        else:self.phase='planning'
        self.emit('round_start',phase=self.phase)
    @staticmethod
    def streak_gold(streak):
        n=abs(streak);return 3 if n>=6 else 2 if n==5 else 1 if n>=2 else 0
    def forced_bench(self, p):
        """Use the same feasible removal plan for the action mask and settlement."""
        excess = self.used_team_size(p) - self.team_cap(p)
        if excess <= 0:
            return []
        candidates = [(i, u) for i, u in p.board
                      if not ('DA_NoScoutNoPivot' in p.augments and u.rounds_fought)]
        # Remove larger pieces first so one free bench slot can resolve two excess slots.
        candidates.sort(key=lambda pair: (-self.piece_size(p, pair[1]), pair[1].cost * pair[1].star, pair[0]))
        plan = []
        free = (i for i in range(28, 37) if p.slots[i] is None)
        for (slot, unit), target in zip(candidates, free):
            plan.append((slot, target))
            excess -= self.piece_size(p, unit)
            if excess <= 0:
                return plan
        return None

    def can_end(self,p):
        return self.forced_bench(p) is not None

    def prepare_board(self,p):
        plan = self.forced_bench(p)
        if plan is None:
            raise IllegalAction('Over team cap and no legal bench move')
        if plan:
            for slot, target in plan:
                p.slots[target], p.slots[slot] = p.slots[slot], None
                self.return_restricted_items(p, p.slots[target], benched=True)
            return
        # Match the client's automatic fielding when fewer than the cap are deployed.
        for slot,u in list(p.bench):
            if self.used_team_size(p)+self.piece_size(p,u)>self.team_cap(p):continue
            target=self.free_board_slot(p)
            if target is None:break
            p.slots[target],p.slots[slot]=u,None
        self.settle_board_traits(p)
    def setup_carousel(self):
        self.phase='carousel';self.carousel=[]
        order=self.living_players[:];self.rng.shuffle(order)
        order.sort(key=lambda p:(2 if 'DA_HardBargain'in p.augments else 0 if 'DA_YoungAndWildAndFree'in p.augments else 1,p.hp))
        self.carousel_order=[p.index for p in order]
        layout=self.carousel_layout()
        for cost,item in zip(layout['costs'],layout['items']):
            cid=self.pool.draw_carousel(self,cost)
            self.carousel.append({'champion':cid,'item':item}if cid else None)
        self.emit('carousel_generated',size=layout['size'],rarities=list(layout['costs']),source=layout['source'],champion_arrangement=layout['champion_arrangement'],identity_policy='uniform_non_unlockable_in_stock')
        self._advance_carousel()

    def pick_carousel(self, p, index):
        if not self.carousel_order or p.index != self.carousel_order[0]:
            raise IllegalAction('Not this player’s carousel turn')
        if 'DA_HardBargain' in p.augments:
            raise IllegalAction('Hard Bargain chooses a leftover automatically')
        if not 0 <= index < len(self.carousel) or not self.carousel[index]:
            raise IllegalAction('Carousel choice already taken')
        self._grant_carousel(p, index)
        self._advance_carousel()

    def _grant_carousel(self, p, index):
        choice = self.carousel[index]
        self.carousel[index] = None
        self.carousel_order.pop(0)
        self.acquire(p, choice['champion'], reserved=1, grant=True)
        self.add_item(p, choice['item'])
        self.emit('carousel_pick', player=p.index, **choice)

    def _advance_carousel(self):
        # A depleted rarity can leave fewer legal picks than living players.
        # Never invent a champion or expose a decision with no valid action.
        available = [i for i, choice in enumerate(self.carousel) if choice]
        unserved = []
        while self.carousel_order:
            p = self.players[self.carousel_order[0]]
            automatic = 'DA_HardBargain' in p.augments
            if automatic:
                p.hp = min(p.max_hp, p.hp + 6)
                p.gold += 8
            if not available:
                unserved.append(self.carousel_order.pop(0))
            elif automatic:
                index = self.rng.choice(available)
                available.remove(index)
                self._grant_carousel(p, index)
            else:
                return
        if unserved:
            self.emit('carousel_empty_pool', unserved=unserved)
        for other in self.carousel:
            if other:
                self.pool.put(other['champion'])
        self.carousel = []
        self.advance_round()

    def pairings(self):
        from env.game.matchmaking import pairings
        return pairings(self)
    def resolve_round(self):
        self.phase='combat';self.last_combats=[];before={p.index:p.hp for p in self.living_players}
        if self.stage==1 or self.round==7:
            for p in self.living_players:
                replay=self.pve_fight(p);self.last_combats.append({'round':self.round_name,'players':[p.index,None],'ghost':False,'pve':True,'replay':replay})
                won=replay['winner']==0
                self.stage_loot(p,replay)
                if not won:p.hp-=max(1,sum(u['alive']for u in replay['snapshots'][-1]['units']if u['team']==1))
                self.after_fight_augments(p,won,False)
        else:
            frozen=deepcopy(self.players)
            for a,b,ghost in self.pairings():
                pa=self.players[a];pb=frozen[b]if ghost else self.players[b]
                replay=self.fight(pa,pb,ghost);self.last_combats.append({'round':self.round_name,'players':[a,b],'ghost':ghost,'pve':False,'replay':replay})
                self.apply_outcome(pa,replay,0,before,pb)
                if not ghost:self.apply_outcome(pb,replay,1,before,pa)
        self.combat_index+=1
        self.eliminate(before)
        if len(self.living_players)<=1:
            if self.living_players:self.living_players[0].placement=1
            self.finished=True;self.phase='terminal';self.emit('match_end',placements={p.index:p.placement for p in self.players});return
        self.advance_round()
    def apply_outcome(self,p,replay,side,before,opponent):
        won=replay['team_outcomes'][side]=='win';p.rounds_fought+=1
        increment=2 if 'DA_QuickStreaks'in p.augments else 1
        p.streak=(max(0,p.streak)+increment)if won else(min(0,p.streak)-increment)
        if p.level>=8:
            p.progress['level8_wins']=p.progress.get('level8_wins',0)+1 if won else 0
            p.progress['level8_losses']=p.progress.get('level8_losses',0)+1 if not won else 0
        damage=0
        if won:p.gold+=1
        else:
            survivors=sum(u['alive']and u['team']==1-side and u['id'].startswith(str(1-side)+':')for u in replay['snapshots'][-1]['units'])
            damage=RULES['player_damage'][str(min(8,self.stage))]+survivors
            if 'DA_CursedCrown'in p.augments:damage*=2
            p.hp-=damage
        if won:
            dealt=RULES['player_damage'][str(min(8,self.stage))]+sum(u['alive']and u['team']==side and u['id'].startswith(str(side)+':')for u in replay['snapshots'][-1]['units'])
            p.add_progress('player_damage',dealt)
            if any(CHAMPIONS[u.champion]['source_id']=='DA_Xayah19'for _,u in p.board):p.add_progress('xayah_player_damage',dealt)
        consumed = self.beast_outcome(p, won)
        self.trait_progression(p,replay,side,won)
        self.progress_rewards(p)
        self.after_fight_augments(p,won,True,opponent,starting_hp=before)
        if consumed:
            # The second loss is terminal even if a trait restores player health.
            penalty = max(100, p.hp)
            damage += penalty
            p.hp -= penalty
        p.last_opponents.append(opponent.index);p.history.append({'round':self.round_name,'opponent':opponent.index,'win':won,'damage_taken':damage,'hp':p.hp})
        self.check_unlocks(p,True);self.emit('combat_outcome',player=p.index,win=won,damage=damage,hp=p.hp)
    def eliminate(self,before):
        dead=[p for p in self.players if p.placement==0 and p.hp<=0];remaining=sum(p.placement==0 for p in self.players)
        self.rng.shuffle(dead);dead.sort(key=lambda p:(p.hp,before.get(p.index,0)))
        for p in dead:
            p.placement=remaining;remaining-=1
            from dataclasses import asdict
            p.final_board=[{'slot':slot,**asdict(unit)}for slot,unit in p.board]
            for u in p.units+p.overflow_units:self.pool.put(u.champion,u.pool_copies)
            for cid in p.shop:
                if cid:self.pool.put(cid)
            for choice in p.choices:
                for champion,n in choice.get('reserved',{}).items():self.pool.put(champion,n)
            p.slots=[None]*37;p.shop=[None]*5;p.overflow_units=[];p.choices=[]
            self.emit('elimination',player=p.index,placement=p.placement)
        for survivor in self.living_players:
            if 'DA_SpeedyDoubleKill'in survivor.augments:
                state=survivor.augment_state['DA_SpeedyDoubleKill'];state['eliminated']=state.get('eliminated',0)+len(dead)
                if state['eliminated']>=2 and not state.get('paid'):survivor.gold+=40;state['paid']=True
    def advance_round(self):
        self.round_index+=1;new_stage=False
        if self.stage==1 and self.round==4 or self.stage>1 and self.round==7:self.stage+=1;self.round=1;new_stage=True
        else:self.round+=1
        self.start_round(new_stage=new_stage)
    def snapshot(self,viewer=0,omniscient=False):
        return {'seed':self.seed,'stage':self.stage,'round':self.round,'phase':self.phase,'round_index':self.round_index,'finished':self.finished,'players':[p.snapshot(omniscient or p.index==viewer)for p in self.players],'carousel':deepcopy(self.carousel),'carousel_order':list(self.carousel_order),'collab_roster':list(self.collab_roster),'pool':deepcopy(self.pool.available)if omniscient else None,'augment_pattern':list(self.augment_pattern)if omniscient else None}
    def clone(self):return deepcopy(self)
