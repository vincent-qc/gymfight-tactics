from env.lib.paths import ASSETS
"""Set19 unlock predicates. Cumulative counters are visible and can be audited."""
import json
from pathlib import Path
from env.game.state import SOURCE_TO_ID, CHAMPIONS
RAW=json.loads((ASSETS / 'sources/riot/tft-unlockable.data.json').read_text())['data']
UNLOCKS={SOURCE_TO_ID[k]:v for k,v in RAW.items()if k in SOURCE_TO_ID}

class Unlocks:
    def trait_units(self,p,*traits):return [u for _,u in p.board if self.unit_traits(u)&set(traits)]
    def unlock(self,p,cid):
        if cid in p.unlocked:return
        p.unlocked.add(cid);p.unlock_queue.append(cid);p.unlock_weights[cid]=1.
        self.emit('unlock',player=p.index,champion=cid)
    def check_unlocks(self,p,post_combat=False):
        src=lambda unit:CHAMPIONS[unit.champion]['source_id']
        units=[u for _,u in p.board];sources={src(u):u for u in units};progress=p.progress
        unique=lambda traits:len({u.champion for u in self.trait_units(p,*traits)})
        stars=lambda traits:sum(max(u.star for u in self.trait_units(p,*traits)if u.champion==cid)for cid in {u.champion for u in self.trait_units(p,*traits)})
        equipped=lambda traits,n:any(len(u.items)>=n for u in self.trait_units(p,*traits))
        tests={
         'DA_Akali_TrueDamage19':lambda:progress.get('bling',0)>=320 and SOURCE_TO_ID['DA_AkaliKDA19']not in p.unlocked,
         'DA_AkaliKDA19':lambda:stars(['DA_KDA19'])>=12 and SOURCE_TO_ID['DA_Akali_TrueDamage19']not in p.unlocked,
         'DA_Alistar19':lambda:any('DA_Component_ChainVest'in u.items and any(x in CHAMPIONS[u.champion]['role_source']for x in('Caster','Marksman'))for u in units),
         'DA_Alune19':lambda:unique(['DA_Heartsteel19','DA_Prodigy19'])>=4,
         'DA_Aphelios19':lambda:any(k in sources and sources[k].star>=2 for k in('DA_Alune19','DA_Yone19')),
         'DA_Ashe19':lambda:equipped(['DA_OceanSong19'],2),
         'DA_BaronNashor19':lambda:progress.get('ensemble_members',0)>=5 and progress.get('malzahar_damage',0)>=60000,
         'DA_Evelynn19':lambda:unique(['DA_KDA19','DA_Renegade19'])>=3,
         'DA_Gwen19':lambda:progress.get('fan_cheers',0)>=250,
         'DA_Janna19':lambda:progress.get('xayah_interest',0)>=25,
         'DA_Jinx19':lambda:equipped(['DA_IonicSpark19','DA_Hitmaker19'],3),
         'DA_Kayle19':lambda:unique(['DA_Pentakill19','DA_Swiftstriker19'])>=4,
         'DA_Kobuko19':lambda:'DA_Ziggs19'in sources and sources['DA_Ziggs19'].star>=2 and len(sources['DA_Ziggs19'].items)>=1,
         'DA_LeeSin19':lambda:progress.get('xayah_player_damage',0)>=40,
         'DA_Lulu19':lambda:progress.get('hyperpop_casts',0)>=10,
         'DA_Mordekaiser19':lambda:stars(['DA_Pentakill19'])>=9,
         'DA_Pyke19':lambda:p.gold>=85,
         'DA_Rakan19':lambda:progress.get('level8_wins',0)>=4 or progress.get('level8_losses',0)>=3,
         'DA_Samira19':lambda:equipped(['DA_Virtuosos19','DA_Renegade19','DA_Trickshot19'],2),
         'DA_Seraphine19_Indie':lambda:progress.get('early_rerolls',0)>=4,
         'DA_Smeech19':lambda:len(self.active_traits(p,nonunique=True))>=9,
         'DA_Sona19':lambda:progress.get('collab_inspirations',0)>=20,
         'DA_Taliyah19':lambda:len({min(u.cost,5)for slot,u in p.board if slot in progress.get('beach_hexes',[])})>=5,
         'DA_Teemo19':lambda:progress.get('hype',0)>=900,
         'DA_Thresh19':lambda:progress.get('captivate_seconds',0)>=275,
         'DA_Tibbers19':lambda:'DA_Annie19'in sources and sources['DA_Annie19'].star>=2 and len(sources['DA_Annie19'].items)>=1,
         'DA_Tristana19':lambda:progress.get('hyperpop_kills',0)>=5,
         'DA_Vayne19':lambda:stars(['DA_DemonVision19','DA_Trickshot19'])>=5,
         'DA_Vladimir19':lambda:sum(slot<14 for slot,u in p.board)==1,
         'DA_Wukong19':lambda:progress.get('xayah_damage',0)>=25000,
         'DA_Yasuo19':lambda:stars(['DA_TrueDamage19','DA_Mosher19','DA_Slayer19'])>=6,
         'DA_Zac19':lambda:unique(['DA_OceanSong19','DA_Juggernaut19'])>=5}
        for cid,row in self.unlocks.items():
            if cid in p.unlocked or p.level<row['requiredPlayerLevel']:continue
            if row.get('requiresPostCombatUnlock')and not post_combat:continue
            source=CHAMPIONS[cid]['source_id'];test=tests.get(source)
            if test and test():self.unlock(p,cid)
