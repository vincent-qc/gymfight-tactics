"""Game/combat adapter. Persistent ownership never depends on surviving combat actors."""
from copy import deepcopy
from types import SimpleNamespace
from env.game.state import CHAMPIONS, ITEMS, SOURCE_TO_ID, AUGMENTS
from env.combat.engine import Combat
from env.combat.augments import CATALOG
from env.combat.items import BARD_HORN, copies
from env.combat.traits import SERAPHINE

CAPPA = 'DA_Artifact_CappaJuice'
PERSISTENT=('permanent_ap_percent','permanent_health','fame','platinum','hype_level','hype','bling','permanent_swords','takedowns')

def captivate_time(replay, side):
    """Use integrated combat time, or merge status intervals in older replays."""
    if 'captivate_seconds' in replay:
        return replay['captivate_seconds'][side]
    last = replay['snapshots'][-1]
    elapsed = [unit.get('mechanics', {}).get('kernel', {}).get('time_captivated', 0)
               for unit in last['units'] if unit.get('team') == 1-side]
    if any(elapsed):
        return round(sum(elapsed), 8)
    end = replay.get('duration', last.get('t', 0))
    intervals = {}
    for event in replay.get('events', []):
        target = event.get('source') if event['kind'] == 'summon_expire' else event.get('target')
        if not str(target).startswith(f'{1-side}:'):
            continue
        t = event.get('t', 0)
        if event['kind'] in ('death', 'summon_expire'):
            if target in intervals:
                intervals[target][-1][1] = min(t, intervals[target][-1][1])
        elif event['kind'] in ('status', 'cc') and event.get('status') == 'captivated':
            spans = intervals.setdefault(target, [])
            stop = min(end, t + event['duration'])
            if spans and t <= spans[-1][1]:
                spans[-1][1] = max(spans[-1][1], stop)
            else:
                spans.append([t, stop])
    return round(sum(max(0, b-a) for spans in intervals.values() for a,b in spans), 8)


