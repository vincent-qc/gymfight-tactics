"""Seeded combat-only Set 19 hypothesis engine. Python standard library only."""
from __future__ import annotations
import hashlib
import heapq
import importlib
import json
import math
import random
from collections import deque
from pathlib import Path
from env.combat import overtime, timing, domain, reference as reference_rules, augments as augment_rules
from env.combat.state import make_state
from copy import deepcopy
from contextlib import contextmanager
from env.lib.version import model_manifest
from env.combat.patch19_2 import PATCH, STATS

_INHERIT = object()
from env.lib.paths import ROOT
CHAMPIONS = json.loads((ROOT.parent / 'data/rules/champions.data.json').read_text())
for _cid, _stats in STATS.items():
    CHAMPIONS[_cid]["base_stats"].update(_stats)
OFFICIAL_RULES = json.loads((ROOT.parent / 'data/rules/official_rules.data.json').read_text())


from env.lib.hex import cube, distance, landing_key, neighbors, to_global


from env.combat import items, traits as trait_rules
from env.combat import economy
from env.combat.trait import da_virtuosos19 as classical


class Unit:
    mount = None

    @property
    def pos(self):
        return self.mount.pos if self.mount is not None else self._pos

    @pos.setter
    def pos(self, value):
        self._pos = value

    def __init__(self, spec, team, uid, parameters=None):
        cid=spec['champion']
        if cid not in CHAMPIONS:
            matches=[k for k,v in CHAMPIONS.items() if v['name'].lower()==str(cid).lower()]
            if len(matches)!=1:raise ValueError(f'Unknown or ambiguous champion: {cid}. Use canonical id.')
            cid=matches[0]
        self.cid,self.definition,self.team,self.uid=cid,CHAMPIONS[cid],team,uid
        self.star=spec.get('star',1)
        if type(self.star) is not int or self.star not in (1,2,3):raise ValueError('star must be 1, 2 or 3')
        pos=spec['position']
        if not isinstance(pos,list) or len(pos)!=2 or any(type(v) is not int for v in pos) or not 0<=pos[0]<4 or not 0<=pos[1]<7:raise ValueError('position must be local [row 0..3, column 0..6]')
        # Both teams specify row0 at their front, columns from their own viewpoint.
        self.pos=to_global(team,pos)
        self.module=importlib.import_module(f'{__package__}.champions.{self.definition["module"]}')
        self.definition=deepcopy(self.definition)
        self.definition['base_stats'].update(self.module.BASE_STATS_OVERRIDES)
        for key, values in getattr(self.module, 'BASE_STATS_BY_STAR', {}).items():
            self.definition['base_stats'][key] = values[self.star - 1]
        sampled = (parameters or {}).get(cid, {})
        domain.apply_fields(self.definition['base_stats'], sampled, 'stats')
        s=self.definition['base_stats']; h=s['health']
        self.stats={'max_hp':h*1.8**(self.star-1),'ad':s['attack_damage']*1.5**(self.star-1),
          'as':s['attack_speed'],'armor':s['armor'],'mr':s['magic_resist'],'ap':100.,
          'range':s['attack_range'],'max_mana':s['max_mana'],'mana_regen':0.,'crit':.25,
          'crit_mult':1.4,'amp':0.,'durability':0.,'vamp':0.}
        self.base_as=self.stats['as'];self.base_hp=self.stats['max_hp'];self.base_ad=self.stats['ad'];self.hp=self.stats['max_hp'];self.mana=s['starting_mana']
        self.mana_locked_until=0.;self.alive=True;self.shields=[];self.status={};self.buffs=[]
        self.attacks=0;self.casts=0;self.next_action=0.;self.action_kind=None;self.damage=0.;self.target=None
        self.attack_ready_at=0.;self.attack_generation=0
        self.attack_cast_at = 0.
        self.attack_launch_id = None
        self.random_attack = None
        self.items=items.resolve(spec.get('items',[]));self.initial_items=list(self.items)
        self.initial_state=spec.get('state',{})
        if not isinstance(self.initial_state,dict):raise ValueError('state must be a mapping')
        owners=json.loads((ROOT.parent / 'data/rules/counter_owners.data.json').read_text())
        self.mechanics,self.counters=make_state(self.initial_state,owners)
        self.champion_state=self.mechanics['champion']
        self.items_state=self.mechanics['items']
        self.traits_state=self.mechanics['traits']
        self.kernel_state=self.mechanics['kernel']
        if 'base_radius_hex' in sampled:
            radius = sampled['base_radius_hex'] * (1 + .1 * (self.star - 1))
            self.kernel_state.setdefault('targeting_radius_hex', radius)

    @property
    def current_target(self):
        # A random attack does not replace the target for the next spell.
        if self.action_kind == 'attack' and self.random_attack:
            generation, uid = self.random_attack
            if generation == self.attack_generation:
                return uid
        return self.target

    def health_multiplier(self):
        """Factor applied to flat health, excluding grants based on base HP."""
        return (self.items_state.get('hp_multiplier', 1.)
                + self.traits_state.get('hp_multiplier', 1.) - 1
                + self.kernel_state.get('augment_hp_multiplier', 0.))

    def apply_health_gain(self, previous_max):
        # Damage callbacks can grant health before a lethal hit resolves.
        if self.hp > 0:
            self.hp += max(0., self.stat('max_hp') - previous_max)

    def stat(self,key):
        value=self.stats.get(key,0.)
        total=value+sum(b[2] for b in self.buffs if b[1]==key)
        if key in ('armor', 'mr') and 'resist_per_attacker' in self.items_state:
            # Target changes can happen between two queued effects on the same tick.
            count = sum(v.current_target == self.uid for v in self.targeting_roster
                        if v.alive and v.team != self.team)
            total += count * self.items_state['resist_per_attacker'][key]
        # Conversions must see changes made between the holder's turns.
        if key in ('ad', 'ap') and 'resist_conversion' in self.items_state:
            ratio = self.items_state['resist_conversion']
            total += ratio * (self.base_ad * self.stat('armor') / 100 if key == 'ad' else self.stat('mr'))
        if key == 'amp' and 'amp_per_1000_hp' in self.items_state:
            total += self.items_state['amp_per_1000_hp'] * self.stat('max_hp') / 1000
        if key in ('ad','as') and hasattr(self.module, 'converted_stat'):
            total = self.module.converted_stat(self, key, total)
        if key in ('ad', 'ap'):
            # Deathblade and Deathcap amplify gains, including their own stats.
            base = self.base_ad if key == 'ad' else 100.
            extra = self.items_state.get(key + '_multiplier', 1.) - 1.
            total += max(0., total - base) * extra
        if key == 'max_hp':
            total *= self.health_multiplier()
            total += self.base_hp * self.items_state.get('base_hp_percent', 0.)
            if not self.kernel_state.get('summon'):
                multiplier = self.kernel_state.get(
                    'augment_champion_hp_multiplier', getattr(self.module, 'BONUS_HEALTH_MULTIPLIER', 1.))
                total += max(0., total - self.base_hp) * (multiplier - 1.)
            # A flat drain is applied after gains and survives temporary health expiry.
            total = max(1., total - self.stats.get('health_drained', 0.))
        if 'stat_factors' in self.traits_state:
            total *= self.traits_state['stat_factors'].get(key, 1.)
        return total

    def snapshot(self):
        return {'id':self.uid,'champion':self.cid,'team':self.team,'star':self.star,
          'position':list(self.pos),'alive':self.alive,'hp':round(self.hp,3),
          'max_hp':round(self.stat('max_hp'),3),'mana':round(self.mana,3),
          'shield':round(sum(s[1] for s in self.shields),3),'items':list(self.items),
          'status':dict(self.status),'counters':deepcopy(dict(self.counters)),'mechanics':deepcopy(self.mechanics),'target':self.current_target,
          'attacks':self.attacks,'casts':self.casts,'damage_dealt':round(self.damage,3),
          'stats':{k:round(self.stat(k),5) for k in self.stats}}


