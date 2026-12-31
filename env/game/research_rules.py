from env.lib.paths import ASSETS
"""Sourced reward/quest adapters. Conflicts and unsourced choices stay in research_review.data.json."""
from pathlib import Path
from collections import Counter
import json
from env.game.state import CHAMPIONS, SOURCE_TO_ID
from env.game.loot import TABLES, BASIC_COMPONENTS
FACTS=json.loads((ASSETS / 'game/rule_facts.data.json').read_text())

# 19.2, https://tftflow.com/tables/set19/cheat-code (live Stage Payouts).
_LATE_CODES = {
    5: ('buy_xp buy_xp reroll reroll buy sell buy sell', 'reroll reroll buy buy buy_xp buy_xp sell sell'),
    6: ('reroll sell sell sell buy buy buy buy_xp', 'buy sell buy sell buy_xp buy_xp buy_xp reroll'),
}
_CHEAT_GOLD = {'Cheat Code':(0,4,5,12,10), 'Cheat Code II':(3,5,6,10,12), 'Cheat Code III':(8,9,4,12,14)}

class ResearchRules:
    def sourced_stat_boosters(self,p,count):
        cid='DA_StatsOnStatsII'if 'DA_StatsOnStatsII'in p.augments else 'DA_StatsOnStats';s=p.augment_state[cid]
        keys=list(FACTS['stat_boosters'])
        if 'booster_pool'not in s:s['booster_pool']={key:2 for key in keys}
        else:
            for u in p.units:
                if not u.items:continue
                role=CHAMPIONS[u.champion]['role_source']
                add=['stat_hp','stat_armor']if 'Tank'in role else ['stat_regen']if 'Caster'in role else ['stat_as']
                if 'Tank'not in role:
                    if 'Magic'in role or 'Hybrid'in role:add.append('stat_ap')
                    if 'Attack'in role or 'Hybrid'in role:add.append('stat_ad')
                for key in add:s['booster_pool'][key]=s['booster_pool'].get(key,0)+1
        for _ in range(count):
            pool=s['booster_pool'];available=[key for key in keys if pool.get(key,0)>0]
            if not available:
                # Pool refill without eligible holders is not documented; explicit fallback.
                pool.update(dict.fromkeys(keys,2));available=keys;self.emit('approximate_booster_refill',player=p.index)
            key=self.rng.choices(available,[pool[key]for key in available])[0];pool[key]-=1;p.consumables[key]=p.consumables.get(key,0)+1
    def set_cheat_code(self,p,cid):
        s=p.augment_state[cid];stage=max(2,min(6,self.stage))
        if stage>=5:
            choices=[seq.split() for seq in _LATE_CODES[stage]]
            code=next(x for x in choices if x!=s['code']) if self.stage>6 and s.get('code') in choices else self.rng.choice(choices)
        else:code=list(self.rng.choice(FACTS['cheat_codes'][str(stage)]))
        s.update(code=code,position=0,paid=False,code_stage=stage,code_history=[])
    def sourced_cheat_action(self,p,action):
        kind=action['type']
        if kind not in('buy','buy_xp','reroll','sell'):return
        for cid in p.augments:
            if not cid.startswith('DA_CheatCode'):continue
            s=p.augment_state[cid]
            if s.get('paid'):continue
            code=s['code'];history=(s.get('code_history',[])+[kind])[-len(code):];s['code_history']=history
            position=max((i for i in range(len(code)+1)if i==0 or history[-i:]==code[:i]),default=0);s['position']=position
            if position==len(code):
                s['paid']=True;tier='Cheat Code III'if 'Prismatic'in cid else 'Cheat Code II'if 'Gold'in cid else 'Cheat Code'
                label=TABLES['academy']['cheat-code'][tier][s['code_stage']-2]
                p.gold+=_CHEAT_GOLD[tier][s['code_stage']-2]
                for token in label.split(': ',1)[1].split(', '):
                    if not token.endswith(' gold'):self.reward_token(p,token)
                self.emit('sourced_cheat_reward',player=p.index,augment=cid,stage=s['code_stage'])
    def prismatic_initial(self,p,cid):
        s=p.augment_state[cid];name=cid.removeprefix('DA_19_').removesuffix('PrismaticTourPlus')if cid.endswith('Plus')else cid.removeprefix('DA_19_').removesuffix('PrismaticTour')
        key=name+('Plus'if cid.endswith('Plus')else '')
        trait={'Heartsteel':'DA_Heartsteel19','IonicSpark':'DA_IonicSpark19','KDA':'DA_KDA19','Pentakill':'DA_Pentakill19','TrueDamage':'DA_TrueDamage19'}[name]
        s.update(trait=trait,quest_progress=0)
        for source in FACTS['prismatic_initial_champions'][key]:self.acquire(p,SOURCE_TO_ID[source],grant=True)
        bundles={
         'Heartsteel':['7 gold','Lucky Item Chest'],
         'HeartsteelPlus':['2 gold','Needlessly Large Rod','Recurve Bow','Chain Vest'],
         'IonicSpark':['7 gold','Lucky Item Chest'],
         'IonicSparkPlus':['10 gold','Needlessly Large Rod','Negatron Cloak'],
         'KDA':['10 gold','2x Tiny Champion Duplicator','Lesser Champion Duplicator'],
         'KDAPlus':['Lesser Champion Duplicator','8 free rerolls'],
         'Pentakill':['7 gold','Lucky Item Chest'],
         'PentakillPlus':['6 gold','B.F. Sword','Chain Vest'],
         'TrueDamage':['2 gold','B.F. Sword','Chain Vest','Sparring Gloves']}
        for token in bundles[key]:self.reward_token(p,token)
        if name=='IonicSpark':s['fansign_hex']=self.rng.randrange(28);s['signatures']=[]
        if name=='TrueDamage':
            # Source only illustrates a sequence; the actual pattern pool is not published.
            s['pattern']=[False,True,False,True,True,False,True];s['record']=[]
            self.emit('approximate_true_damage_pattern',player=p.index,pattern=s['pattern'])
    def researched_select(self,p,cid):
        if cid in('DA_BoosterPack','DA_BoosterPackPlus','DA_BoosterPackPlusPlus'):
            self.weighted_reward(p,TABLES['booster_packs'][str(2 if cid.endswith('PlusPlus')else 1 if cid.endswith('Plus')else 0)],cid)
        elif cid=='DA_BoosterBox':self.weighted_reward(p,TABLES['booster_box']['2'],'BoosterBox:2')
        elif cid in('DA_StatsOnStats','DA_StatsOnStatsII'):self.sourced_stat_boosters(p,3 if cid.endswith('II')else 2)
        elif cid.startswith('DA_CheatCode'):self.set_cheat_code(p,cid)
        elif 'PrismaticTour'in cid:self.prismatic_initial(p,cid)
        elif cid in('DA_BonusGift','DA_BonusGiftPlus'):
            for _ in range(2 if cid.endswith('Plus')else 1):self.open_orb(p,'silver',bonus=False)
        elif cid in('DA_BundleOShroomsSilver','DA_BundleOShroomsGold'):
            huge_count=0;silver=cid.endswith('Silver')
            for i in range(6 if silver else 11):
                huge=huge_count<2 and self.rng.random()<.05;huge_count+=int(huge);mult=2 if huge else 1
                color=self.rng.randrange(2 if silver and i<2 else 3)
                if color==0:p.free_rerolls+=mult
                elif color==1:self.gain_xp(p,2*mult)
                else:p.max_hp+=3*mult;p.hp+=3*mult
        else:return False
        return True
    def quest_combat(self,p,replay,side):
        """Only eligible units in eligible PvP fights advance source-defined quests."""
        active=self.active_traits(p);actors={f'{side}:{i}':u for i,(_,u)in enumerate(p.board)}
        for cid in p.augments:
            if 'PrismaticTour'not in cid:continue
            s=p.augment_state[cid];trait=s['trait'];n=active.get(trait,0)
            if 'Heartsteel'in cid and n>=7:
                progress=s.setdefault('metrics',{});members={uid for uid,u in actors.items()if trait in self.unit_traits(u)}
                for e in replay.get('events',[]):
                    source=e.get('source');target=e.get('target')
                    if e['kind']=='damage':
                        if source in members:
                            key=e.get('damage_type','')+'_damage';progress[key]=progress.get(key,0)+e.get('amount',0)+e.get('shield_damage',0)
                        if target in members:
                            calc=e.get('calculation',{});delta=max(0,calc.get('pre_mitigation',calc.get('raw',0))-calc.get('before_champion_rule',0));progress['mitigated']=progress.get('mitigated',0)+delta
                    elif e['kind']=='heal'and source in members:progress['healed']=progress.get('healed',0)+e.get('amount',0)
            elif 'Pentakill'in cid and n>=7:
                kills=Counter(e['source']for e in replay.get('events',[])if e['kind']=='death'and e.get('source')in actors and trait in self.unit_traits(actors[e['source']])and e.get('target','').startswith(str(1-side)+':'))
                # Finding the Lightbringer precedes the subsequent55-kill counter.
                if s.get('lightbringer'):
                    uid=next((uid for uid,u in actors.items()if u.uid==s['lightbringer']),None);s['lightbringer_kills']=s.get('lightbringer_kills',0)+kills.get(uid,0)
                else:
                    chosen=next((uid for uid,num in kills.items()if num>=5),None)
                    if chosen:s['lightbringer']=actors[chosen].uid;s['lightbringer_kills']=0
            elif 'IonicSpark'in cid and n>=7:
                unit=p.slots[s['fansign_hex']]
                if unit and unit.star>=2 and trait in self.unit_traits(unit)and unit.champion not in s['signatures']:s['signatures'].append(unit.champion)
    def quest_complete(self,p,cid,won):
        s=p.augment_state[cid];trait=s['trait'];count=self.active_traits(p).get(trait,0)
        if 'KDA'in cid:return count>=21
        if 'Heartsteel'in cid:return all(s.get('metrics',{}).get(key,0)>=value for key,value in FACTS['heartsteel_quest'].items()if key in('physical_damage','magic_damage','mitigated','healed'))
        if 'Pentakill'in cid:return s.get('lightbringer_kills',0)>=55 and p.level>=10
        if 'IonicSpark'in cid:return len(s.get('signatures',[]))>=10 and count>=10
        if 'TrueDamage'in cid:
            if count>=5:s['record']=(s['record']+[bool(won)])[-len(s['pattern']):]
            return s['record']==s['pattern']
        return False
    def sourced_dice_reward(self,p,cid,dice):
        rolls=[self.rng.randint(1,6)for _ in range(dice)];total=sum(rolls)
        if dice==1:
            if total==5:p.progress['team_permanent_hp']=p.progress.get('team_permanent_hp',0)+160
            else:self.academy_reward(p,'magic-roll','Roll '+str(total))
        elif rolls==[6,2,6]:
            # Published secret payout; exact egg delay is still not reported by these tables.
            self.reward_token(p,'5 gold');seen=[]
            for _ in range(2):
                choices=[c for c,row in CHAMPIONS.items()if row['cost']==5 and c not in seen and(c not in self.unlocks or c in p.unlocked)]
                if choices:
                    chosen=self.rng.choice(choices);seen.append(chosen);self.acquire(p,chosen,grant=True)
            self.reward_token(p,'Tacticians Crown');self.emit('approximate_secret_egg_delivery',player=p.index,delay=0)
        elif len(set(rolls))==1:
            if rolls[0]<=3:
                self.reward_token(p,'3x Lesser Champion Duplicator');p.gold+=self.rng.randint(4,6)
                self.emit('approximate_triple_gold_selection',player=p.index,range=[4,6])
            else:self.reward_token(p,"Tactician's Cape")
        elif total<=8:p.progress['team_permanent_hp']=p.progress.get('team_permanent_hp',0)+250
        elif total<=11:
            for cost in(1,2,2,3):self.grant_random_champion(p,cost,2)
        elif total<=15:self.reward_token(p,'4 copies of one random component');self.reward_token(p,'Reforger')
        else:self.reward_token(p,'Frying Pan');self.reward_token(p,'2 random components')
        self.emit('sourced_dice_reward',player=p.index,augment=cid,rolls=rolls);return rolls