class CombatAdapter:
    def combat_board(self,p):
        result=[]
        for slot,u in p.board:
            state=deepcopy(u.state);state['gold']=p.gold
            hats = state.pop('cappa_hats', None)
            if hats and CAPPA in u.items:
                state.setdefault('mechanics', {}).setdefault('items', {}).setdefault('rules', {}).update(hats)
            if u.champion == SERAPHINE:
                state['three_star_count'] = len(self.three_star_champions(p))
            if u.champion == 'DA_Malzahar19':
                state['ensemble_members'] = p.progress.get('ensemble_members', 0)
            if 'DA_Heavenscale19' in CHAMPIONS[u.champion]['traits']:
                state['player_level'] = p.level
            state['hype_level']=p.progress.get('hype_level',0)
            state['hyperpop_hype']=p.progress.get('hype',0)
            if p.progress.get('team_permanent_hp'):
                bonuses=state.setdefault('permanent_bonuses',{});bonuses['max_hp']=bonuses.get('max_hp',0)+p.progress['team_permanent_hp']
            if u.champion in self.collab_roster:state['additional_traits']=['DA_Collab19']
            from env.combat.engine import distance
            count=self.active_traits(p).get('DA_OceanSong19',0);instruments=p.progress.get('instrument_hexes',[])[:2 if count>=5 else 1 if count>=3 else 0]
            empowered=[i for i in range(28)if any(distance((3-i//7,i%7),(3-pos//7,pos%7))<=1 for pos in instruments)]
            p.progress['beach_hexes']=empowered
            state['ocean_song_empowered']=slot in empowered
            heartsteel=self.trait_variables(p,'DA_Heartsteel19');bias_count=heartsteel.get('NumBiases',0)if heartsteel else 0
            biases=p.progress.get('bias_uids',[p.progress.get('bias_uid')])[:int(bias_count)]
            if u.uid in biases:state['heartsteel_upgrade']=True
            selections={}
            for trait in('DA_Heartsteel19','DA_KDA19','DA_TrueDamage19','DA_IonicSpark19','DA_Pentakill19'):
                index=self.trait_effect_index(p,trait)
                if index is not None:selections[trait]=index
            if selections:state['trait_effect_indices']=selections
            if slot in p.progress.get('manager_hexes',[]):state['manager_spotlight']=True
            state['true_damage_side']=p.progress.get('true_damage_side','A')
            result.append({'champion':u.champion,'star':u.star,'position':[slot//7,slot%7],'items':list(u.items),'state':state})
        return result
    def combat_augments(self,p,side):
        indexed={u.uid:f'{side}:{i}'for i,(slot,u)in enumerate(p.board)}
        ids=[u.champion for _,u in p.board];members=[u for _,u in p.board]
        result=[]
        for cid in p.augments:
            rule=CATALOG[cid].get('rule')
            if not rule:continue
            s=p.augment_state[cid];ctx=deepcopy(s.get('combat_context',{}));kind=rule['kind']
            if kind=='dummy'and cid in p.progress.get('dummy_positions',{}):
                slot=p.progress['dummy_positions'][cid];row,col=divmod(slot,7)
                ctx['position']=[3-row,col]if side==0 else[4+row,6-col]
            if kind=='hero':
                # Match prepare_hero's ranking. Same champion and star imply equal base AD.
                candidates=(u for u in members if CHAMPIONS[u.champion]['source_id']==rule['params']['champion'])
                target=max(candidates,key=lambda u:(u.star,len(u.items),indexed[u.uid]),default=None)
                if target:ctx['kills_before']=target.kills
            for required in rule.get('requires',[]):
                if required in ctx:continue
                if required=='level':ctx[required]=p.level
                elif required=='rounds_fought':ctx[required]=p.rounds_fought-s.get('selected_fights',0)
                elif required=='player_health':ctx[required]=max(0,p.hp)
                elif required=='unlockable_ids':ctx[required]=list(self.unlocks)
                elif required=='champion_uid':ctx[required]=indexed.get(s.get('champion_uid'))
                elif required=='bias_uids':ctx[required]=[indexed[uid]for uid in p.progress.get('bias_uids',[p.progress.get('bias_uid')])if uid in indexed]
                elif required=='manager_uids':ctx[required]=[indexed[u.uid]for slot,u in p.board if slot in p.progress.get('manager_hexes',[])]
                elif required=='trait':
                    emblems=[self.emblem_traits[i][0]for i in p.items+[x for u in members for x in u.items]if i in self.emblem_traits]
                    ctx[required]=s.get('trait',emblems[0]if emblems else 'none')
                elif required=='interest_earned':ctx[required]={indexed[u.uid]:s.get('interest_by_unit',{}).get(u.uid,0)for u in members}
                elif required=='combats_fought_by_unit':ctx[required]={indexed[u.uid]:s.get('unit_combats',{}).get(u.uid,0)for u in members}
                elif required in('permanent_health_by_unit','takedowns_by_unit'):ctx[required]={indexed[u.uid]:s.get(required,{}).get(u.uid,0)for u in members}
                elif required=='gifts':ctx[required]=p.progress.get('gifts',0)
                elif required=='executions':ctx[required]=p.progress.get('pentakill_executions',0)
                elif required=='bling':ctx[required]=p.progress.get('bling',0)
                elif required=='side':ctx[required]=p.progress.get('true_damage_side','A')
                elif required=='takedowns':ctx[required]=s.get('takedowns',0)
                elif required=='dummy_health':ctx[required]=s.get('dummy_health',650)
                elif required=='statue_health_fraction':ctx[required]=.5 # Explicit game-level assumption, coverage flags this.
                elif required=='combats_remaining':ctx[required]=s.get('combats_remaining',0)
                else:raise RuntimeError(f'No full-game input adapter for {cid}: {required}')
            # No fielded target means FOURcing has no current team bonus.
            if kind=='fourcing'and ctx.get('champion_uid')not in indexed.values():continue
            result.append({'id':cid,'state':ctx})
        return result
    def fight(self,a,b,ghost=False):
        if not ghost:
            for player,opponent in ((a,b),(b,a)):
                if player.progress.get('pyramid_level',0)>=2:
                    self.spread_pyramid(player,opponent)
        boards=[self.combat_board(a),self.combat_board(b)]
        config={'seed':self.rng.randrange(2**32),'stage':min(10,self.stage),'augments':[self.combat_augments(a,0),self.combat_augments(b,1)],'snapshot_interval':self.snapshot_interval,'domain_randomization':self.domain_randomization}
        if self.priors is not None:
            config['priors'] = self.priors
        replay=self.combat_backend(boards,**config)
        if replay.get('truncated'):raise RuntimeError('Full-game battle backend returned an unfinished fight')
        self.consume_combat(a,replay,0)
        if not ghost:self.consume_combat(b,replay,1)
        return replay
    def consume_combat(self,p,replay,side,pvp=True):
        actors={f'{side}:{i}':u for i,(_,u)in enumerate(p.board)}
        composer = max((u for u in actors.values() if u.champion == 'DA_Malzahar19'),
                       key=lambda u: (u.star, len(u.items)), default=None)
        # The combat runtime already includes the previous fights' takedowns.
        deathbringer = 'DA_DemonVision19_Deathbringer'
        if deathbringer in p.augment_state and 'augment_state' in replay:
            runtime = replay['augment_state'][side].get(deathbringer, {})
            if 'takedowns' in runtime:
                p.augment_state[deathbringer]['takedowns'] = runtime['takedowns']
        last=replay['snapshots'][-1]['units']
        for record in last:
            u=actors.get(record['id'])
            if not u:continue
            mechanics=record.get('mechanics',{});champion=mechanics.get('champion',{})
            if CAPPA in u.items:
                # Only keep hats from permanent copies, after the death penalty.
                rules = mechanics.get('items', {}).get('rules', {})
                keys = (getattr(item, 'state_key', item) for item in copies(u) if item == CAPPA)
                u.state['cappa_hats'] = {k: {'hats': rules[k]['hats']} for k in keys if k in rules}
            # Combat counters start at zero each fight; collect actual generated gold once.
            p.gold+=int(mechanics.get('items',{}).get('gold_estimate',0)+mechanics.get('traits',{}).get('gold_estimate',0)+champion.get('gold_estimate',0)+champion.get('gold_generated',0))
            for key in PERSISTENT:
                if key in champion:u.state[key]=deepcopy(champion[key])
            if pvp:u.rounds_fought+=1
        has_xayah=any(CHAMPIONS[u.champion]['source_id']=='DA_Xayah19'for u in actors.values())
        active=self.active_traits(p);p.progress['first_kill']=None
        p.progress['last_survivors']=sum(record.get('alive',False)and record.get('team')==side and record['id']in actors for record in last)
        enemy_by_id={record['id']:record['champion']for record in last if record.get('team')!=side}
        meep_xp = 0
        for event in replay.get('events',[]):
            u=actors.get(event.get('source'));target=event.get('target','')
            if event['kind']=='damage'and event.get('target')in actors:
                p.add_progress('damage_taken',event.get('amount',0)+event.get('shield_damage',0))
                calc=event.get('calculation',{});p.add_progress('mitigated',max(0,calc.get('pre_mitigation',calc.get('raw',0))-calc.get('before_champion_rule',0)))
            if event['kind']=='damage'and u:
                n=event.get('amount',0)+event.get('shield_damage',0);p.add_progress('damage',n)
                p.add_progress(event.get('damage_type','')+'_damage',n)
                if has_xayah:p.add_progress('xayah_damage',n)
                if u is composer:p.add_progress('malzahar_damage',n)
                if event.get('label')=='pentakill_execute':p.add_progress('pentakill_executions',1)
            elif event['kind'] == 'economy_cast' and u and event.get('item') == BARD_HORN:
                meep_xp += event.get('xp', 0)
            elif (event['kind'] == 'buff' and u and event.get('stat') == 'max_hp'
                  and event.get('rule_id') == 'augments.DA_HeartOfSteel.periodic'):
                state=p.augment_state.get('DA_HeartOfSteel',{}).setdefault('permanent_health_by_unit',{});state[u.uid]=state.get(u.uid,0)+event.get('value',0)
            elif event['kind']=='buff'and u and event.get('stat')=='ad'and event.get('rule_id','').startswith('traits.DA_Manager19.'):
                for cid in('DA_Augment19_Manager_ManagementTrack','DA_Augment19_Manager_ManagementTrackPlus'):
                    if cid in p.augments and self.rng.random()<.5:
                        state=p.augment_state[cid];state['manager_gold']=state.get('manager_gold',0)+1;p.gold+=1
                        if state['manager_gold']>=(20 if cid.endswith('Plus')else 35)and not state.get('paid'):
                            state['paid']=True;self.acquire(p,SOURCE_TO_ID['DA_DrMundo19'],grant=True);self.add_item(p,'DA_WarmogsArmor')
            elif event['kind']=='attack'and u:
                p.add_progress('attacks',1)
                if 'DA_Swiftstriker19'in self.unit_traits(u):p.add_progress('swift_attacks',1)
            elif event['kind']=='cast'and u:
                p.add_progress('mana_spent',event.get('mana_spent',u.state.get('max_mana',CHAMPIONS[u.champion]['base_stats']['max_mana'])))
                if 'DA_GlitterBomb19'in active and 'DA_GlitterBomb19'in CHAMPIONS[u.champion]['traits']:p.add_progress('hyperpop_casts',1)
            elif event['kind']=='death'and target in actors and not actors[target].items and 'DA_GoodForSomethingI'in p.augments:
                if self.rng.random()<.45:p.gold+=1
            elif event['kind']=='death'and u and not target.startswith(str(side)+':'):
                u.kills+=1;p.add_progress('kills',1)
                if p.progress.get('first_kill')is None:p.progress['first_kill']=enemy_by_id.get(target)
                for cid in('DA_MaliciousMonetization','DA_Renegade19_HighRolling'):
                    if cid in p.augments:
                        state=p.augment_state[cid]
                        if cid=='DA_MaliciousMonetization'and self.combat_index-state['selected_combat_round']<2:p.gold+=2
                        if cid=='DA_Renegade19_HighRolling'and 'DA_Renegade19'in self.unit_traits(u)and self.rng.random()<.1625:p.gold+=2 if self.rng.random()<.25 else 1
                if p.augment_state.get('DA_SoloLeveling',{}).get('combats_remaining',0)>0:self.gain_xp(p,1)
                if 'DA_GlitterBomb19'in active:p.add_progress('hyperpop_kills',1)
            elif event['kind'] == 'augment_takedown' and u:
                counts = p.augment_state[event['augment']].setdefault('takedowns_by_unit', {})
                counts[u.uid] = counts.get(u.uid, 0) + 1
            elif pvp and event['kind']=='classical_recruit' and event['team']==side:
                self.acquire(p, event['champion'], grant=True)
        # The training action space has no meep sale. Cash out after combat.
        if pvp and meep_xp:
            self.gain_xp(p, meep_xp)
        seconds = captivate_time(replay, side)
        if seconds:
            p.add_progress('captivate_seconds', seconds)
        if pvp:self.quest_combat(p,replay,side)
        for cid in p.augments:
            s=p.augment_state[cid];history=s.setdefault('unit_combats',{})
            if pvp:
                for u in actors.values():history[u.uid]=history.get(u.uid,0)+1
    def pve_fight(self,p):
        # Public NPC exact values are incomplete; these isolated templates are explicitly approximated.
        stage=self.stage;n=1 if stage==1 and self.round==2 else 2 if stage==1 and self.round==3 else 3 if stage<=2 else 5 if stage in(3,4)else 1
        enemy_cid=SOURCE_TO_ID.get('DA_Ziggs19',next(iter(CHAMPIONS)))
        enemy=[{'champion':enemy_cid,'position':[i//7,i%7]}for i in range(n)]
        boards=[self.combat_board(p),enemy]
        for unit in boards[0]:
            if BARD_HORN in unit['items']:
                unit['state']['bard_horn_disabled'] = True
        combat=Combat(boards,seed=self.rng.randrange(2**32),stage=min(10,stage),snapshot_interval=self.snapshot_interval,domain_randomization=self.domain_randomization,priors=self.priors,augments=[self.combat_augments(p,0),[]])
        health,ad=(140,8)if stage==1 else(450,25)if stage==2 else(500,35)if stage==3 else(650,45)if stage==4 else(3000,80)
        for u in combat.units:
            if u.team!=1:continue
            u.definition=deepcopy(u.definition);u.definition.update(name={1:'Minion',2:'Krug',3:'Wolf',4:'Raptor'}.get(stage,'Dragon'),traits=[],role_source='Attack Fighter')
            u.cid='PVE_'+u.definition['name'];u.stats.update(max_hp=health,ad=ad,armor=20,mr=20,as_=.6,max_mana=0,range=1);u.stats.pop('as_',None);u.stats['as']=.6
            u.base_hp=health;u.base_ad=ad;u.base_as=.6;u.hp=health;u.buffs=[];u.kernel_state={'summon':u.definition['name']};u.traits_state={};u.items_state={};u.champion_state={};u.mana=0
            u.module=SimpleNamespace(PLAN={'passive_only':True,'cast_seconds':0},on_kill=lambda *args:None)
        combat.snapshots=[];combat.capture();replay=combat.run();replay['pve_template']={'stage':stage,'count':n,'health':health,'ad':ad,'status':'approximate'}
        self.consume_combat(p,replay,0,False);return replay
