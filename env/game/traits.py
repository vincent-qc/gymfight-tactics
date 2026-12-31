from env.lib.paths import ASSETS
"""Across-round trait progression backed by pinned Set19 formulas and reward tables."""
from pathlib import Path
import json,re
from env.game.state import CHAMPIONS, ITEMS, COMPONENTS, COMPLETED, RADIANT, EMBLEMS, SOURCE_TO_ID
from env.game.augments import NAME_ITEMS, NAME_CHAMPS, norm
from env.combat.traits import RESEARCH, SERAPHINE, INDIE, SUPERSTAR, seraphine_form
from env.combat.items import BARD_HORN, REGISTRY
TABLES=json.loads((ASSETS / 'game/loot_tables.data.json').read_text())
GU_FENG = 'DA_Heavenscale19'
PRAYER = 'DA_Heavenscale19_HeavenlyPrayer'
BEAST = 'DA_Heavenscale19_DangerousItem'

class GameTraits:
    def settle_board_traits(self, p):
        self.settle_seraphine(p)
        if not p.progress.get('bard_horn_granted') and any(u.champion == 'DA_Bard19' for _, u in p.board):
            p.progress['bard_horn_granted'] = True
            if (BARD_HORN not in p.items and BARD_HORN not in p.overflow_items
                    and not any(BARD_HORN in u.items for u in p.units + p.overflow_units)):
                self.add_item(p, BARD_HORN)
        if 'gu_feng_scroll' in p.progress:
            return
        members = {u.champion for _, u in p.board if GU_FENG in CHAMPIONS[u.champion]['traits']}
        if len(members) >= 4:
            p.progress['gu_feng_scroll'] = 'pending'
            p.choices.append({'kind': 'item', 'source': GU_FENG, 'options': [PRAYER, BEAST]})

    def choose_scroll(self, p, item):
        p.progress['gu_feng_scroll'] = item
        if item == BEAST:
            # 19.2 specifies 20% of current health. Round down to whole XP.
            xp = max(0, p.hp) // 5
            if p.level == 10:
                p.xp += xp
            else:
                self.gain_xp(p, xp)

    def beast_outcome(self, p, won):
        """Apply win XP and report whether this PvP loss triggers elimination."""
        if p.progress.get('gu_feng_scroll') != BEAST:
            return False
        if not won:
            p.add_progress('beast_losses', 1)
            return p.progress['beast_losses'] == 2
        p.progress['beast_losses'] = 0
        if p.level < 10:
            self.gain_xp(p, 4)
        elif p.level == 10:
            p.xp += 200
            if p.xp >= RESEARCH[GU_FENG]['effects'][-1]['variables']['Level11XP']:
                p.level, p.xp = 11, 0
                self.emit('level', player=p.index, level=p.level)
                self.on_level(p)
        return False

    @staticmethod
    def three_star_champions(p):
        # Count each champion once, preserving milestones through sales and bench moves.
        return set(p.progress.get('three_star_champions', ())) | {
            u.champion for u in p.units if u.star == 3
        }

    def settle_seraphine(self, p):
        stars = self.three_star_champions(p)
        if not stars:
            return
        p.progress['three_star_champions'] = sorted(stars)
        if not any(u.champion == SERAPHINE for _, u in p.board):
            return
        previous = p.progress.get('seraphine_form', INDIE)
        form = seraphine_form(len(stars))
        if previous == form:
            return
        if previous == INDIE:
            self.grant_reward_token(p, 'Lesser Champion Duplicator')
        if form == SUPERSTAR:
            self.offer_anvil(p, 'component')
            p.gold += 5
        p.progress['seraphine_form'] = form
        self.emit('seraphine_upgrade', player=p.index, form=form)

    def trait_effect_index(self,p,tid):
        count=self.active_traits(p).get(tid,0);effects=RESEARCH[tid]['effects'];allowed=[]
        for i,row in enumerate(effects):
            if row['minUnits']>count:continue
            if row.get('style')==6 and tid not in p.progress.get('prismatic_completed',[]):continue
            if tid=='DA_TrueDamage19'and len(effects)==6 and(i>=3)!=(p.progress.get('true_damage_side','A')=='B'):continue
            allowed.append(i)
        return max(allowed,key=lambda i:(effects[i]['minUnits'],effects[i].get('style')==6))if allowed else None
    def trait_variables(self,p,tid):
        index=self.trait_effect_index(p,tid)
        return RESEARCH[tid]['effects'][index]['variables']if index is not None else None
    def choose_collab_roster(self):
        # The final four rows are explicitly experimental; only the first36 are sampled.
        names=self.rng.choice(TABLES['collab_rosters'][:36])
        return [NAME_CHAMPS[norm(name)]for name in names]
    def unit_traits(self,u):
        result=set(CHAMPIONS[u.champion]['traits'])
        if u.champion in self.collab_roster:result.add('DA_Collab19')
        for item in u.items:result.update(self.emblem_traits.get(item,()))
        return result
    def radiant(self,item):
        return next((candidate for candidate in RADIANT if REGISTRY.get(candidate)==REGISTRY.get(item)),item)
    def grant_reward_token(self,p,token):
        token=token.strip();n=1
        multiple=re.match(r'(\d+)×\s*(.*)',token)
        if multiple:n=int(multiple.group(1));token=multiple.group(2)
        gold=re.fullmatch(r'(\d+) gold',token)
        if gold:p.gold+=int(gold.group(1))*n;return
        kinds={'Item Remover':'remover','Champion Duplicator':'duplicator','Lesser Champion Duplicator':'lesser_duplicator','Tiny Champion Duplicator':'tiny_duplicator','Golden Item Remover':'golden_remover','Reforger':'reforger'}
        if token in kinds:
            key=kinds[token];p.consumables[key]=p.consumables.get(key,0)+n;return
        if token=='every item upgraded to radiant':
            p.items=[self.radiant(i)for i in p.items]
            for u in p.units:u.items=[self.radiant(i)for i in u.items]
            return
        pool={'component':COMPONENTS,'completed item':COMPLETED,'radiant item':RADIANT,'emblem':EMBLEMS}.get(token)
        if pool:
            for _ in range(n):self.add_item(p,self.rng.choice(pool))
            return
        if 'Anvil'in token or 'Lucky Item Chest'in token:
            kind='component'if 'Component'in token else'artifact'if 'Artifact'in token else'radiant'if 'Radiant'in token else'completed'
            for _ in range(n):self.offer_anvil(p,kind)
            return
        cost=re.search(r'(\d)(?:[–-](\d))?-cost champion',token)
        if cost:
            for _ in range(n):self.grant_random_champion(p,self.rng.randint(int(cost.group(1)),int(cost.group(2)or cost.group(1))))
            return
        item=NAME_ITEMS.get(norm(token))
        if item:
            for _ in range(n):self.add_item(p,item)
            return
        champion=NAME_CHAMPS.get(norm(token))
        if champion:
            for _ in range(n):self.acquire(p,champion,grant=True)
            return
        raise RuntimeError('Unparsed published reward token: '+token)
    def grant_reward(self,p,row):
        reward=self.rng.choices(row['rewards'],[x['weight']for x in row['rewards']])[0]
        for token in reward['tokens']:self.grant_reward_token(p,token)
        self.emit('trait_reward',player=p.index,level=row['level'],tokens=list(reward['tokens']))
    def cashout(self,p):
        bling=p.progress.get('bling',0);rows=[row for row in TABLES['true-damage-cashouts']if row['threshold']<=bling]
        self.grant_reward(p,max(rows,key=lambda row:row['threshold']));p.progress['bling']=0
    def trait_progression(self,p,replay,side,won):
        members={f'{side}:{i}':u for i,(_,u)in enumerate(p.board)}
        if any(u.champion == SERAPHINE for u in members.values()):
            p.progress['seraphine_gift_pending'] = True
        final=replay['snapshots'][-1]['units'];byid={u['id']:u for u in final};active=self.active_traits(p)
        # Counters emitted by the combat trait modules avoid inventing per-attack gift rates.
        gifts=0;inspirations=0
        for uid,u in members.items():
            traits=byid.get(uid,{}).get('mechanics',{}).get('traits',{})
            inspirations+=traits.get('DA_Collab19',{}).get('inspirations',0)
        for event in replay.get('events',[]):
            if event.get('source')in members and event['kind']=='buff'and event.get('stat')=='as'and event.get('rule_id','').startswith('traits.DA_IonicSpark19.periodic'):gifts+=1
        p.add_progress('gifts',gifts);p.add_progress('fan_cheers',gifts)
        previous=p.progress.get('collab_inspirations',0);p.add_progress('collab_inspirations',inspirations)
        if 'DA_Collab19'in active:
            interval=int(self.trait_variables(p,'DA_Collab19')['CollabInspirationToCashNum'])
            count=int(p.progress['collab_inspirations']//interval-previous//interval)
            choices=[u.champion for u in members.values()if 'DA_Collab19'in self.unit_traits(u)]
            if choices:
                for _ in range(count):self.acquire(p,self.rng.choice(choices),grant=True)
        if 'DA_Illbeats19' in active:
            # Award at settlement. Source is the killing unit, not each assist.
            for event in replay.get('events', []):
                if event['kind'] != 'death' or event.get('source') not in members:
                    continue
                if not (event.get('target') or '').startswith(f'{1-side}:'):
                    continue
                owner = byid.get(event['source'], {}).get('mechanics', {}).get('traits', {})
                chance = owner.get('DA_Illbeats19', {}).get('gold_chance', 0)
                if chance and self.rng.random() < chance:
                    p.gold += 1 if self.stage <= 4 else 2
        if 'DA_GlitterBomb19'in active:
            v=self.trait_variables(p,'DA_GlitterBomb19');hypers={uid:u for uid,u in members.items()if 'DA_GlitterBomb19'in self.unit_traits(u)}
            takedowns=0;recent={}
            for e in replay.get('events',[]):
                if (e['kind'] == 'damage' and e.get('source') in hypers
                        and (e.get('amount', 0) > 0 or e.get('shield_damage', 0) > 0)):
                    recent.setdefault(e['target'], {})[e['source']] = e['t']
                if e['kind']=='death'and e.get('target','').startswith(str(1-side)+':'):
                    takedowns+=sum(e['t']-t<=v['TakedownTimer']+1e-8 for t in recent.get(e['target'],{}).values())
            hype=(sum(v[str(u.star)+'StarPoints']for u in hypers.values())+takedowns*v['KillsPerPoint'])*v['HypeMult']
            p.add_progress('hype',hype)
            for row in TABLES['hyperpop-rewards']:
                if p.progress['hype']>=row['threshold'] and row['level']>p.progress.get('hype_level',0):self.grant_reward(p,row);p.progress['hype_level']=row['level']
        if 'DA_TrueDamage19'in active:
            v=self.trait_variables(p,'DA_TrueDamage19');side_name=p.progress.get('true_damage_side','A')
            if side_name=='A':
                kills=sum(e['kind']=='death'and e.get('source')in members and 'DA_TrueDamage19'in self.unit_traits(members[e['source']])for e in replay.get('events',[]))
                p.add_progress('bling',kills*v['SideB_BlingGainOnKill']+(v['SideB_BlingGainOnWin']if won else 0))
                p.progress['record_losses']=0
            else:
                if won:p.progress['bling']=p.progress.get('bling',0)*(1-v['SideA_BlingPercentLossOnWin']);p.progress['record_losses']=0
                else:
                    p.progress['record_losses']=p.progress.get('record_losses',0)+1;p.add_progress('bling',v['SideA_BlingGainOnLoss']+v['SideA_RepGainOnLoss']*p.progress['record_losses'])
                p.hp=min(p.max_hp,p.hp+v['SideA_HealEachRound']);self.gain_xp(p,v['SideA_XPGainEachRound'])
            p.add_progress('record_rounds',1)
            if p.progress['record_rounds']%v['RoundsBetweenCashouts']==0:p.choices.append({'kind':'cashout','source':'True Damage','options':['cash_out','keep_rising']})
        elif p.progress.get('record_losses'):
            # Only consecutive player losses with B-Side active advance the bonus.
            p.progress['record_losses'] = 0
        if 'DA_IonicSpark19'in active and active['DA_IonicSpark19']>=7:
            v=self.trait_variables(p,'DA_IonicSpark19');p.add_progress('ionic_performances',1)
            if p.progress['ionic_performances']%v['PerformanceNumRounds']==0:
                p.gold+=self.rng.randint(2,5) # Gold/consumable reward weights are explicitly approximate.
                self.add_item(p,self.rng.choice(COMPONENTS))
