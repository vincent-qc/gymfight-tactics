"""Published Set19 stage/orb tables and reward tokens, separate from combat mechanics."""
from pathlib import Path
import json,re
from .state import COMPONENTS,COMPLETED,ARTIFACTS,RADIANT,EMBLEMS,ITEMS,CHAMPIONS,IllegalAction
TABLES=json.loads((Path(__file__).resolve().parent/'research_tables.json').read_text())
BASIC_COMPONENTS=[x for x in COMPONENTS if not any(k in x for k in('Spatula','FryingPan'))]
CONSUMABLE_NAMES={'Reforger':'reforger','Item Remover':'remover','Magnetic Remover':'remover','Golden Item Remover':'golden_remover','Lesser Champion Duplicator':'lesser_duplicator','Tiny Champion Duplicator':'tiny_duplicator','Champion Duplicator':'duplicator','Masterwork Upgrade':'masterwork','Lucky Item Chest':'lucky_chest','Radiant Lucky Item Chest':'radiant_lucky_chest'}

def token_count(token):
    match=re.match(r'^(\d+)\s*[×x]\s*(.*)$',token.strip())
    return (int(match.group(1)),match.group(2))if match else(1,token.strip())

class Loot:
    def weighted_reward(self,p,rows,source):
        row=self.rng.choices(rows,[r['weight']for r in rows])[0]
        for token in row['tokens']:self.reward_token(p,token)
        self.emit('sourced_reward',player=p.index,source=source,tokens=list(row['tokens']));return row
    def academy_reward(self,p,slug,heading):
        rows=[]
        for label in TABLES['academy'][slug][heading]:
            chance,contents=label.split(': ',1);rows.append({'weight':float(chance.rstrip('%')),'tokens':contents.split(', ')})
        return self.weighted_reward(p,rows,'academy:'+slug+':'+heading)
    def reward_token(self,p,token):
        from .augments import NAME_ITEMS,norm
        n,token=token_count(token);token=token.strip()
        gold=re.fullmatch(r'(\d+) gold',token,re.I)
        if gold:p.gold+=int(gold.group(1))*n;return
        rerolls=re.fullmatch(r'(\d+) free rerolls',token)
        if rerolls:p.free_rerolls+=int(rerolls.group(1))*n;return
        same=re.fullmatch(r'(\d+) copies of one random ([1-7])-cost champion',token)
        randoms=re.fullmatch(r'(?:(\d+) )?(?:random )?([1-7])-cost(?: ([23])-star)? champion(?:s)?',token)
        if same:
            cid=self.grant_random_champion(p,int(same.group(2))).champion
            for _ in range(int(same.group(1))*n-1):self.acquire(p,cid,grant=True)
            return
        if randoms:
            for _ in range(int(randoms.group(1)or 1)*n):self.grant_random_champion(p,int(randoms.group(2)),star=int(randoms.group(3)or 1))
            return
        same_component=re.fullmatch(r'(\d+) copies of one random component',token)
        if same_component:
            item=self.rng.choice(BASIC_COMPONENTS)
            for _ in range(n*int(same_component.group(1))):self.add_item(p,item)
            return
        random_components=re.fullmatch(r'(\d+) random components',token)
        if random_components:
            for _ in range(n*int(random_components.group(1))):self.add_item(p,self.rng.choice(BASIC_COMPONENTS))
            return
        if token in CONSUMABLE_NAMES:
            kind=CONSUMABLE_NAMES[token];p.consumables[kind]=p.consumables.get(kind,0)+n;return
        anvils={'Component Anvil':'component','Completed Item Anvil':'completed','Artifact Anvil':'artifact','Artifact Item Anvil':'artifact'}
        if token in anvils:
            for _ in range(n):self.offer_anvil(p,anvils[token])
            return
        if token in('component','random component','completed item','random completed item','artifact','radiant item','random emblem','Spatula or Frying Pan'):
            pool={'component':BASIC_COMPONENTS,'random component':BASIC_COMPONENTS,'completed item':COMPLETED,'random completed item':COMPLETED,'artifact':ARTIFACTS,'radiant item':RADIANT,'random emblem':EMBLEMS,'Spatula or Frying Pan':['DA_Component_Spatula','DA_Component_FryingPan']}[token]
            for _ in range(n):self.add_item(p,self.rng.choice(pool))
            return
        # Public tables omit apostrophes in Tacticians names and sometimes prefix Radiant.
        key=norm(token);item=NAME_ITEMS.get(key)
        if not item and token.startswith('Radiant '):
            base=NAME_ITEMS.get(norm(token[8:]));item=self.radiant(base)if base else None
        if item:
            for _ in range(n):self.add_item(p,item)
            return
        raise RuntimeError('Unparsed sourced reward token: '+token)
    def initialize_loot(self):
        count=self.rng.choices(range(5),TABLES['high_stage_count_weights'])[0]
        high=set(self.rng.sample(range(1,5),count));self.high_loot_stages=high
        # Published totals constrain the joint draw. Exact client conditioning is unknown.
        for attempt in range(1000):
            plan={}
            for stage in range(1,5):
                rows=TABLES['stage_loot'][str(stage)]['high'if stage in high else 'normal'];row=self.rng.choices(rows,[r['weight']for r in rows])[0]
                orbs=[]
                for token in row['tokens']:
                    n,kind=token_count(token);orbs.extend([kind.removesuffix(' orb')]*n)
                plan[stage]=orbs
            total=sum(orbs.count('component')for orbs in plan.values())
            if 11<=total<=15:self.loot_plan=plan;return
        raise RuntimeError('Cannot sample a source-consistent component total')
    def component_drop(self,p):
        bag=p.progress.setdefault('component_bag',dict.fromkeys(BASIC_COMPONENTS,1))
        choices=[key for key,value in bag.items()if value>0]
        if not choices:raise RuntimeError('Component bag exhausted')
        item=self.rng.choices(choices,[bag[key]for key in choices])[0];bag[item]-=1;self.add_item(p,item);return item
    def open_orb(self,p,kind,stage=None,bonus=True):
        stage=self.stage if stage is None else stage
        if kind=='component':self.component_drop(p)
        elif kind in('silver','blue','gold','prismatic'):
            key=kind if kind=='prismatic'else kind+('_early'if stage<(3 if kind=='silver'else 4)else '_late')
            self.weighted_reward(p,TABLES['orbs'][key],'orb:'+key)
        elif kind=='completed_anvil':self.offer_anvil(p)
        elif kind=='component_anvil':self.offer_anvil(p,'component')
        else:raise RuntimeError('Unknown orb '+kind)
        if bonus:
            for cid in('DA_BonusGift','DA_BonusGiftPlus'):
                if cid not in p.augments:continue
                state=p.augment_state[cid];misses=state.get('orb_misses',0)
                limit=2 if stage==2 and cid=='DA_BonusGift'else 64
                for _ in range(limit):
                    misses=state.get('orb_misses',0)
                    if misses>=3 or self.rng.random()<.35:
                        state['orb_misses']=0;self.open_orb(p,'silver',stage,False)
                    else:state['orb_misses']=misses+1;break
                else:
                    if limit==64:self.emit('approximate_bonus_orb_chain_cap',player=p.index,cap=limit)
    def stage_loot(self,p,replay):
        stage=self.stage
        if stage<=4:
            if stage>1 and p.progress.get('component_bag_stage')!=stage:
                bag=p.progress.setdefault('component_bag',dict.fromkeys(BASIC_COMPONENTS,1))
                for item in BASIC_COMPONENTS:bag[item]+=1
                p.progress['component_bag_stage']=stage
            orbs=list(self.loot_plan[stage])
            if stage==1:
                # The existing no-encounter starter component is credited against stage1's total.
                if 'component'in orbs:orbs.remove('component')
                orbs=[kind for i,kind in enumerate(orbs)if i%3==self.round-2]
            if stage==4 and 'component'in orbs:orbs[len(orbs)-1-orbs[::-1].index('component')]='component_anvil'
            # Exact within-round drop assignment is unknown. Preserve unclaimed rewards on loss.
            pending=p.progress.setdefault('pending_pve_orbs',[]);pending.extend(orbs)
            won=replay['winner']==0
            if not won:return
            pay=list(pending);p.progress['pending_pve_orbs']=[]
            for kind in pay:self.open_orb(p,kind)
        else:
            # Epic-monster HP thresholds are observable even when the fight is lost.
            enemy=[u for u in replay['snapshots'][-1]['units']if u['team']==1]
            ratio=min((u['hp']/max(1,u.get('max_hp',u.get('stats',{}).get('max_hp',1)))for u in enemy),default=0)
            if ratio<=.66:self.open_orb(p,'silver')
            if ratio<=.33:self.open_orb(p,'blue')
            if replay['winner']==0:self.open_orb(p,'completed_anvil')

    def carousel_items(self):
        from .research_rules import FACTS
        facts=FACTS['carousel_items'];special=['DA_Component_Spatula','DA_Component_FryingPan']
        if self.stage<=4:
            which=self.rng.choices(range(3),facts['stage2_4_weights'])[0]
            items=list(BASIC_COMPONENTS)+[self.rng.choice(BASIC_COMPONENTS)]if which==0 else list(BASIC_COMPONENTS)+[self.rng.choice(special)]if which==1 else [self.rng.choice(BASIC_COMPONENTS)for _ in range(6)]+[self.rng.choice(special)for _ in range(3)]
        else:
            stage5=self.stage==5;which=self.rng.choices(range(5 if stage5 else 4),facts['stage5_weights'if stage5 else 'stage6_weights'])[0]
            if stage5 and which==4:items=['DA_TacticiansCrown']*3+['DA_TacticiansCape']*3+['DA_TacticiansShield']*3
            elif not stage5 and which==0:items=[self.rng.choice(COMPLETED)for _ in range(5)]+self.rng.sample(BASIC_COMPONENTS,4)
            else:
                emblem_count=({0:0,1:1,2:2,3:3}if stage5 else{1:0,2:2,3:3})[which]
                emblems=[self.rng.choice(EMBLEMS)for _ in range(emblem_count)]
                pool=COMPLETED
                if stage5 and which==1:
                    component=self.rng.choice(BASIC_COMPONENTS);pool=[i for i in COMPLETED if component in ITEMS[i].get('components',[])]
                    candidates=[i for i in EMBLEMS if component in ITEMS[i].get('components',[])]
                    if candidates:emblems=[self.rng.choice(candidates)]
                items=[self.rng.choice(pool)for _ in range(9-emblem_count)]+emblems
        self.rng.shuffle(items);return items
