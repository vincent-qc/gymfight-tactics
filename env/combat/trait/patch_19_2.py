"""Set 19.2 through Dec 18. Overlay on the in-memory 19.1c catalog only.

https://teamfighttactics.leagueoflegends.com/en-us/news/game-updates/teamfight-tactics-patch-19-2/
https://static.communitydragon.org/tft/19.2/cdragon/tft/en_us.json
"""
def apply_patch(catalog):
    def update(trait, threshold=0, **fields):
        for row in catalog[trait]['effects']:
            if row['minUnits'] >= threshold:
                row['variables'].update(fields)

    update('DA_Arcanist19', 6, ArcanistAP=.80, NonArcanistAP=.35)
    update('DA_Virtuosos19', 4, VirtuosoHeal=.08)
    update('DA_Virtuosos19', 6, VirtuosoDA=.38)
    # CDragon still has 1.2 in the runtime field. Riot and the tooltip specify 1.4.
    update('DA_Heartsteel19', StanIncreaseTooltip1=1.4)
    update('DA_Heartsteel19', 7, StanPercentIncrease=1.4)
    update('DA_Hitmaker19', 4, BonusAD=.45)
    update('DA_Jazz19', 4, JazzChampionBonus=.50, JazzHealthPercent=.015, JazzDamageAmp=.015)
    update('DA_Collab19', 5, CollabInspiredADAP=.25)
    update('DA_Pentakill19', PrismaticMaxHealthDamagePerSecond=.12)
    update('DA_IonicSpark19', 10, WaveDamage=700, WaveMagicResistIgnore=.50)
    update('DA_Nunu19_UniqueTrait', CastRequirement=5)
    update('DA_TwistedFate19_UniqueTrait', PrimaryTargetDamage=125)
    for form in ('Indie', 'RisingStar', 'Superstar'):
        update('DA_Seraphine19_' + form + 'Trait', DamageAP=520)

    # The exported SideA_* bling keys describe the playable B-side. The
    # export repeats prismatic values in regular rows. Only prismatic wins
    # skip the penalty. Keep separate 3/5/quest tiers on each side.
    for row in catalog['DA_TrueDamage19']['effects']:
        prismatic = row['style'] == 6
        v = row['variables']
        v.update(SideA_BlingGainOnLoss=22, SideA_BlingPercentLossOnWin=0 if prismatic else .10)
        if row['minUnits'] == 3:
            v.update(SideA_HealEachRound=0, SideA_XPGainEachRound=0)
        elif not prismatic:
            v.update(SideB_BonusTDPercent=.30, SideB_BlingGainOnKill=4, SideB_BlingGainOnWin=20)
