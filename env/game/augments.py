"""Game-level augment events. Supported offer pool is explicit and audited."""
import math
import re
from env.game.state import AUGMENTS, CHAMPIONS, ITEMS, COMPONENTS, COMPLETED, ARTIFACTS, RADIANT, EMBLEMS, SOURCE_TO_ID, IllegalAction
from env.combat.augments import COMBAT_IDS
from env.combat.items import SPATULA_ITEMS
from env.game.loot import BASIC_COMPONENTS

from env.game.special_augments import SpecialAugments
# Solo base game excludes Double Up and received-only Pyramid copies.
MODE_EXCLUDED={cid for cid,row in AUGMENTS.items()if any(token in row['description_plain'].lower()for token in('your partner','your teammate','teamwork cannon','timers for cannons'))}
RECEIVED_ONLY={cid for cid in AUGMENTS if cid.startswith('DA_19_PyramidScheme_Level')}
UNSUPPORTED={'DA_FamilyHeirlooms'} # Item-trade prerequisites could not be established for base Set19.
SUPPORTED=set(AUGMENTS)-{'DA_KDA19_StarPower'}-MODE_EXCLUDED-RECEIVED_ONLY-UNSUPPORTED

def norm(s):return re.sub('[^a-z0-9]','',s.lower().replace('Of','of'))
NAME_ITEMS={norm(v['name']):k for k,v in ITEMS.items()}
NAME_CHAMPS={norm(v['name']):k for k,v in CHAMPIONS.items()}

