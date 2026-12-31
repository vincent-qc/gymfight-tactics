"""Bespoke economy chains. Undocumented loot weights use explicit, logged approximations."""
from collections import Counter
from env.combat.items import unique_conflict
from env.game.state import CHAMPIONS, ITEMS, COMPONENTS, COMPLETED, ARTIFACTS, EMBLEMS, SOURCE_TO_ID, REROLL_POOLS

from env.game.research_rules import ResearchRules
from env.game.loot import TABLES

class SpecialAugments(ResearchRules):
    def roll_items(self, items, *, equipped=False):
        # Approximate Pandora's draw weights within each item family.
        rolled = []
        for cid in items:
            pool = REROLL_POOLS.get(cid)
            if pool and equipped and len(items) > 1:
                pool = [i for i in pool if 'ThiefsGloves' not in i and not unique_conflict(i, rolled)]
            rolled.append(self.rng.choice(pool) if pool else cid)
        return rolled

    def approximate_reward(self,p,cid,gold=0,components=0,completed=0):
        p.gold+=gold
        for _ in range(components):self.add_item(p,self.rng.choice(COMPONENTS))
        for _ in range(completed):self.add_item(p,self.rng.choice(COMPLETED))
        self.emit('approximate_reward',player=p.index,augment=cid,gold=gold,components=components,completed=completed)
    def random_package(self,p,budget,trait=None,guaranteed=None):
        if guaranteed:
            unit=self.grant_random_champion(p,guaranteed)
            if unit:budget-=guaranteed
        for _ in range(50):
            choices=[cid for cid,row in CHAMPIONS.items()if row['cost']<=budget and(cid not in self.unlocks or cid in p.unlocked)and(not trait or trait in row['traits'])]
            if not choices:break
            cid=self.rng.choice(choices);self.acquire(p,cid,grant=True);budget-=CHAMPIONS[cid]['cost']
    def replace_with_random_augment(self,p,cid,tier,penalty=0):
        from env.game.augments import AUGMENTS, SUPPORTED
        wrappers=('BlindBox','Destiny','PandorasBox')
        excluded=[key for key in SUPPORTED if any(token in key for token in wrappers)]
        child=self.offer_augment(p,tier,excluded);p.gold=max(0,p.gold-penalty)
        p.augments.remove(cid);p.augment_state.pop(cid,None);p.augment_offers=[child];self.select_augment(p,0)
        self.emit('augment_replacement',player=p.index,old=cid,new=child);return True
    def transform_board(self,p):
        for slot,u in list(p.board):
            choices=[cid for cid,row in CHAMPIONS.items()if row['cost']==min(5,u.cost+1)and(cid not in self.unlocks or cid in p.unlocked)]
            if not choices:continue
            self.pool.put(u.champion,u.pool_copies);cid=self.rng.choice(choices);physical=min(u.copies,self.pool.available[cid]);self.pool.take(cid,physical)
            u.champion=cid;u.pool_copies=physical;u.state={};u.kills=0
            self.return_restricted_items(p, u)
        self.settle(p)
    def stat_boosters(self,p,count):self.sourced_stat_boosters(p,count)
    def dice_reward(self,p,cid,dice=3):
        if cid in('DA_SlightlyMagicRoll','DA_MagicRoll'):return self.sourced_dice_reward(p,cid,dice)
        rolls=[self.rng.randint(1,6)for _ in range(dice)];total=sum(rolls)
        # The action and dice are modeled; exact reward-weight tables are a named gap.
        self.approximate_reward(p,cid,gold=total,components=int(total>=9),completed=int(total>=15));return rolls
    def blueprint(self,p,cid):
        from env.combat.traits import CATALOG
        frontline = cid == 'DA_FrontlineFoundation'
        any_trait = cid == 'DA_StarOfTheShow'
        cost, star = (1, 2) if frontline or any_trait else (3, 1)
        # Draw a champion first so having two matching emblems does not double its odds.
        choices = {}
        for champion, row in CHAMPIONS.items():
            if row['cost'] != cost or ('Tank' in row['role_source']) != frontline or champion in self.unlocks:
                continue
            traits = {t for t in row['traits'] if any_trait or CATALOG[t]['category'] == 'class'}
            matches = [i for i in EMBLEMS if not traits.isdisjoint(self.emblem_traits[i])]
            if matches:
                choices[champion] = matches
        champion = self.rng.choice(list(choices))
        self.acquire(p, champion, star, grant=True)
        self.add_item(p, self.rng.choice(choices[champion]))
        if any_trait:
            p.augment_state[cid]['champion'] = champion
    def special_select(self,p,cid):
        from env.game.augments import AUGMENTS
        s=p.augment_state[cid]
        if self.researched_select(p,cid):return False
        if 'BlindBox'in cid:
            cost=14 if cid.endswith('PlusPlus')else 12 if cid=='DA_BlindBoxIIPlus'else 8 if cid!='DA_BlindBox'else 5
            return self.replace_with_random_augment(p,cid,3 if 'BoxII'in cid else 2,cost)
        if 'Destiny'in cid:
            tier=1 if 'Silver'in cid else 2 if 'GoldDestiny'in cid else 3
            if cid=='DA_PrismaticDestiny':p.gold+=4;self.emit('approximate_unknown_gold',player=p.index,augment=cid,gold=4)
            return self.replace_with_random_augment(p,cid,tier)
        if cid=='DA_SliceOfLife':
            cost=min(5,max(1,self.stage));self.grant_random_champion(p,cost);s['finished']=cost==5
        elif cid in('DA_Recombobulator','DA_PandorasBox'):
            self.transform_board(p)
            if cid=='DA_PandorasBox':
                p.items = self.roll_items(p.items)
                for u in p.units:
                    u.state.pop('cappa_hats', None)
                    u.items = self.roll_items(u.items, equipped=True)
                self.add_item(p,self.rng.choice(COMPLETED));return self.replace_with_random_augment(p,cid,2)
        elif cid in('DA_ReunionShowI','DA_ReunionShowII'):
            traits=[tid for tid in self.trait_catalog if any(row['cost']==1 and tid in row['traits']for row in CHAMPIONS.values())]
            self.random_package(p,16 if cid.endswith('II')else 10,self.rng.choice(traits))
        elif cid=='DA_LoadedDice':
            p.progress['lucky_dice']=1;p.gold+=self.rng.choices(range(1,7),[1,1,2,2,3,3])[0]+int(self.rng.random()<.65)
        elif cid in('DA_MagicRoll','DA_SlightlyMagicRoll','DA_ExpectedUnexpectedness'):self.dice_reward(p,cid,1 if cid=='DA_SlightlyMagicRoll'else 3)
        elif cid in('DA_AllThatShimmers','DA_AllThatShimmers+'):
            pool=[i for i in ARTIFACTS if 'gold'in ITEMS[i].get('description','').lower()]
            p.choices.append({'kind':'item','source':'gold_artifact','options':self.rng.sample(pool,min(4,len(pool)))})
            p.consumables['remover']=p.consumables.get('remover',0)+1
            if cid.endswith('+'):p.gold+=4
        elif cid in('DA_BacklineBlueprint','DA_FrontlineFoundation','DA_StarOfTheShow'):self.blueprint(p,cid)
        elif cid=='DA_CallToChaos':self.approximate_reward(p,cid,gold=20,components=2,completed=1)
        elif cid=='DA_ExclusiveCustomization':p.consumables['lucky_chest']=p.consumables.get('lucky_chest',0)+1
        elif cid=='DA_Glitterbomb19_RerollExe':
            self.acquire(p,SOURCE_TO_ID['DA_Ziggs19'],2,grant=True);p.free_rerolls+=2+int(p.progress.get('hype',0)//250)
        elif cid=='DA_GoodFOURtune':
            p.gold+=16;choices=[c for c,row in CHAMPIONS.items()if row['cost']==4 and c not in self.unlocks]
            choices=[c for c in choices if self.pool.available[c]>=3];options=self.rng.sample(choices,min(5,len(choices)))
            for champion in options:self.pool.take(champion,3)
            p.choices.append({'kind':'shop','source':'Good FOURtune','cost':12,'options':options,'reserved':{c:3 for c in options}})
        elif cid=='DA_Replication':
            self.offer_anvil(p,'component',3);p.choices[-1]['owner']=cid
        elif cid=='DA_GoldenEgg':s['remaining']=11
        elif cid in('DA_NestingAnvils','DA_NestingAnvilsPlus'):
            if p.choices:p.choices[-1]['owner']=cid
        elif cid=='DA_LuxurySubscription':
            # Initial package is decoded by generic_grants; future stages repeat it below.
            pass
        elif cid=='DA_19_PyramidScheme':p.progress['pyramid_level']=1
        return False

    def special_buy(self,p,u):
        if 'DA_19_AimHigh'in p.augments and u.cost==5 and u.champion in self.unlocks:
            s=p.augment_state['DA_19_AimHigh'];seen=s.setdefault('seen',[])
            if len(seen)<2 and u.champion not in seen:
                from types import SimpleNamespace
                from env.combat.augments import recommended
                seen.append(u.champion)
                p.gold += 7
                self.add_item(p, self.rng.choice(recommended(SimpleNamespace(definition=CHAMPIONS[u.champion]))))
    def special_merge(self,p,u):
        if u.star==2 and 'DA_KDA19_StarPower'in p.augments and 'DA_KDA19'in self.unit_traits(u):
            choices=[cid for cid,row in CHAMPIONS.items()if 'DA_KDA19'in row['traits']and cid not in self.unlocks]
            self.acquire(p,self.rng.choice(choices),grant=True)
        if u.star==3 and 'DA_18_WeightTheWorth'in p.augments:
            copies=p.augment_state['DA_18_WeightTheWorth'].setdefault('copies',{});copies[u.champion]=copies.get(u.champion,0)+1
    def special_action(self,p,action):self.sourced_cheat_action(p,action)
    def special_round(self,p,cid,new_stage):
        s=p.augment_state[cid];age=self.combat_index-s['selected_combat_round']
        if cid=='DA_TrueDamage19_PainIntoPassion':p.gold+=s.pop('pending_gold',0)
        if cid in('DA_StatsOnStats','DA_StatsOnStatsII')and age>0 and age%5==0:self.stat_boosters(p,3 if cid.endswith('II')else 2)
        elif cid=='DA_ChampionAirdrop':
            s.setdefault('next',s['selected_combat_round']+5);s.setdefault('quantity',3);s.setdefault('delay',5)
            if self.combat_index>=s['next']:
                for _ in range(s['quantity']):self.grant_random_champion(p,2)
                s['quantity']+=1;s['delay']+=1;s['next']=self.combat_index+s['delay']
        elif cid=='DA_Expedition':
            unit=p.slots[36]
            if unit:
                p.slots[36]=None;self.pool.put(unit.champion,unit.pool_copies);s['consumed']=s.get('consumed',0)+unit.cost*unit.copies
                for item in unit.items:self.add_item(p,item)
                self.settle(p)
                if s['consumed']>=33 and not s.get('paid'):s['paid']=True;self.academy_reward(p,'expedition','After losing 33 gold of champions')
        elif cid=='DA_Pilfer'and p.progress.get('first_kill')in CHAMPIONS:
            champion=p.progress['first_kill'];self.acquire(p,champion,grant=True);s['value']=s.get('value',0)+CHAMPIONS[champion]['cost']
            if s['value']>=21 and not s.get('paid'):s['paid']=True;self.add_item(p,'DA_ThiefsGloves')
        elif cid=='DA_SliceOfLife'and not s.get('finished')and self.round in(1,5):
            cost=min(5,max(1,self.stage));self.grant_random_champion(p,cost);s['finished']=cost==5
        elif cid=='DA_StarOfTheShow'and(self.stage,self.round)==(3,1)and not s.get('paid'):
            s['paid']=True
            for _ in range(6):self.acquire(p,s['champion'],grant=True)
        elif cid=='DA_18_WeightTheWorth':
            for champion,n in list(s.get('copies',{}).items()):
                for _ in range(n):self.acquire(p,champion,grant=True)
        elif cid=='DA_Replication'and s.get('component')and age<=2:self.add_item(p,s['component'])
        elif cid=='DA_19_PyramidScheme':
            count=sum(other.progress.get('pyramid_level',0)>0 for other in self.players);p.gold+=10 if count==8 else count
        if new_stage:
            if cid in('DA_MoneyHungryPlus','DA_MoneyHungry_NotBroken'):p.gold+=7
            elif cid=='DA_Glitterbomb19_RerollExe':p.free_rerolls+=2+int(p.progress.get('hype',0)//250)
            elif cid=='DA_ExpectedUnexpectedness'and s.get('stages',0)<2:s['stages']=s.get('stages',0)+1;self.dice_reward(p,cid)
            elif cid=='DA_BoosterBox'and s.get('stages',0)<2:s['stages']=s.get('stages',0)+1;self.weighted_reward(p,TABLES['booster_box'][str(min(4,self.stage))],'BoosterBox:'+str(self.stage))
            elif cid=='DA_LuxurySubscription'and s.get('stages',0)<2:
                s['stages']=s.get('stages',0)+1;self.grant_random_champion(p,5);self.grant_random_champion(p,1,2);p.gold+=5
            elif cid.startswith('DA_CheatCode'):self.set_cheat_code(p,cid)
    def spread_pyramid(self,p,opponent):
        # A frozen ghost shares the real player's index but has no economy of its own.
        if self.players[opponent.index] is not opponent or opponent.progress.get('pyramid_level'):
            return
        # Pinned GoldToSteal is 1 even for level 7's unresolved display placeholder.
        amount=min(opponent.gold,1)
        opponent.gold-=amount
        p.gold+=amount
        opponent.progress['pyramid_level']=min(8,p.progress['pyramid_level']+1)

    def special_after_fight(self,p,won,pvp,opponent):
        if pvp and opponent and p.progress.get('pyramid_level')==1:
            self.spread_pyramid(p,opponent)
        for cid in p.augments:
            s=p.augment_state[cid];age=p.rounds_fought-s['selected_fights']
            if cid=='DA_GoldenEgg':
                s['remaining']-=1+int(pvp and won)
                if s['remaining']<=0 and not s.get('paid'):s['paid']=True;self.weighted_reward(p,TABLES['golden_egg'],'DA_GoldenEgg')
            # Dance Party specifies any combat win. Both combat paths record survivors.
            if cid == 'DA_Choreographer19_DanceParty' and won:
                chance = min(1, .05 + .15 * len(self.trait_units(p, 'DA_Choreographer19')))
                p.gold += sum(self.rng.random() < chance for _ in range(p.progress.get('last_survivors', 0)))
            if not pvp:continue
            if cid=='DA_TrueDamage19_PainIntoPassion' and not won and p.progress.get('true_damage_side')=='B':
                s['pending_gold']=3
            if cid=='DA_Swiftstriker19_DeathByAThousandCuts':
                attacks=p.progress.get('swift_attacks',0)-s.get('progress_start',{}).get('swift_attacks',0)
                # 19.2 specifies two cashouts with 7 gold and a completed anvil each.
                for threshold, flag in ((250, 'first_paid'), (1000, 'second_paid')):
                    if attacks >= threshold and not s.get(flag):
                        self.offer_anvil(p)
                        p.gold += 7
                        s[flag] = True
            if cid=='DA_Cloning'and p.board:
                candidates=[u for _,u in p.board]
                if self.rng.random()<.2:
                    highest=max(u.cost for u in candidates)
                    candidates=[u for u in candidates if u.cost==highest]
                unit=self.rng.choice(candidates)
                if len({u.champion for _,u in p.board})<3 and self.rng.random()<.5:p.gold+=unit.cost
                else:self.acquire(p,unit.champion,grant=True)
            elif cid=='DA_Warpath'and p.progress.get('player_damage',0)-s.get('progress_start',{}).get('player_damage',0)>=80 and not s.get('paid'):
                s['paid']=True;self.academy_reward(p,'warpath','After dealing 80 player damage')
            elif cid=='DA_Oceansong19_EconAugment':
                # The export specifies eligibility only. Chance and gold are estimates.
                unique={u.champion for slot,u in p.board if slot in p.progress.get('beach_hexes',[])and 'DA_OceanSong19'in self.unit_traits(u)}
                p.gold+=sum(2 for _ in unique if self.rng.random()<.25)
            elif cid=='DA_TraitLadder':
                target=s.get('target',2);count=len(self.active_traits(p,True))
                if count>=target and target<=14:
                    self.academy_reward(p,'trait-ladder',str(target)+' traits')
                    s['target']=13 if target==9 else min(15,target+1)
            if 'PrismaticTour'in cid:
                trait=s['trait'];complete=self.quest_complete(p,cid,won)
                if complete and not s.get('complete'):
                    s['complete']=True;p.progress.setdefault('prismatic_completed',[]).append(trait);self.emit('prismatic_quest_complete',player=p.index,trait=trait)
