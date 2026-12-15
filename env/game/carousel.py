"""Published carousel rarity layouts; uniform non-unlockable identity draws by policy."""
from env.game.loot import TABLES, BASIC_COMPONENTS
from env.game.state import CHAMPIONS, ITEMS, COMPLETED, EMBLEMS
SOURCE='https://tftflow.com/tables/set19/carousel-odds'

class Carousel:
    def carousel_tables(self):
        # The source's Stage7+section covers later stages as well.
        return TABLES.get('carousel',{}).get(str(min(7,self.stage)))
    def carousel_items(self,size=9,arrangement=None):
        data=self.carousel_tables()
        if arrangement is None and data:
            rows=data['items'];arrangement=self.rng.choices(rows,[r['weight']for r in rows])[0]
        if arrangement is None:
            pool=BASIC_COMPONENTS if self.stage<5 else [x for x in COMPLETED if 'Tactician'not in x]
            return [self.rng.choice(pool)for _ in range(size)]
        items=[];used_emblems=set();used_components=set()
        for token in arrangement['slots'][:size]:
            if isinstance(token,list):token=self.rng.choice(token)
            if token in ITEMS:item=token
            elif token in('Frying Pan','Spatula'):item='DA_Component_FryingPan'if token=='Frying Pan'else 'DA_Component_Spatula'
            elif token=='Component':
                candidates=[x for x in BASIC_COMPONENTS if x not in used_components]if arrangement['name']=='Half Full Half Comp'else BASIC_COMPONENTS
                item=self.rng.choice(candidates);used_components.add(item)
            elif token=='Completed Item':item=self.rng.choice([x for x in COMPLETED if 'Tactician'not in x])
            elif token=='Emblem':
                choices=[x for x in EMBLEMS if x not in used_emblems];item=self.rng.choice(choices);used_emblems.add(item)
            else:raise RuntimeError('Unknown carousel item token '+str(token))
            items.append(item)
        if len(items)!=size:raise RuntimeError('Carousel item layout has too few slots')
        self.rng.shuffle(items);return items
    def carousel_layout(self):
        data=self.carousel_tables()
        if data:
            size=self.rng.choices(data['sizes'],[r['weight']for r in data['sizes']])[0]['size']
            rows=data['champions'];arrangement=self.rng.choices(rows,[r['weight']for r in rows])[0]
            costs=arrangement['slots'][:size];source=SOURCE;name=arrangement['name']
        else:
            # User-approved fallback when no usable arrangement probabilities exist.
            size=9;cost=min(5,max(1,self.stage-1));costs=[cost]*size;source='project_uniform_fallback';name='stage_cost'
        costs=list(costs);self.rng.shuffle(costs)
        return {'costs':costs,'items':self.carousel_items(size),'size':size,'source':source,'champion_arrangement':name}
