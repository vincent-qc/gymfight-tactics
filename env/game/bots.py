"""Cheap deterministic-baseline opponents. They are replaceable policies, not training targets."""
from env.game.state import CHAMPIONS, IllegalAction
from env.game.augments import AUGMENTS

class BaselinePolicy:
    def choose(self,game,index):
        p=game.players[index];phase=game.action_phase(p)
        if phase=='armory':
            choice=p.choices[0];index=0
            if choice['kind']=='shop':
                eligible=[i for i,c in enumerate(choice['options'])if p.gold>=choice['cost']and(any(u is None for u in p.slots[28:])or sum(u.champion==c and u.star==2 for u in p.units)>=2)]
                index=eligible[0]if eligible else 5
            return {'type':'choose_item','index':index}
        if phase=='augment':
            def score(cid):
                r=AUGMENTS[cid].get('rule',{});hero=r.get('params',{}).get('champion')
                return (bool(r),sum(CHAMPIONS[u.champion]['source_id']==hero for u in p.units),-len(r.get('requires',[])))
            return {'type':'choose_augment','index':max(range(3),key=lambda i:score(p.augment_offers[i]))}
        if phase=='carousel':
            candidates=[i for i,x in enumerate(game.carousel)if x]
            return {'type':'choose_carousel','index':max(candidates,key=lambda i:(p.count(game.carousel[i]['champion']),CHAMPIONS[game.carousel[i]['champion']]['cost']))}
        if phase!='planning':return None
        return {'type':'end'}
    def plan(self,game,index):
        p=game.players[index]
        # Stable finite shopping: prioritize pairs and synergy, keep an economy reserve late.
        for _ in range(12):
            legal=[i for i in range(5)if game.can_buy(p,i)and not game.shop_disabled(p)]
            if not legal:break
            instrument = p.progress.get('instrument_offer')
            if instrument and instrument['slot'] in legal:
                game.apply(index, {'type': 'buy', 'index': instrument['slot']})
                continue
            score=lambda i:(p.count(p.shop[i]),sum(bool(set(CHAMPIONS[u.champion]['traits'])&set(CHAMPIONS[p.shop[i]]['traits']))for u in p.units),CHAMPIONS[p.shop[i]]['cost'])
            choice=max(legal,key=score)
            reserve=0 if game.stage==1 or p.hp<35 else min(30,max(0,(game.stage-2)*10))
            if p.gold-CHAMPIONS[p.shop[choice]]['cost']<reserve and p.count(p.shop[choice])<2:break
            game.apply(index,{'type':'buy','index':choice})
            if game.action_phase(p)!='planning':return
        target=min(9,max(3,game.stage+3))
        for _ in range(12):
            if p.level>=target or p.gold<game.xp_price(p)+(0 if p.hp<35 else 10):break
            game.apply(index,{'type':'buy_xp'})
            if game.action_phase(p)!='planning':return
        score=lambda u:u.star*u.star*u.cost+len(u.items)
        wanted=[];budget=game.team_cap(p)
        for u in sorted(p.units,key=score,reverse=True):
            size=game.piece_size(p,u)
            if size<=budget:wanted.append(u);budget-=size
        for slot,u in list(p.board):
            if u in wanted:continue
            target=next((i for i in range(28,37)if p.slots[i]is None),None)
            if target is not None and game.can_move(p,slot,target):game.apply(index,{'type':'move','source':slot,'target':target})
            if game.action_phase(p)!='planning':return
        for unit in wanted:
            slot=next((i for i,u in enumerate(p.slots)if u is unit),None)
            if slot is None or slot<28:continue
            ranged=any(x in CHAMPIONS[unit.champion]['role_source']for x in('Caster','Marksman'))
            rows=(3,2,1,0)if ranged else(0,1,2,3)
            target=game.free_board_slot(p, (r*7+c for r in rows for c in (3,2,4,1,5,0,6)))
            if target is not None and game.can_move(p,slot,target):game.apply(index,{'type':'move','source':slot,'target':target})
            if game.action_phase(p)!='planning':return
        for _ in range(20):
            choice=next(((j,i)for i,u in sorted(p.board,key=lambda pair:-score(pair[1]))for j,item in enumerate(p.items)if game.can_equip(u,item)),None)
            if choice is None:break
            item,slot=choice;game.apply(index,{'type':'equip','item':item,'slot':slot})
            if game.action_phase(p)!='planning':return
        if not p.progress.get('bias_uid'):
            bias=next((u for _,u in p.board if 'DA_Heartsteel19'in game.unit_traits(u)),None)
            if bias:p.progress['bias_uid']=bias.uid
        # Grants and new team-size modifiers can leave a full bench and excess board.
        while not game.can_end(p):
            legal = [(slot, u) for slot, u in p.board
                     if not ('DA_NoScoutNoPivot' in p.augments and u.rounds_fought)]
            if not legal:
                raise IllegalAction('All over-cap units are locked')
            slot, _ = min(legal, key=lambda pair: score(pair[1]))
            game.apply(index, {'type':'sell', 'slot':slot})
            if game.action_phase(p) != 'planning':return
        game.apply(index,{'type':'end'})
