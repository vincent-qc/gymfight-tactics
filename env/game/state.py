from env.lib.paths import ASSETS
"""Persistent match ownership, separate from transient combat actors."""
from dataclasses import dataclass,field,asdict
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path

ROOT=ASSETS / 'game'
RULES=json.loads((ROOT/'rules.data.json').read_text())
from env.combat.engine import CHAMPIONS
from env.combat.items import CATALOG as ITEMS, COMPLETED, RADIANT, TACTICIANS
from env.combat.augments import CATALOG as AUGMENTS

# Catalog IDs and source IDs can differ; all market ownership uses combat-canonical IDs.
SOURCE_TO_ID={v['source_id']:k for k,v in CHAMPIONS.items()}
CHAMPION_IDS=sorted(CHAMPIONS)
ITEM_IDS=sorted(ITEMS)
AUGMENT_IDS=sorted(AUGMENTS)
RECIPES={tuple(sorted(v.get('components',[]))):k for k,v in ITEMS.items()if len(v.get('components',[]))==2 and all('Component' in x for x in v['components'])}
COMPONENTS=[k for k in ITEMS if 'Component' in k and not any(x in k for x in('Duplicator','Remover'))]
ARTIFACTS=[k for k,v in ITEMS.items()if 'Artifact' in k]
# Crafting can return a legacy Prodigy ID. Draw its canonical item only once.
EMBLEMS = [k for k, v in ITEMS.items() if v.get('category_source') == 'emblem' and v.get('source_id', k) == k]

REROLL_POOLS = {cid: pool for pool in (COMPONENTS, COMPLETED, TACTICIANS, RADIANT, ARTIFACTS, EMBLEMS)
                for cid in pool}
REROLL_POOLS['TFT_Emblem_CHANGEME'] = EMBLEMS

class IllegalAction(ValueError):pass

@dataclass
class Piece:
    uid:str
    champion:str
    star:int=1
    items:list=field(default_factory=list)
    pool_copies:int=1
    state:dict=field(default_factory=dict)
    rounds_fought:int=0
    kills:int=0
    permanent_health:float=0

    @property
    def cost(self):return CHAMPIONS[self.champion]['cost']
    @property
    def copies(self):return 3**(self.star-1)
    @property
    def sell_value(self):return self.cost*self.copies-(1 if self.star>1 and self.cost>1 else 0)

@dataclass
class Player:
    index:int
    hp:int=100
    max_hp:int=100
    gold:int=0
    level:int=1
    xp:int=0
    slots:list=field(default_factory=lambda:[None]*37)
    shop:list=field(default_factory=lambda:[None]*5)
    items:list=field(default_factory=list)
    overflow_items:list=field(default_factory=list)
    consumables:dict=field(default_factory=dict)
    overflow_units:list=field(default_factory=list)
    augments:list=field(default_factory=list)
    augment_offers:list=field(default_factory=list)
    augment_rerolled:set=field(default_factory=set)
    augment_state:dict=field(default_factory=dict)
    choices:list=field(default_factory=list)
    choice_return_phase:str='planning'
    locked:bool=False
    ready:bool=False
    streak:int=0
    free_rerolls:int=0
    placement:int=0
    final_board:list=field(default_factory=list)
    unlocked:set=field(default_factory=set)
    unlock_queue:list=field(default_factory=list)
    unlock_weights:dict=field(default_factory=dict)
    progress:dict=field(default_factory=dict)
    history:list=field(default_factory=list)
    last_opponents:list=field(default_factory=list)
    rounds_fought:int=0
    bought_this_round:bool=False
    bought_last_round:bool=False

    @property
    def alive(self):return self.placement==0 and self.hp>0
    @property
    def units(self):return [u for u in self.slots if u]
    @property
    def board(self):return [(i,u)for i,u in enumerate(self.slots[:28])if u]
    @property
    def bench(self):return [(i,u)for i,u in enumerate(self.slots[28:],28)if u]
    def has(self,cid):return any(u.champion==cid for u in self.units+self.overflow_units)
    def count(self,cid):return sum(u.copies for u in self.units+self.overflow_units if u.champion==cid)
    def add_progress(self,key,value):self.progress[key]=self.progress.get(key,0)+value
    def snapshot(self,private=False):
        result={'index':self.index,'hp':self.hp,'max_hp':self.max_hp,'level':self.level,'streak':self.streak,'placement':self.placement,'slots':[asdict(u)if u else None for u in self.slots],'augments':list(self.augments),'ready':self.ready,'final_board':deepcopy(self.final_board)}
        if private:result.update(gold=self.gold,xp=self.xp,shop=list(self.shop),items=list(self.items),overflow_items=list(self.overflow_items),overflow_units=[asdict(u)for u in self.overflow_units],consumables=deepcopy(self.consumables),free_rerolls=self.free_rerolls,augment_offers=list(self.augment_offers),augment_rerolled=sorted(self.augment_rerolled),choices=deepcopy(self.choices),unlocked=sorted(self.unlocked),progress=deepcopy(self.progress),augment_state=deepcopy(self.augment_state))
        return result
