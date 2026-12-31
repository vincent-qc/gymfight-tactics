"""Set 19.2 balance changes including Riot's December 18 mid-patch update.

The literal source dictionaries and frozen training evidence remain at 19.1.
Only apply reviewed deltas to the runtime view. Values use the local units
(percent points for Dr. Mundo), with one through three playable stars.
https://teamfighttactics.leagueoflegends.com/en-us/news/game-updates/teamfight-tactics-patch-19-2/
"""
PATCH = '19.2 (2026-12-18)'

STATS = {
    'DA_Varus19': {'max_mana': 65},
    'DA_Aphelios19': {'attack_damage': 65},
    'DA_DrMundo19': {'armor': 65, 'magic_resist': 65},
}

# Tuples after the star values identify (cast index, optional term index).
# Abilities with handwritten handlers read SOURCE_VARIABLES directly.
SPELLS = {
    'DA_Bard19': {'ManaPerAttack': ([2,7,20],), 'MeepXP': ([1,1,1],)},
    'DA_Lillia19': {'HealAmount': ([330,400,600], (0,))},
    'DA_Neeko19': {'DamageAP': ([74,110,165],)},
    'DA_Ziggs19': {'AADamageAP': ([33,50,75],)},
    'DA_Annie19': {'ShieldAP': ([300,350,475], (0,))},
    'DA_Camille19': {'ADDamage': ([195,290,475], (0,0))},
    'DA_Gragas19': {'HealAP': ([55,60,65], (0,1))},
    'DA_Jax19': {'APDamage': ([190,285,450], (0,)), 'EDMAPDamage': ([42,63,100], (1,))},
    'DA_RenataGlasc19': {'ToxinDamageAP': ([175,260,600],)},
    'DA_Seraphine19_Indie': {
        'DamageAP': ([520,780,1150],),
        'ExtraNoteDamageAP': ([20,30,45],),
        'HighNoteDamageAP': ([45,68,100],),
        'RisingStarExtraNotes': ([6,6,6],),
    },
    'DA_Tristana19': {'ADDamage': ([140,210,315],)},
    'DA_Briar19': {'DamageFrenzyAD': ([83,125,210], (2,))},
    'DA_KSante19': {'APShield': ([600,700,850], (0,))},
    'DA_Jinx19': {'DamagePerMissileAD': ([45,68,350], (0,0))},
    'DA_Thresh19': {'APHealBase': ([340,475,1500],)},
    'DA_Yuumi19': {'DoTDamageAP': ([200,300,1500],)},
    'DA_Garen19': {'HealAP': ([375,435,1500], (0,1)), 'Damage': ([70,105,1500], (1,))},
    'DA_Leona19': {'ShieldAP': ([625,775,1500], (0,))},
    'DA_Shyvana19': {'DragonHealth': ([250,450,2000],)},
    'DA_Yorick19': {'APHeal': ([475,565,1500],)},
    'DA_Zac19': {'HealAP': ([475,525,1500],)},
    'DA_Aphelios19': {'ADDamage': ([315,475,8000], (0,0), (1,0))},
    'DA_DrMundo19': {'PercentHealthHeal': ([12,12,100], (0,0)), 'FlatHealing': ([450,550,3000], (0,1))},
    'DA_Nidalee19': {'SpearDamageAP': ([360,540,8000],), 'PounceDamageAP': ([150,225,4000],)},
    'DA_Pyke19': {'BigBoomADDamage': ([300,470,8000],), 'DashADDamage': ([90,135,1000],)},
    'DA_Smeech19': {'BaseDamagePerStrike': ([215,330,2600],), 'ShieldAP': ([250,325,40000],)},
    'DA_TwistedFate19': {'PrimaryTargetDamage': ([125,190,2000],)},
    'DA_Vi19': {'ADDamageOnTarget': ([130,200,8000],)},
    'DA_Vladimir19': {'APDamage': ([110,165,1500],)},
}


def apply_spell(cid, variables, plan):
    for name, (values, *paths) in SPELLS[cid].items():
        for index, *term in paths:
            packet = plan['cast'][index]
            if term:
                packet = packet['terms'][term[0]]
            if packet['values'] != variables[name][1:4]:
                raise ValueError(f'Unexpected source packet for {cid}.{name}')
            packet['values'] = list(values)
        variables[name] = [values[0], *values, values[-1]]
