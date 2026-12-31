"""Atomic buy, merge, movement and item settlement; no animation intermediate states."""
from env.combat.items import BARD_HORN, GU_FENG_SCROLLS, TACTICIANS, is_consumable, unique_conflict
from env.game.loot import CONSUMABLE_NAMES, IONIC_BOOSTS, IONIC_ENCORES, IONIC_GIFTS
from env.game.state import Piece, IllegalAction, CHAMPIONS, ITEMS, RECIPES, COMPONENTS, COMPLETED, REROLL_POOLS

class Inventory:
    @staticmethod
    def free_board_slot(p, slots=range(28)):
        dummies = p.progress.get('dummy_positions', {}).values()
        return next((i for i in slots if p.slots[i] is None and i not in dummies), None)

    def team_cap(self,p):
        if 'DA_SoloLeveling'in p.augments and p.augment_state.get('DA_SoloLeveling',{}).get('combats_remaining',0)>0:return 1
        bonus=2 if 'DA_CursedCrown'in p.augments else 0
        bonus += sum(i in TACTICIANS for i in p.items + p.overflow_items + [item for u in p.units for item in u.items])
        return min(28,p.level+bonus)
    def piece_size(self,p,u):
        extra=int(CHAMPIONS[u.champion]['source_id']=='DA_BaronNashor19')
        if 'DA_TheGoldenDragon'in p.augments:extra+=sum('MogulsMail'in item for item in u.items)
        return 1+extra
    def used_team_size(self,p):return sum(self.piece_size(p,u)for _,u in p.board)
    def can_buy(self,p,index):
        offer = p.progress.get('instrument_offer')
        if offer and offer['slot'] == index:
            return p.gold >= offer['cost']
        if not 0<=index<5 or not p.shop[index]:return False
        cid=p.shop[index]
        if p.gold<CHAMPIONS[cid]['cost']:return False
        merge=sum(u.champion==cid and u.star==1 for u in p.units)>=2
        return any(x is None for x in p.slots[28:])or merge
    def grant_consumable(self, p, kind, count=1):
        if kind == 'remover' and p.consumables.get('golden_remover'):
            kind = 'reforger'
        p.consumables[kind] = p.consumables.get(kind, 0) + count

    def add_item(self,p,item,from_choice=False):
        if item not in ITEMS:raise ValueError('Unknown item '+item)
        if is_consumable(item) and ITEMS[item]['name'] in CONSUMABLE_NAMES:
            self.grant_consumable(p, CONSUMABLE_NAMES[ITEMS[item]['name']])
            return
        if item in COMPONENTS and 'DA_ComponentBuffet'in p.augments and not from_choice:
            self.offer_anvil(p,'component',4);return
        (p.items if len(p.items)<20 else p.overflow_items).append(item)

    def return_restricted_items(self, p, unit, *, benched=False):
        for item in tuple(unit.items):
            if ((item == BARD_HORN and (benched or unit.champion != 'DA_Bard19'))
                    or (benched and 'Item.Equippable.RemovedOnBench' in ITEMS[item].get('tags', ()))
                    or (item in GU_FENG_SCROLLS and 'DA_Heavenscale19' not in CHAMPIONS[unit.champion]['traits'])):
                unit.items.remove(item)
                self.add_item(p, item)

    def can_equip(self,u,item):
        if not u or is_consumable(item):return False
        if item == BARD_HORN and u.champion != 'DA_Bard19':return False
        if item in GU_FENG_SCROLLS and 'DA_Heavenscale19' not in CHAMPIONS[u.champion]['traits']:return False
        if unique_conflict(item, u.items):return False
        if any('ThiefsGloves'in x for x in u.items):return False
        if 'ThiefsGloves'in item:return not u.items
        if item in COMPONENTS and any(tuple(sorted((old,item)))in RECIPES for old in u.items if old in COMPONENTS):return True
        return len(u.items)<3
    def add_equipped(self,p,u,item):
        if not self.can_equip(u,item):self.add_item(p,item);return False
        if item in COMPONENTS:
            for j,old in enumerate(u.items):
                recipe=RECIPES.get(tuple(sorted((old,item))))if old in COMPONENTS else None
                if recipe:
                    if unique_conflict(recipe, u.items) or ('ThiefsGloves' in recipe and len(u.items) > 1):
                        u.items.pop(j)
                        self.add_item(p, recipe)
                    else:
                        u.items[j] = recipe
                    self.on_craft(p, recipe)
                    return True
        u.items.append(item);return True
    def acquire(self,p,cid,star=1,reserved=0,items=(),grant=False):
        if cid not in CHAMPIONS:raise ValueError('Unknown canonical champion '+cid)
        copies=3**(star-1);owned=reserved
        if not reserved:
            owned=min(copies,self.pool.available[cid]);self.pool.take(cid,owned)
        self.serial+=1;unit=Piece(f'p{p.index}:{self.serial}',cid,star,list(items),owned)
        free=next((i for i in range(28,37)if p.slots[i]is None),None)
        if free is None:
            if sum(u.champion==cid and u.star==star for u in p.units)>=2:p.slots.append(unit)
            else:p.overflow_units.append(unit);return unit
        else:p.slots[free]=unit
        return self.settle(p, unit)

    @staticmethod
    def merge_progress(p, base, consumed):
        # Round and interest histories can overlap. Keep the furthest progress,
        # as for rounds_fought. Each spent stat booster is a separate grant.
        for key, value in consumed.state.get('permanent_bonuses', {}).items():
            bonuses = base.state.setdefault('permanent_bonuses', {})
            bonuses[key] = bonuses.get(key, 0) + value
        for state in p.augment_state.values():
            for key in ('champion_uid', 'lightbringer'):
                if state.get(key) == consumed.uid:
                    state[key] = base.uid
            for key in ('unit_combats', 'interest_by_unit', 'permanent_health_by_unit', 'takedowns_by_unit'):
                counts = state.get(key)
                if counts and consumed.uid in counts:
                    counts[base.uid] = max(counts.get(base.uid, 0), counts.pop(consumed.uid))

    def settle(self,p,tracked=None):
        """Follow an acquired copy through merges, including overflow settlement."""
        changed=True
        while changed:
            changed=False
            for star in(1,2):
                if star==2 and 'DA_DuplicatorDeal'in p.augments:continue
                for cid in sorted({u.champion for u in p.slots if u and u.star==star}):
                    matches=[i for i,u in enumerate(p.slots)if u and u.champion==cid and u.star==star]
                    if len(matches)<3:continue
                    matches=sorted(matches,key=lambda i:(i>=28,-len(p.slots[i].items),i))[:3];target=matches[0];base=p.slots[target]
                    all_items=[it for i in matches for it in p.slots[i].items]
                    base.pool_copies=sum(p.slots[i].pool_copies for i in matches);base.star+=1;base.items=[]
                    base.rounds_fought=max(p.slots[i].rounds_fought for i in matches);base.kills=sum(p.slots[i].kills for i in matches)
                    base.permanent_health=max(p.slots[i].permanent_health for i in matches)
                    for i in matches[1:]:
                        consumed = p.slots[i]
                        if tracked is consumed:
                            tracked = base
                        self.merge_progress(p, base, consumed)
                        p.slots[i] = None
                    for it in all_items:self.add_equipped(p,base,it)
                    self.emit('merge',player=p.index,unit=base.uid,champion=cid,star=base.star)
                    self.on_merge(p,base);changed=True;break
                if changed:break
        if len(p.slots)>37:
            overflow=p.slots[37:];p.slots=p.slots[:37]
            p.overflow_units.extend(u for u in overflow if u)
        while p.overflow_items and len(p.items)<20:p.items.append(p.overflow_items.pop(0))
        while p.overflow_units:
            free=next((i for i in range(28,37)if p.slots[i]is None),None)
            if free is None:break
            p.slots[free] = p.overflow_units.pop(0)
            tracked = self.settle(p, tracked)
        self.settle_board_traits(p)
        return tracked
    def buy(self,p,index):
        if not self.can_buy(p,index):raise IllegalAction('Shop purchase cannot settle onto the bench')
        offer = p.progress.get('instrument_offer')
        if offer and offer['slot'] == index:
            p.progress.pop('instrument_offer')
            p.gold -= offer['cost']
            collected = p.progress.setdefault('instrument_rarities', [])
            collected.append(offer['cost'])
            p.progress['ensemble_members'] = len(collected)
            self.emit('buy_instrument', player=p.index, rarity=offer['cost'])
            return
        cid=p.shop[index];p.gold-=CHAMPIONS[cid]['cost'];p.shop[index]=None;p.bought_this_round=True
        p.unlock_weights[cid]=1.;u=self.acquire(p,cid,reserved=1)
        self.on_buy(p,u);self.emit('buy',player=p.index,champion=cid,shop_slot=index)
    def return_gear(self, p, u, *, salvage=False):
        for item in u.items:
            parts = ITEMS[item]['components'] if salvage and item in COMPLETED else ()
            for recovered in parts or (item,):
                self.add_item(p, recovered)
        u.state.pop('cappa_hats', None)
        u.items = []

    def sell(self,p,slot):
        u=p.slots[slot]
        if not u:raise IllegalAction('Cannot sell an empty slot')
        if 'DA_NoScoutNoPivot'in p.augments and u.rounds_fought:raise IllegalAction('NO SCOUT NO PIVOT locks fielded champions')
        p.gold+=u.sell_value;self.pool.put(u.champion,u.pool_copies);p.slots[slot]=None
        self.return_gear(p, u, salvage=bool({'DA_SalvageBin', 'DA_SalvageBinPlus'}.intersection(p.augments)))
        self.settle(p);self.emit('sell',player=p.index,unit=u.uid,gold=u.sell_value)
    def can_move(self,p,source,target):
        if not 0<=source<37 or not 0<=target<37 or source==target or not p.slots[source]:return False
        if target<28 and target in p.progress.get('dummy_positions',{}).values():return False
        a,b=p.slots[source],p.slots[target]
        if source<28<=target:
            if 'DA_NoScoutNoPivot'in p.augments and a.rounds_fought:return False
            if b and self.used_team_size(p)-self.piece_size(p,a)+self.piece_size(p,b)>self.team_cap(p):return False
        if target<28<=source and self.used_team_size(p)+self.piece_size(p,a)-(self.piece_size(p,b)if b else 0)>self.team_cap(p):return False
        if target<28<=source and b and 'DA_NoScoutNoPivot'in p.augments and b.rounds_fought:return False
        return True
    def move_piece(self,p,source,target):
        if not self.can_move(p,source,target):raise IllegalAction('Illegal board/bench movement')
        p.slots[source],p.slots[target]=p.slots[target],p.slots[source]
        if min(source, target) < 28 <= max(source, target):
            benched = p.slots[max(source, target)]
            if benched:
                self.return_restricted_items(p, benched, benched=True)
        self.settle(p);self.emit('move',player=p.index,source=source,target=target)
    def can_apply_item(self, p, item_index, slot):
        if not 0 <= item_index < len(p.items) or not p.slots[slot]:
            return False
        item, u = p.items[item_index], p.slots[slot]
        if item == 'DA_ScissorSalvager':
            return bool(u.items)
        if item in IONIC_GIFTS:
            if 'DA_IonicSpark19' not in self.unit_traits(u):
                return False
            if item == 'DA_IonicSpark19_LesserEncore' and u.cost > 3:
                return False
            return item not in IONIC_ENCORES or self.copy_fits(p, u)
        return self.can_equip(u, item)

    def equip(self, p, item_index, slot):
        # A consumable can target a unit through the usual item action but
        # never enters its three gear slots or the combat item registry.
        if not self.can_apply_item(p, item_index, slot):
            raise IllegalAction('Illegal equip')
        item, u = p.items.pop(item_index), p.slots[slot]
        if item == 'DA_ScissorSalvager':
            self.return_gear(p, u, salvage=True)
        elif item in IONIC_ENCORES:
            self.acquire(p, u.champion, grant=True)
        elif item in IONIC_BOOSTS:
            stat, amount = IONIC_BOOSTS[item]
            self.boost_unit(u, {stat: amount})
        else:
            self.add_equipped(p, u, item)
        self.settle(p)
        if is_consumable(item):
            self.emit('consumable', player=p.index, consumable=item, target=slot)
        else:
            self.emit('equip', player=p.index, item=item, slot=slot)
    def combine_items(self,p,a,b):
        if a==b or not 0<=a<len(p.items)or not 0<=b<len(p.items):raise IllegalAction('Illegal bench recipe')
        recipe=RECIPES.get(tuple(sorted((p.items[a],p.items[b]))))
        if not recipe:raise IllegalAction('Items do not form a recipe')
        for i in sorted((a,b),reverse=True):p.items.pop(i)
        self.add_item(p,recipe);self.on_craft(p,recipe);self.settle(p)

    @staticmethod
    def copy_fits(p, u):
        return (any(x is None for x in p.slots[28:])
                or sum(x.champion == u.champion and x.star == 1 for x in p.units) >= 2)

    @staticmethod
    def boost_unit(u, stats):
        bonuses = u.state.setdefault('permanent_bonuses', {})
        for key, amount in stats.items():
            bonuses[key] = bonuses.get(key, 0) + amount

    def can_duplicate(self,p,slot,kind):
        u=p.slots[slot]
        if not u or p.consumables.get(kind,0)<=0:return False
        if kind=='lesser_duplicator'and u.cost>3:return False
        if kind=='tiny_duplicator'and u.cost>1:return False
        return self.copy_fits(p, u)
    def use_consumable(self,p,kind,slot):
        if kind.startswith('stat_'):
            u=p.slots[slot]
            if not u or p.consumables.get(kind,0)<=0:raise IllegalAction('Stat booster needs a champion')
            from env.game.research_rules import FACTS
            p.consumables[kind]-=1
            self.boost_unit(u, FACTS['stat_boosters'][kind])
        elif kind=='masterwork':
            u=p.slots[slot]
            choices=[item for item in u.items if item in COMPLETED]if u else []
            if not choices or p.consumables.get(kind,0)<=0:raise IllegalAction('Masterwork needs a craftable completed item')
            p.consumables[kind]-=1;p.choices.append({'kind':'masterwork','source':'masterwork','unit':u.uid,'originals':choices,'options':[self.radiant(item)for item in choices]})
        elif kind in('lucky_chest','radiant_lucky_chest'):
            u=p.slots[slot]
            if not u or p.consumables.get(kind,0)<=0:raise IllegalAction('Item chest needs a champion')
            from types import SimpleNamespace
            from env.combat.augments import recommended
            p.consumables[kind]-=1
            options = recommended(SimpleNamespace(definition=CHAMPIONS[u.champion]))
            if kind == 'radiant_lucky_chest':
                options = [self.radiant(item) for item in options]
            p.choices.append({'kind': 'item', 'source': kind, 'options': options})
        elif kind in('duplicator','lesser_duplicator','tiny_duplicator'):
            if not self.can_duplicate(p,slot,kind):raise IllegalAction('Duplicator cannot settle')
            cid=p.slots[slot].champion;p.consumables[kind]-=1;self.acquire(p,cid,grant=True)
        elif kind in('remover','golden_remover'):
            u=p.slots[slot]
            if not u or not u.items or p.consumables.get(kind,0)<=0:raise IllegalAction('Remover needs an equipped unit')
            if kind!='golden_remover':p.consumables[kind]-=1
            self.return_gear(p, u)
            self.settle(p)
        elif kind=='reforger':
            if not 0<=slot<len(p.items)or p.consumables.get(kind,0)<=0:raise IllegalAction('Reforger needs an item')
            old=p.items[slot]
            pool = [x for x in REROLL_POOLS.get(old, ()) if ITEMS[x]['name'] != ITEMS[old]['name']]
            if not pool:raise IllegalAction('No alternative in this item family')
            p.consumables[kind]-=1;p.items[slot]=self.rng.choice(pool)
        else:raise IllegalAction('Unknown consumable')
        self.emit('consumable',player=p.index,consumable=kind,target=slot)