class GameAugments(SpecialAugments):
    def begin_augment_pick(self, p, pick):
        """Consume next-offer modifiers once, before drawing the three slots."""
        tier = int(self.augment_pattern[pick])
        for modifier, delta in [('DA_AugmentedPower', 1), ('DA_AdvancedLoan', -1), ('DA_AdvancedLoanPlus', -1)]:
            if modifier in p.augments and not p.augment_state[modifier].get('next_applied'):
                tier += delta
                p.augment_state[modifier]['next_applied'] = True
        return max(1, min(3, tier))

    def eligible_augments(self,p,tier,exclude=()):
        variants={tag for cid in p.augments for tag in AUGMENTS[cid].get('tags',[])if tag.startswith('Augment.Variant.')}
        roundtag={2:'Early',3:'Mid',4:'Late'}.get(self.stage,'Late')
        options=[]
        for cid in sorted(SUPPORTED):
            v=AUGMENTS[cid]
            if cid in p.augments or cid in exclude or v['tier']!='tier'+str(tier):continue
            if cid=='DA_19_TrueDamagePrismaticTour' and p.hp<40:continue
            if {cid,*p.augments}>={'DA_18_WeightTheWorth','DA_DoubleTrouble'}:continue
            tags=v.get('tags',[])
            if any(tag in variants for tag in tags):continue
            rounds=[tag.split('.')[-1]for tag in tags if tag.startswith('Augment.RoundVariant.')]
            if rounds and roundtag not in rounds:continue
            if v.get('trait')and not self.trait_units(p,v['trait']):continue
            options.append(cid)
        return options

    def offer_augment(self,p,tier,exclude=()):
        options=self.eligible_augments(p,tier,exclude)
        if not options:raise RuntimeError('Supported augment pool exhausted')
        return self.rng.choice(options)
    def offer_anvil(self,p,kind='completed',count=None):
        pool={'component':BASIC_COMPONENTS,'completed':COMPLETED,'artifact':ARTIFACTS,'radiant':RADIANT,'emblem':EMBLEMS}[kind]
        n=count or(5 if kind=='radiant'else 4)
        p.choices.append({'kind':'item','source':kind,'options':self.rng.sample(pool,min(n,len(pool)))})
    def choose_item(self,p,index):
        if not p.choices or not(0<=index<len(p.choices[0]['options'])or index==5 and p.choices[0]['kind']=='shop'):raise IllegalAction('Invalid armory choice')
        choice=p.choices[0]
        if choice['kind']=='shop':
            if index!=5:
                champion=choice['options'][index]
                space=any(u is None for u in p.slots[28:])or sum(u.champion==champion and u.star==2 for u in p.units)>=2
                if p.gold<choice['cost']or not space:raise IllegalAction('Special shop purchase cannot settle')
                p.gold-=choice['cost'];self.acquire(p,champion,2,reserved=choice['reserved'][champion],grant=True)
            for candidate,n in choice.get('reserved',{}).items():
                if index==5 or candidate!=choice['options'][index]:self.pool.put(candidate,n)
            p.choices.pop(0);return
        if choice['kind']=='masterwork':
            unit=next((u for u in p.units if u.uid==choice['unit']),None)
            if not unit or choice['originals'][index]not in unit.items:raise IllegalAction('Masterwork target changed')
            unit.items.remove(choice['originals'][index])
        p.choices.pop(0)
        if choice['kind']=='cashout':
            if index==0:self.cashout(p)
            self.emit('cashout_choice',player=p.index,cash_out=index==0);return
        item=choice['options'][index];self.add_item(p,item,from_choice=True)
        if choice.get('source') == 'DA_Heavenscale19':
            self.choose_scroll(p, item)
        owner=choice.get('owner')
        if owner=='DA_Replication':p.augment_state[owner]['component']=item
        if owner in('DA_NestingAnvils','DA_NestingAnvilsPlus'):
            if choice['source']=='artifact':self.offer_anvil(p,'component');p.choices[-1]['owner']=owner
            else:p.gold+=8 if owner.endswith('Plus')else 6
        self.emit('armory_choice',player=p.index,item=item)
    def grant_random_champion(self,p,cost,star=1,trait=None):
        choices=[cid for cid,row in CHAMPIONS.items()if row['cost']==cost and(cid not in self.unlocks or cid in p.unlocked)and(not trait or trait in row['traits'])]
        if not choices:return None
        return self.acquire(p,self.rng.choice(choices),star=star,grant=True)
    def schedule(self,p,delay,reward):
        p.progress.setdefault('scheduled',[]).append({'round':self.combat_index+delay,**reward})
    def generic_grants(self,p,cid):
        if AUGMENTS[cid].get('rule',{}).get('kind')=='dummy':return
        if cid == 'DA_18_FOURcing':
            granted = self.grant_random_champion(p, 4)
            if granted:
                p.augment_state[cid]['champion_uid'] = granted.uid
            return
        text=AUGMENTS[cid]['description_plain']
        # Initial packages owned by selection, level or combat hooks must not
        # also be inferred from later clauses of the displayed description.
        if cid in ('DA_BirthdayPresent','DA_HardBargain','DA_CaretakersFavor',
                   'DA_Hustler','DA_Epoch','DA_EpochPlus','DA_SoloLeveling',
                   'DA_ExplosiveGrowth','DA_ExplosiveGrowthPlus',
                   'DA_BundleOShroomsSilver','DA_BundleOShroomsGold',
                   'DA_UpwardMobility','DA_LateGameScaling','DA_ComponentQuest',
                   'DA_Glitterbomb19_RerollExe','DA_BacklineBlueprint',
                   'DA_FrontlineFoundation','DA_StarOfTheShow'):return
        if cid == 'DA_GoingLong':
            p.gold += 10  # XP is awarded only by after_fight_augments.
            return
        if cid == 'DA_WeStickTogether':
            self.offer_anvil(p,'completed')
            return  # The stick handler picks and records the matching emblem.
        if cid == 'DA_BaronsLair':
            # Same estimated Tank pool as Armor Stand.
            from types import SimpleNamespace
            from env.combat.augments import recommended
            self.add_item(p,self.rng.choice(recommended(SimpleNamespace(definition={'role_source':'Tank'}))))
            return
        if cid == 'DA_DuoQueue':
            for _ in range(2):self.grant_random_champion(p,5)
            return  # The selection hook supplies the matching pair of components.
        if cid == 'DA_Annie19_HeroAugment':self.unlock(p,'DA_Tibbers19')
        text = text.replace('Tactician’s Crown','Tacticians Crown').replace('BF Swords','B.F. Swords')
        text = text.replace('Hands of Justice','Hand of Justices').replace('Gain Sparring Gloves','Gain a Sparring Gloves')
        text = text.replace('Gain two 5-cost champions','Gain 2 5-cost champions')
        if cid in ('DA_RadiantRascal','DA_LegionOfThrees'):text=text.split('. ',1)[0]
        if cid in ('DA_ThreeFourTime','DA_FourFourTime','DA_SalvageBin','DA_SalvageBinPlus'):
            text=text.split(' now,',1)[0]
        if 'PandorasItems'in cid and 'Gain 'in text:text=text[text.index('Gain '):]
        if not any(text.startswith(prefix)for prefix in('Gain ','Now','Thief','Your team')):
            if cid in('DA_AllThatShimmers','DA_AllThatShimmers+','DA_GoodFOURtune'):return
            match=re.search(r'(?:^|[.!])\s*(Gain .*)',text)
            if match:text=match.group(1)
        # Apply the initial grant clause; later conditional grants have their own hooks.
        initial=re.split(r'After |When |If |In \d+ rounds|At Level |At the start|Every |On Stage |Round Start:',text,maxsplit=1)[0]
        if not any(initial.startswith(x)for x in('Gain ','Now','Your team','Thief')):return
        for amount in re.findall(r'(?:Gain |, |and )(\d+) gold\b(?! of)',initial,re.I):p.gold+=int(amount)
        xp=re.search(r'(?:Gain |, |and )(\d+) XP\b',initial,re.I)
        if xp:self.gain_xp(p,int(xp.group(1)))
        rr=re.search(r'(?:Gain |, |and )(\d+) (?:free )?(?:Shop )?rerolls?\b',initial,re.I)
        if rr:p.free_rerolls+=int(rr.group(1))
        hp=re.search(r'(?:Gain |, |and )(\d+) player Health\b',initial,re.I)
        if hp:p.hp=min(p.max_hp,p.hp+int(hp.group(1)))
        # Explicit item/champion names, longest first. Generic component grants handled separately.
        for key,row in sorted(ITEMS.items(),key=lambda x:-len(x[1]['name'])):
            if row.get('category_source')=='consumable':continue
            name=row['name'];m=re.search(r'(?<![\w])(?:(\d+) |an? )'+re.escape(name)+r'(?:s)?(?=[.,!]|$| (?!Emblem\b))',initial,re.I)
            if m:self.add_item(p,key)
            if m and m.group(1):
                for _ in range(int(m.group(1))-1):self.add_item(p,key)
        for name,candidate in sorted(NAME_CHAMPS.items(),key=lambda x:-len(x[0])):
            display=CHAMPIONS[candidate]['name'];pattern=r'Renata(?: Glasc)?'if display=='Renata Glasc'else re.escape(display);m=re.search(r'(?:(\d+) |an? )(?:([23])-star )?'+pattern+r'(?:s)?(?=[., !]|$)',initial,re.I)
            if m:
                if candidate in self.unlocks:self.unlock(p,candidate)
                for _ in range(int(m.group(1)or 1)):
                    granted=self.acquire(p,candidate,star=int(m.group(2)or 1),grant=True)
                    if cid.startswith('DA_19_') and cid.endswith(('Circlet','Crown')) and granted in p.overflow_units:
                        slot=self.free_board_slot(p)
                        if slot is not None:
                            p.overflow_units.remove(granted);p.slots[slot]=granted;self.settle(p)
        for m in re.finditer(r'\b(\d+|a|an) (?:random )?(?:item )?(components?|completed items?|Emblems?|Radiant items?)\b(?! anvils?\b)',initial,re.I):
            n=int(m.group(1))if m.group(1).isdigit()else 1
            kind=m.group(2).lower();pool=COMPONENTS if kind.startswith('component')else COMPLETED if kind.startswith('completed')else EMBLEMS if kind.startswith('emblem')else RADIANT
            if any(x in cid for x in('Smith','smith')):
                component='DA_Component_GiantsBelt'if 'Belt'in cid else'DA_Component_NeedlesslyLargeRod'if 'Staff'in cid else'DA_Component_BFSword'
                pool=[item for item in COMPLETED if component in ITEMS[item].get('components',[])]
            for _ in range(n):self.add_item(p,self.rng.choice(pool))
        manual=cid in('DA_CaretakersAlly','DA_WorththeWait','DA_WorththeWaitII','DA_BuildABud','DA_KickStart','DA_ClutteredMind')
        for m in ([]if manual else re.finditer(r'(\d+|a|an) (?:random )?(?:([23])-star )?(\d)-cost champions?',initial,re.I)):
            for _ in range(int(m.group(1))if m.group(1).isdigit()else 1):self.grant_random_champion(p,int(m.group(3)),int(m.group(2)or 1))
        for name,key in [('Magnetic Remover','remover'),('Golden Item Remover','golden_remover'),('Reforger','reforger'),('Lesser Champion Duplicator','lesser_duplicator'),('Tiny Duplicator','tiny_duplicator'),('Champion Duplicator','duplicator')]:
            pattern=r'(?<!Lesser )(?:(\d+) |an? )'+re.escape(name)+r's?'
            match=re.search(pattern,initial,re.I)
            if match:self.grant_consumable(p, key, int(match.group(1) or 1))
        anvil=re.search(r'(?:Gain |, |and )(\d+|an?|another) (?:random )?(Completed Item |Artifact |Component )?anvils?\b',initial,re.I)
        if anvil:
            n=int(anvil.group(1))if anvil.group(1).isdigit()else 1
            label=(anvil.group(2)or '').lower();kind='component'if 'component'in label else'artifact'if 'artifact'in label else'completed'
            for _ in range(n):self.offer_anvil(p,kind)
    def select_augment(self,p,index):
        if not 0<=index<len(p.augment_offers):raise IllegalAction('Invalid augment choice')
        cid=p.augment_offers[index];p.augment_offers=[];p.augment_rerolled.clear();p.augments.append(cid)
        s=p.augment_state.setdefault(cid,{});s['progress_start']={k:v for k,v in p.progress.items()if type(v)in(int,float)}
        s.update(selected_round=self.round_index,selected_combat_round=self.combat_index,selected_fights=p.rounds_fought)
        if 'PrismaticTour'not in cid and cid not in('DA_BoosterBox','DA_BoosterPack','DA_BoosterPackPlus','DA_BoosterPackPlusPlus'):self.generic_grants(p,cid)
        if self.special_select(p,cid):return
        kind=AUGMENTS[cid].get('rule',{}).get('kind')
        if kind=='manager':p.progress['manager_hexes']=sorted(set(p.progress.get('manager_hexes',[]))|{9,11})
        if kind=='stick':
            item=self.rng.choice(EMBLEMS);self.add_item(p,item);s['trait']=self.emblem_traits[item][0]
        if cid=='DA_ComponentQuest':
            p.gold += 1
            s['components'] = [self.rng.choice(BASIC_COMPONENTS)]
            self.add_item(p, s['components'][0])
        elif cid=='DA_Choreographer19_DanceParty':
            pool = [key for key, row in CHAMPIONS.items()
                    if 'DA_Choreographer19' in row['traits'] and (key not in self.unlocks or key in p.unlocked)]
            for _ in range(2):
                self.acquire(p, self.rng.choice(pool), grant=True)
        elif cid=='DA_PortableForge':self.offer_anvil(p,'artifact',4)
        elif cid=='DA_FutureFocused':p.hp-=20
        elif cid=='DA_CalledShot':p.streak=4
        elif cid=='DA_Hustler':p.gold+=3
        elif cid=='DA_DuoQueue':
            component=self.rng.choice(COMPONENTS);self.add_item(p,component);self.add_item(p,component)
        elif cid=='DA_ForgedInStrength':self.add_item(p,self.rng.choice(ARTIFACTS))
        elif cid=='DA_LevelUp':self.gain_xp(p,8)
        elif cid=='DA_CaretakersAlly':
            u=self.grant_random_champion(p,2);s['champion']=u.champion if u else None
        elif cid in('DA_WorththeWait','DA_WorththeWaitII'):
            cost=2 if cid.endswith('II')else 1;u=self.grant_random_champion(p,cost);s['champion']=u.champion if u else None
            if cid.endswith('II')and u:self.acquire(p,u.champion,grant=True)
        elif cid=='DA_BuildABud':self.grant_random_champion(p,1,3)
        elif cid=='DA_KickStart':self.grant_random_champion(p,2,2)
        elif cid=='DA_MissedConnections':
            for c,row in CHAMPIONS.items():
                if row['cost']==1 and (c not in self.unlocks or c in p.unlocked):self.acquire(p,c,grant=True)
        elif cid=='DA_ClutteredMind':
            for _ in range(4):self.grant_random_champion(p,1)
        elif cid in('DA_FeelingLucky','DA_FeelingLuckyPlus'):
            if self.rng.random()<.5:p.gold+=6 if cid.endswith('Plus')else 4
        elif cid.startswith('DA_GoldenGamble'):
            if self.rng.random()<.5:p.consumables['radiant_lucky_chest']=p.consumables.get('radiant_lucky_chest',0)+1
            else:self.offer_anvil(p);self.offer_anvil(p)
        elif cid=='DA_RadiantRascal':pass # Named item grant was already applied.
        elif cid=='DA_RadiantRelic':self.offer_anvil(p,'radiant',5)
        elif cid=='DA_SoloLeveling':s['combats_remaining']=5
        elif cid=='DA_Dummify':
            health=sum(CHAMPIONS[u.champion]['base_stats']['health']*1.8**(u.star-1)for u in p.units)
            for u in list(p.units):
                self.pool.put(u.champion,u.pool_copies)
                for item in u.items:self.add_item(p,item)
            p.slots=[None]*37;s['dummy_health']=max(1,.75*health)
            choices=[c for c,row in CHAMPIONS.items()if row['cost']==2 and 'Tank'not in row['role_source']and c not in self.unlocks]
            self.acquire(p,self.rng.choice(choices),2,grant=True)
        elif cid=='DA_Augment19_Manager_StakeholderMeeting':self.schedule(p,4,{'named_champion':'DA_Leona19','trait_champions':['DA_Prodigy19',2]})
        elif cid=='DA_TimeSkip':s['disabled_until']=self.combat_index+3
        elif cid in('DA_ExplosiveGrowth','DA_ExplosiveGrowthPlus'):
            amount=9 if cid.endswith('Plus')else 7;self.gain_xp(p,amount)
            for n in(1,2,3):self.schedule(p,n,{'xp':amount})
        elif cid in('DA_Epoch','DA_EpochPlus'):self.gain_xp(p,8 if cid.endswith('Plus')else 4);p.free_rerolls+=3
        elif 'Apprentice'in cid:pass # Player-combat counter handled after_fight.
        elif cid in('DA_ThreeFourTime','DA_FourFourTime'):self.schedule(p,4,{'champion_cost':3 if cid=='DA_ThreeFourTime'else 4})
        elif cid=='DA_SpreadingRoots':self.schedule(p,3,{'item':self.rng.choice(EMBLEMS)})
        elif any(x in cid for x in('Smith','smith'))and ('now and another in 1 round'in AUGMENTS[cid]['description_plain']):
            component='DA_Component_GiantsBelt'if 'Belt'in cid else'DA_Component_NeedlesslyLargeRod'if 'Staff'in cid else'DA_Component_BFSword'
            self.schedule(p,1,{'item':self.rng.choice([item for item in COMPLETED if component in ITEMS[item].get('components',[])])})
        elif cid=='DA_TacticiansKitchen':self.schedule(p,3,{'item':'DA_TacticiansCape'})
        elif cid.startswith('DA_ChampDelivery'):
            cost=4 if cid.endswith('PlusPlus')else 3 if cid.endswith('Plus')else 2
            self.schedule(p,6,{'champion_cost':cost,'count':3})
        if kind=='dummy':
            target=self.free_board_slot(p)
            if target is not None:p.progress.setdefault('dummy_positions',{})[cid]=target
        self.settle(p);self.check_unlocks(p);self.emit('augment_selected',player=p.index,augment=cid)
    def reroll_augment(self,p,index):
        if not 0<=index<len(p.augment_offers)or index in p.augment_rerolled:raise IllegalAction('Augment slot already rerolled')
        old=p.augment_offers[index];p.augment_rerolled.add(index);tier=int(AUGMENTS[old]['tier'][-1])
        p.augment_offers[index]=self.offer_augment(p,tier,p.augment_offers)
    def on_level(self,p):
        if 'DA_CaretakersAlly'in p.augments:
            c=p.augment_state['DA_CaretakersAlly'].get('champion')
            if c:self.acquire(p,c,grant=True)
        if 'DA_ShoppingSpree'in p.augments:p.free_rerolls+=p.level+1
        if 'DA_UpwardMobility'in p.augments:p.hp=min(p.max_hp,p.hp+2);p.free_rerolls+=2
        if 'DA_BirthdayPresent'in p.augments and p.level>=5:self.grant_random_champion(p,min(5,p.level-4),2);p.gold+=1
        if 'DA_CaretakersFavor'in p.augments and p.level in(5,6,7,8):self.offer_anvil(p,'component')
        if p.level==8 and 'DA_EpicRolldown'in p.augments:p.free_rerolls+=20
        if p.level==9 and 'DA_LateGameSpecialist'in p.augments:p.gold+=27
        if p.level==9 and 'DA_MaxBuild'in p.augments:p.free_rerolls+=3;p.consumables['duplicator']=p.consumables.get('duplicator',0)+1
        if 'DA_BirthdayReunion'in p.augments:
            if p.level==6:self.add_item(p,self.rng.choice(COMPONENTS))
            if p.level==9:self.grant_random_champion(p,5,2)
    def on_buy(self,p,u):
        self.special_buy(p,u)
        for cid in('DA_ForgeAFriend','DA_ConstructACompanion'):
            if cid in p.augments and u.cost==1 and not p.augment_state[cid].get('used'):
                u.star=3;p.augment_state[cid]['used']=True;self.emit('augment_upgrade',player=p.index,unit=u.uid,star=3)
                self.settle_seraphine(p)
    def on_merge(self,p,u):self.special_merge(p,u)
    def on_craft(self,p,item):
        if 'DA_CraftedCrafting'in p.augments:p.free_rerolls+=2
    def round_augments(self,p,new_stage=False):
        for entry in list(p.progress.get('scheduled',[])):
            if entry['round']>self.combat_index:continue
            p.progress['scheduled'].remove(entry)
            p.gold+=entry.get('gold',0);self.gain_xp(p,entry.get('xp',0))
            if 'item'in entry:self.add_item(p,entry['item'])
            if 'named_champion'in entry:self.acquire(p,SOURCE_TO_ID[entry['named_champion']],grant=True)
            if 'trait_champions'in entry:
                trait,count=entry['trait_champions'];choices=[c for c,row in CHAMPIONS.items()if trait in row['traits']and c not in self.unlocks]
                for _ in range(count):self.acquire(p,self.rng.choice(choices),grant=True)
            if 'champion_cost'in entry:
                for _ in range(entry.get('count',1)):self.grant_random_champion(p,entry['champion_cost'])
            if 'apprentice'in entry:
                key=entry['apprentice'];item='DA_Component_NeedlesslyLargeRod'if 'Caster'in key else'DA_Component_ChainVest'if 'Fighter'in key else'DA_Component_BFSword'if 'Marksman'in key else'DA_Component_NegatronCloak'
                self.add_item(p,item)
        for cid in p.augments:
            s=p.augment_state[cid];age=self.combat_index-s['selected_combat_round']
            self.special_round(p,cid,new_stage)
            if cid=='DA_CookingPot':
                from env.combat.engine import distance
                holders=[(slot,u)for slot,u in p.board if not SPATULA_ITEMS.isdisjoint(u.items)]
                for slot,owner in holders:
                    candidates=[(i,u)for i,u in p.board if u is not owner]or[(slot,owner)]
                    pos=lambda i:(3-i//7,i%7)
                    target=min(candidates,key=lambda pair:(distance(pos(slot),pos(pair[0])),pair[0]))[1]
                    health=s.setdefault('permanent_health_by_unit',{});health[target.uid]=health.get(target.uid,0)+70
            if cid=='DA_PatienceIsAVirtue'and not p.bought_last_round:p.free_rerolls+=1
            elif cid in('DA_CapitalGainsI','DA_CapitalGainsII')and(self.stage,self.round)==(3,3)and not s.get('paid'):
                p.gold+=int(s.get('stored_interest',0)*(1.25 if cid.endswith('II')else 1));s['paid']=True
            elif cid=='DA_MoneyMonsoon':p.gold+=7
            elif cid=='DA_Royalties':p.gold+=2
            elif cid=='DA_CommerceCore':p.free_rerolls+=3
            elif cid in('DA_TradeSector','DA_TradeSectorPlus'):p.free_rerolls+=1
            elif cid in('DA_InvestedPlus','DA_InvestedPlusPlus'):p.free_rerolls+=max(0,min(3,(p.gold-50)//10))
            elif cid in('DA_WorththeWait','DA_WorththeWaitII')and s.get('champion'):self.acquire(p,s['champion'],grant=True)
            elif cid=='DA_BuriedTreasuresIII'and age<=6:self.add_item(p,self.rng.choice(COMPONENTS))
            elif 'PandorasItems'in cid:
                p.items = self.roll_items(p.items)
            elif cid=='DA_PandorasBench':
                for slot in range(34,37):
                    u=p.slots[slot]
                    if not u:continue
                    # Approximate the unpublished odds with combinations of remaining copies.
                    self.pool.put(u.champion,u.pool_copies)
                    copies=3**(u.star-1)
                    choices=[champ for champ,row in CHAMPIONS.items() if row['cost']==u.cost
                             and (champ not in self.unlocks or champ in p.unlocked)
                             and self.pool.available[champ]>=copies]
                    if not choices:
                        self.pool.take(u.champion,u.pool_copies)
                        continue
                    weights=[math.comb(self.pool.available[champ],copies) for champ in choices]
                    u.champion=self.rng.choices(choices,weights)[0]
                    self.pool.take(u.champion,copies);u.pool_copies=copies
                    self.return_restricted_items(p, u)
                self.settle(p)
            elif cid=='DA_TimeSkip' and self.combat_index >= s['disabled_until'] and not s.get('paid'):
                s['paid'] = True
                self.gain_xp(p, 32)
            if new_stage and cid in('DA_Epoch','DA_EpochPlus'):self.gain_xp(p,8 if cid.endswith('Plus')else 4);p.free_rerolls+=3
            if new_stage and cid=='DA_Flexible':self.add_item(p,self.rng.choice(EMBLEMS))
            if new_stage and cid=='DA_Dummify':s['dummy_health']+=1150
    def after_fight_augments(self,p,won,pvp=True,opponent=None,*,starting_hp=None):
        if 'DA_SoloLeveling'in p.augments:
            s=p.augment_state['DA_SoloLeveling'];before=s['combats_remaining'];s['combats_remaining']=max(0,before-1)
            if before==1:
                for _ in range(2):self.add_item(p,self.rng.choice(COMPONENTS))
        self.special_after_fight(p,won,pvp,opponent)
        if not pvp:return
        n=p.rounds_fought
        if won and 'DA_KeepingTempo'in p.augments:p.free_rerolls+=1
        if not won and 'DA_CalculatedLoss'in p.augments:p.gold+=2;p.free_rerolls+=1
        if 'DA_ClearMind'in p.augments and not p.bench:self.gain_xp(p,3)
        if 'DA_ClutteredMind'in p.augments and len(p.bench)==9:self.gain_xp(p,3)
        if any(x in p.augments for x in ('DA_Slammin', 'DA_SlamminPlus')) and all(
                'Item.Equippable.SlamminExclude' in ITEMS[i].get('tags', ()) for i in p.items):
            self.gain_xp(p, 2)
        if 'DA_GoingLong'in p.augments:self.gain_xp(p,4)
        for cid in p.augments:
            s=p.augment_state[cid];age=n-s['selected_fights']
            if 'Apprentice'in cid and age==3:
                item='DA_Component_NeedlesslyLargeRod'if 'Caster'in cid else'DA_Component_ChainVest'if 'Fighter'in cid else'DA_Component_BFSword'if 'Marksman'in cid else'DA_Component_NegatronCloak'
                self.add_item(p,item)
            if cid=='DA_ForgedInStrength'and p.hp<35 and not s.get('paid'):
                s['paid']=True;self.add_item(p,self.rng.choice(ARTIFACTS));self.add_item(p,self.rng.choice(COMPLETED))
                for _ in range(3):self.add_item(p,self.rng.choice(COMPONENTS))
            if cid=='DA_FutureFocused'and age==5:
                for _ in range(3):self.grant_random_champion(p,4)
                p.gold+=5
            if (cid,age) in (('DA_SalvageBin',8),('DA_SalvageBinPlus',4)):
                self.add_item(p,self.rng.choice(COMPONENTS))
            if cid=='DA_LuckyGlovesPlus' and age==4:self.add_item(p,'DA_Component_SparringGloves')
            if cid=='DA_TeamBuilding'and age==5:p.consumables['lesser_duplicator']=p.consumables.get('lesser_duplicator',0)+1
            if cid=='DA_ComponentQuest' and won and len(s['components']) < len(BASIC_COMPONENTS):
                remaining = [item for item in BASIC_COMPONENTS if item not in s['components']]
                item = self.rng.choice(remaining)
                s['components'].append(item)
                self.add_item(p, item)
                if len(remaining) == 1:p.gold += 1
            if cid=='DA_PatientStudy':self.gain_xp(p,2 if won else 3)
            if cid=='DA_Kingslayer' and won:
                # The losing player's health may already have been reduced.
                hp = starting_hp or {}
                higher = opponent and hp.get(opponent.index, opponent.hp) > hp.get(p.index, p.hp)
                p.gold += 6 if higher else 1
            if cid=='DA_GoodForSomethingI':pass # Requires death events; accounted in consume_combat.
            if cid=='DA_LivingForge'and age%10==0:self.offer_anvil(p,'artifact')
            if cid=='DA_LatentForge'and age==8:self.offer_anvil(p,'artifact')
            if cid=='DA_WorldTour'and age%7==0:self.offer_anvil(p)
            if cid in('DA_BandOfThievesII','DA_BandOfThievesIIPlus','DA_BandOfThievesIIPlusPlus')and age==(3 if cid.endswith('PlusPlus')else 5):self.add_item(p,'DA_ThiefsGloves')
            if cid=='DA_ThreeStepsAhead'and not won and s.get('losses',0)<3:
                s['losses']=s.get('losses',0)+1;self.grant_random_champion(p,5)
                for _ in range(2):self.add_item(p,self.rng.choice(COMPONENTS))
            if cid=='DA_ShimmerscaleEssence'and age==6:self.add_item(p,'DA_Artifact_MogulsMail')

    def progress_rewards(self,p):
        rules={'DA_BackupBows':('attacks',1000,'DA_Component_RecurveBow'),'DA_CarveAPath':('physical_damage',65000,'DA_Component_BFSword'),'DA_ExtraBuckles':('damage_taken',75000,'DA_Component_GiantsBelt'),'DA_FlowingTears':('mana_spent',7000,'DA_Component_TearOfTheGoddess')}
        for cid,(key,threshold,item)in rules.items():
            if cid not in p.augments:continue
            state=p.augment_state[cid]
            if p.progress.get(key,0)-state.get('progress_start',{}).get(key,0)>=threshold and not state.get('paid'):
                state['paid']=True;self.add_item(p,item);self.add_item(p,item)
        if 'DA_WovenMagic'in p.augments:
            s=p.augment_state['DA_WovenMagic'];n=min(3,int((p.progress.get('mana_spent',0)-s.get('progress_start',{}).get('mana_spent',0))/2200))
            while s.get('paid',0)<n:s['paid']=s.get('paid',0)+1;self.add_item(p,self.rng.choice(COMPONENTS))
