"""One conserved shared pool: shop offers reserve copies until bought or refreshed."""
from collections import Counter
from env.game.state import RULES, CHAMPIONS

class SharedPool:
    def __init__(self):
        self.capacity={cid:RULES['pool_sizes'][str(row['cost'])]for cid,row in CHAMPIONS.items()}
        self.available=dict(self.capacity)
    def take(self,cid,count=1):
        if self.available[cid]<count:return False
        self.available[cid]-=count;return True
    def put(self,cid,count=1):
        if count<0 or self.available[cid]+count>self.capacity[cid]:raise AssertionError('Pool over-release: '+cid)
        self.available[cid]+=count
    def candidates(self,game,p,tier):
        return [cid for cid,row in CHAMPIONS.items()if min(row['cost'],5)==tier and self.available[cid]>0 and(cid not in game.unlocks or cid in p.unlocked)and not any(u.champion==cid and u.star==3 for u in p.units)]
    def draw(self,game,p,tier=None):
        # The pinned shop table ends at 10. Use that row as an estimate at 11.
        if tier is None:tier=game.rng.choices(range(1,6),RULES['shop_odds'][str(min(10,p.level))])[0]
        choices=self.candidates(game,p,tier)
        if not choices:return None
        weights=[]
        for cid in choices:
            weight=self.available[cid]
            if cid in game.unlocks:
                weight*=p.unlock_weights.get(cid,1)
                if CHAMPIONS[cid]['cost']in(4,5)and p.count(cid)>=3 and sum(cid in other.unlocked for other in game.players)<4:weight*=.2
            weights.append(weight)
        cid=game.rng.choices(choices,weights)[0];self.take(cid);return cid
    def draw_carousel(self,game,cost):
        # Carousel identity is uniform by user decision, independent of shops/unlocks.
        choices=[cid for cid,row in CHAMPIONS.items()if row['cost']==cost and cid not in game.unlocks and self.available[cid]>0]
        if not choices:return None
        cid=game.rng.choice(sorted(choices));self.take(cid);return cid
    def refresh(self,game,p,force=False):
        if p.locked and not force:return
        for cid in p.shop:
            if cid:self.put(cid)
        p.shop=[None]*5
        for cid in p.unlocked:
            if not p.has(cid):p.unlock_weights[cid]=max(.2,p.unlock_weights.get(cid,1)*.8)
        for i in range(5):p.shop[i]=self.draw(game,p)
        if p.unlock_queue:
            cid=p.unlock_queue.pop(0)
            if self.take(cid):
                if p.shop[4]:self.put(p.shop[4])
                p.shop[4]=cid
    def audit(self,game):
        held=Counter()
        for p in game.players:
            for u in p.units+p.overflow_units:held[u.champion]+=u.pool_copies
            held.update(cid for cid in p.shop if cid)
            for choice in p.choices:held.update(choice.get('reserved',{}))
        held.update(x['champion']for x in game.carousel if x and x.get('champion'))
        for cid,n in self.capacity.items():
            if self.available[cid]+held[cid]!=n:raise AssertionError(f'Pool conservation failed for {cid}: {self.available[cid]} + {held[cid]} != {n}')
        return True
