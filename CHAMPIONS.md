# Champion checklist for 19.2 (2026-12-18)

Compared 94 loaded modules with [CommunityDragon](https://static.communitydragon.org/tft/19.2/cdragon/tft/en_us.json) (`1c391763a2745349c92f3f4a83f1690f61fac84e712780d7ebea9483226b4c16`). Regenerate with `python -m training.champion_coverage`.

Configuration covers HP, armor, MR, AD, attack speed, range, starting and maximum mana, purchase price (four 7-gold units use cost tier 5), role and traits. Spells compare normalized source arrays (ignore case, spaces, underscores and fallback Base suffix, use MinusOne for Pumped Up health gain, flag percent conversions) at stars 1–3. A zero denominator means no comparison. Other fields may be hardcoded or unused. Review entries show local vs reference, including unit differences, missing data and intentional Riot overrides. Timing compares the local plan with the pinned timing profile. Launch is the reference fraction only. All behavior still needs independent fight validation.

| Champion | Cost and role | Traits | Config | Spells | Cast / hit / lock (s) | Launch | Review |
|---|---|---|---|---|---|---|---|
| DA_19_Ahri | 4 APCaster | K/DA, Choreographer | 11/11 | 6/6 | 0.944 / 0.516 / 0.944 | 0.129 | 0 |
| DA_AkaliKDA19 | 5 ADReaper | K/DA | 11/11 | 2/2 | 1.017 / 0.369 / 1.017 | 0.338 | 0 |
| DA_Akali_TrueDamage19 | 5 APFighter | True Damage, Freestyle | 11/11 | 4/4 | 0.998 / 0.042 / 2.042 | 0.221 | 0 |
| DA_Alistar19 | 4 APTank | Country | 11/11 | 3/3 | 1.15 / 0.627 / 1.15 | 0.177 | 0 |
| DA_Alune19 | 4 APCaster | Heartsteel, Manager, Prodigy | 11/11 | 3/3 | 1.295 / 0.962 / 1.295 | 0.22 | 0 |
| DA_Amumu19 | 3 APTank | Emo | 11/11 | 3/3 | 0.005 / – / 0.005 | 0.507 | 1 |
| DA_Annie19 | 2 APTank | Ionic Spark, Arcanist, Juggernaut | 11/11 | 2/2 | 0.87 / 0.32 / 4 | 0.216 | 0 |
| DA_Aphelios19 | 5 ADCarry | Heartsteel | 11/11 | 5/5 | 3.2 / 2.102 / 4 | 0.223 | 0 |
| DA_Ashe19 | 2 ADCarry | Beach Pop, Swiftstriker | 11/11 | 1/1 | 0.333 / – / 0.333 | 0.139 | 1 |
| DA_Aurora19 | 4 APCaster | Ionic Spark, Renegade | 11/11 | 2/2 | 0.516 / 0.019 / 0.516 | 0.129 | 0 |
| DA_Bard19 | 3 APCarry | Jazz, Swiftstriker | 11/11 | 1/1 | 1.096 / – / 1.096 | 0.182 | 1 |
| DA_BaronNashor19 | 7 ADFighter | One Monster Band | 11/11 | 3/3 | 1.924 / 0.502 / 1.924 | 0.317 | 0 |
| DA_Braum19 | 3 APTank | Illbeats, Juggernaut | 11/11 | 2/2 | 0.972 / – / 4 | 0.208 | 1 |
| DA_Briar19 | 3 ADReaper | Ionic Spark, Slayer | 11/11 | 3/3 | 1.414 / 0.512 / 1.414 | 0.184 | 0 |
| DA_Camille19 | 2 ADFighter | Rock, Slayer | 11/11 | 3/3 | 0.895 / 0.525 / 0.895 | 0.135 | 0 |
| DA_DrMundo19 | 5 APTank | Record Mogul, Manager | 11/11 | 9/9 | 0.855 / – / 5 | 0.156 | 1 |
| DA_Draven19 | 3 ADCaster | Illbeats, Trickshot | 11/11 | 3/3 | 1.655 / – / 1.655 | 0.177 | 1 |
| DA_Ekko19 | 3 APTank | True Damage, Juggernaut, Prodigy | 11/11 | 2/2 | 1.101 / 0.092 / 1.101 | 0.113 | 0 |
| DA_Elise19 | 1 APTank | Ionic Spark, Frontman | 11/11 | 3/3 | 0.929 / – / 0.929 | 0.25 | 1 |
| DA_Evelynn19 | 3 APFighter | K/DA, Renegade | 11/11 | 2/2 | 0.599 / 0.18 / 0.599 | 0.15 | 0 |
| DA_Ezreal19 | 2 ADCaster | Heartsteel, Encore | 11/11 | 2/2 | 0.666 / – / 0.666 | 0.123 | 1 |
| DA_Galio19 | 3 APTank | Jazz, Frontman | 11/11 | 2/2 | 1.593 / 0.332 / 4 | 0.175 | 0 |
| DA_Garen19 | 4 ADTank | Synthwave, Choreographer | 11/11 | 2/2 | 1.75 / – / 1.75 | 0.148 | 1 |
| DA_Gnar19 | 1 HSpecialist | Pentakill, Trickshot | 11/11 | 1/1 | 0 / – / 0 | 0.136 | 1 |
| DA_Gragas19 | 2 APTank | K/DA, Juggernaut | 11/11 | 2/2 | 0.701 / – / 5 | 0.5 | 1 |
| DA_Graves19 | 4 ADFighter | Beach Pop, Renegade | 11/11 | 2/2 | 0 / – / 0 | 0.084 | 1 |
| DA_Gwen19 | 5 APFighter | Ionic Spark, Melodic Heart | 11/11 | 5/5 | 2.644 / 1.484 / 2.644 | 0.11 | 0 |
| DA_Illaoi19 | 2 APTank | Illbeats, Frontman | 11/11 | 2/2 | 1.153 / 0.769 / 1.153 | 0.187 | 0 |
| DA_Janna19 | 5 APCaster | Windblessed, Gu Feng, Prodigy | 11/11 | 3/3 | 1.502 / 0.337 / 1.502 | 0.33 | 0 |
| DA_Jax19 | 2 APFighter | EDM, Bodyguard, Swiftstriker | 11/11 | 2/2 | 0.576 / 0.42 / 0.576 | 0.152 | 0 |
| DA_Jhin19 | 4 ADSpecialist | Classical, Encore | 11/11 | 3/3 | 0.836 / – / 0.836 | None | 1 |
| DA_Jinx19 | 4 ADCarry | Ionic Spark, Hitmaker | 11/11 | 2/2 | 2.244 / 0.561 / 2.244 | 0.157 | 0 |
| DA_KSante19 | 3 ADTank | Heartsteel, Bodyguard | 11/11 | 3/3 | 0.867 / – / 4 | 0.104 | 1 |
| DA_Kaisa19 | 3 ADCarry | K/DA, Trickshot | 11/11 | 2/2 | 0 / – / 0 | 0.049 | 1 |
| DA_Karthus19 | 2 APCaster | Pentakill, Arcanist | 11/11 | 1/1 | 1.337 / 1.127 / 1.337 | 0.25 | 0 |
| DA_Katarina19 | 1 APFighter | Classical, Slayer | 11/11 | 2/2 | 0.6 / – / 0.6 | 0.199 | 1 |
| DA_Kayle19 | 4 APCarry | Pentakill, Swiftstriker | 11/11 | 3/3 | 0.493 / 0.132 / 4 | 0.187 | 0 |
| DA_Kayn19 | 1 ADFighter | Heartsteel, Slayer | 11/11 | 2/2 | 0.73 / 0.459 / 0.73 | 0.126 | 0 |
| DA_Kennen19 | 1 APTank | True Damage, Bodyguard | 11/11 | 2/2 | 0 / – / 0 | 0.494 | 1 |
| DA_Kobuko19 | 1 APTank | Hyperpop, Frontman | 11/11 | 1/1 | 0.996 / 0.694 / 8 | 0.104 | 0 |
| DA_LeeSin19 | 5 ADFighter | Gu Feng | 11/11 | 4/4 | 1.146 / 0.382 / 1.146 | 0.254 | 0 |
| DA_Leona19 | 4 APTank | K/DA, Bodyguard, Manager | 11/11 | 3/3 | 1.622 / 0.663 / 4 | 0.247 | 0 |
| DA_Lillia19 | 1 APTank | K/DA, Bodyguard | 11/11 | 2/2 | 1.364 / 0.789 / 1.364 | 0.138 | 0 |
| DA_Locke19 | 4 APReaper | Rock, Swiftstriker | 10/11 | 3/3 | 1.039 / 0.315 / 1.039 | 0.1 | 1 |
| DA_Lucian19 | 2 ADCaster | Jazz, Hitmaker, Encore | 11/11 | 2/2 | 0.93 / – / 0.93 | 0.175 | 1 |
| DA_Lulu19 | 2 APCaster | Hyperpop, Choreographer | 11/11 | 4/4 | 1 / 0.305 / 1 | 0.273 | 0 |
| DA_Lux19 | 2 APCaster | Ionic Spark, Prodigy | 11/11 | 2/2 | 1.601 / 0.314 / 1.601 | 0.248 | 0 |
| DA_Malzahar19 | 3 APCaster | Composer, Prodigy | 11/11 | 2/2 | 2.469 / 0.352 / 2.469 | 0.445 | 0 |
| DA_Mel19 | 4 APCaster | R&B, Arcanist | 11/11 | 2/2 | 2.179 / 0.508 / 2.179 | 0.166 | 0 |
| DA_MissFortune19 | 5 ADCaster | 8-Bit, Hitmaker | 11/11 | 2/2 | 1.049 / 0.286 / 1.049 | 0.1 | 0 |
| DA_Mordekaiser19 | 5 APFighter | Pentakill | 11/11 | 3/3 | 1.58 / 1.475 / 60 | 0.308 | 0 |
| DA_Nasus19 | 2 APTank | Classical, Bodyguard | 11/11 | 3/3 | 2.007 / 0.181 / 2.007 | 0.164 | 0 |
| DA_Neeko19 | 1 APCaster | K/DA, Encore, Prodigy | 11/11 | 1/1 | 0.8 / 0.233 / 0.8 | 0.143 | 0 |
| DA_Nidalee19 | 5 APFighter | Mariachi, Choreographer | 11/11 | 6/6 | 1.483 / 0.757 / 1.483 | 0.17 | 0 |
| DA_Nunu19 | 5 APSpecialist | Disco, Frontman | 11/11 | 3/3 | 0.333 / 0.5 / 0.333 | None | 0 |
| DA_Olaf19 | 1 ADTank | Pentakill, Rock, Juggernaut | 11/11 | 1/1 | 1.501 / 0.501 / 1.501 | 0.428 | 0 |
| DA_Pyke19 | 5 ADFighter | Rock, Renegade | 11/11 | 3/3 | 1.001 / 0.483 / 1.001 | 0.159 | 0 |
| DA_Qiyana19 | 2 ADFighter | True Damage, Renegade | 11/11 | 2/2 | 1.501 / 0.401 / 1.501 | 0.204 | 0 |
| DA_Rakan19 | 7 APReaper | Boy Band, Choreographer | 11/11 | 2/2 | 1.135 / 0.421 / 1.135 | 0.118 | 0 |
| DA_Rell19 | 5 APTank | R&B, Beat Master | 11/11 | 4/4 | 2.439 / 0.934 / 4 | 0.014 | 0 |
| DA_RenataGlasc19 | 2 APCaster | Classical, Choreographer | 11/11 | 1/1 | 0.933 / 0.197 / 0.933 | 0.142 | 0 |
| DA_Renekton19 | 2 ADTank | Beach Pop, Frontman | 11/11 | 2/2 | 1.212 / 0.453 / 1.212 | 0.307 | 0 |
| DA_Samira19 | 2 ADCaster | Classical, Renegade, Trickshot | 11/11 | 2/2 | 1.311 / 0.196 / 1.311 | 0.096 | 0 |
| DA_Senna19 | 3 ADCaster | True Damage, Hitmaker | 11/11 | 2/2 | 1.199 / 1.199 / 1.199 | 0.212 | 1 |
| DA_Seraphine19_Indie | 2 APCaster | Indie | 11/11 | 1/1 | 0.914 / 0.257 / 0.914 | 0.164 | 0 |
| DA_Sett19 | 1 ADTank | Heartsteel, Frontman | 11/11 | 1/1 | 1.2 / 0.282 / 1.2 | 0.129 | 0 |
| DA_Shyvana19 | 4 APTank | Ionic Spark, Frontman | 10/11 | 5/5 | 0 / 0 / 0 | 0.149 | 2 |
| DA_Smeech19 | 7 ADSpecialist | Jazz, Slayer | 11/11 | 7/7 | 1.088 / 0.229 / 1.088 | 0.092 | 0 |
| DA_Sona19 | 7 APSpecialist | Producer, Collab | 10/11 | 10/10 | 2.598 / 1.266 / 2.598 | None | 1 |
| DA_Swain19 | 3 APTank | Rock, Arcanist, Frontman | 11/11 | 4/4 | 1.361 / 0.618 / 1.361 | 0.165 | 0 |
| DA_Syndra19 | 3 APCaster | Beach Pop, Choreographer | 11/11 | 2/2 | 0.19 / 0.105 / 0.19 | 0.064 | 0 |
| DA_Taliyah19 | 5 APCaster | Beach Pop, Encore | 11/11 | 4/4 | 1.911 / 1.911 / 1.911 | 0.137 | 1 |
| DA_Taric19 | 1 APTank | Beach Pop, Juggernaut | 11/11 | 1/1 | 0.77 / 0.258 / 4 | 0.171 | 0 |
| DA_Teemo19 | 5 APCaster | Hyperpop, Hype Man | 11/11 | 3/3 | 2.004 / 0.89 / 2.004 | 0.153 | 0 |
| DA_Thresh19 | 4 APTank | Classical, Frontman | 11/11 | 2/2 | 1 / 1.0 / 4 | 0.222 | 1 |
| DA_Tibbers19 | 3 ADTank | Ionic Spark, Bodyguard | 10/11 | 2/2 | 0.738 / 0.196 / 4 | 0.247 | 1 |
| DA_Tristana19 | 2 ADCaster | Hyperpop, Hitmaker | 11/11 | 2/2 | 0.638 / 0.638 / 0.638 | 0.121 | 1 |
| DA_TwistedFate19 | 5 APCarry | Tango, Trickshot | 11/11 | 3/3 | 0 / 0 / 0 | 0.93 | 1 |
| DA_Varus19 | 1 ADCaster | Rock, Encore | 11/11 | 2/2 | 1 / 0.428 / 1 | 0.17 | 0 |
| DA_Vayne19 | 4 ADCarry | Rock, Trickshot | 11/11 | 2/2 | 0.697 / 0.073 / 0.697 | 0.184 | 0 |
| DA_Vi19 | 5 ADFighter | EDM, Juggernaut | 11/11 | 6/6 | 0.646 / 0.305 / 2 | 0.258 | 0 |
| DA_Viego19 | 3 ADFighter | Pentakill, Choreographer, Slayer | 11/11 | 2/2 | 1.832 / 1.058 / 1.832 | 0.122 | 0 |
| DA_Vladimir19 | 5 APFighter | Classical, Arcanist | 11/11 | 4/4 | 0.961 / 0.143 / 0.961 | 0.38 | 0 |
| DA_Wukong19 | 4 ADTank | Gu Feng | 11/11 | 2/2 | 0.118 / 0.045 / 0.118 | 0.32 | 0 |
| DA_Xayah19 | 4 ADCaster | Gu Feng, Hitmaker | 11/11 | 3/3 | 2.123 / 0.247 / 2.123 | 0.089 | 0 |
| DA_Yasuo19 | 4 ADFighter | True Damage, Slayer | 11/11 | 5/5 | 0.783 / 0.235 / 0.783 | 0.174 | 0 |
| DA_Yone19 | 4 ADFighter | Heartsteel, Slayer | 11/11 | 4/4 | 0.666 / 0.381 / 0.666 | 0.129 | 0 |
| DA_Yorick19 | 4 APTank | Pentakill, Juggernaut | 11/11 | 3/3 | 2.71 / 0.154 / 2.71 | 0.199 | 0 |
| DA_Yunara19 | 1 ADCarry | Ionic Spark, Swiftstriker | 11/11 | 2/2 | 0 / 0 / 0 | 0.104 | 1 |
| DA_Yuumi19 | 4 APCaster | Illbeats, Encore | 11/11 | 1/1 | 1 / 0.365 / 1 | 0.138 | 0 |
| DA_Zac19 | 4 APTank | Beach Pop, Juggernaut | 11/11 | 4/4 | 2 / 2 / 2 | 0.238 | 0 |
| DA_Zeri19 | 5 ADCaster | Goth, Swiftstriker | 11/11 | 2/2 | 0.4 / 0.074 / 0.4 | 0.187 | 0 |
| DA_Ziggs19 | 1 APCarry | Hyperpop, Arcanist, Swiftstriker | 11/11 | 3/3 | 0.8 / 0.8 / 0.8 | 0.4 | 1 |
| DA_Zoe19 | 1 APCaster | Beach Pop, Arcanist | 11/11 | 1/1 | 1.814 / 0.288 / 1.814 | 0.159 | 0 |

### DA_19_Ahri

- Matched spell fields — APDamage, APDamage_Secondary, FoxFiresPerCast, HexRangeAroundTarget, BaseFoxFires, MaxFoxFires
- Review — no direct mismatches
- Other source fields — apatmaxfire, autoattackdamage, magicdamagecalc1, magicdamagecalc2

### DA_AkaliKDA19

- Matched spell fields — ADDamage, APDamage
- Review — no direct mismatches
- Other source fields — autoattackdamage, megacastpercentdamage, normalcastsecondarytargetspercentdamage, numcastsformegacast, physicaldamagecalc1, physicaldamagecalc2, physicaldamagecalc3, vunerablepercent

### DA_Akali_TrueDamage19

- Matched spell fields — ASideTakedownHealthReward, ShroudHexRadius, SlashTotalDamage, ExplosionDamage
- Review — no direct mismatches
- Other source fields — asidekillhealthreward, asidepassivekillreq, asidepassivetakedownreq, autoattackdamage, bsidefreererollsreward, bsidekillgoldreward, bsidepassivekillreq, bsidepassivetakedownreq, bsidetakedowngoldreward, durabilitycalc1, magicdamagecalc1, magicdamagecalc2, magicdamagecalc3, numslashes, shrouddurability, shroudduration, stack, strikeduration, tankdamageincrease, tankdamageincreaseminusone

### DA_Alistar19

- Matched spell fields — StunDuration, HealAP, Damage
- Review — no direct mismatches
- Other source fields — autoattackdamage, countrydurability, countryhealththreshold, durabilitycalc1, genericcalc1, healingincreasebasedonmissinghealthmax, healthcalc1, hexrange, magicdamagecalc1

### DA_Alune19

- Matched spell fields — Damage, AOESplitDamage, HeartsteelStanAPDamage
- Review — no direct mismatches
- Other source fields — autoattackdamage, heartsteelstannummissiles, hexradius, magicdamagecalc1, magicdamagecalc2, magicdamagecalc3, minimumdamage, overkillnumtargets

### DA_Amumu19

- Matched spell fields — StunDuration, HealAP, SpellDamageAP
- Review — effect_seconds None vs None
- Other source fields — aoehexrange, autoattackdamage, bonusarmormr, healthcalc1, magicdamagecalc1, noallieswithinhexrangetooltiponly, numtargets, tosshexrange

### DA_Annie19

- Matched spell fields — ShieldAP, TargetDamageAP
- Review — no direct mismatches
- Other source fields — autoattackdamage, burnduration, burnlevel, magicdamagecalc1, shieldcalc1, shieldduration, tibbersradius, woundlevel

### DA_Aphelios19

- Matched spell fields — MaxChakramsExtraAD (×100), PercentSecondaryDamage (×100), HeartsteelStanADDamage, ADDamage, APDamage
- Review — no direct mismatches
- Other source fields — attackspeedcalc1, autoattackdamage, genericcalc1, heartsteelstancombatstartchakrams, heartsteelstanexcesschakramarmorreduction, heartsteelstanmaxchakrams, heartsteelstannumattacksforchakram, maxchakramsextrarange, numboltstosplitto, numenemies, physicaldamagecalc1, physicaldamagecalc2, physicaldamagecalc3, postcaseas, postcaseasduration, postcaseasperenemyhit

### DA_Ashe19

- Matched spell fields — ArrowDamageAD
- Review — effect_seconds None vs None
- Other source fields — arrowsperflurry, attackspeedcalc1, autoattackdamage, numflurryattacks, onhiteffectivenessperflurryarrow, physicaldamagecalc1, spellasap, spellasbase

### DA_Aurora19

- Matched spell fields — PrimaryDamageAP, AOEDamageAP
- Review — no direct mismatches
- Other source fields — autoattackdamage, magicdamagecalc1, magicdamagecalc2, maximumhexmove, minimumhexmove

### DA_Bard19

- Matched spell fields — MeepsDamage
- Review — effect_seconds None vs None
- Other source fields — autoattackdamage, falloffperunit, magicdamagecalc1, manacalc1, manaperattack, maxmeeps, meepxp, minimumdamagepercent

### DA_BaronNashor19

- Matched spell fields — ADDamageBase, APDamage, ADDamagePerSummonAttack
- Review — no direct mismatches
- Other source fields — autoattackdamage, benchpercentscaledecrease, genericcalc1, genericcalc2, knockupduration, magicdamagecalc1, numattackspersummon, numenemiestotarget, physicaldamagecalc1, physicaldamagecalc2, uniquetraitstatsteal

### DA_Braum19

- Matched spell fields — ShieldAP, DamageAP
- Review — effect_seconds None vs None
- Other source fields — autoattackdamage, magicdamagecalc1, shieldcalc1, shieldduration, shieldhppercent, stunduration

### DA_Briar19

- Matched spell fields — HealFrenzyAP, DamageAOEAD, DamageFrenzyAD
- Review — no direct mismatches
- Other source fields — autoattackdamage, frenzyas, healthcalc1, hexrangeaoe, hexrangesnack, numfrenzyattacks, physicaldamagecalc1, physicaldamagecalc2

### DA_Camille19

- Matched spell fields — PassiveDamage, ADDamage, APDamage
- Review — no direct mismatches
- Other source fields — autoattackdamage, physicaldamagecalc1, physicaldamagecalc2

### DA_DrMundo19

- Matched spell fields — PumpedUpPercentHealthGain (×100), PumpedUpDamagePercentHealth (×100), PumpedUpFlatDamage, PercentHealthHeal (×100), FlatHealing, Duration, AOEDamageHealth (×100), AOEDamageAP, AOEHexRadius
- Review — effect_seconds None vs None
- Other source fields — activehealinitialpercent, activehealovertimepercent, aoedamagead, autoattackdamage, genericcalc1, goldperkill, goldtoyoink, healap, healthcalc1, healthcalc2, healthcalc3, magicdamagecalc1, magicdamagecalc2, pumpedupmaxhealthreq, pumpeduppercenthealthgain, pumpeduppercentscaleincrease, tickrate

### DA_Draven19

- Matched spell fields — BladeDamage, BladeRiftPerSecondAD, BladeRiftPerSecondAP
- Review — effect_seconds None vs None
- Other source fields — autoattackdamage, duration, genericcalc1, genericcalc2, physicaldamagecalc1, physicaldamagecalc2

### DA_Ekko19

- Matched spell fields — BaseHealAP, BaseDamageAP
- Review — no direct mismatches
- Other source fields — autoattackdamage, damagerewindpercent, healthcalc1, magicdamagecalc1, rewindovertime, rewindpercent, rewindtickrate

### DA_Elise19

- Matched spell fields — BonusHealth, Damage, HealAmount
- Review — effect_seconds None vs None
- Other source fields — autoattackdamage, hadamage, haincreaseddamageagainsttanks, hareduceddamageonrecast, healthcalc1, healthcalc2, magicdamagecalc1, stunduration

### DA_Evelynn19

- Matched spell fields — DamageTarget, DamageNonTarget
- Review — no direct mismatches
- Other source fields — autoattackdamage, genericcalc1, magicdamagecalc1, magicdamagecalc2, mrpercentignore, passivedurability, passivedurabilityinverted, passiveduration, passivenumallies, semicirclehex

### DA_Ezreal19

- Matched spell fields — ADDamage, APDamage
- Review — effect_seconds None vs None
- Other source fields — aoepercentdamage, autoattackdamage, heartsteelstanpercentincreasedabilitydamage, physicaldamagecalc1, physicaldamagecalc2

### DA_Galio19

- Matched spell fields — ShieldAP, Damage
- Review — no direct mismatches
- Other source fields — autoattackdamage, magicdamagecalc1, shieldcalc1, shieldduration, shieldhppercent, stunduration

### DA_Garen19

- Matched spell fields — HealAP, Damage
- Review — effect_seconds None vs None
- Other source fields — autoattackdamage, healoverseconds, healpercenthealth, healthcalc1, hexrange, percenthealupfront, physicaldamagecalc1, uniquetraithealththreshold, uniquetraitpercenthealshieldrepeat, uniquetraitshieldduration, weakenduration, weakenpercent

### DA_Gnar19

- Matched spell fields — ADDamage
- Review — effect_seconds None vs None
- Other source fields — attackspeedap, attackspeedcalc1, attackspeedcalc1minusone, autoattackdamage, physicaldamagecalc1

### DA_Gragas19

- Matched spell fields — HealAP, DamageAP
- Review — effect_seconds None vs None
- Other source fields — autoattackdamage, duration, genericcalc1, healthcalc1, healtickrate, kdaincrease, magicdamagecalc1, maxhealthregen, percenthpmagicdamage

### DA_Graves19

- Matched spell fields — ADDamage, APDamage
- Review — effect_seconds None vs None
- Other source fields — attackspeed, attackspeedcalc1, autoattackdamage, conewidth, extraattackperkill, numattacks, nummissiles, onhiteffectivenessperbullet, physicaldamagecalc1, physicaldamagecalc2

### DA_Gwen19

- Matched spell fields — RefundManaAmount, BonusAutoDamageAP, BonusConeDamageAP, RowDamageAP, SplitDamageAP
- Review — no direct mismatches
- Other source fields — autoattackdamage, coneonhiteffectiveness, genericcalc1, magicdamagecalc1, magicdamagecalc2, magicdamagecalc3, recasteffectiveness, refundmananumenemies, uniquetraitdr, uniquetraithexrange, uniquetraitseconds

### DA_Illaoi19

- Matched spell fields — APHeal, APDamage
- Review — no direct mismatches
- Other source fields — autoattackdamage, blingbasegainpercast, blingdurability, blinggoldamount, blinggolddropinterval, blingmult, blingrequired, durabilitycalc1, goldperblingvfx, healthcalc1, magicdamagecalc1, maxgoldtoearnblingfrom, percentincreaseperbreakpoint, stack, stack2

### DA_Janna19

- Matched spell fields — NumCastsForStorm, MissileDamageAP, StormDamageAP
- Review — no direct mismatches
- Other source fields — autoattackdamage, magicdamagecalc1, magicdamagecalc2, missilehexrange, nummissiles, stormduration, stormtickrate, uniqueknockupduration

### DA_Jax19

- Matched spell fields — APDamage, EDMAPDamage
- Review — no direct mismatches
- Other source fields — asduration, asoncast, autoattackdamage, edmattackspeed, edmdamagereductionperenemyhit, edmnumbeams, magicdamagecalc1, magicdamagecalc2, percentheal, shieldcalc1

### DA_Jhin19

- Matched spell fields — ViolinDamageAD, 4thShotDamageAD, 4thShotDamageAP
- Review — effect_seconds None vs None
- Other source fields — astoadratio, autoattackdamage, baseattackspeed, captivateduration, damagereductionperhit, mindamagepercent, num4thshotstoascend, physicaldamagecalc1, physicaldamagecalc2

### DA_Jinx19

- Matched spell fields — DamagePerMissileAD, DamagePerMissileAP
- Review — no direct mismatches
- Other source fields — attackspeedcalc1, autoattackdamage, basemissiles, bonusasperbonusmissile, genericcalc2, nhex, nummissilespersimulatedauto, percentmissileseveryoneelse, percentmissilesoncurrenttarget, percentmissilesonnhexwithintarget, physicaldamagecalc1

### DA_KSante19

- Matched spell fields — APShield, ADDamage, HeartsteelStanArmorMRPercentDamageOnAttack (×100)
- Review — effect_seconds None vs None
- Other source fields — autoattackdamage, heartsteelstanarmormr, physicaldamagecalc1, physicaldamagecalc2, shieldcalc1, shieldduration, stunduration

### DA_Kaisa19

- Matched spell fields — ADDamage, APDamage
- Review — effect_seconds None vs None
- Other source fields — asduration, asoncast, autoattackdamage, hexsearchrangearoundcurrenttarget, maxsecondarytargets, numattacksformissiles, nummissiles, percentmissilesoncurrenttarget, physicaldamagecalc1

### DA_Karthus19

- Matched spell fields — APDamage
- Review — no direct mismatches
- Other source fields — autoattackdamage, magicdamagecalc1, percentdamageofpreviouscast

### DA_Katarina19

- Matched spell fields — AoEDamageAp, TargetDamageAP
- Review — effect_seconds None vs None
- Other source fields — aoeradius, autoattackdamage, captivateduration, magicdamagecalc1, magicdamagecalc2

### DA_Kayle19

- Matched spell fields — APDamage, AOEDamageAP, SwordAPDamage
- Review — no direct mismatches
- Other source fields — aoehexrange, ascensiontwowavepercent, attackspeedcalc1, autoattackdamage, bonusattackspeed, duration, extracastsextraswords, firstascensioneveryxattacks, magicdamagecalc1, magicdamagecalc2, magicdamagecalc3, secondascensioneveryxattacks, thirdascensioneveryxattacks

### DA_Kayn19

- Matched spell fields — SpellPhysicalDamage, SpellMagicDamage
- Review — no direct mismatches
- Other source fields — autoattackdamage, extradashrangeaboveattackrange, genericcalc1, genericcalc2, heartsteelstanmagicdamageposttransform, heartsteelstanpercenthealthtrigger, physicaldamagecalc1, spellhexlength, spelllength, spellwidth

### DA_Kennen19

- Matched spell fields — APDR, Damage
- Review — effect_seconds None vs None
- Other source fields — autoattackdamage, flatdr, genericcalc2, magicdamagecalc1, nonautoattackcooldown, refreshduration

### DA_Kobuko19

- Matched spell fields — APHeal
- Review — no direct mismatches
- Other source fields — autoattackdamage, duration, genericcalc1, genericcalc2, healthcalc1, healthperhype, maxhealthheal, permanentscaleperhp, stack

### DA_LeeSin19

- Matched spell fields — SpinKnockupDuration, BaseComboMoves, SlamDamageAD, SlamDamageAP
- Review — no direct mismatches
- Other source fields — autoattackdamage, extramovespercast, genericcalc1, genericcalc2, physicaldamagecalc1, physicaldamagecalc2, physicaldamagecalc3, punchbonuspercent, punchdamagepercent, punchesforbonus, slamaoepercent, slamhexrange, spinaoepercent, spindamagepercent, spindamagesplitovernhits, spinhexrange

### DA_Leona19

- Matched spell fields — NumLasers, ShieldAP, LaserDamageAP
- Review — no direct mismatches
- Other source fields — autoattackdamage, lasershowfallbackn, lasershowhexrange, magicdamagecalc1, mrshred, shieldcalc1, shieldduration

### DA_Lillia19

- Matched spell fields — HealAmount, Damage
- Review — no direct mismatches
- Other source fields — autoattackdamage, healthcalc1, magicdamagecalc1, weakenduration, weakenpercent

### DA_Locke19

- Matched spell fields — APDamageOnAttack, APDamageBase, FinalAPDamage
- Review — health 1000 vs None
- Other source fields — autoattackdamage, bonuspercentpernail, magicdamagecalc1, magicdamagecalc2, magicdamagecalc3, searchhexrange

### DA_Lucian19

- Matched spell fields — ADDamage, APDamage
- Review — effect_seconds None vs None
- Other source fields — autoattackdamage, mindashdistance, physicaldamagecalc1

### DA_Lulu19

- Matched spell fields — WhimsyASAP (×100), WhimsyMagicDamageBonus, WildGrowthHealth, WildGrowthPerTickDamage
- Review — no direct mismatches
- Other source fields — attackspeedcalc1, autoattackdamage, damage, genericcalc1, healthcalc1, magicdamagecalc1, magicdamagecalc2, magicdamagecalc3, whimsyasflat, whimsyduration, wildgrowthduration, wildgrowthtickinterval

### DA_Lux19

- Matched spell fields — PrimaryDamageAP, SecondaryDamageAP
- Review — no direct mismatches
- Other source fields — autoattackdamage, magicdamagecalc1, magicdamagecalc2, manarefundonkill, numsecondarytargets

### DA_Malzahar19

- Matched spell fields — DamageAP, SecondaryDamageAP
- Review — no direct mismatches
- Other source fields — aoehexrange, autoattackdamage, damageoversecondsdontchange, magicdamagecalc1, magicdamagecalc2, primarytickrate, shredduration, shredpercent, uniquetraitapperinstrument, uniquetraitdamagedealttooltiponlyeditunlockcondition, uniquetraitglpnuminstruments, uniquetraitglpnumshops, uniquetraitmalzaharbonusappercent

### DA_Mel19

- Matched spell fields — NumMissiles, APDamage
- Review — no direct mismatches
- Other source fields — aoerangearoundtarget, autoattackdamage, genericcalc1, magicdamagecalc1, negativedrforradiancebundle, numenemies, percentdamageoncurrenttarget, radiancestacksfornegativedr

### DA_MissFortune19

- Matched spell fields — DamageAmountPhysical, DamageAmountMagic
- Review — no direct mismatches
- Other source fields — 8bitmissfortunebonusscoremultiplier, autoattackdamage, damagereductionperhit, minimumdamagepercent, physicaldamagecalc1, pinballaimbotmaxanglecheck, pinballbouncerandomangleamount, projectilehitnumbeforeexpire, projectilespeedbase, projectilespeedincrease, projectilespeedmax

### DA_Mordekaiser19

- Matched spell fields — YeetDamage, SlamDamage, SlamAOE
- Review — no direct mismatches
- Other source fields — autoattackdamage, clawbonusdamageamp, durability, durabilitycalc1, magicdamagecalc1, magicdamagecalc2, magicdamagecalc3, maxpulldistance, numtoyeet, omnivamp, rangebonus, slamradius, stunduration, ultduration

### DA_Nasus19

- Matched spell fields — SelfHPSAP, HealPerSecondAP, DamagePerSecondAP
- Review — no direct mismatches
- Other source fields — autoattackdamage, bonuspercaptivated, captivateduration, durability, durabilitycalc1, fieldduration, fieldhexrange, fieldtickrate, genericcalc1, genericcalc2, healap, healthcalc1, healthcalc2, healthcalc3, magicdamagecalc1, magicdamagecalc2

### DA_Neeko19

- Matched spell fields — DamageAP
- Review — no direct mismatches
- Other source fields — apgain, autoattackdamage, killbuffer, magicdamagecalc1, numprojectiles, stack

### DA_Nidalee19

- Matched spell fields — NumPounces, ExtraDamagePercentPerPounce (×100), PounceDamageAP, HealAP, SpearDamageAP, FlowerDamageAP
- Review — no direct mismatches
- Other source fields — 3star5costmaxhealthregen, aoehexrange, autoattackdamage, cougarmanareduction, durabilitycalc1, genericcalc1, healpercentweaken, healthcalc1, healththresholdcougar, healththresholdhuman, magicdamagecalc1, magicdamagecalc2, magicdamagecalc3, numflowers, pouncesearchradius, uniquecougarda, uniquehumandurability, weakenduration, weakenlevel

### DA_Nunu19

- Matched spell fields — ManaRegen, SizeDamageIncrease (×100), Damage
- Review — no direct mismatches
- Other source fields — autoattackdamage, beamdamage, damagecooldown, magicdamagecalc1, magicdamagecalc2, magicdamagecalc3, maxmovementspeed, minmovementspeed, movespeed, silvermeredawnmspercentreduction

### DA_Olaf19

- Matched spell fields — HealPerAutoAP
- Review — no direct mismatches
- Other source fields — attackspeedcalc1, autoattackdamage, bonusas, healperautohp, healthcalc1, healthdrainpercent, healthdraintickrate, healthdraintimer, hpthreshold, physicaldamagecalc1, revivehealovertimeduration, reviveinitialhealpercent

### DA_Pyke19

- Matched spell fields — ExecuteAP (×100), BigBoomADDamage, DashADDamage
- Review — no direct mismatches
- Other source fields — autoattackdamage, executebase, executesforbigboom, genericcalc1, percentdealttootherunits, physicaldamagecalc1, physicaldamagecalc2, physicaldamagecalc3, shadowaddamage

### DA_Qiyana19

- Matched spell fields — DamageAP, DamageAD
- Review — no direct mismatches
- Other source fields — autoattackdamage, bluemanarefund, blueweight, goldamount, goldchanceindependent, greenhealpercent, greenweight, physicaldamagecalc1, physicaldamagecalc2, redbonusdamagepercent, redweight, secondarydamagepercent, stack, timeringchange, wavenumhexesbehindtarget

### DA_Rakan19

- Matched spell fields — NumFeathers, APDamage
- Review — no direct mismatches
- Other source fields — autoattackdamage, clonedamagemultiplier, clonehealthmulitiplier, knockupduration, magicdamagecalc1, numclones, numrepeatsbase, numrepeatsperkill

### DA_Rell19

- Matched spell fields — SlamSingleTargetDamageMultOfConeDamage (×100), SlamDamageMultOfConeDamage (×100), ShieldAmount, PercentArmorMRSpeakerDamage (×100)
- Review — no direct mismatches
- Other source fields — autoattackdamage, genericcalc1, magicdamagecalc1, magicdamagecalc2, magicdamagecalc3, shieldcalc1, shieldduration, speakerattackspeed, traitlinedamagepercentarmormrlevel1, traitlinedamagepercentarmormrlevel2, traitlinedamagepercentarmormrlevel3, traitmaxmanareduction, traitpercenthealthtransform, traitrevivetime

### DA_RenataGlasc19

- Matched spell fields — ToxinDamageAP
- Review — no direct mismatches
- Other source fields — autoattackdamage, captivatedurationlong, captivatedurationshort, magicdamagecalc1, magicdamagecalc2, magicdamagecalc3, numsecondarytargets, primarytargetspelldamage, primarytargetstacks, secondarytargetspelldamage, secondarytargetstacks, stunduration, tickrate, toxinduration

### DA_Renekton19

- Matched spell fields — MaxHealthAP, DamageAD
- Review — no direct mismatches
- Other source fields — aoehexrange, autoattackdamage, damagehppercent, healthcalc1, physicaldamagecalc1

### DA_Samira19

- Matched spell fields — DamageAP, DamageAD
- Review — no direct mismatches
- Other source fields — autoattackdamage, captivateduration, numbullets, physicaldamagecalc1

### DA_Senna19

- Matched spell fields — SpellAD, SpellAP
- Review — effect_seconds 1.199 vs None
- Other source fields — aoerange, autoattackdamage, bonusda, duration, markerpercentofspellad, physicaldamagecalc1, physicaldamagecalc2

### DA_Seraphine19_Indie

- Matched spell fields — DamageAP
- Review — no direct mismatches
- Other source fields — autoattackdamage, extranotedamageap, genericcalc1, healamount, healradius, healthcalc1, highnotedamageap, magicdamagecalc1, magicdamagecalc2, magicdamagecalc3, popularityforreward, popularityperfreereroll, popularityperpaidreroll, rewardsforfirstupgrade, rewardsforsecondupgrade, risingstarextranotes, shieldamount, shieldcalc1, shieldduration

### DA_Sett19

- Matched spell fields — HealAmount
- Review — no direct mismatches
- Other source fields — autoattackdamage, bonusmaxhealth, bonusmaxhealthminusone, genericcalc1, healthcalc1, healthcalc2, healthscalepercent, heartsteelstanpercenthealth, heartsteelstanpercentincreasemaxbasedonmissinghealth, heartsteelstanrefreshduration, maxhealthdamage, physicaldamagecalc1

### DA_Shyvana19

- Matched spell fields — TransformHealthThreshold (×100), DragonHealth, DragonAttackSpeed (×100), DamageAP, ShieldAP
- Review — health 1000 vs None · effect_seconds 0 vs None
- Other source fields — attackspeedcalc1, autoattackdamage, magicdamagecalc1, numattacksdragon, shieldcalc1, shieldduration, shieldhppercent

### DA_Smeech19

- Matched spell fields — BeatGainMin, BeatGainMax, ShieldDuration, ShieldAP, AoEDamageAD, BaseDamagePerStrike, DamagePerBeat
- Review — no direct mismatches
- Other source fields — autoattackdamage, basebeatreq, emblemtailoringamount, genericcalc1, genericcalc3, magicdamagecalc3, maxstrikes, minstrikes, passiveduration, physicaldamagecalc1, physicaldamagecalc2, physicaldamagecalc3, resourcepersecond, shieldcalc1, specialdamageduration, specialdamageinterval, specialenemydamage, stack

### DA_Sona19

- Matched spell fields — PassiveNumEnemies, PassiveNumAllies, PassiveDuration, ActiveStunDuration, ActiveShieldDuration, ManaPerPassiveTick, PassiveDamage, PassiveShield, ActiveDamage, ActiveShieldBase
- Review — health 1000 vs None
- Other source fields — attackspeedcalc1, autoattackdamage, heartsteeladap, heartsteeladditionalpassiveallies, heartsteeladditionalpassiveeffectiveness, heartsteelmanaregen, ionicsparkattackspeed, kdamanaperpassivetickreduction, kdamanaregen, magicdamagecalc1, magicdamagecalc2, manacalc1, manaconversionmult, manaperattackconversionmult, manaregenconversionmult, passiveas, passivecadence, pentakillhealth, resourcestartcast, shieldcalc1, shieldcalc2, statconversionmult, truedamagepercenttruedamage

### DA_Swain19

- Matched spell fields — MaxHealthGainAP, DamagePassiveTransformed, HealAPForSubsequentCasts, DamageIncreaseForSubsequentCasts
- Review — no direct mismatches
- Other source fields — autoattackdamage, healanddamagetickrate, healthcalc1, healthcalc2, magicdamagecalc1, magicdamagecalc2

### DA_Syndra19

- Matched spell fields — PrimaryDamageAP, SecondaryDamageAP
- Review — no direct mismatches
- Other source fields — autoattackdamage, magicdamagecalc1, magicdamagecalc2, searchangleincreasepercheck, shredduration, shredpercent, startingbounceangle

### DA_Taliyah19

- Matched spell fields — WaveEveryNthCast, SmallSpellDamageAP, SpellDamageAP, PercentMaxHPDamageAP (×100)
- Review — effect_seconds 1.911 vs None
- Other source fields — autoattackdamage, chancechest, chancecoin, chancecomponent, componentcooldown, genericcalc1, knockupduration, magicdamagecalc1, magicdamagecalc2, maxgoldchest, mingoldchest, percentjunkperhit, percenttreasureperhit, smallspellnumrocks

### DA_Taric19

- Matched spell fields — ShieldAmountAP
- Review — no direct mismatches
- Other source fields — autoattackdamage, duration, shieldcalc1

### DA_Teemo19

- Matched spell fields — ViralDamage, ZombieExplosionDamage, CastDamage
- Review — no direct mismatches
- Other source fields — abilitycenterhexrange, autoattackdamage, dottickrate, magicdamagecalc1, magicdamagecalc2, magicdamagecalc3, percentreductionfromcenter, viralduration

### DA_Thresh19

- Matched spell fields — APHealBase, APHealthToSteal
- Review — effect_seconds 1.0 vs None
- Other source fields — autoattackdamage, captivateduration, captivatetimer, drainduration, durability, durabilitycalc1, genericcalc1, healthcalc1, magicdamagecalc1, numenemiestodrain, searchhexrange, tickrate

### DA_Tibbers19

- Matched spell fields — EnrageHealth, ShieldAP
- Review — health 1000 vs None
- Other source fields — attackspeedcalc1, autoattackdamage, decayoverseconds, enragead, enrageas, enragethreshold, shieldcalc1, shieldduration

### DA_Tristana19

- Matched spell fields — ADDamage, APDamage
- Review — effect_seconds 0.638 vs None
- Other source fields — autoattackdamage, finalshotpercentofnormalshot, physicaldamagecalc1, physicaldamagecalc2

### DA_TwistedFate19

- Matched spell fields — 2MatchGold, PrimaryTargetDamage, APDamage
- Review — effect_seconds 0 vs None
- Other source fields — 1matchgold, 3star5costdamage, attackspeed, attackspeedcalc1, autoattackdamage, burnpercent, duration, genericcalc1, lootchance, magicdamagecalc1, magicdamagecalc2, magicdamagecalc3, managrant, percentdamagepercost, secondaryonhiteffectiveness, traitattackspeed, uniquetraitmaxhealthdamage, woundpercent

### DA_Varus19

- Matched spell fields — DamageAP, DamageAD
- Review — no direct mismatches
- Other source fields — aoedamagepercent, aoehexrange, autoattackdamage, physicaldamagecalc1, physicaldamagecalc2, slowduration, slowlevel

### DA_Vayne19

- Matched spell fields — PercentMaxHealthDamage (×100), DamageAD
- Review — no direct mismatches
- Other source fields — autoattackdamage, durabilitycalc1, durabilityduration, genericcalc1, genericcalc2, genericcalc3, maxtumblehexdistance, numattacks, physicaldamagecalc1, tumblecooldown, tumbledurability

### DA_Vi19

- Matched spell fields — NumBonusAlliesForShield, BoardSlamsTotal, ShieldAmountAP, AllyShieldPercentAP, ADDamageOnTarget, ADDamageOnOtherUnits
- Review — no direct mismatches
- Other source fields — autoattackdamage, edmextraslams, edmupgradehealpercent, numstrikesforsimulatedauto, physicaldamagecalc1, physicaldamagecalc2, shieldcalc1, shieldcalc2, shieldduration

### DA_Viego19

- Matched spell fields — DamagePerSwordAD, DamagePerSwordAP
- Review — no direct mismatches
- Other source fields — autoattackdamage, genericcalc1, killstogainsword, numbaseswords, physicaldamagecalc1, stack, swordperstack

### DA_Vladimir19

- Matched spell fields — PassiveOmnivamp (×100), NumCastsForChandelier, APDamage, ChandelierDamage
- Review — no direct mismatches
- Other source fields — 3stardamageampnerf, autoattackdamage, captivateduration, captivatespellduration, damageminimumpercent, damagereductionperhexfromcenter, magicdamagecalc1, magicdamagecalc2, numenemiesmaincast, shredpercent

### DA_Wukong19

- Matched spell fields — HealAP, DamageAD
- Review — no direct mismatches
- Other source fields — autoattackdamage, healpercenthealth, healpercentinitial, healthcalc1, numclones, physicaldamagecalc1, resiststealperhit

### DA_Xayah19

- Matched spell fields — NumFeathers, FeatherDamageBase, FeatherDamageAP
- Review — no direct mismatches
- Other source fields — armorreduction, autoattackdamage, genericcalc1, physicaldamagecalc1, physicaldamagecalc2, physicaldamagecalc3, retractiondamage, tankbonusdamage

### DA_Yasuo19

- Matched spell fields — AOEHexRadius, SlashDamageAD, UltDamageAD, UltDamageAOEAD, UltDamageAOEAP
- Review — no direct mismatches
- Other source fields — autoattackdamage, genericcalc1, genericcalc2, numcaststoult, physicaldamagecalc1, physicaldamagecalc2, physicaldamagecalc3, slashhexlength, targetsearchradius, ultknockupduration

### DA_Yone19

- Matched spell fields — NumSpirits, AutoAttackDamage, PrimaryDamage, SecondaryDamage
- Review — no direct mismatches
- Other source fields — aoerangearoundcurrenttarget, genericcalc1, heartsteelstanarmorignore, heartsteelstanextraclones, magicdamagecalc1, magicdamagecalc2, magicdamagecalc3, numbonusenemies, percentstrikesontarget, physicaldamagecalc1, physicaldamagecalc2, physicaldamagecalc3, tanksbonusdamage

### DA_Yorick19

- Matched spell fields — APHeal, APDamagePerSecondInZone, DamageAmount
- Review — no direct mismatches
- Other source fields — autoattackdamage, chillamount, debuffduration, healthcalc1, hexrange, hpheal, magicdamagecalc1, magicdamagecalc2, upfronthealpercent, zonetickrate

### DA_Yunara19

- Matched spell fields — ADDamage, APDamage
- Review — effect_seconds 0 vs None
- Other source fields — autoattackdamage, numorbstoadd, physicaldamagecalc1

### DA_Yuumi19

- Matched spell fields — DoTDamageAP
- Review — no direct mismatches
- Other source fields — autoattackdamage, dotduration, genericcalc1, genericcalc2, genericcalc3, magicdamagecalc1, magicdamagecalc2, mrshredpersecond, numdiscstopop, numtargetstodistributediscs, popdamageap, poppeddotpercenttomaintarget, poppeddotpercenttoothertargets, tickrate

### DA_Zac19

- Matched spell fields — ChargeDuration, Durability (×100), HealAP, DamageAP
- Review — no direct mismatches
- Other source fields — autoattackdamage, durabilitycalc1, healhppercent, healpercentinitial, healthcalc1, healtickrate, hexrangeaoe, knockupduration, magicdamagecalc1

### DA_Zeri19

- Matched spell fields — LaserDamageAP, LaserDamageAD
- Review — no direct mismatches
- Other source fields — armorpen, autoattackdamage, bonusfighterdamage, bonustankdamage, genericcalc1, numlasers, physicaldamagecalc1, simulateautoeveryxlasers, uniquetraitadsteal, uniquetraithealththreshold

### DA_Ziggs19

- Matched spell fields — AADamageAP, InitialDamage, SecondaryDamageAP
- Review — effect_seconds 0.8 vs None
- Other source fields — autoattackdamage, magicdamagecalc1, magicdamagecalc2, magicdamagecalc3

### DA_Zoe19

- Matched spell fields — SpellDamageAP
- Review — no direct mismatches
- Other source fields — autoattackdamage, magicdamagecalc1
