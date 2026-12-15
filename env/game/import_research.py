"""Import factual Set19 tables from pinned public pages; keep conflicts in review.json."""
from pathlib import Path
import json,re
from .import_tables import Parser,Node

SOURCE=Path(__file__).resolve().parent/'sources/research_2026_12_15'

def tree(slug):
    p=Parser();p.feed((SOURCE/(slug+'.html')).read_text());return p.root

def clean(text):
    text=' '.join(text.split())
    return re.sub(r'\b([1-7]) \1-cost champion',r'\1-cost champion',text)

def tables(slug):
    result=[]
    for table in tree(slug).walk():
        if table.tag!='table':continue
        rows=[]
        for row in table.walk():
            if row.tag!='tr':continue
            cells=[clean(c.text())for c in row.children if isinstance(c,Node)and c.tag in('td','th')]
            if cells:rows.append(cells)
        result.append(rows)
    return result

def weighted(table):
    return [{'weight':float(row[0].strip('%')),'tokens':[t.strip()for t in row[1].split(' + ')]}for row in table[1:]]

def academy(slug):
    """Accessible group labels preserve the facts that icon-only plain text omits."""
    heading='';result={}
    for node in tree('academy-'+slug).walk():
        if node.tag in('h2','h3'):heading=clean(node.text())
        label=node.attrs.get('aria-label','')
        if node.attrs.get('role')=='group'and label:
            result.setdefault(heading,[]).append(label)
    return result

def flow_packs():
    result={}
    for node in tree('flow-booster-box').walk():
        key=node.attrs.get('data-table-apiname','')
        if not key.startswith('DT_BoosterBox_Stage')or re.search(r'Stage(\d)',key).group(1)in result:continue
        stage=re.search(r'Stage(\d)',key).group(1);rows=[]
        for row in node.walk():
            if not row.has_class('loot-outcome'):continue
            weight=float(re.search(r'([\d.]+)%',row.text()).group(1));tokens=[]
            for item in row.walk():
                if not item.has_class('loot-item'):continue
                image=next((x for x in item.walk()if x.tag=='img'),None)
                if not image:continue
                name=image.attrs['alt'];amount=re.search(r'\bx(\d+)',item.text());amount=int(amount.group(1))if amount else 1
                match=re.fullmatch(r'Random ([1-7])-cost(?: ([23])-star)?',name)
                if not match:raise ValueError('Unknown Flow pack token '+name)
                token='random '+match.group(1)+'-cost '+((match.group(2)+'-star ')if match.group(2)else '')+'champion'
                tokens.append((str(amount)+'x ')if amount>1 else '')
                tokens[-1]+=token
            rows.append({'weight':weight,'tokens':tokens})
        if stage not in result:result[stage]=rows
    return result

def parse():
    stage=tables('rounds-loot');orb=tables('loot-orbs')
    out={'set':19,'target_patch':'19.1c','stage_loot':{},'orbs':{}}
    for index in range(4):
        out['stage_loot'][str(index+1)]={'normal':weighted(stage[2+index*2]),'high':weighted(stage[3+index*2])}
    # LoLCHESS supplies the unrounded high-roll count odds; tftez rounds5.8 to6 and .2 to<1.
    out['high_stage_count_weights']=[63,30,5.8,1,.2]
    for key,table in zip(('silver_early','silver_late','blue_early','blue_late','gold_early','gold_late','prismatic'),orb):out['orbs'][key]=weighted(table)
    out['booster_box']=flow_packs()
    out['golden_egg']=weighted(tables('golden-egg')[0])
    out['booster_packs']={str(i):weighted(table)for i,table in enumerate(tables('booster-packs'))}
    out['academy']={slug:academy(slug)for slug in('booster-box','trait-ladder','cheat-code','expedition','warpath','magic-roll','expected-unexpectedness')}
    # Table labels are facts; these distributions are explicitly contradicted by other current sites.
    out['conflicts']={
      'stage1_normal':{'chosen':'tftez Set19 table (36/36/14/14; no1component opener)','alternative':'LoLCHESS includes .88%1component opener; TFTClimb still includes2%1component opener; Riot19.1 explicitly removed these'},
      'prismatic_masterwork_count':{'chosen':1,'tftez':24,'corroborating':['TFTClimb19','LittleBuddyBot19.1c'],'reason':'Two current tables show one upgrade; tftez24 is inconsistent with that reward bundle and remains contradicted'},
      'gold_special_component':{'chosen':'Spatula or Frying Pan','tftez':'generic component','corroborating':['TFTClimb19','LittleBuddyBot19.1c']},
      'booster_pack_odds':'Displayed integer percentages may sum above100; sample normalized published weights, preserving their proportions.'}
    out['orbs']['prismatic'][1]['tokens'][0]='Masterwork Upgrade'
    out['orbs']['gold_early'][2]['tokens'][1]='Spatula or Frying Pan'
    out['orbs']['gold_late'][5]['tokens'][1]='Spatula or Frying Pan'
    out['sources']={'stages':'https://tftez.gg/info/rounds-loot/','orbs':'https://tftez.gg/info/loot-orbs/','booster_packs':'https://tftez.gg/info/booster-packs/','egg':'https://tftez.gg/info/golden-egg/','code':'https://tftacademy.com/tools/tables/cheat-code','orbs_crosscheck':'https://www.tftclimb.com/en/cheatsheet/tft-loot-orbs'}
    return out

if __name__=='__main__':
    output=Path(__file__).resolve().parent/'research_tables.json';data=parse();output.write_text(json.dumps(data,indent=2)+'\n')
    print({'stage_tables':8,'orb_tables':len(data['orbs']),'egg_bundles':len(data['golden_egg']),'booster_bundles':sum(map(len,data['booster_packs'].values()))})