class Combat:
    def __init__(self,boards,seed=0,dt=.05,max_time=45,snapshot_interval=.25,traits=True,stage=2,augments=None,domain_randomization=False,item_events=None,attack_cast_lock='normal',priors=None):
        if not isinstance(boards,list) or len(boards)!=2:raise ValueError('Provide exactly two boards')
        for x in (dt,max_time,snapshot_interval):
            if isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) or x<=0:raise ValueError('timings must be finite positive numbers')
        if not .01<=dt<=.25 or max_time>180 or snapshot_interval<dt:raise ValueError('Use dt .01..25, max_time <=180 and snapshot_interval >=dt')
        if sum(len(b) for b in boards)>56:raise ValueError('At most 56 initial combatants')
        if type(stage) is not int or not 1<=stage<=10:raise ValueError('stage must be an integer 1..10')
        if type(domain_randomization) is not bool:raise ValueError('domain_randomization must be a boolean')
        self.domain_randomization=domain_randomization
        if attack_cast_lock not in ('normal', 'half_recovery', 'none'):
            raise ValueError('attack_cast_lock must be normal, half_recovery or none')
        self.attack_cast_lock = attack_cast_lock
        if priors is not None and not domain_randomization:
            raise ValueError('Combat priors require domain_randomization=True')
        self.parameter_values = domain.overrides(seed, priors) if priors is not None else {}
        if attack_cast_lock != 'normal' and any('recovery_fraction' in v for v in self.parameter_values.values()):
            raise ValueError('Choose either a recovery prior or a global attack lock')
        self.augment_params = augment_rules.sampled_params(self.parameter_values)
        self.stage=stage
        self.augments=augment_rules.resolve(augments)
        self.input_boards=deepcopy(boards)
        self.rng=random.Random(seed);self.seed=seed;self.dt=dt;self.max_time=min(max_time,overtime.END);self.interval=snapshot_interval
        self.captivate_seconds = [0., 0.]
        self.captivators = [[], []]
        self.painters = [[], []]
        self.resist_auras = [{}, {}]
        self.decaying_shields = []
        self.classical_misses = [0, 0]
        self._overtime_stacks=0
        self.t=0.;self.units=[];self.queue=[];self.serial=0;self.events=[];self.snapshots=[]
        self._rule_id=None;self._parent_event_id=None;self._actor=None;self._damage_depth=0
        self.model_config={'dt':dt,'max_time':self.max_time,'snapshot_interval':snapshot_interval,'traits':traits,'stage':stage,'domain_randomization':domain_randomization}
        if priors is not None:
            self.model_config['priors'] = deepcopy(priors)
        if attack_cast_lock != 'normal':
            self.model_config['attack_cast_lock'] = attack_cast_lock
        if any(self.augments):self.model_config['augments']=deepcopy(self.augments)
        self.item_events = items.schedule(boards, item_events, self.max_time)
        if self.item_events:
            self.model_config['item_events'] = deepcopy(self.item_events)
        self.manifest=model_manifest(self.model_config)
        for team,board in enumerate(boards):
            occupied=set()
            for local_index,spec in enumerate(board):
                u=Unit(spec,team,f'{team}:{local_index}',self.parameter_values)
                if u.pos in occupied:raise ValueError('Duplicate occupied hex on team')
                occupied.add(u.pos);self.units.append(u)
        economy.initialize(self)
        self.domain=domain.sample(seed,self.units,self.parameter_values) if domain_randomization else {}
        self.attack_recovery = {**timing.RECOVERY_FRACTIONS, **self.domain.get('recovery_fraction', {})}
        self.assumptions={'champions':sorted({u.cid for u in self.units}),'items':sorted({i for u in self.units for i in u.items}),'traits_enabled':traits}
        augment_rules.prepare(self)
        for u in list(self.units):items.start(self,u)
        if traits:
            from env.combat.traits import apply_traits
            apply_traits(self)
        for u in list(self.units):
            u.hp=u.stat('max_hp')
            self.invoke(u,'on_start')
            if 'Fighter' in u.definition['role_source']:
                with self.rule('kernel.roles.fighter'):
                    self.buff(u,'as',u.base_as*{1:0.,2:.05,3:.1,4:.2}.get(stage,.3))
        augment_rules.start(self)
        for u in self.units:
            if u.items:
                items.dispatch('combat_start', self, u)
            initial=u.initial_state
            if 'hp' in initial:
                hp=initial['hp']
                if isinstance(hp,bool) or not isinstance(hp,(int,float)) or not math.isfinite(hp) or not 0<=hp<=u.stat('max_hp'):raise ValueError('state.hp outside valid health range')
                u.hp=hp;u.alive=hp>0
            if 'mana' in initial:
                mana=initial['mana']
                if isinstance(mana,bool) or not isinstance(mana,(int,float)) or not math.isfinite(mana) or not 0<=mana<=u.stat('max_mana'):raise ValueError('state.mana outside valid range')
                u.mana=mana
        for u in self.units:
            if u.alive and u.items:
                items.dispatch('on_team_ready', self, u)
            if u.alive and u.target is None:
                candidates=self.nearest(u,role_priority=True)
                if candidates:u.target=candidates[0].uid
        # Freeze the opening geometry before either side takes a step.
        self.wait_for_approach = {
            u.uid for u in self.units if u.alive and u.stat('range') > 1
            and any(self.center_distance(u.pos, v.pos) <= self.ranged_reach(u, v)
                    + self.domain.get('opening_approach_hex', {}).get(u.cid, domain.OPENING_APPROACH_HEX)
                    for v in self.enemies(u))
        }
        self.capture()

    @contextmanager
    def rule(self,rule_id,parent_event_id=_INHERIT):
        previous=self._rule_id,self._parent_event_id
        self._rule_id=rule_id
        if parent_event_id is not _INHERIT:self._parent_event_id=parent_event_id
        try:yield
        finally:self._rule_id,self._parent_event_id=previous

    @contextmanager
    def actor(self,u):
        previous=self._actor;self._actor=u
        try:yield
        finally:self._actor=previous

    _hit_health = None

    def hit_health(self, unit):
        if self._hit_health and self._hit_health[0] is unit:
            return self._hit_health[1]
        return unit.hp, unit.stat('max_hp')

    @contextmanager
    def hit_reactions(self, target, event):
        # Retaliation can start another hit before the first hit's defenses run.
        previous = self._hit_health
        self._hit_health = target, (target.hp, target.stat('max_hp'))
        try:
            with self.rule(self._rule_id, event):
                yield
        finally:
            self._hit_health = previous

    def invoke(self,u,hook,*args):
        with self.rule(f'champions.{u.cid}.{hook}'),self.actor(u):
            handled,result=augment_rules.hero_override(self,u,hook,*args)
            return result if handled else getattr(u.module,hook)(self,u,*args)

    def emit(self,kind,source=None,target=None,**values):
        event_id=len(self.events)
        self.events.append({'id':event_id,'t':round(self.t,5),'kind':kind,
                            'rule_id':self._rule_id or f'kernel.{kind}',
                            'parent_event_id':self._parent_event_id,
                            'source':source.uid if source else None,
                            'target':target.uid if target else None,**values})
        return event_id

    def living(self,team):return [u for u in self.units if u.team==team and u.alive]
    def enemies(self,u):return self.living(1-u.team)
    def allies(self,u):return self.living(u.team)

    def enemies_in_radius(self, u, radius):
        """Select one pulse's victims before a takedown can move the caster."""
        return [v for v in self.enemies(u) if distance(u.pos, v.pos) <= radius]

    def nearest(self,u,for_attack=False,role_priority=False):
        # Lethal hits can trigger another targeting decision before death resolves.
        candidates = [v for v in self.enemies(u) if v.hp > 0 and v.status.get('untargetable', 0) <= self.t
                      and (not for_attack or v.status.get('attack_untargetable', 0) <= self.t)]
        def key(v):
            if not role_priority or not reference_rules.POLICY['rules']['role_target_priority']:
                return distance(u.pos,v.pos),domain.target_key(self,u,v)
            role=v.definition['role_source']
            priority=0 if 'Tank' in role else 2 if 'Assassin' in role else 1
            surface=max(0.,self.center_distance(u.pos,v.pos)-self.targeting_radius(v))
            return distance(u.pos,v.pos),priority,surface,domain.target_key(self,u,v)
        return sorted(candidates,key=key)

    def basic_attack_targets(self, u, *, role_priority=True):
        # Only redirect new attacks. Spells and committed hits keep their targets.
        candidates = self.nearest(u, for_attack=True, role_priority=role_priority)
        preferred = [v for v in candidates if v.status.get('attack_deprioritized', 0) <= self.t]
        return preferred or candidates

    def later(self, delay, fn, *, boundary=False):
        rule_id,parent,actor=self._rule_id,self._parent_event_id,self._actor
        def execute():
            with self.rule(rule_id,parent),self.actor(actor):fn()
        self.serial += 1
        order = (not boundary, self.serial)
        due = round(self.t + max(delay, self.dt), 8)
        heapq.heappush(self.queue, (due, order, execute))
        return order

    def repeat(self, period, fn, delay=None):
        """Keep the original cadence across late steps. Return False from fn to stop."""
        deadline = self.t + (period if delay is None else delay)

        def tick():
            nonlocal deadline
            if fn() is False:
                return
            deadline += period
            self.later(deadline - self.t, tick)

        self.later(deadline - self.t, tick)

    def current_gold(self,team):return economy.current(self,team)
    def set_gold(self,team,gold):economy.set_bank(self,team,gold)
    def unit_snapshot(self, u):
        snapshot = u.snapshot()
        for key in self.resist_auras[u.team]:
            until = self.debuff_until(u, key)
            if until > self.t:
                snapshot['status'][key] = until
            else:
                snapshot['status'].pop(key, None)
        if u.alive and self.paint_vulnerability(u):
            snapshot['status']['vulnerable'] = max(self.max_time, u.status.get('vulnerable', 0))
        until = classical.captivated_until(self, u)
        if u.alive and until > self.t:
            snapshot['status']['captivated'] = until
        return snapshot

    def capture(self):self.snapshots.append({'t':round(self.t,5),'overtime':overtime.state(self.t),'units':[self.unit_snapshot(u) for u in self.units]})
    def attack_speed(self,u,t=None):
        state=overtime.state(self.t if t is None else t)
        slow=1-self.status_strength(u,'slow',.3,self.t if t is None else t)
        if 'attack_speed_lock' in u.items_state:return max(.1,min(5,u.items_state['attack_speed_lock']))
        return max(.1,min(5,u.stat('as')*state['attack_speed_multiplier']*slow))
    def sync_overtime(self):
        state=overtime.state(self.t)
        if state['stacks']==self._overtime_stacks:return
        previous_time=self.t-self.dt
        old=overtime.state(previous_time)
        if self._overtime_stacks==0:self.emit('overtime_start')
        launch_scales = {}
        for u in self.units:
            if not u.alive:continue
            pending_attack = u.action_kind == 'attack' or u.attack_ready_at > self.t
            if pending_attack:
                old_speed = self.attack_speed(u, previous_time)
            if state['cc_immune']:
                for key in overtime.CC_STATUSES:
                    if key in getattr(u.module,'INTRINSIC_STATUSES',()):continue
                    u.status.pop(key,None)
            # Launch, action unlock and cooldown share the same attack clock.
            if pending_attack:
                scale = old_speed / self.attack_speed(u)
                if u.action_kind == 'attack' and u.next_action > self.t:
                    u.next_action = self.t + (u.next_action - self.t) * scale
                    if u.attack_cast_at > self.t:
                        u.attack_cast_at = self.t + (u.attack_cast_at - self.t) * scale
                if u.attack_ready_at > self.t:
                    u.attack_ready_at = self.t + (u.attack_ready_at - self.t) * scale
                if u.attack_launch_id is not None:
                    launch_scales[u.attack_launch_id] = scale
            if u.action_kind=='move' and u.next_action>self.t:
                u.next_action=self.t+(u.next_action-self.t)*old['movement_multiplier']/state['movement_multiplier']
        if launch_scales:
            for i, (due, serial, fn) in enumerate(self.queue):
                if serial in launch_scales and due > self.t:
                    due = self.t + (due - self.t) * launch_scales[serial]
                    self.queue[i] = (due, serial, fn)
            heapq.heapify(self.queue)
        if state['cc_immune'] and not old['cc_immune']:self.emit('overtime_cc_immunity')
        self._overtime_stacks=state['stacks']
        self.emit('overtime_stack',**state)

    def buff(self,u,key,value,duration=None):
        if not u.alive:return
        if self._rule_id and self._rule_id.startswith('traits.DA_Manager19.'):
            value*=u.kernel_state.get('augment_manager_multiplier',1.)
        if duration is None:u.stats[key]=u.stats.get(key,0)+value
        else:u.buffs.append((self.t+duration,key,value))
        self.emit('buff',u,stat=key,value=value,duration=duration)
    def grant_max_health(self, u, amount, duration=None):
        before = u.stat('max_hp')
        self.buff(u, 'max_hp', amount, duration)
        u.apply_health_gain(before)

    def received_heal_shield_multiplier(self,u):
        return u.items_state.get('heal_shield_received_multiplier',1.)*u.traits_state.get('heal_shield_received_multiplier',1.)

    def shield(self,u,value,duration=4,*,decay=False,spell=False,cap=None):
        if u.alive:
            value=items.modify_shield(self,u,max(0,value),duration)*self.received_heal_shield_multiplier(u)*overtime.state(self.t)['healing_shield_multiplier']
            if cap is not None:
                value = min(value, cap)
            u.kernel_state['shielding_received']=u.kernel_state.get('shielding_received',0)+value
            shield = [self.t + duration, value]
            u.shields.append(shield)
            if spell:
                cast = u.kernel_state.get('cast_timing')
                if cast and cast['pending_effect'] and cast['mode'] == 'shield':
                    cast['shields'].append(shield)
            if decay and duration > 0:
                self.decaying_shields.append((u, shield, value, duration))
            self.emit('shield',u,amount=value,duration=duration)
    def heal(self,u,value,source=None):
        if not u.alive or u.hp <= 0:return 0
        value=max(0,value)*(1-self.status_strength(u,'wound',.33))*self.received_heal_shield_multiplier(u)*overtime.state(self.t)['healing_shield_multiplier']
        applied=min(value,max(0,u.stat('max_hp')-u.hp));u.hp+=applied
        u.kernel_state['healing_received']=u.kernel_state.get('healing_received',0)+applied
        self.emit('heal',source or u,u,amount=round(applied,4))
        if applied:
            if u.items:
                items.dispatch('on_heal', self, u)
            trait_rules.dispatch('on_heal', self, u)
        augment_rules.after_heal(self,u,max(0,value-applied))
        return applied
    def gain_mana(self,u,amount,source=None,reason='effect',ignore_lock=False):
        timing.refresh_mana_lock(self,u)
        if not u.alive or u.stat('max_mana')<=0:return 0.
        if not ignore_lock and self.t<u.mana_locked_until:return 0.
        if self._rule_id and self._rule_id.startswith('traits.DA_Manager19.'):
            amount*=u.kernel_state.get('augment_manager_multiplier',1.)
        amount=max(0,amount)
        if reason != 'starting_mana':
            amount *= u.items_state.get('mana_gain_multiplier', 1.)
        maximum=u.stat('max_mana');before=u.mana
        trigger=reference_rules.mana_trigger(self)
        eligible=reason!='tank_damage' and reference_rules.POLICY['rules']['mana_overflow']
        same_trigger=u.kernel_state.get('mana_fill_trigger')==trigger
        applied=min(amount,max(0,maximum-before));u.mana=min(maximum,before+applied)
        if eligible and before<maximum and u.mana>=maximum:
            u.kernel_state['mana_fill_trigger']=trigger;same_trigger=True
        excess=max(0,amount-applied)
        if eligible and same_trigger and excess>1e-9:
            u.kernel_state['mana_overflow_bank']=u.kernel_state.get('mana_overflow_bank',0)+excess
            self.emit('mana_overflow',source or u,u,amount=excess,reason=reason)
        if applied:self.emit('mana',source or u,u,amount=applied,reason=reason)
        return applied

    def paint_vulnerability(self, u):
        for painter in self.painters[1 - u.team]:
            if painter.alive and list(u.pos) in painter.champion_state.get('painted_hexes', ()):
                return painter.module.PAINT_VULNERABILITY
        return 0.

    def resist_aura(self, holder, key, radius):
        sources = self.resist_auras[1 - holder.team].setdefault(key, {})
        sources[holder] = max(radius, sources.get(holder, 0))
        # Keep the periodic status events for replays. Actual coverage follows movement.
        for target in self.enemies(holder):
            if distance(holder.pos, target.pos) <= radius:
                self.cc(target, key, 1.05, aura=True)

    def in_resist_aura(self, unit, key):
        sources = self.resist_auras[unit.team].get(key)
        return bool(sources) and any(holder.alive and distance(unit.pos, holder.pos) <= radius
                                     for holder, radius in sources.items())

    def debuff_until(self, unit, key):
        if key not in self.resist_auras[unit.team]:
            return unit.status.get(key, 0)
        records = unit.kernel_state.get('status_effects', {}).get(key, ())
        timed = max((r['until'] for r in records), default=0)
        return max(timed, round(self.t + 1.05, 8)) if self.in_resist_aura(unit, key) else timed

    def status_strength(self,u,key,default,t=None):
        t=self.t if t is None else t
        ground = self.paint_vulnerability(u) if key == 'vulnerable' else 0.
        if key in self.resist_auras[u.team]:
            ground = .3 if self.in_resist_aura(u, key) else 0.
            default = 0.
        if u.status.get(key,0)<=t:return ground
        values=[r['magnitude'] for r in u.kernel_state.get('status_effects',{}).get(key,[]) if r['until']>t]
        return max(ground, max(values, default=default))

    def cc_immune(self, u):
        return u.status.get('immune', 0) > self.t or self.t >= overtime.CC_IMMUNITY

    def cc(self,u,key,duration,source=None,magnitude=None,*,aura=False):
        source=source or self._actor
        if not u.alive or duration<=0:return False
        if not items.filter_status(self,u,key):return False
        if key in overtime.CC_STATUSES:
            if self.cc_immune(u):return False
            duration*=overtime.state(self.t)['cc_duration_multiplier']
        until = round(self.t + duration, 8)
        u.status[key]=max(u.status.get(key,0),until)
        if key in ('stun','disarm') and u.action_kind=='attack' and self.t + 1e-8 < u.next_action:
            u.attack_generation+=1
        if not aura and key in ('shred', 'sunder') and magnitude is None:
            magnitude = .3
        if magnitude is not None:
            records=u.kernel_state.setdefault('status_effects',{}).setdefault(key,[])
            records[:]=[r for r in records if r['until']>self.t]
            records.append({'until':until,'magnitude':max(0,min(1,magnitude))})
        self.emit('status',source,u,status=key,duration=duration,magnitude=magnitude)
        if key=='stun' and source:items.on_stun(self,source,u)
        return True

    def nonlethal_damage(self,source,target,value,label='deferred_damage'):
        if not target.alive or target.status.get('invulnerable', 0) > self.t:return 0.
        lost=min(max(0,value),max(0,target.hp-1));target.hp-=lost;source.damage+=lost
        event = self.emit('damage',source,target,amount=lost,damage_type='true',label=label,post_mitigation=True,nonlethal=True)
        if lost:
            # Health thresholds respond immediately, without counting a second hit.
            with self.hit_reactions(target, event):
                augment_rules.damaged(self, target)
                items.dispatch('on_deferred_damage', self, target, source, lost)
                trait_rules.dispatch('on_deferred_damage', self, target, source, lost)
        return lost

    def execute(self,source,target,label='execute'):
        if not target.alive or target.status.get('invulnerable', 0) > self.t:return 0.
        lost=target.hp;target.hp=0;source.damage+=lost
        self.emit('damage',source,target,amount=lost,damage_type='true',label=label,bypass_mitigation=True)
        self.die(target,source)
        if not target.alive:augment_rules.on_execute(self,source,target,label)
        return lost

    def apply_burn(self,source,target,rate,duration):
        if not items.filter_status(self, target, 'burn'):
            return
        self.cc(target,'wound',duration,source=source,magnitude=.33)
        # One tick stream per victim. A weaker refresh must never extend a
        # stronger burn or attribute its later damage to the wrong attacker.
        stream = target.kernel_state.get('burn')
        # A late frame can process a refresh just before a still-owed tick.
        running = stream and any(b['until'] + 1e-8 >= min(self.t, stream['next_tick'])
                                 for b in stream['effects'].values())
        if not running:
            stream = target.kernel_state['burn'] = {'effects': {}}
        burns = stream['effects']
        key = f'{source.uid}:{rate}'
        expiry = max(self.t + duration, burns.get(key, {}).get('until', 0))
        burns[key] = {'rate': rate, 'source': source.uid, 'until': expiry}
        if running:
            return

        def tick(deadline):
            if not target.alive or target.kernel_state.get('burn') is not stream:
                return
            for key in list(burns):
                if deadline > burns[key]['until'] + 1e-8:
                    del burns[key]
            if not burns:
                target.kernel_state.pop('burn')
                return
            active = max(burns.values(), key=lambda b: b['rate'])
            owner = next(u for u in self.units if u.uid == active['source'])
            self.damage(owner, target, target.stat('max_hp') * active['rate'], 'true', proc=False, label='burn')
            schedule(deadline + 1)

        def schedule(deadline):
            # Pay the preceding interval before a same-time hit can replace its owner.
            stream['next_tick'] = deadline
            self.later(deadline - self.t, lambda: tick(deadline), boundary=True)
        schedule(self.t + 1)

    def dot(self, source, target, total, duration, kind='magic', *, interval=1.):
        ticks = max(1, math.ceil(duration / interval))
        amount = total / ticks

        def pulse():
            self.damage(source, target, amount, kind, proc=False, label='dot')

        for i in range(1, ticks + 1):
            self.later(i * interval, pulse)

    def damage(self,source,target,value,kind='physical',proc=True,label='ability',resist_ignore=0.,armor_ignore=0.,mr_ignore=0.,can_crit=None,crit_result=None):
        if not target.alive or target.hp <= 0:return 0.
        owners={id(u):u for u in (source,target)}
        keys=('last_damage_kind','last_damage_label','last_attack_critical','fatal_overkill','ricochet_base')
        saved={key:{k:u.kernel_state[k] for k in keys if k in u.kernel_state} for key,u in owners.items()}
        for u in owners.values():
            u.kernel_state.update(last_damage_kind=kind,last_damage_label=label,fatal_overkill=0.)
        self._damage_depth+=1
        try:
            return self._damage(source,target,value,kind,proc,label,resist_ignore,armor_ignore,mr_ignore,can_crit,crit_result)
        finally:
            self._damage_depth-=1
            if self._damage_depth:
                for key,u in owners.items():
                    for name in keys:u.kernel_state.pop(name,None)
                    u.kernel_state.update(saved[key])

    def _damage(self,source,target,value,kind,proc,label,resist_ignore,armor_ignore,mr_ignore,can_crit,crit_result):
        if target.status.get('invulnerable',0)>self.t:return 0.
        if hasattr(target.module, 'before_damage') and not target.kernel_state.get('summon'):
            self.invoke(target, 'before_damage')
        raw=value
        if label == 'augment_redirect':
            # The original hit already includes all outgoing modifiers.
            amplifier = ot_multiplier = 1.
        else:
            if hasattr(source.module, 'outgoing_multiplier'):
                value *= source.module.outgoing_multiplier(source, target)
            value=items.modify_outgoing_damage(self,source,target,max(0,value),kind,label)
            amplifier = 1 + source.stat('amp') + items.damage_amp(self, source, target)
            amplifier -= self.status_strength(source, 'weaken_amp', .1)
            ot_multiplier=overtime.state(self.t)['damage_multiplier']
            value=max(0,value)*max(0,amplifier)*ot_multiplier
            value*=1-self.status_strength(source,'weaken',.1)
            value*=1-classical.reduction(self,source)
        value*=1+self.status_strength(target,'vulnerable',.1)
        eligible=(label=='attack' or label in ('ability','passive') and (items.has(source,'infinityedge','jeweledgauntlet') or (source.traits_state.get('ability_crit') or source.kernel_state.get('augment_precision')))) if can_crit is None else can_crit
        critical = crit_result if crit_result is not None else bool(eligible and self.rng.random() < max(0, min(1, source.stat('crit'))))
        # Official 13.23 reverted excess-crit conversion to one half.
        crit_multiplier=source.stat('crit_mult')+max(0,source.stat('crit')-1)*.5
        if critical:
            crit_multiplier += items.critical_bonus(self, source)
            value *= crit_multiplier
        if label == 'attack' or (label in ('ability', 'passive') and source.kernel_state.get('replacement_attack')):
            source.kernel_state['last_attack_critical'] = critical
        # A bounce carries the original crit roll, then resolves modifiers against its own target.
        source.kernel_state['ricochet_base'] = raw * crit_multiplier if critical else raw
        pre_mitigation=value
        resist=target.stat('armor' if kind=='physical' else 'mr');base_resist=resist
        resist*=1-self.status_strength(target,'sunder' if kind=='physical' else 'shred',.3)
        penetration=max(resist_ignore,armor_ignore if kind=='physical' else mr_ignore)
        if not 0<=penetration<=1:raise ValueError('resistance ignore must be 0..1')
        if resist>0:resist*=1-penetration
        resist_multiplier=1 if kind=='true' else 100/(100+resist) if resist>=0 else 2-100/(100-resist)
        value*=resist_multiplier
        durability_multiplier=1-min(.9,max(0,target.stat('durability')))
        value*=durability_multiplier
        if label=='ability':value*=1-target.traits_state.get('ability_damage_reduction',0.)
        if 'Assassin' in target.definition['role_source'] and target.current_target!=source.uid:value*=.85
        before_champion_rule=value
        value=max(0,self.invoke(target,'modify_incoming_damage',value)) if not target.kernel_state.get('summon') else value
        after_champion_rule=value
        value=items.modify_incoming_damage(self,target,source,value,kind,label)
        value=augment_rules.incoming(self,target,source,value,label)
        # Only the damage left on this target can become deferred damage.
        if value > 0 and target.items:
            value = items.modify_incoming_damage(self, target, source, value, kind, label, hook='defer_damage')
        before_shields=value
        for shield in sorted(target.shields):
            take=min(shield[1],value);shield[1]-=take;value-=take
        hp_before=target.hp
        lost=min(target.hp,max(0,value));target.hp-=lost
        absorbed=before_shields-value
        dealt=lost+absorbed;source.damage+=dealt
        target.kernel_state['fatal_overkill']=max(0,value-hp_before)
        if dealt:
            target.kernel_state.setdefault('damage_contributors',{})[source.uid]=self.t
        if 'Tank' in target.definition['role_source'] and before_shields>0:
            # Current secondary references disagree on cap and post share; policy remains explicit.
            self.gain_mana(target,min(42.5,pre_mitigation*.01+before_shields*.03),source,reason='tank_damage')
        damage_event=self.emit('damage',source,target,amount=round(lost,4),shield_damage=round(absorbed,4),damage_type=kind,label=label,
            calculation={'raw':raw,'pre_mitigation':pre_mitigation,'amplifier':amplifier,'overtime_multiplier':ot_multiplier,
                'critical':critical,'crit_multiplier':crit_multiplier if critical else 1,
                'base_resistance':base_resist,'effective_resistance':resist,'resistance_multiplier':resist_multiplier,
                'resistance_ignore':penetration,'durability_multiplier':durability_multiplier,
                'before_champion_rule':before_champion_rule,'after_champion_rule':after_champion_rule,
                'incoming_rule_id':f'champions.{target.cid}.modify_incoming_damage',
                'after_item_rules':before_shields,'shield_absorbed':absorbed,'hp_before':hp_before,'hp_after':target.hp,
                'overkill':max(0,value-lost)})
        with self.hit_reactions(target, damage_event):
            if critical:
                items.on_critical(self,source,target)
                if hasattr(source.module,'on_critical'):self.invoke(source,'on_critical',target)
            if dealt:
                augment_rules.damaged(self,target)
                if source.stat('vamp')>0:self.heal(source,dealt*source.stat('vamp'),source)
                augment_rules.after_damage(self,source,target,dealt,label)
                items.on_damage(self,source,target,dealt,label)
                if proc:trait_rules.on_damage(self,source,target,dealt,label)
                items.on_damaged(self,target,source,dealt)
                trait_rules.on_damaged(self,target,source,dealt)
                # Retaliation uses the holder's updated health, defenses and omnivamp.
                if label == 'attack' and target.items:
                    items.dispatch('on_attacked', self, target)
                if hasattr(target.module,'on_damaged'):self.invoke(target,'on_damaged',source,dealt,label)
            if lost and target.alive:
                from env.combat.trait.da_pentakill19 import finish_hit
                finish_hit(self,source,target)
            if target.hp<=0 and target.alive:self.die(target,source)
        return dealt
    def die(self,u,killer):
        if not u.alive:return
        if not u.kernel_state.get('summon') and self.invoke(u,'on_death'):return
        # Death blasts can trigger another death before the first hook returns.
        # Remove this unit from targeting and damage resolution during that chain.
        u.alive=False
        if items.on_death(self,u):
            u.alive=True
            return
        u.hp=0;death_event=self.emit('death',killer,u)
        with self.rule('kernel.death',death_event):
            trait_rules.dispatch('on_death', self, u)
            with self.rule('traits.DA_Virtuosos19.on_enemy_death', death_event):
                classical.on_enemy_death(self, u)
            # Use the same damage-credit proxy for item and augment takedowns.
            contributors = u.kernel_state.get('damage_contributors', {})
            credited = [v for v in self.enemies(u) if not v.kernel_state.get('summon')
                        and (v is killer or v.uid in contributors)]
            augment_rules.on_death(self,u,killer,credited)
            for v in credited:
                if v.items:
                    items.dispatch('on_takedown', self, v, u)
            if killer is not None:
                items.on_kill(self,killer,u)
                self.invoke(killer,'on_kill',u)
            for enemy in list(self.units):
                if enemy.team == u.team or enemy.kernel_state.get('summon'):
                    continue
                if hasattr(enemy.module, 'on_enemy_death') and (
                        enemy.alive or getattr(enemy.module, 'PERSIST_ON_ENEMY_DEATH', False)):
                    self.invoke(enemy, 'on_enemy_death', u)
            for ally in list(self.living(u.team)):
                items.on_ally_death(self,ally,u)
                trait_rules.on_ally_death(self,ally,u)
    @staticmethod
    def targeting_radius(unit):
        # Estimated in adjacent-hex widths. Ignore malformed state overrides.
        default = .25 * (1 + .1 * (unit.star - 1))
        radius = unit.kernel_state.get('targeting_radius_hex', default)
        return radius if type(radius) in (int, float) and math.isfinite(radius) and radius >= 0 else default

    @staticmethod
    def center_distance(pos, other):
        return math.sqrt(sum((a - b) ** 2 for a, b in zip(cube(pos), cube(other))) / 2)

    def ranged_reach(self, u, victim):
        bonus = self.domain.get('ranged_reach_bonus_hex', {}).get(u.cid, domain.RANGED_REACH_BONUS)
        return u.stat('range') + self.targeting_radius(u) + self.targeting_radius(victim) + bonus

    def attack_reaches(self, u, pos, victim):
        # CORE-ranged-reach estimates ranged basic attack reach between unit edges.
        reach = u.stat('range')
        if reach <= 1:
            return distance(pos, victim.pos) <= reach
        return self.center_distance(pos, victim.pos) <= self.ranged_reach(u, victim)

    def pull_on_acquisition(self, u, target):
        # The tooltip does not specify cadence. Try once per new primary target.
        if u.items_state.get('last_pull_target') == target.uid:
            return
        u.items_state['last_pull_target'] = target.uid
        if distance(u.pos, target.pos) <= 1 or self.cc_immune(target):
            return
        occupied = {v.pos for v in self.units if v.alive}
        free = set(neighbors(u.pos)) - occupied
        if free:
            old = target.pos
            target.pos = min(free, key=lambda cell: landing_key(u.team, old, cell))
            self.emit('move', target, position=list(target.pos), previous=list(old),
                      reason='indomitable', pulled_by=u.uid)

    def move(self,u,target):
        if u.mount is not None or u.status.get('root',0)>self.t:return
        occupied={v.pos for v in self.units if v.alive and v is not u}
        todo=deque([(u.pos,[])]);seen={u.pos};best=None
        while todo:
            pos,path=todo.popleft()
            if pos!=u.pos and self.attack_reaches(u,pos,target):
                best=path[0];break
            # Among shortest paths prefer steps closer to the target in world space.
            goal=cube(target.pos)
            for n in sorted(neighbors(pos, u.team),key=lambda cell:sum((a-b)**2 for a,b in zip(cube(cell),goal))):
                if n not in seen and n not in occupied:seen.add(n);todo.append((n,path+[n]))
        if best is not None:
            old=u.pos;u.pos=best;self.emit('move',u,position=list(best),previous=list(old))
        speed = overtime.state(self.t)['movement_multiplier'] * u.items_state.get('move_speed_multiplier', 1.)
        u.next_action=self.t+self.domain.get('step_seconds', {}).get(u.cid, .25)/speed
        u.action_kind = 'move'
    def summon(self,owner,name,hp=500,ad=40,*,position=None,identity=None,team=None):
        if len(self.units)>=100:return
        if owner is None and (team not in (0,1) or identity is None or position is None):
            raise ValueError('Independent summons need a team, identity and position')
        occupied={u.pos for u in self.units if u.alive}
        origin = owner.pos if owner is not None else position
        acting_team = owner.team if owner is not None else team
        free = ((r, c) for r in range(8) for c in range(7) if (r, c) not in occupied)
        slots = sorted(free, key=lambda p: landing_key(acting_team, origin, p))
        if not slots:return
        import copy
        if owner is None:
            # No champion template on an empty board. The independent actor
            # initialization below supplies the definition, module and stats.
            u = Unit.__new__(Unit)
            u.team, u.stats = team, {'as': .7}
        else:
            u = copy.copy(owner)
            u.mount = None
            u.stats = dict(owner.stats)
            u.stats.pop('health_drained', None)
        u.uid=f'summon:{len(self.units)}';u.pos=slots[0]
        u.stats.update(max_hp=hp,ad=ad,max_mana=0,range=1);u.base_ad=ad;u.base_hp=hp;u.base_as=u.stats['as'];u.mana_locked_until=0.;u.hp=hp;u.mana=0;u.items=[]
        u.mechanics,u.counters=make_state({'summon':name},{'summon':'kernel'})
        u.champion_state=u.mechanics['champion'];u.items_state=u.mechanics['items']
        u.traits_state=u.mechanics['traits'];u.kernel_state=u.mechanics['kernel']
        u.shields=[];u.status={};u.buffs=[];u.alive=True;u.damage=0;u.attacks=0;u.casts=0
        # A new actor has no pending action or inventory, even when its owner
        # is mid-cast. The summon can acquire its own target on the next step.
        u.initial_items = []
        u.initial_state = {}
        u.target = u.action_kind = None
        u.attack_cast_at = u.attack_ready_at = u.next_action = self.t
        u.attack_generation = 0
        u.attack_launch_id = None
        u.random_attack = None
        if identity is not None:
            # Independent trait summons use generic melee estimates, never owner bonuses.
            from types import SimpleNamespace
            u.uid=identity;u.cid=name;u.star=1
            u.pos=position if position in slots else min(slots,key=lambda p:distance(position,p))
            u.definition={'traits':[],'role_source':'Fighter','name':name}
            u.module=SimpleNamespace(PLAN={'passive_only':True},on_kill=lambda *_:None)
            u.stats.update({'as':.7,'armor':20,'mr':20,'ap':100.,'mana_regen':0.,
                            'crit':.25,'crit_mult':1.4,'amp':0.,'durability':0.,'vamp':0.})
            u.base_as=.7
        self.units.append(u);self.emit('summon',owner,u,name=name)
    def cast_reactions(self, u, cast_event, mana_spent):
        with self.rule('kernel.cast', cast_event):
            items.on_cast(self, u, mana_spent)
            trait_rules.on_cast(self, u)
            augment_rules.on_cast(self, u, mana_spent)
            for ally in list(self.allies(u)):
                items.on_ally_cast(self, ally, u, mana_spent)
            for enemy in list(self.enemies(u)):
                items.on_enemy_cast(self, enemy, u, mana_spent)

    def free_cast(self, u, target):
        """Resolve a champion-triggered cast without consuming mana or starting a normal windup."""
        u.casts += 1
        event = self.emit('cast', u, target, ability=u.definition['ability']['name'], mana_spent=0)
        self.cast_reactions(u, event, 0)
        with self.rule(f'champions.{u.cid}.on_cast', event):
            self.emit('cast_effect', u, target)
            self.invoke(u, 'on_cast', target)

    def step(self):
        previous = self.t
        self.t=min(round(self.t+self.dt,8),self.max_time)
        classical.advance(self, previous)
        if self.t>=overtime.END:return
        # Expiration is a clock boundary, independent of shuffled action order.
        # Queued hits and equipment changes must see the same stats as actors.
        if self.decaying_shields:
            elapsed = self.t - previous
            remaining = []
            for u, shield, initial, duration in self.decaying_shields:
                if u.alive and shield[0] > self.t + 1e-8 and shield[1] > 0:
                    shield[1] = max(0., shield[1] - initial * elapsed / duration)
                    if shield[1] > 0:
                        remaining.append((u, shield, initial, duration))
            self.decaying_shields = remaining
        for u in self.units:
            if u.alive and u.shields:
                u.shields = [s for s in u.shields if s[0] > self.t + 1e-8 and s[1] > 0]
            # Delayed damage still reads its source's stats after death.
            if u.buffs:
                count = len(u.buffs)
                u.buffs = [b for b in u.buffs if b[0] > self.t + 1e-8]
                if u.alive and len(u.buffs) != count:
                    u.hp = min(u.hp, u.stat('max_hp'))
        self.sync_overtime()
        while self.item_events and self.item_events[0]['t'] <= self.t + 1e-8:
            event = self.item_events.pop(0)
            unit = next(u for u in self.units if u.uid == event['unit'])
            with self.rule('items.equip'), self.actor(unit):
                items.equip(self, unit, event)
        # Aura coverage must be independent of the order in which units act.
        for u in self.units:
            if u.alive and u.items and u.items_state.get('item_second') != int(self.t):
                items.dispatch('tick_aura', self, u)
        while self.queue and self.queue[0][0]<=self.t+1e-8:
            _,_,fn=heapq.heappop(self.queue);fn()
        order=[u for u in self.units if u.alive];self.rng.shuffle(order)
        for u in order:
            if not u.alive:continue
            augment_rules.before_regeneration(self, u)
            self.gain_mana(u,u.stat('mana_regen')*self.dt,reason='regeneration')
            if not u.kernel_state.get('summon'):self.invoke(u,'on_tick',self.dt)
            if not u.alive:continue
            items.tick(self,u,self.dt)
            trait_rules.on_tick(self,u,self.dt)
            augment_rules.tick(self,u)
            if not u.alive:continue
            if u.status.get('stun',0)>self.t:continue
            locked = self.t + 1e-8 < u.next_action
            if locked:
                if u.action_kind != 'attack' or self.t + 1e-8 < u.attack_cast_at:
                    continue
                if self.attack_cast_lock == 'normal' and u.cid not in self.attack_recovery:
                    continue
            plan = augment_rules.cast_plan(u) or u.module.PLAN
            can_cast = (self.t >= u.mana_locked_until and u.stat('max_mana') > 0
                        and u.mana >= u.stat('max_mana') and not plan['passive_only']
                        and not u.kernel_state.get('summon'))
            if locked and not can_cast:
                continue
            targets=self.nearest(u,role_priority=True)
            if not targets:continue
            target=next((v for v in targets if v.uid==u.target),targets[0])
            if not can_cast and (target.status.get('attack_deprioritized', 0) > self.t
                                 or targets[0].status.get('attack_deprioritized', 0) > self.t):
                targets = self.basic_attack_targets(u)
                if not targets:
                    continue
                if target not in targets:
                    # An idle attacker need not commit to a replacement until it can act.
                    if self.t + 1e-8 < u.attack_ready_at and self.attack_reaches(u, u.pos, targets[0]):
                        continue
                    self.emit('retarget', u, targets[0], previous_target=target.uid, reason='attack_priority')
                    target = targets[0]
            if reference_rules.POLICY['rules']['retarget_after_move'] and u.action_kind=='move' and not self.attack_reaches(u,u.pos,target):
                if target is not targets[0]:
                    self.emit('retarget',u,targets[0],previous_target=target.uid,reason='after_move')
                target=targets[0]
            u.target=target.uid
            if u.items_state.get('pull_target_to_melee'):
                self.pull_on_acquisition(u, target)
            if can_cast:
                mana_spent=u.stat('max_mana');u.mana=0;u.casts+=1
                cast_state=timing.begin_cast(self,u)
                cast_event=self.emit('cast',u,target,ability=u.definition['ability']['name'],mana_spent=mana_spent)
                if hasattr(u.module, 'on_cast_start'):
                    self.invoke(u, 'on_cast_start', target)
                # Defenses are active during mana-spend reactions. Healing requires survival.
                self.cast_reactions(u, cast_event, mana_spent)
                if not u.alive:
                    continue
                with self.rule(f'champions.{u.cid}.on_cast',cast_event):
                    if hasattr(u.module, 'on_cast_committed'):
                        self.invoke(u, 'on_cast_committed', target)
                    self.later(timing.effect_delay(self,u,cast_state),lambda u=u,v=target,state=cast_state:timing.resolve_cast(self,u,v,state))
                continue
            if target.status.get('attack_untargetable',0)>self.t:
                targets = self.basic_attack_targets(u)
                if not targets:continue
                target=targets[0];u.target=target.uid
            if not self.attack_reaches(u,u.pos,target):
                in_range=[v for v in self.basic_attack_targets(u) if self.attack_reaches(u,u.pos,v)]
                if OFFICIAL_RULES['runtime']['retarget_before_chase'] and in_range:
                    previous=u.target;target=in_range[0];u.target=target.uid
                    self.emit('retarget',u,target,previous_target=previous,reason='in_range_before_chase')
                else:
                    chase = self.domain.get('ranged_chase_seconds', {}).get(u.cid, .25)
                    if self.t <= chase and u.uid in self.wait_for_approach and u.stat('range') > 1:
                        continue
                    self.move(u,target);continue
            if u.status.get('disarm',0)>self.t:continue
            if self.t + 1e-8 < u.attack_ready_at:continue
            if u.items_state.get('random_attack_targets'):
                eligible = [v for v in self.basic_attack_targets(u, role_priority=False) if self.attack_reaches(u, u.pos, v)]
                if len(eligible) > 1:
                    target = self.rng.choice(eligible)
            timing.begin_attack(self,u,target)

    def lulu_onhit(self, u, target):
        # Consume champion hit scaling before items.on_attack clears the hit list.
        if u.champion_state.get('lulu_onhit_until', 0) > self.t:
            for victim, scale in getattr(u, '_item_hits', ((target, 1),)):
                if victim.alive:
                    self.damage(u, victim, u.champion_state['lulu_onhit_value'] * scale,
                                'magic', proc=False, label='lulu_onhit')

    def resolve_attack(self,u,target,generation):
        if not u.alive or generation!=u.attack_generation:return
        u.attack_launch_id = None
        if u.status.get('stun',0)>self.t or u.status.get('disarm',0)>self.t:return
        if not target.alive or target.status.get('untargetable',0)>self.t or target.status.get('attack_untargetable',0)>self.t:return
        u.attacks+=1
        u.kernel_state['last_attack_critical'] = False
        plan=u.module.PLAN
        attack_event=self.emit('attack',u,target)
        with self.rule('kernel.attack',attack_event):
            handler=getattr(u.module,'basic_attack',None) if not u.kernel_state.get('summon') else None
            handled=augment_rules.basic_attack(self,u,target)
            if not handled and handler:handled=bool(self.invoke(u,'basic_attack',target))
            every=plan.get('basic_attack_replacement_every')
            replacement=u.champion_state.get('replace_basic_attack') or every and u.attacks%every==0
            if not handled and not replacement:self.damage(u,target,u.stat('ad'),'physical',label='attack')
            role=u.definition['role_source']
            if 'Specialist' not in role:self.gain_mana(u,5 if 'Tank' in role else 7 if 'Caster' in role else 10,reason='attack')
            if replacement and not handled:
                u.kernel_state['replacement_attack'] = True
            if not u.kernel_state.get('summon'):self.invoke(u,'on_attack',target)
            u.kernel_state.pop('replacement_attack', None)
            self.lulu_onhit(u, target)
            items.on_attack(self,u,target)
            trait_rules.on_attack(self,u,target)
            augment_rules.on_attack(self,u,target)
            if u.kernel_state.get('attack_limit') and u.attacks>=u.kernel_state['attack_limit']:
                u.alive=False;u.hp=0;self.emit('summon_expire',u)
    def run(self):
        next_snapshot=self.interval
        while self.t<self.max_time and self.living(0) and self.living(1):
            self.step()
            if self.t+1e-8>=next_snapshot:self.capture();next_snapshot+=self.interval
        alive=[bool(self.living(i)) for i in (0,1)];winner=0 if alive==[True,False] else 1 if alive==[False,True] else None
        if winner is not None:
            for u in self.units:
                if u.team == winner and u.items:
                    items.dispatch('on_victory', self, u)
        # Include final payouts even if the fight ended on a snapshot boundary.
        if self.snapshots[-1]['t'] == round(self.t, 5):
            self.snapshots.pop()
        self.capture()
        truncated=all(alive) and self.t<overtime.END
        resolution='simulation_limit' if truncated else 'combat_timeout' if all(alive) else 'elimination' if winner is not None else 'mutual_elimination'
        outcomes=[None,None] if truncated else ['win','loss'] if winner==0 else ['loss','win'] if winner==1 else ['loss','loss']
        self.emit('combat_end',resolution=resolution,winner=winner,team_outcomes=outcomes)
        manifest=deepcopy(self.manifest)
        fingerprint=hashlib.sha256()
        for path,sha in manifest['files'].items():
            if path.endswith('.py'):fingerprint.update((path+sha).encode())
        return {'schema_version':1,'set':19,'patch':PATCH,'seed':self.seed,
          'winner':winner,'draw':winner is None and not truncated,'timed_out':all(alive),'truncated':truncated,
          'resolution':resolution,'team_outcomes':outcomes,'duration':round(self.t,5),
          'client_identical':False,'input':{'boards':deepcopy(self.input_boards)},'model_sha256':manifest['sha256'],'model_manifest':manifest,'code_sha256':fingerprint.hexdigest(),'assumptions':self.assumptions,
          'domain_randomization':{'enabled':self.domain_randomization,'parameters':deepcopy(self.domain)},
          'dt':self.dt,'snapshot_interval':self.interval,'active_traits':getattr(self,'active_traits',[{},{}]),
          **({'augments':deepcopy(self.augments),'augment_state':deepcopy(self.augment_runtime)}if any(self.augments)else{}),
          'captivate_seconds':list(self.captivate_seconds),
          'events':self.events,'snapshots':self.snapshots,'survivors':[self.unit_snapshot(u) for u in self.units if u.alive]}


def simulate(boards,**kwargs):return Combat(boards,**kwargs).run()
