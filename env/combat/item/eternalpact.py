"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *
from env.lib.hex import to_local

def on_team_ready(sim,u,cid):
    # Compare full starting HP after every ally's equipment and team bonuses.
    allies = [v for v in sim.allies(u) if v is not u and not v.kernel_state.get('summon')]
    if not allies:
        return
    # Local hex order keeps equal-health ties independent of input order.
    ally = min(allies, key=lambda v: (-v.stat('max_hp'), to_local(v.team, v.pos)))
    state(u, cid)['bound'] = ally.uid
    def trigger():
        if ally.alive:sim.shield(ally,u.stat('ap')*effect(cid,'ShieldPercentOfAP'),effect(cid,'Frequency'))
    recur(sim,u,cid,effect(cid,'Frequency'),trigger)
def on_ally_cast(sim,u,cid,ally,mana_spent):
    if ally.uid==state(u,cid).get('bound'):mana(sim,u,effect(cid,'ManaOnAbilityUse'))
def on_ally_death(sim,u,cid,ally):
    if ally.uid==state(u,cid).get('bound') and not state(u,cid).get('dead'):
        state(u,cid)['dead']=True;sim.buff(u,'mana_regen',effect(cid,'ManaRegenOnDeath'));sim.buff(u,'ap',100*effect(cid,'APOnDeath'))
