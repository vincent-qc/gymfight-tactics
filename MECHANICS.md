# Set 19.2 mechanics review queue

Regenerate with `python -m training.coverage_inventory`. See [champion coverage](CHAMPIONS.md) for base kits.

The active simulator lists 175 items including 33 artifacts, 50 traits and 384 augments. 123 augments have combat rules including 7 hero variants. 365 augments are eligible for the solo offer pool before contextual filters.

## Evidence and limits

Each unchecked row needs independent validation against a same-patch client fight or game trace. A hook or rule identifies executable code. A game ID reference can be a condition or exclusion. A generic route may only parse grants. The test column counts literal ID presence in test source, so parameterized tests can be missed and a mention alone proves no behavior.

For executable coverage, run the loadout and team tests in `env/tests`. They check board participation, equipment and trait activation. Every champion, nonhero combat augment and equippable item has at least three configurations, including quest markers in `test_quest_items.py`. Each hero augment has five team scenarios plus two fights that transfer an artifact between copies in `test_hero_history.py`. Active Solo Leveling uses a one-champion board. The 49 fieldable traits are checked in three matchup settings. Mystical Instrument is a shop collectible covered by `test_composer.py`. These counts describe scenarios, not verified effect accuracy. `test_offer_coverage.py` checks each of 247 eligible noncombat offers on a starter board, a team saving gold and a team with a full bench. It exercises selection, replacement, resource conservation and exclusions. For payout boundaries see `test_champion_grants.py`, `test_item_grants.py`, `test_delayed_rewards.py` and `test_augment_payouts.py`.

`test_hero_edges.py` adds five focused regressions per hero. For every other combat augment, `test_augment_deltas.py` or `test_augment_triggers.py` checks a stat change or effect, and `test_shared_augments.py` checks opposing teams using the same pick. `test_economy_edges.py` checks offer rerolls and loss-to-win progression with scripted outcomes.

The artifact tests cover component bonuses, individual effects, selected artifact interactions, completed and radiant builds, and mid-fight equips with augments. `test_artifact_pairs.py` also checks starting stats and four seconds of combat for all distinct pairs in both slot orders. The 33 focused pairs have separate interaction checks. Same-hit ordering follows equipment slots in these tests. Item health gains cannot revive a holder at zero HP. Both assumptions need independent validation.

`test_lineup_settlement.py` plays 14 constructed matchups in both team orders and against a ghost, checking trait counts, damage, deaths, survivors and round settlement. The 28 boards include all champions and fieldable traits. Endgames assume the special units are unlocked. `test_trait_combinations.py` checks specific interactions. `test_masterwork_fights.py` checks each completed item across two fights with a radiant upgrade in between. `test_artifact_dynamics.py` treats zero-HP units awaiting death resolution as ineligible for a share of Void Gauntlet damage. The exact client ordering is unverified.

### Transition regressions

| Suite | Cases | What can change during the test |
|---|---:|---|
| `test_champion_interrupts.py` | 188 | Each champion has an attack or passive timing check and a spell release or passive check. Casts are compared with a caster killed before release. |
| `test_equipment_transitions.py` | 108 | Mid-fight equipment, component replacement and replay timing for 34 recipes. Quicksilver and Thief’s Gloves have separate timing restrictions. |
| `test_emblem_transitions.py` | 96 | Bench swaps, duplicates, merges and sales for 23 emblem IDs and one dual-emblem build. |
| `test_economy_pairs.py` | 91 | Thirteen early picks paired with seven later picks, using scripted results to check income, XP and rerolls through carousel. |
| `test_artifact_ownership.py` | 66 | Each artifact goes through a duplicate merge and a salvage sale followed by crafting on a new holder. |
| `test_roster_copies.py` | 188 | Every champion gets a full-bench upgrade test and a duplication and sale test with all other copies held by opponents. |
| `test_overtime_loadouts.py` | 180 | Six interactions with ordinary and radiant builds at each overtime second, including delayed damage, healing and shield decay. |
| `test_hero_matchups.py` | 168 | All 42 ordered pairs of different hero augments at levels 5–8, with an artifact on the attacking hero. |
| `test_path_cases.py` | 160 | Mirrored pursuit and target changes, with shortest paths checked by a separate flood fill. |
| `test_augment_transfer.py` | 116 | Nonhero combat picks after deployment and equipment changes, alongside a second augment. Double Up teammate context is supplied by the test. |
| `test_cast_reactions.py` | 94 | Each champion between Eternal Pact and Ionic Spark. Covers actual mana spent, passive attacks, free casts and interruption by lethal damage. |
| `test_replay_accounting.py` | 94 | Reconstruct team fights from serialized inputs for each champion as an artifact holder. Check events across sampling rates and reconcile attacks, casts and damage with every snapshot. |
| `test_combined_augments.py` | 232 | Three combat picks interact across shared timers, per-unit history, formation bonuses, equipment and overheal caps. |
| `test_artifact_procs.py` | 198 | Nine damaging artifacts each encounter 22 defenses, trigger restrictions and takedown scenarios. |
| `test_trait_thresholds.py` | 180 | Check stat changes at and below 34 breakpoints across ten traits, including duplicates and one or two emblems. |
| `test_inventory_rerolls.py` | 153 | Each equippable ID goes through Pandora’s Items, benching, removal and reforging. Check legal actions, observation values and draw pools. |
| `test_hero_reflections.py` | 126 | All seven heroes at three star levels in six formations. Compare landing cells and damage recipients after rotating both teams. |
| `test_support_overlap.py` | 111 | Twelve formations with ordered pairs of three support auras plus three triple-aura cases. Compare both teams with unequipped controls. |

For the 22 consumable IDs, see `test_duplicators.py`, `test_item_chests.py`, `test_ionic_consumables.py` and `test_removers.py`. The two Tiny Duplicator IDs share a charge. The six Stats on Stats actions are separate and covered in `test_boosters.py`. Consumable tests exercise planning actions, including rejected targets, overflow and stacking.

Historical flags come from `data/rules/item/audit.data.json`, `trait/audit.data.json` and `augments.data.json`. They are review prompts from 19.1 and may already be resolved by 19.2 changes. The active registries include patch overlays. This inventory cannot detect entities absent from every local catalog.

## Independent catalog comparison

One-time comparison with [CommunityDragon 19.2](https://static.communitydragon.org/tft/19.2/cdragon/tft/en_us.json), using distinct IDs in the TFTSet19 record. All 172 item IDs, 50 trait IDs and seven hero augment IDs were present locally. Of 348 distinct augment IDs, 337 matched directly. The other 11 have matching display names under these local IDs. Display names alone do not establish equal variant behavior.

- `DA_VIPAccess` family → `DA_BlindBox` family (five variants)
- `DA_DangerousDuet` family → `DA_StrangeDuet` family (three variants)
- `DA_Steamroll` → `DA_KeepingTempo`
- `DA_KnowledgeDownload` → `DA_KnowledgeDownloadI`
- `DA_BundleOShrooms` → `DA_BundleOShroomsSilver`

47 local augment IDs were absent under their exact ID in that record, including alternate names and non-solo entries. Recheck offer eligibility before treating the solo pool as a client distribution.

## Priority checks

- [ ] Replay targeting ties, path conflicts, move speed, projectile landing, crowd control, interrupted casts, shield expiry, execute versus revive ordering, summons and simultaneous deaths.
- [ ] Compare duplicate-item state, aura overlap and generated-item pools. Check Fishbones target rerolls and Indomitable pulls during blocked movement. Both flags now have engine consumers.
- [ ] Check all hero variants with duplicate holders, emblems, attack resets and mana locks. Compare strongest-unit ties and event order for Slay at exactly 100% crit and 12% target health.
- [ ] Compare generic reward parsing with actual inventory deltas, including full benches and merges. Aim High estimates item pools by role. Pandora’s Bench uses combination weights. Cloning retains an estimated fallback.
- [ ] Verify True Damage quest patterns, Ionic Spark signatures and reward delivery across rounds. The True Damage pattern is a single example. Verify Cheat Code payouts independently at stages 5 and 6+.

## Match scope

Excluded in the base research mode — encounters, real-time animation and planning clock simulation, Double Up teammates/cannons, client networking.

Historical game approximation areas from `data/rules/game/coverage.data.json`

- [ ] start and neutral rounds
- [ ] matchmaking
- [ ] carousel
- [ ] unlock market weights
- [ ] rare augment rewards
- [ ] stat boosters and cheat codes
- [ ] prismatic quests
- [ ] Ionic Spark high-tier gifts
- [ ] inventory overflow
- [ ] instruments
- [ ] combat augments and champion mechanics

## Artifacts (33)

| Review | ID | Name | Route | Test ID | Check or historical flag |
|---|---|---|---|---|---|
| [ ] | `DA_Artifact_AegisOfDawn` | Aegis of Dawn | aegisofdawn / start_primary | yes | Healing amount is ? in pinned tooltip and absent from effects. Stage healing formula unverified. Tooltip contains unresolved placeholders; do not treat missing numbers as known zeros. |
| [ ] | `DA_Artifact_AegisOfDusk` | Aegis of Dusk | aegisofdusk / start_primary | yes | Stage-scaling formula is not supplied; implements documented base18%MR damage and theft only. |
| [ ] | `DA_Artifact_BlightingJewel` | Blighting Jewel | blightingjewel / on_damage_primary | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_Artifact_CappaJuice` | Cappa Juice | cappajuice / on_death, on_takedown, start_primary | yes | Credits living damage contributors. Verify assist window and non-damage assists. Hats persist on equipped copies. Verify removal, transfers and death rounding. |
| [ ] | `DA_Artifact_Dawncore` | Dawncore | dawncore / discount, on_cast_secondary, start_primary | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_Artifact_DeathsDefiance` | Death's Defiance | deathsdefiance / modify_incoming_damage | yes | Uses quarter-second deferred nonlethal ticks; source gives4s total but not tick granularity. |
| [ ] | `DA_Artifact_EternalPact` | Eternal Pact | eternalpact / on_ally_cast, on_ally_death, on_team_ready | yes | Binding uses final starting health. Verify equal-health ties and six-second shield duration. |
| [ ] | `DA_Artifact_Fishbones` | Fishbones | fishbones / start_primary | yes | Check targeting cadence and range against footage. |
| [ ] | `DA_Artifact_ForbiddenIdol` | Forbidden Idol | forbiddenidol / modify_shield | yes | Order relative to incoming shield amplification and overtime needs verification. |
| [ ] | `DA_Artifact_GamblersBlade` | Gambler's Blade | gamblersblade / on_attack_primary, start_primary, tick_continuous | yes | Initial gold must be supplied in unit state. Live gold-bank rescaling after drops not yet implemented. Tooltip contains unresolved placeholders; do not treat missing numbers as known zeros. |
| [ ] | `DA_Artifact_GoldCollector` | Gold Collector | goldcollector / on_damage_primary, on_kill_holder | yes | Tooltip contains unresolved placeholders; do not treat missing numbers as known zeros. |
| [ ] | `DA_Artifact_HellfireHatchet` | Hellfire Hatchet | hellfirehatchet / on_attack_primary, on_damaged_primary, tick_continuous, tick_primary, update | yes | Compare stage boundaries and on-hit order against client. |
| [ ] | `DA_Artifact_HorizonFocus` | Horizon Focus | horizonfocus / on_stun | yes | Requires source attribution of a successfully applied stun in kernel; mere animation does not suffice. |
| [ ] | `DA_Artifact_Hullcrusher` | Hullcrusher | hullcrusher / start_primary | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_Artifact_InfinityForce` | Infinity Force | infinityforce / no local hook | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_Artifact_LichBane` | Lich Bane | lichbane / on_attack_primary, on_cast_primary | yes | Compare stage boundaries and on-hit order against client. |
| [ ] | `DA_Artifact_LightshieldCrest` | Lightshield Crest | lightshieldcrest / on_death, shield, start_primary | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_Artifact_LudensTempest` | Luden's Tempest | ludenstempest / on_kill_secondary | yes | Depends on fatal_overkill metadata and exact kill/overkill ordering supplied by kernel. |
| [ ] | `DA_Artifact_Manazane` | Manazane | manazane / on_cast_primary | yes | Check whether mana gained during a cast lock is lost, deferred or applied. |
| [ ] | `DA_Artifact_Mittens` | Mittens | mittens / filter_status, start_primary | yes | Movement-speed conversion assumes ordinary500 base MS; hex-duration conversion remains kernel approximation. |
| [ ] | `DA_Artifact_MogulsMail` | Mogul's Mail | mogulsmail / on_damaged_primary | yes | Taking-damage vs shield absorption trigger semantics need client verification. Tooltip contains unresolved placeholders; do not treat missing numbers as known zeros. |
| [ ] | `DA_Artifact_NavoriFlickerblade` | Flickerblades | flickerblades / on_attack_primary | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_Artifact_RapidFireCannon` | Rapid Firecannon | rapidfirecannon / on_kill_secondary, start_primary | yes | Pinned stat crosscheck damage_amp1.05 may encode a1.05multiplier rather than105%amp; preserved protected facts and flag source conflict. |
| [ ] | `DA_Artifact_SeekersArmguard` | Seeker's Armguard | seekersarmguard / on_takedown | yes | Credits living damage contributors. Verify assist window and non-damage assists. |
| [ ] | `DA_Artifact_SilvermereDawn` | Silvermere Dawn | silvermeredawn / filter_status, on_attack_primary, start_primary | yes | Fixed0.5AS is set before global overtime multiplier; interaction requires client verification. |
| [ ] | `DA_Artifact_SnipersFocus` | Sniper's Focus | snipersfocus / modify_outgoing_damage | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_Artifact_StatikkShiv` | Statikk Shiv | statikkshiv / on_attack_primary | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_Artifact_TheIndomitable` | The Indomitable | theindomitable / start_primary | yes | Check targeting cadence and range against footage. |
| [ ] | `DA_Artifact_TitanicHydra` | Titanic Hydra | titanichydra / on_attack_primary | yes | Compare stage boundaries and on-hit order against client. |
| [ ] | `DA_Artifact_VoidGauntlet` | Void Gauntlet | voidgauntlet / on_death | yes | Uses source MaxTime24 counter cap; tooltip does not mention that cap. Death order and split eligibility need client verification. |
| [ ] | `DA_Artifact_WitsEnd` | Wit's End | witsend / on_attack_primary, on_damage_primary | yes | Compare stage boundaries and on-hit order against client. |
| [ ] | `DA_Artifact_ZhonyasParadox` | Zhonya's Paradox | zhonyasparadox / on_damaged_primary | yes | Lethal threshold crossing/proc order needs client verification. |
| [ ] | `DA_Item_Artifact_TalismanOfAscension` | Talisman of Ascension | talismanofascension / start_primary | yes | MaxHP growth/current-health adjustment interaction and startup order require verification. |

## Other items, consumables and emblems (142)

| Review | ID | Name | Route | Test ID | Check or historical flag |
|---|---|---|---|---|---|
| [ ] | `DA_AdaptiveHelm` | Adaptive Helm | adaptivehelm / start_primary | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_AdaptiveHelm_Radiant` | Radiant Adaptive Helm | adaptivehelm / start_primary | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_Arcanist19_Emblem` | Arcanist Emblem | emblems / modify_outgoing_damage, on_attack_primary, on_cast_primary, on_damage_primary, on_kill_secondary, start_primary, tick_continuous / DA_Arcanist19 | yes | Source-only/cosmetic/economy/consumable entries may have no combat action; see each source description. |
| [ ] | `DA_ArchangelsStaff` | Archangel's Staff | archangelsstaff / start_primary | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_ArchangelsStaffRadiant` | Radiant Archangel's Staff | archangelsstaff / start_primary | — | Check stats, stacking and acquisition. |
| [ ] | `DA_Bard19_UniqueItem` | Bard's Horn of the Traveler | bardshornofthetraveler / start_primary | yes | Check first acquisition, meep count and XP sale timing. The model sells after combat. |
| [ ] | `DA_Bloodthirster` | Bloodthirster | bloodthirster / on_damaged_primary | yes | Threshold crossing against a single lethal packet requires client verification. |
| [ ] | `DA_BloodthirsterRadiant` | Radiant Bloodthirster | bloodthirster / on_damaged_primary | yes | Threshold crossing against a single lethal packet requires client verification. |
| [ ] | `DA_BlueBuff` | Blue Buff | bluebuff / start_secondary | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_BlueBuffRadiant` | Radiant Blue Buff | bluebuff / start_secondary | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_Bodyguard19_Emblem` | Bodyguard Emblem | emblems / modify_outgoing_damage, on_attack_primary, on_cast_primary, on_damage_primary, on_kill_secondary, start_primary, tick_continuous / DA_Bodyguard19 | yes | Source-only/cosmetic/economy/consumable entries may have no combat action; see each source description. |
| [ ] | `DA_BrambleVest` | Bramble Vest | bramblevest / modify_incoming_damage, on_damaged_primary, start_primary | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_BrambleVestRadiant` | Radiant Bramble Vest | bramblevest / modify_incoming_damage, on_damaged_primary, start_primary | — | Check stats, stacking and acquisition. |
| [ ] | `DA_ChaliceOfPower` | Chalice of Power | chaliceofpower / start_primary | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_Choreographer19_Emblem` | Choreographer Emblem | emblems / modify_outgoing_damage, on_attack_primary, on_cast_primary, on_damage_primary, on_kill_secondary, start_primary, tick_continuous / DA_Choreographer19 | yes | Source-only/cosmetic/economy/consumable entries may have no combat action; see each source description. |
| [ ] | `DA_Component_BFSword` | B.F. Sword | stats_only / no local hook | yes | Source-only/cosmetic/economy/consumable entries may have no combat action; see each source description. |
| [ ] | `DA_Component_ChainVest` | Chain Vest | stats_only / no local hook | yes | Source-only/cosmetic/economy/consumable entries may have no combat action; see each source description. |
| [ ] | `DA_Component_FryingPan` | Frying Pan | stats_only / no local hook | yes | Source-only/cosmetic/economy/consumable entries may have no combat action; see each source description. Tooltip contains unresolved placeholders; do not treat missing numbers as known zeros. |
| [ ] | `DA_Component_GiantsBelt` | Giant's Belt | stats_only / no local hook | yes | Source-only/cosmetic/economy/consumable entries may have no combat action; see each source description. |
| [ ] | `DA_Component_NeedlesslyLargeRod` | Needlessly Large Rod | stats_only / no local hook | yes | Source-only/cosmetic/economy/consumable entries may have no combat action; see each source description. |
| [ ] | `DA_Component_NegatronCloak` | Negatron Cloak | stats_only / no local hook | yes | Source-only/cosmetic/economy/consumable entries may have no combat action; see each source description. |
| [ ] | `DA_Component_RecurveBow` | Recurve Bow | stats_only / no local hook | yes | Source-only/cosmetic/economy/consumable entries may have no combat action; see each source description. |
| [ ] | `DA_Component_SparringGloves` | Sparring Gloves | stats_only / no local hook | yes | Source-only/cosmetic/economy/consumable entries may have no combat action; see each source description. |
| [ ] | `DA_Component_Spatula` | Spatula | stats_only / no local hook | — | Source-only/cosmetic/economy/consumable entries may have no combat action; see each source description. |
| [ ] | `DA_Component_TearOfTheGoddess` | Tear Of The Goddess | stats_only / no local hook | yes | Source-only/cosmetic/economy/consumable entries may have no combat action; see each source description. |
| [ ] | `DA_Consumable_ChampionDuplicator` | Champion Duplicator | use_consumable / duplicator | yes | Verify targeting and grant timing. |
| [ ] | `DA_Consumable_GoldenItemRemover` | Golden Item Remover | use_consumable / golden_remover | yes | Verify targeting and grant timing. |
| [ ] | `DA_Consumable_ItemRemover` | Item Remover | use_consumable / remover | yes | Verify targeting and grant timing. |
| [ ] | `DA_Consumable_LesserChampionDuplicator` | Lesser Champion Duplicator | use_consumable / lesser_duplicator | yes | Verify targeting and grant timing. |
| [ ] | `DA_Consumable_TinyChampionDuplicator` | Tiny Champion Duplicator | use_consumable / tiny_duplicator | yes | Verify targeting and grant timing. |
| [ ] | `DA_Crownguard` | Crownguard | crownguard / on_equip, start_primary | yes | Shield creation order relative to later item/trait maxHP grants requires start-phase verification. |
| [ ] | `DA_CrownguardRadiant` | Radiant Crownguard | crownguard / on_equip, start_primary | yes | Shield creation order relative to later item/trait maxHP grants requires start-phase verification. |
| [ ] | `DA_Deathblade` | Deathblade | deathblade / on_kill_holder, start_primary | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_DeathbladeRadiant` | Radiant Deathblade | deathblade / on_kill_holder, start_primary | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_DemonVision19_Emblem` | Rock Emblem | stats_only / no local hook / DA_DemonVision19 | — | Source-only/cosmetic/economy/consumable entries may have no combat action; see each source description. |
| [ ] | `DA_DragonsClaw` | Dragon's Claw | dragonsclaw / start_primary | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_DragonsClawRadiant` | Radiant Dragon's Claw | dragonsclaw / start_primary | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_EdgeOfNight` | Edge of Night | edgeofnight / on_damaged_primary | yes | Radiant untargetability duration omitted by source; uses normal1s explicitly as unresolved fallback. |
| [ ] | `DA_EdgeOfNightRadiant` | Radiant Edge of Night | edgeofnight / on_damaged_primary | yes | Radiant untargetability duration omitted by source; uses normal1s explicitly as unresolved fallback. |
| [ ] | `DA_Evenshroud` | Evenshroud | evenshroud / start_primary, tick_primary | — | Check stats, stacking and acquisition. |
| [ ] | `DA_EvenshroudRadiant` | Radiant Evenshroud | evenshroud / start_primary, tick_primary | — | Check stats, stacking and acquisition. |
| [ ] | `DA_Frontman19_Emblem` | Frontman Emblem | emblems / modify_outgoing_damage, on_attack_primary, on_cast_primary, on_damage_primary, on_kill_secondary, start_primary, tick_continuous / DA_Frontman19 | yes | Source-only/cosmetic/economy/consumable entries may have no combat action; see each source description. |
| [ ] | `DA_GargoyleStoneplate` | Gargoyle Stoneplate | gargoylestoneplate / tick_continuous, tick_primary | yes | Current targeting-count refresh uses item tick cadence; instantaneous target-change refresh pending shared hook. |
| [ ] | `DA_GargoyleStoneplate_Radiant` | Radiant Gargoyle Stoneplate | gargoylestoneplate / tick_continuous, tick_primary | — | Current targeting-count refresh uses item tick cadence; instantaneous target-change refresh pending shared hook. |
| [ ] | `DA_GiantSlayer` | Giant Slayer | giantslayer / modify_outgoing_damage | — | Pinned source base damage_amp0.15 conflicts with tooltip-only conditional bonus; shared stats retained unchanged as required. |
| [ ] | `DA_GiantSlayer_Radiant` | Radiant Giant Slayer | giantslayer / modify_outgoing_damage | — | Pinned source base damage_amp0.15 conflicts with tooltip-only conditional bonus; shared stats retained unchanged as required. |
| [ ] | `DA_GlitterBomb19_Emblem` | Hyperpop Emblem | stats_only / no local hook / DA_GlitterBomb19 | yes | Source-only/cosmetic/economy/consumable entries may have no combat action; see each source description. |
| [ ] | `DA_GuinsoosRageblade` | Guinsoo's Rageblade | guinsoosrageblade / start_primary | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_GuinsoosRagebladeRadiant` | Radiant Guinsoo's Rageblade | guinsoosrageblade / start_primary | — | Check stats, stacking and acquisition. |
| [ ] | `DA_HandOfJustice` | Hand Of Justice | handofjustice / on_damaged_primary, start_primary, tick_continuous, tick_primary, update | yes | Healing across50% threshold currently refreshed on periodic tick; exact immediate update after heal pending. |
| [ ] | `DA_HandOfJusticeRadiant` | Radiant Hand of Justice | handofjustice / on_damaged_primary, start_primary, tick_continuous, tick_primary, update | — | Healing across50% threshold currently refreshed on periodic tick; exact immediate update after heal pending. |
| [ ] | `DA_Heartsteel19_Emblem` | Heartsteel Emblem | stats_only / no local hook / DA_Heartsteel19 | yes | Source-only/cosmetic/economy/consumable entries may have no combat action; see each source description. |
| [ ] | `DA_Heartsteel19_PrismaticQuestItem` | Heartsteel Prismatic Quest | stats_only / no local hook | — | Source-only/cosmetic/economy/consumable entries may have no combat action; see each source description. |
| [ ] | `DA_Heavenscale19_DangerousItem` | Scroll of The Beast | scrollofthebeast / no local hook | yes | Check XP rounding and level 11 shop odds. The special finale is unmodeled. |
| [ ] | `DA_Heavenscale19_HeavenlyPrayer` | Scroll of Heavenly Prayer | scrollofheavenlyprayer / start_primary | yes | Role pools approximate recommended items. Verify champion lists and roll timing. |
| [ ] | `DA_HextechGunblade` | Hextech Gunblade | hextechgunblade / on_damage_primary | yes | Tooltip contains unresolved placeholders; do not treat missing numbers as known zeros. |
| [ ] | `DA_HextechGunbladeRadiant` | Radiant Hextech Gunblade | hextechgunblade / on_damage_primary | yes | Tooltip contains unresolved placeholders; do not treat missing numbers as known zeros. |
| [ ] | `DA_Hitmaker19_Emblem` | Hitmaker Emblem | stats_only / no local hook / DA_Hitmaker19 | yes | Source-only/cosmetic/economy/consumable entries may have no combat action; see each source description. |
| [ ] | `DA_IllBeats19_Emblem` | IllBeats Emblem | stats_only / no local hook / DA_Illbeats19 | yes | Source-only/cosmetic/economy/consumable entries may have no combat action; see each source description. |
| [ ] | `DA_InfinityEdge` | Infinity Edge | infinityedge / start_primary | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_InfinityEdgeRadiant` | Radiant Infinity Edge | infinityedge / start_primary | — | Check stats, stacking and acquisition. |
| [ ] | `DA_IonicSpark` | Ionic Spark | ionicspark / on_enemy_cast, tick_primary | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_IonicSpark19_Emblem` | Ionic Spark Emblem | ionicsparkemblem / no local hook / DA_IonicSpark19 | — | Emblem trait grant handled by source emblem mapping; no unrelated fake AP proc. |
| [ ] | `DA_IonicSpark19_GreaterEncore` | Encore | Ionic Spark / copy | — | Check reward weights, persistence and emblem targeting. |
| [ ] | `DA_IonicSpark19_LargeAPConsumable` | Large Hex Mix | Ionic Spark / ap | — | Check reward weights, persistence and emblem targeting. |
| [ ] | `DA_IonicSpark19_LargeASConsumable` | Large Shark Chips | Ionic Spark / as_pct | — | Check reward weights, persistence and emblem targeting. |
| [ ] | `DA_IonicSpark19_LargeCritConsumable` | Large Purritos Bag | Ionic Spark / crit | — | Check reward weights, persistence and emblem targeting. |
| [ ] | `DA_IonicSpark19_LargeHPConsumable` | Large SHREDDED Celery | Ionic Spark / hp_pct | — | Check reward weights, persistence and emblem targeting. |
| [ ] | `DA_IonicSpark19_LesserEncore` | Small Encore | Ionic Spark / copy | — | Check reward weights, persistence and emblem targeting. |
| [ ] | `DA_IonicSpark19_PrismaticQuestItem` | Ionic Spark Prismatic Quest | ionicsparkquest / no local hook | — | Quest progression/rewards not supplied as complete combat behavior; no fake periodic buff. |
| [ ] | `DA_IonicSpark19_SmallADConsumable` | Fearless Charm | Ionic Spark / ad_pct | — | Check reward weights, persistence and emblem targeting. |
| [ ] | `DA_IonicSpark19_SmallAPConsumable` | Passion Charm | Ionic Spark / ap | — | Check reward weights, persistence and emblem targeting. |
| [ ] | `DA_IonicSpark19_SmallASConsumable` | Energetic Charm | Ionic Spark / as_pct | — | Check reward weights, persistence and emblem targeting. |
| [ ] | `DA_IonicSpark19_SmallCritConsumable` | Lucky Charm | Ionic Spark / crit | — | Check reward weights, persistence and emblem targeting. |
| [ ] | `DA_IonicSpark19_SmallHPConsumable` | Joyous Charm | Ionic Spark / hp_pct | — | Check reward weights, persistence and emblem targeting. |
| [ ] | `DA_IonicSparkRadiant` | Radiant Ionic Spark | ionicspark / on_enemy_cast, tick_primary | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_Jazz19_Emblem` | Jazz Emblem | stats_only / no local hook / DA_Jazz19 | — | Source-only/cosmetic/economy/consumable entries may have no combat action; see each source description. |
| [ ] | `DA_JeweledGauntlet` | Jeweled Gauntlet | jeweledgauntlet / start_primary | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_JeweledGauntletRadiant` | Radiant Jeweled Gauntlet | jeweledgauntlet / start_primary | — | Check stats, stacking and acquisition. |
| [ ] | `DA_Juggernaut19_Emblem` | Juggernaut Emblem | emblems / modify_outgoing_damage, on_attack_primary, on_cast_primary, on_damage_primary, on_kill_secondary, start_primary, tick_continuous / DA_Juggernaut19 | yes | Source-only/cosmetic/economy/consumable entries may have no combat action; see each source description. |
| [ ] | `DA_KDA19_Emblem` | K/DA Emblem | stats_only / no local hook / DA_KDA19 | yes | Source-only/cosmetic/economy/consumable entries may have no combat action; see each source description. |
| [ ] | `DA_KDA19_PrismaticQuestItem` | KDA Prismatic Quest | stats_only / no local hook | — | Source-only/cosmetic/economy/consumable entries may have no combat action; see each source description. |
| [ ] | `DA_KrakensFury` | Kraken's Fury | krakensfury / on_attack_primary | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_KrakensFury_Radiant` | Radiant Kraken's Fury | krakensfury / on_attack_primary | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_LastWhisper` | Last Whisper | lastwhisper / on_damage_primary | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_LastWhisperRadiant` | Radiant Last Whisper | lastwhisper / on_damage_primary | — | Check stats, stacking and acquisition. |
| [ ] | `DA_LuckyItemChest` | Lucky Item Chest | use_consumable / lucky_chest | yes | Armory uses three role-based recommendations. Check per-champion offers. |
| [ ] | `DA_Manager19_Emblem` | Manager Emblem | emblems / modify_outgoing_damage, on_attack_primary, on_cast_primary, on_damage_primary, on_kill_secondary, start_primary, tick_continuous / DA_Manager19 | yes | Source-only/cosmetic/economy/consumable entries may have no combat action; see each source description. |
| [ ] | `DA_MasterworkUpgrade` | Masterwork Upgrade | use_consumable / masterwork | yes | Verify targeting and grant timing. |
| [ ] | `DA_Morellonomicon` | Morellonomicon | morellonomicon / on_damage_primary | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_MorellonomiconRadiant` | Radiant Morellonomicon | morellonomicon / on_damage_primary | — | Check stats, stacking and acquisition. |
| [ ] | `DA_Mosher19_Emblem` | Slayer Emblem | emblems / modify_outgoing_damage, on_attack_primary, on_cast_primary, on_damage_primary, on_kill_secondary, start_primary, tick_continuous / DA_Mosher19 | yes | Source-only/cosmetic/economy/consumable entries may have no combat action; see each source description. |
| [ ] | `DA_NashorsTooth` | Nashor's Tooth | nashorstooth / on_attack_primary | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_NashorsToothRadiant` | Radiant Nashor's Tooth | nashorstooth / on_attack_primary | — | Check stats, stacking and acquisition. |
| [ ] | `DA_Oceansong19_Emblem` | Beach Pop Emblem | stats_only / no local hook / DA_OceanSong19 | yes | Source-only/cosmetic/economy/consumable entries may have no combat action; see each source description. |
| [ ] | `DA_Pentakill19_Emblem` | Pentakill Emblem | stats_only / no local hook / DA_Pentakill19 | — | Source-only/cosmetic/economy/consumable entries may have no combat action; see each source description. |
| [ ] | `DA_Pentakill19_PrismaticQuestItem` | Pentakill Prismatic Quest | stats_only / no local hook | — | Source-only/cosmetic/economy/consumable entries may have no combat action; see each source description. |
| [ ] | `DA_Prodigy19_Emblem` | Prodigy Emblem | prodigy_emblem / on_cast_primary / DA_Prodigy19 | yes | Source-only/cosmetic/economy/consumable entries may have no combat action; see each source description. |
| [ ] | `DA_ProtectorsVow` | Protector's Vow | protectorsvow / on_damaged_primary, start_primary, start_secondary | yes | No shield duration in source; keeps until combat end as explicit unresolved assumption. |
| [ ] | `DA_ProtectorsVowRadiant` | Radiant Protector's Vow | protectorsvow / on_damaged_primary, start_primary, start_secondary | yes | No shield duration in source; keeps until combat end as explicit unresolved assumption. |
| [ ] | `DA_Quicksilver` | Quicksilver | quicksilver / start_primary | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_QuicksilverRadiant` | Radiant Quicksilver | quicksilver / start_primary | — | Check stats, stacking and acquisition. |
| [ ] | `DA_RabadonsDeathcap` | Rabadon's Deathcap | rabadonsdeathcap / start_primary | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_RabadonsDeathcap_Radiant` | Radiant Rabadon's Deathcap | rabadonsdeathcap / start_primary | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_RadiantLuckyItemChest` | Radiant Lucky Item Chest | use_consumable / radiant_lucky_chest | yes | Armory uses three role-based recommendations. Check per-champion offers. |
| [ ] | `DA_RanduinsOmen` | Randuin's Omen | randuinsomen / start_primary | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_RedBuff` | Red Buff | redbuff / on_damage_primary | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_RedBuffRadiant` | Radiant Red Buff | redbuff / on_damage_primary | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_Reforger` | Reforger | use_consumable / reforger | yes | The action rerolls one loose item. Reforging an entire equipped set is not modeled. |
| [ ] | `DA_Renegade19_Emblem` | Renegade Emblem | emblems / modify_outgoing_damage, on_attack_primary, on_cast_primary, on_damage_primary, on_kill_secondary, start_primary, tick_continuous / DA_Renegade19 | yes | Source-only/cosmetic/economy/consumable entries may have no combat action; see each source description. |
| [ ] | `DA_ScissorSalvager` | Salvager | return_gear / salvage | yes | Check special items without recipes. |
| [ ] | `DA_SpearOfShojin` | Spear of Shojin | spearofshojin / on_attack_primary | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_SpearOfShojinRadiant` | Radiant Spear of Shojin | spearofshojin / on_attack_primary | — | Check stats, stacking and acquisition. |
| [ ] | `DA_SpiritVisage` | Spirit Visage | spiritvisage / start_primary | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_SpiritVisage_Radiant` | Radiant Spirit Visage | spiritvisage / start_primary | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_SteadfastHeart` | Steadfast Heart | steadfastheart / modify_incoming_damage | yes | Durability added with existing durability before cap; exact cap remains kernel rule. |
| [ ] | `DA_SteadfastHeartRadiant` | Radiant Steadfast Heart | steadfastheart / modify_incoming_damage | yes | Durability added with existing durability before cap; exact cap remains kernel rule. |
| [ ] | `DA_SteraksGage` | Sterak's Gage | steraksgage / on_damaged_primary | yes | Rapid decay modeled linearly over sourced4/6s. Source does not specify exact decay curve. |
| [ ] | `DA_SteraksGageRadiant` | Radiant Sterak's Gage | steraksgage / on_damaged_primary | yes | Rapid decay modeled linearly over sourced4/6s. Source does not specify exact decay curve. |
| [ ] | `DA_StrikersFlail` | Striker's Flail | strikersflail / on_critical | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_StrikersFlailRadiant` | Radiant Striker's Flail | strikersflail / on_critical | — | Check stats, stacking and acquisition. |
| [ ] | `DA_SunfireCape` | Sunfire Cape | sunfirecape / start_primary | yes | Strongest global burn/nonstacking logic delegated kernel. Target tie selection not independently sourced. |
| [ ] | `DA_SunfireCape_Radiant` | Radiant Sunfire Cape | sunfirecape / start_primary | — | Strongest global burn/nonstacking logic delegated kernel. Target tie selection not independently sourced. |
| [ ] | `DA_Swiftstriker19_Emblem` | Swiftstriker Emblem | emblems / modify_outgoing_damage, on_attack_primary, on_cast_primary, on_damage_primary, on_kill_secondary, start_primary, tick_continuous / DA_Swiftstriker19 | yes | Source-only/cosmetic/economy/consumable entries may have no combat action; see each source description. Tooltip contains unresolved placeholders; do not treat missing numbers as known zeros. |
| [ ] | `DA_TacticiansCape` | Tactician's Cape | tacticians / on_death, on_victory, start_primary | yes | Verify payout eligibility for dead or benched holders and temporary copies. |
| [ ] | `DA_TacticiansCrown` | Tacticians Crown | tacticians / on_death, on_victory, start_primary | yes | Verify payout eligibility for dead or benched holders and temporary copies. |
| [ ] | `DA_TacticiansShield` | Tacticians Shield | tacticians / on_death, on_victory, start_primary | yes | Verify payout eligibility for dead or benched holders and temporary copies. |
| [ ] | `DA_ThiefsGloves` | Thief's Gloves | thiefsgloves / start_primary | yes | Actual random-item drop table not supplied; retains explicit existing craftable/radiant pool, including source-only team-size entries. |
| [ ] | `DA_ThiefsGlovesRadiant` | Radiant Thief's Gloves | thiefsgloves / start_primary | yes | Actual random-item drop table not supplied; retains explicit existing craftable/radiant pool, including source-only team-size entries. |
| [ ] | `DA_TitansResolve` | Titan's Resolve | titansresolve / on_attack_primary, on_damaged_primary, stack | yes | Duplicate copies currently share per-ID state; exact per-copy stack ownership needs slot identities. |
| [ ] | `DA_TitansResolve_Radiant` | Radiant Titan's Resolve | titansresolve / on_attack_primary, on_damaged_primary, stack | yes | Duplicate copies currently share per-ID state; exact per-copy stack ownership needs slot identities. |
| [ ] | `DA_TrueDamage19_Emblem` | True Damage Emblem | stats_only / no local hook / DA_TrueDamage19 | — | Source-only/cosmetic/economy/consumable entries may have no combat action; see each source description. |
| [ ] | `DA_TrueDamage19_PrismaticQuestItem` | True Damage Prismatic Quest | stats_only / no local hook | — | Source-only/cosmetic/economy/consumable entries may have no combat action; see each source description. |
| [ ] | `DA_Virtuosos19_Emblem` | Classical Emblem | emblems / modify_outgoing_damage, on_attack_primary, on_cast_primary, on_damage_primary, on_kill_secondary, start_primary, tick_continuous / DA_Virtuosos19 | yes | Source-only/cosmetic/economy/consumable entries may have no combat action; see each source description. |
| [ ] | `DA_VoidStaff` | Void Staff | voidstaff / on_damage_primary | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_VoidStaffRadiant` | Radiant Void Staff | voidstaff / on_damage_primary | — | Check stats, stacking and acquisition. |
| [ ] | `DA_WarmogsArmor` | Warmog's Armor | warmogsarmor / start_primary | yes | Check stats, stacking and acquisition. |
| [ ] | `DA_WarmogsArmorRadiant` | Radiant Warmog's Armor | warmogsarmor / start_primary | — | Check stats, stacking and acquisition. |
| [ ] | `DA_ZZRotPortal` | Zz'Rot Portal | zzrotportal / no local hook | yes | Voidspawn summon stats by stage are absent; no arbitrary500HP summon claimed correct. |
| [ ] | `DA_ZekesHerald` | Zeke's Herald | zekesherald / start_primary | yes | Check stats, stacking and acquisition. |
| [ ] | `TFT_Consumable_ChampionDuplicator_I` | Tiny Champion Duplicator | use_consumable / tiny_duplicator | yes | Verify targeting and grant timing. |
| [ ] | `TFT_Emblem_CHANGEME` | Prodigy Emblem | prodigy_emblem / on_cast_primary / DA_Prodigy19 | yes | Source-only/cosmetic/economy/consumable entries may have no combat action; see each source description. |

## Traits (50)

| Review | ID | Name | Route | Test ID | Check or historical flag |
|---|---|---|---|---|---|
| [ ] | `DA_Akali_TrueDamage19_UniqueTrait` | Freestyle | apply / review champion delegation | — | Champion-specific unique behavior delegated to champion module; implementation there must be separately verified. No blanket ability-variable stat grant. |
| [ ] | `DA_Alistar19_UniqueTrait` | Country | apply / review champion delegation | — | Champion-specific unique behavior delegated to champion module; implementation there must be separately verified. No blanket ability-variable stat grant. |
| [ ] | `DA_Amumu19_UniqueTrait` | Emo | apply / review champion delegation | — | Champion-specific unique behavior delegated to champion module; implementation there must be separately verified. No blanket ability-variable stat grant. |
| [ ] | `DA_Arcanist19` | Arcanist | apply | yes | Champion-specific unique behavior delegated to champion module; implementation there must be separately verified. No blanket ability-variable stat grant. |
| [ ] | `DA_BaronNashor19_UniqueTrait` | One Monster Band | apply / review champion delegation | — | Champion-specific unique behavior delegated to champion module; implementation there must be separately verified. No blanket ability-variable stat grant. |
| [ ] | `DA_Bodyguard19` | Bodyguard | apply, on_tick, update | yes | Buff removed when last living Bodyguard dies; per-tick update and death timing require kernel dispatch. |
| [ ] | `DA_Choreographer19` | Choreographer | apply | yes | Five-piece DashPercentHealthTriger source variable has no complete behavioral description. |
| [ ] | `DA_Collab19` | Collab | apply, on_damage, on_damaged, trigger | yes | Combat AD/AP inspirations implemented; exact repeated-inspiration duration/stack interpretation and champion-copy rewards remain unverified/out of scope. |
| [ ] | `DA_DemonVision19` | Rock | apply | yes | Infernal Idol stats, star scaling, projectile geometry and repeat-damage definition absent. No fabricated summon. |
| [ ] | `DA_DrMundo19_UniqueTrait` | Record Mogul | apply / review champion delegation | — | Champion-specific unique behavior delegated to champion module; implementation there must be separately verified. No blanket ability-variable stat grant. |
| [ ] | `DA_EDM19` | EDM | apply | — | Upgrade gate is exposed as edm_upgraded; owning champion must implement sourced upgrade packet. |
| [ ] | `DA_Encore19` | Encore | apply, on_cast, projectile_amounts, projectile_damage | — | Only projectile abilities qualify. Generic AD damage-on-cast removed; owning projectile implementation must apply extra projectile effectiveness. |
| [ ] | `DA_Frontman19` | Frontman | apply, on_cast | yes | HP percent combined with all-source multipliers; first cast transition implemented. |
| [ ] | `DA_Garen19_UniqueTrait` | Synthwave | apply, on_damaged / review champion delegation | — | Champion-specific unique behavior delegated to champion module; implementation there must be separately verified. No blanket ability-variable stat grant. |
| [ ] | `DA_GlitterBomb19` | Hyperpop | apply | yes | Requires hype_level input for cumulative bonuses; between-combat Hype/reward processing out of scope. |
| [ ] | `DA_Gwen19_UniqueTrait` | Melodic Heart | apply / review champion delegation | — | Champion-specific unique behavior delegated to champion module; implementation there must be separately verified. No blanket ability-variable stat grant. |
| [ ] | `DA_Heartsteel19` | Heartsteel | apply, upgraded | yes | Bias choice/ability empowers require input and champion implementation. Prismatic car/ascension behavior unresolved. Duplicate tier styles in source. Sona healing/shield-power direction needs verification. Emblem team bonus activation not implemented. |
| [ ] | `DA_Heavenscale19` | Gu Feng | apply | — | Check timing of the one-time scroll choice and the level 11 finale. |
| [ ] | `DA_Hitmaker19` | Hitmaker | apply | yes | Most-items selection implemented; ties use star/AD/UID as explicit unverified policy. Big Shot size increase is cosmetic. |
| [ ] | `DA_Illbeats19` | Illbeats | apply | yes | Slider allocation and per-decibel stat conversion absent; no guessed mix. |
| [ ] | `DA_IonicSpark19` | Ionic Spark | apply, fan_waves | yes | Letters heal/AS and tier health implemented. Personalized-gift AD/AP choice, fan targeting, fan-rush summons/progression rewards unresolved. |
| [ ] | `DA_Janna19_UniqueTrait` | Windblessed | apply / review champion delegation | — | Champion-specific unique behavior delegated to champion module; implementation there must be separately verified. No blanket ability-variable stat grant. |
| [ ] | `DA_Jazz19` | Jazz | apply | yes | Counts source-active nonunique traits. Start-phase ordering of proportionalHP relative to other team bonuses needs verification. |
| [ ] | `DA_Juggernaut19` | Juggernaut | apply, on_damaged, on_tick, update | yes | Linear missingHP interpolation between sourced min/max is explicit hypothesis; source does not supply nonlinear curve. |
| [ ] | `DA_KDA19` | K/DA | apply | yes | Shared counter must use total KDA star levels. Four-star ascension unsupported. Global stun/burn songs trigger once per team via living leader. Exact song damage tick cadence and AS decay curve not source-certified. |
| [ ] | `DA_Malzahar19_UniqueTrait` | Composer | apply / review champion delegation | yes | Shop collection, team AP and Baron unlock. Check offer odds, price, eligibility and damage credit. |
| [ ] | `DA_Manager19` | Manager | apply | yes | Requires explicit manager_spotlight input; physical spotlight placement rules not simulated. |
| [ ] | `DA_MissFortune19_UniqueTrait` | 8-Bit | apply / review champion delegation | — | Champion-specific unique behavior delegated to champion module; implementation there must be separately verified. No blanket ability-variable stat grant. |
| [ ] | `DA_Mosher19` | Slayer | apply, on_damaged, on_tick, update | yes | Linear missingHP scaling to sourced maximum; exact curve not independently specified. |
| [ ] | `DA_MysticInstrument19` | Mystical Instrument | apply / review champion delegation | yes | Shop collection, team AP and Baron unlock. Check offer odds, price, eligibility and damage credit. |
| [ ] | `DA_Nidalee19_UniqueTrait` | Mariachi | apply / review champion delegation | — | Champion-specific unique behavior delegated to champion module; implementation there must be separately verified. No blanket ability-variable stat grant. |
| [ ] | `DA_Nunu19_UniqueTrait` | Disco | apply, on_cast / review champion delegation | yes | Champion-specific unique behavior delegated to champion module; implementation there must be separately verified. No blanket ability-variable stat grant. |
| [ ] | `DA_OceanSong19` | Beach Pop | apply | yes | Requires explicit ocean_song_empowered input. Physical instrument placement and per-instrument special mechanics not implemented. |
| [ ] | `DA_Pentakill19` | Pentakill | apply, finish_hit, mosh_pit | yes | AD/AP implemented. Executions/limited ghoul spawns/Iron Maiden stats/mosh pit require dedicated sourced objects. Duplicate inconsistent tiers retained in source. |
| [ ] | `DA_Prodigy19` | Prodigy | apply, on_damage | yes | Five-piece ability-damage healing implemented; lowest percentHP ties deterministic. |
| [ ] | `DA_Rakan19_UniqueTrait` | Boy Band | apply / review champion delegation | — | Champion-specific unique behavior delegated to champion module; implementation there must be separately verified. No blanket ability-variable stat grant. |
| [ ] | `DA_Rell19_UniqueTrait` | Beat Master | apply / review champion delegation | — | Champion-specific unique behavior delegated to champion module; implementation there must be separately verified. No blanket ability-variable stat grant. |
| [ ] | `DA_Renegade19` | Renegade | apply | yes | Precision and duplicate Precision crit multiplier exposed; packet eligibility remains kernel/champion responsibility. |
| [ ] | `DA_RnB19` | R&B | apply | — | Team ability-damage reduction implemented via metadata. Mel/Rell redirect/soul-link healing requires champion-agent cooperation. |
| [ ] | `DA_Seraphine19_IndieTrait` | Indie | apply / review champion delegation | — | Check follower draw weights, note targeting, timing and retained upgrades. |
| [ ] | `DA_Seraphine19_RisingStarTrait` | Rising Star | apply / review champion delegation | — | Check follower draw weights, note targeting, timing and retained upgrades. |
| [ ] | `DA_Seraphine19_SuperstarTrait` | Superstar | apply / review champion delegation | — | Check follower draw weights, note targeting, timing and retained upgrades. |
| [ ] | `DA_Sona19_UniqueTrait` | Producer | apply / review champion delegation | — | Champion-specific unique behavior delegated to champion module; implementation there must be separately verified. No blanket ability-variable stat grant. |
| [ ] | `DA_Swiftstriker19` | Swiftstriker | apply | yes | Sourced teamAS, every2s per-member stacks and5stack cap implemented. |
| [ ] | `DA_Teemo19_UniqueTrait` | Hype Man | apply / review champion delegation | — | Champion-specific unique behavior delegated to champion module; implementation there must be separately verified. No blanket ability-variable stat grant. |
| [ ] | `DA_Trickshot19` | Trickshot | apply, on_attack, on_damage | — | Both attack/ability damage bounce; raw premitigation metadata preferred, postmitigation fallback remains a known formula gap. Projectile geometry/delays/cross-bounce crit rules not supplied. |
| [ ] | `DA_TrueDamage19` | True Damage | apply, on_attack, on_damage | yes | Requires explicit true_damage_side=A; absent side gives no invented bonus. Source duplicate A/B tier rows conflict. Bonus-damage base and amplification order not client-certified. |
| [ ] | `DA_TwistedFate19_UniqueTrait` | Tango | apply / review champion delegation | — | Champion-specific unique behavior delegated to champion module; implementation there must be separately verified. No blanket ability-variable stat grant. |
| [ ] | `DA_Virtuosos19` | Classical | advance, apply, on_enemy_death, reduction | yes | Base DamageAmp implemented. Champion-specific Captivate definitions/status assignment, accumulation, reduction and rose healing not implemented by generic trait module. |
| [ ] | `DA_Zeri19_UniqueTrait` | Goth | apply / review champion delegation | — | Champion-specific unique behavior delegated to champion module; implementation there must be separately verified. No blanket ability-variable stat grant. |

## Hero augments (7)

| Review | ID | Name | Route | Test ID | Check or historical flag |
|---|---|---|---|---|---|
| [ ] | `DA_Annie19_HeroAugment` | Tibbers! I Can't See the Stage | hero / annie | — | effect_seconds, secondary_range, no_tibbers, dismount |
| [ ] | `DA_Elise19_HeroAugment` | Bite Marks | hero / elise | — | effect_seconds, recast_seconds, starting_mana, landing |
| [ ] | `DA_Kennen19_HeroAugment` | He's Electric | hero / kennen | yes | effect_seconds, lightning_delay, storm_collision, mana_lock_seconds |
| [ ] | `DA_Lillia19_HeroAugment` | Dancin' n' Prancin' | hero / lillia | — | effect_seconds, starting_mana, dust_ticks, landing |
| [ ] | `DA_Olaf19_HeroAugment` | Axe Crescendo | hero / olaf | yes | cast_seconds, effect_seconds, damage_scaling, mana_lock |
| [ ] | `DA_Renekton19_HeroAugment` | Lifeguard on Duty | hero / renekton | — | cast_seconds, effect_seconds, hit_interval, rescue_landing, solo |
| [ ] | `DA_Sett19_HeroAugment` | Punch Line | hero / sett | yes | effect_seconds, damage_scaling, corpse_collision |

## Other solo combat augments (110)

| Review | ID | Name | Route | Test ID | Check or historical flag |
|---|---|---|---|---|---|
| [ ] | `DA_18_FOURcing` | FOURcing | fourcing | yes | inputs — champion_uid |
| [ ] | `DA_19_HundredPercentChanceOfSlay` | 100% Chance of Slay | slay | — | Check combat triggers. |
| [ ] | `DA_19_RareCollection` | Rare Collection | rare | — | inputs — unlockable_ids |
| [ ] | `DA_ArcaneViktory` | Arcane Viktor-y | viktor | — | Check combat triggers. |
| [ ] | `DA_ArmedAndGenerous` | Armed and Generous | gunblade | — | Check combat triggers. |
| [ ] | `DA_ArmorStand` | Armor Stand | dummy | yes | armor_stand_tank_pool |
| [ ] | `DA_Ascension` | Ascension | ascension | yes | Check combat triggers. |
| [ ] | `DA_Augment19_Heartsteel_BigSolo` | Big Solo | boost_trait | — | inputs — bias_uids |
| [ ] | `DA_Augment19_Heartsteel_SmallSquad` | Small Squad | boost_trait | — | Check combat triggers. |
| [ ] | `DA_Augment19_Manager_StakeholderMeeting` | Stakeholder Management | manager | — | inputs — manager_uids |
| [ ] | `DA_Augment19_Manager_StakeholderMeetingLate` | Stakeholder Management+ | manager | — | inputs — manager_uids |
| [ ] | `DA_BaronsLair` | Baron's Lair | baron | — | Check combat triggers. |
| [ ] | `DA_BattleOfTheBands` | Battle of the Bands | bands | — | bands_membership |
| [ ] | `DA_BeltOverflow` | Belt Overflow | component | — | Check combat triggers. |
| [ ] | `DA_BodyguardTraining` | Bodyguard Training | bodyguard | — | inputs — level |
| [ ] | `DA_BoxingLessons` | Boxing Lessons | boxing | yes | Check combat triggers. |
| [ ] | `DA_BronzeForLifeI` | Bronze For Life | bronze | — | Check combat triggers. |
| [ ] | `DA_BronzeForLifeII` | Bronze For Life II | bronze | — | Check combat triggers. |
| [ ] | `DA_CelestialBlessingI` | Celestial Blessing | celestial | — | temporary_shield_lifetime |
| [ ] | `DA_CelestialBlessingII` | Celestial Blessing II | celestial | — | temporary_shield_lifetime |
| [ ] | `DA_CelestialBlessingIII` | Celestial Blessing III | celestial | — | temporary_shield_lifetime |
| [ ] | `DA_ChallengersGrace` | Challenger's Grace | challenger | yes | challenger_dash |
| [ ] | `DA_Classical19_CombatAugment` | Immortalized in Theater | statues | yes | statue_health, inputs — statue_health_fraction |
| [ ] | `DA_ClockworkAccelerator` | Clockwork Accelerator | clockwork | — | Check combat triggers. |
| [ ] | `DA_ComebackStory` | Comeback Story | comeback | — | inputs — player_health |
| [ ] | `DA_CookingPot` | Cooking Pot | cooking | yes | inputs — permanent_health_by_unit |
| [ ] | `DA_Corrosion` | Corrosion | corrosion | — | corrosion_position_scope |
| [ ] | `DA_CritQuintessence` | Crit Rune | stats | yes | Check combat triggers. |
| [ ] | `DA_CritQuintessencePlus` | Crit Rune+ | stats | — | Check combat triggers. |
| [ ] | `DA_CryMeARiver` | Cry Me A River | river | — | Check combat triggers. |
| [ ] | `DA_CyberneticImplants_Gold` | Cybernetic Implants | cybernetic | yes | Check combat triggers. |
| [ ] | `DA_CyberneticUplink_Gold` | Cybernetic Uplink | cybernetic | yes | Check combat triggers. |
| [ ] | `DA_DeadlierBlades` | Deadlier Blades | deadlier_blade | yes | permanent_stat_credit, inputs — takedowns_by_unit |
| [ ] | `DA_DeadlierCaps` | Deadlier Caps | deadlier_cap | yes | permanent_stat_credit, inputs — takedowns_by_unit |
| [ ] | `DA_DemonVision19_Deathbringer` | Deathbringer | deathbringer | yes | permanent_stat_credit, Infernal Idol effects unavailable without the summon, inputs — takedowns |
| [ ] | `DA_DemonVision19_RockAllNite` | Rock All Nite | rock | — | Infernal Idol effects unavailable without the summon |
| [ ] | `DA_DoubleTrouble` | Double Trouble | double | — | Check combat triggers. |
| [ ] | `DA_Dummify` | Dummify | dummy | — | dummify_creation, inputs — dummy_health |
| [ ] | `DA_EarlyLearnings` | Early Learnings | early | yes | inputs — rounds_fought |
| [ ] | `DA_ElectrochargeI` | Electrocharge | electro | yes | nearby_electro_geometry |
| [ ] | `DA_ElectrochargeII` | Electrocharge II | electro | yes | nearby_electro_geometry |
| [ ] | `DA_FighterFlight` | Fighter Flight | fighter_flight | yes | fighter_flight_movement_conversion |
| [ ] | `DA_FighterFlightII` | Fighter Flight II | fighter_flight | yes | fighter_flight_movement_conversion |
| [ ] | `DA_FindYourCenter` | Find Your Center | center | — | Check combat triggers. |
| [ ] | `DA_Flexible` | Flexible | flexible | — | Check combat triggers. |
| [ ] | `DA_FocusedFire` | Focused Fire | growing_ad | yes | Check combat triggers. |
| [ ] | `DA_GiantAndMighty` | Giant and Mighty | giant | — | Check combat triggers. |
| [ ] | `DA_GildedSteel` | Gilded Steel | gilded | — | Check combat triggers. |
| [ ] | `DA_GlassCannon_Gold` | Glass Cannon II | glass | — | Check combat triggers. |
| [ ] | `DA_GlassCannon_Silver` | Glass Cannon | glass | — | Check combat triggers. |
| [ ] | `DA_GroupHugI` | Group Hug | group_hug | — | Check combat triggers. |
| [ ] | `DA_GroupHugII` | Group Hug II | group_hug | — | Check combat triggers. |
| [ ] | `DA_HealingOrbsI` | Healing Orbs | orbs | yes | orb_selection |
| [ ] | `DA_HealingOrbsII` | Healing Orbs II | orbs | yes | orb_selection |
| [ ] | `DA_HeartOfSteel` | Heart of Steel | heart | yes | permanent_stat_credit, inputs — permanent_health_by_unit |
| [ ] | `DA_HoldTheLine` | Hold the Line | hold_line | — | Check combat triggers. |
| [ ] | `DA_InfinityProtection` | Infinity Protection | infinity_shield | yes | temporary_shield_lifetime |
| [ ] | `DA_InvestmentStrategy` | Investment Strategy II | investment | yes | inputs — interest_earned |
| [ ] | `DA_InvestmentStrategyI` | Investment Strategy | investment | yes | inputs — interest_earned |
| [ ] | `DA_IonicSpark19_ForeverBurningBrighter` | Forever Burning Brighter | gifts | — | inputs — gifts |
| [ ] | `DA_IonicSpark19_LightUpTheSky` | Light up the Sky | light_sky | — | Check combat triggers. |
| [ ] | `DA_IonicSpark19_OurHeartsAligned` | Our Hearts Aligned | hearts | — | Check combat triggers. |
| [ ] | `DA_ItsMeBaby` | It's Me, Baby | corner | — | Check combat triggers. |
| [ ] | `DA_Jazz19_DigOnThis` | Dig on This | boost_trait | — | Check combat triggers. |
| [ ] | `DA_JeweledLotus_I` | Jeweled Lotus | precision | — | Check combat triggers. |
| [ ] | `DA_JeweledLotus_II` | Jeweled Lotus II | precision | — | Check combat triggers. |
| [ ] | `DA_KDA19_RunningWild` | Running Wild | running | yes | recommended_item_pools |
| [ ] | `DA_KnowYourEnemy` | Know Your Enemy | know_enemy | yes | Check combat triggers. |
| [ ] | `DA_LateGameScaling` | Late Game Scaling | five_cost | — | Check combat triggers. |
| [ ] | `DA_LegionOfThrees` | Legion Of Threes | legion | — | Check combat triggers. |
| [ ] | `DA_LuckyGloves` | Lucky Gloves | lucky_gloves | — | recommended_item_pools |
| [ ] | `DA_LuckyGlovesPlus` | Lucky Gloves+ | lucky_gloves | — | recommended_item_pools |
| [ ] | `DA_MadScience` | Mad Science | mad | yes | mad_science_probability |
| [ ] | `DA_MakeshiftArmorI` | Makeshift Armor | makeshift | yes | Check combat triggers. |
| [ ] | `DA_MakeshiftArmorII` | Makeshift Armor II | makeshift | yes | Check combat triggers. |
| [ ] | `DA_NoScoutNoPivot` | NO SCOUT NO PIVOT | history_growth | yes | inputs — combats_fought_by_unit |
| [ ] | `DA_Omelas` | Sacrificial Dummy | dummy | yes | redirect_order |
| [ ] | `DA_PartialAscension` | Partial Ascension | ascension | yes | Check combat triggers. |
| [ ] | `DA_Pentakill19_GatheringStorm` | Gathering Storm | gathering | yes | permanent_stat_credit, inputs — executions |
| [ ] | `DA_Pinata` | Piñata | dummy | yes | Check combat triggers. |
| [ ] | `DA_PlotArmor` | Plot Armor | plot | — | Check combat triggers. |
| [ ] | `DA_PromisedProtection` | Promised Protection | vow | yes | Check combat triggers. |
| [ ] | `DA_Retribution` | Retribution | retribution | — | Check combat triggers. |
| [ ] | `DA_SeraphimsStaff` | Seraphim's Staff | seraphim | — | Check combat triggers. |
| [ ] | `DA_SoloLeveling` | Solo Leveling | solo | yes | inputs — combats_remaining |
| [ ] | `DA_SoloPlate` | Solo Plate | solo_plate | — | Check combat triggers. |
| [ ] | `DA_SoulAwakening` | Soul Awakening | soul | — | soul_true_damage_basis |
| [ ] | `DA_SpiritOfRedemption` | Spirit Of Redemption | spirit | — | Check combat triggers. |
| [ ] | `DA_StandUnited` | Stand United | stand | yes | Check combat triggers. |
| [ ] | `DA_StrangeDuet` | Strange Duet | duet | — | Check combat triggers. |
| [ ] | `DA_StrangeDuetII` | Strange Duet II | duet | — | Check combat triggers. |
| [ ] | `DA_StrangeDuetIII` | Strange Duet III | duet | — | Check combat triggers. |
| [ ] | `DA_SubmitToThePit` | Submit to the Pit | pit | — | Check combat triggers. |
| [ ] | `DA_SweetTreats` | Sweet Treats | sweet | — | Check combat triggers. |
| [ ] | `DA_SwordOverflow` | Sword Overflow | component | — | Check combat triggers. |
| [ ] | `DA_ThatsThatEspresso` | Espresso | espresso | — | Check combat triggers. |
| [ ] | `DA_TheDrop` | The Drop | drop | yes | Check combat triggers. |
| [ ] | `DA_TheDropGold` | The Drop II | drop | yes | Check combat triggers. |
| [ ] | `DA_TheGoldenDragon` | The Golden Dragon | dragon | yes | Check combat triggers. |
| [ ] | `DA_TheTower` | The Tower | dummy | — | Check combat triggers. |
| [ ] | `DA_TonsOfStatsI` | Tons of Stats! | stats | yes | Check combat triggers. |
| [ ] | `DA_TonsOfStatsII` | TONS of Stats! | stats | — | Check combat triggers. |
| [ ] | `DA_TrueDamage19_PainIntoPassion` | Pain into Passion | bling | — | inputs — bling, side |
| [ ] | `DA_TwinGuardians` | Twin Guardians | twin | — | Check combat triggers. |
| [ ] | `DA_URF` | U.R.F | spatula | yes | Check combat triggers. |
| [ ] | `DA_VerticalityI` | Verticality | vertical | — | Check combat triggers. |
| [ ] | `DA_VerticalityII` | Verticality II | vertical | — | Check combat triggers. |
| [ ] | `DA_VerticalityIII` | Verticality III | vertical | — | Check combat triggers. |
| [ ] | `DA_WandOverflow` | Wand Overflow | component | — | Check combat triggers. |
| [ ] | `DA_WeStickTogether` | We Stick Together | stick | — | inputs — trait |

## Solo economy and board augments (248)

| Review | ID | Name | Route | Test ID | Check or historical flag |
|---|---|---|---|---|---|
| [ ] | `DA_18_WeightTheWorth` | Weight The Worth | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_19_AimHigh` | Aim High | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_19_ArcanistCirclet` | Arcanist Circlet | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_19_ArcanistCrown` | Arcanist Crown | generic / inspect | yes | Check grants and later triggers. |
| [ ] | `DA_19_ChoreographerCirclet` | Choreographer Circlet | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_19_ChoreographerCrown` | Choreographer Crown | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_19_DemonVisionCirclet` | Rock Circlet | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_19_DemonVisionCrown` | Rock Crown | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_19_HeartsteelCirclet` | Heartsteel Circlet | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_19_HeartsteelCrown` | Heartsteel Crown | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_19_HeartsteelPrismaticTour` | Heartsteel Prismatic Tour | generic / inspect | yes | Check grants and later triggers. |
| [ ] | `DA_19_HeartsteelPrismaticTourPlus` | Heartsteel Prismatic Tour+ | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_19_HitmakerCirclet` | Hitmaker Circlet | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_19_HitmakerCrown` | Hitmaker Crown | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_19_IllBeatsCirclet` | Illbeats Circlet | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_19_IllBeatsCrown` | Illbeats Crown | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_19_IonicSparkCirclet` | Ionic Spark Circlet | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_19_IonicSparkCrown` | Ionic Spark Crown | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_19_IonicSparkPrismaticTour` | Ionic Spark Prismatic Tour | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_19_IonicSparkPrismaticTourPlus` | Ionic Spark Prismatic Tour+ | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_19_JazzCirclet` | Jazz Circlet | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_19_JazzCrown` | Jazz Crown | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_19_KDACirclet` | K/DA Circlet | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_19_KDACrown` | K/DA Crown | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_19_KDAPrismaticTour` | K/DA Prismatic Tour | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_19_KDAPrismaticTourPlus` | K/DA Prismatic Tour+ | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_19_MosherCirclet` | Slayer Circlet | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_19_MosherCrown` | Slayer Crown | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_19_OceanSongCirclet` | Beach Pop Circlet | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_19_OceanSongCrown` | Beach Pop Crown | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_19_PentakillCirclet` | Pentakill Circlet | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_19_PentakillCrown` | Pentakill Crown | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_19_PentakillPrismaticTour` | Pentakill Prismatic Tour | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_19_PentakillPrismaticTourPlus` | Pentakill Prismatic Tour+ | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_19_PyramidScheme` | Pyramid Scheme | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_19_RenegadeCirclet` | Renegade Circlet | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_19_RenegadeCrown` | Renegade Crown | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_19_SwiftstrikerCirclet` | Swiftstriker Circlet | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_19_SwiftstrikerCrown` | Swiftstriker Crown | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_19_TrueDamageCirclet` | True Damage Circlet | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_19_TrueDamageCrown` | True Damage Crown | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_19_TrueDamagePrismaticTour` | True Damage Prismatic Tour | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_19_VirtuososCirclet` | Classical Circlet | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_19_VirtuososCrown` | Classical Crown | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_AdvancedLoan` | Advanced Loan | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_AdvancedLoanPlus` | Advanced Loan+ | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_AllThatShimmers` | All That Shimmers | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_AllThatShimmers+` | All That Shimmers+ | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_Augment19_Manager_ManagementTrack` | Management Track | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_Augment19_Manager_ManagementTrackPlus` | Management Track+ | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_AugmentedPower` | Augmented Power | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_BacklineBlueprint` | Backline Blueprint | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_BackupBows` | Backup Bows | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_BandOfThieves` | Band of Thieves | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_BandOfThievesII` | Band of Thieves II | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_BandOfThievesIIPlus` | Band of Thieves II+ | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_BandOfThievesIIPlusPlus` | Band of Thieves II++ | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_BeltSmith1` | Beltsmith | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_BeltSmith2` | Beltsmith II | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_BigGrabBag` | Big Grab Bag | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_BirthdayPresent` | Birthday Present | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_BirthdayReunion` | Birthday Reunion | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_BlindBox` | Blind Box | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_BlindBoxII` | Blind Box II | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_BlindBoxIIPlus` | Blind Box II | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_BlindBoxPlus` | Blind Box | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_BlindBoxPlusPlus` | Blind Box | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_BonusGift` | Bonus Gifts | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_BonusGiftPlus` | Bonus Gifts+ | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_BoosterBox` | Booster Box | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_BoosterPack` | Booster Pack | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_BoosterPackPlus` | Booster Pack+ | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_BoosterPackPlusPlus` | Booster Pack++ | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_BranchingOut` | Branching Out | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_BranchingOutPlus` | Branching Out+ | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_BuildABud` | Build A Bud | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_BundleOShroomsGold` | Bundle o' Shrooms II | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_BundleOShroomsSilver` | Bundle o' Shrooms | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_BuriedTreasuresIII` | Buried Treasures III | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_CalculatedLoss` | Calculated Loss | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_CallToChaos` | Call To Chaos | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_CalledShot` | Called Shot | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_CapitalGainsI` | Capital Gains | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_CapitalGainsII` | Capital Gains II | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_CaretakersAlly` | Caretaker's Ally | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_CaretakersFavor` | Caretaker's Favor | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_CarveAPath` | Carve a Path | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_CasterApprentice` | Caster Apprentice | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_ChaliceOfPowerAugment` | Chalice of Power | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_ChampDelivery` | Champ Delivery | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_ChampDeliveryPlus` | Champ Delivery+ | generic / inspect | yes | Check grants and later triggers. |
| [ ] | `DA_ChampDeliveryPlusPlus` | Champ Delivery++ | generic / inspect | yes | Check grants and later triggers. |
| [ ] | `DA_ChampionAirdrop` | Champion Airdrop | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_CheatCode` | Cheat Code | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_CheatCodeGold` | Cheat Code II | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_CheatCodePrismatic` | Cheat Code III | generic / inspect | yes | Check grants and later triggers. |
| [ ] | `DA_Choreographer19_DanceParty` | Dance Party | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_ClearMind` | Clear Mind | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_Cloning` | Cloning | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_ClutteredMind` | Cluttered Mind | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_CognitiveOverload` | Cognitive Overload | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_CognitiveTax` | Cognitive Tax | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_CognitiveTaxPlus` | Cognitive Tax+ | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_CommerceCore` | Commerce Core | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_ComponentBuffet` | Component Buffet | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_ComponentQuest` | Component Quest | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_ConstructACompanion` | Construct a Companion | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_CraftedCrafting` | Crafted Crafting | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_CursedCrown` | Cursed Crown | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_DuoQueue` | Duo Queue | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_DuplicatorDeal` | Duplicator Deal | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_EpicRolldown` | Epic Rolldown | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_Epoch` | Epoch | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_EpochPlus` | Epoch+ | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_ExclusiveCustomization` | Exclusive Customization | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_ExpectedUnexpectedness` | Expected Unexpectedness | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_Expedition` | Expedition | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_ExplosiveGrowth` | Explosive Growth | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_ExplosiveGrowthPlus` | Explosive Growth+ | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_ExtraBuckles` | Extra Buckles | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_FeelingLucky` | Feeling Lucky | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_FeelingLuckyPlus` | Feeling Lucky+ | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_FighterApprentice` | Fighter Apprentice | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_FlowingTears` | Flowing Tears | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_ForgeAFriend` | Forge A Friend | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_ForgedInStrength` | Forged In Strength | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_FourFourTime` | 4/4 Time | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_FrontlineFoundation` | Frontline Foundation | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_FutureFocused` | Future Focused | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_GainGold` | Gain 21 Gold | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_GainGoldPlus` | Gain 28 Gold | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_Glitterbomb19_RerollExe` | reroll.exe | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_GoingLong` | Going Long | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_GoldDestiny` | Gold Destiny | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_GoldDestinyPlus` | Gold Destiny+ | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_GoldenEgg` | The Golden Egg | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_GoldenGamble` | Golden Gamble | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_GoldenGamblePlus` | Golden Gamble+ | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_GoldenGamblePlusPlus` | Golden Gamble++ | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_GoodFOURtune` | Good FOURtune | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_GoodForSomethingI` | Good For Something | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_HardBargain` | Hard Bargain | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_Heavenscale19_TheImmortalJourney` | The Immortal Journey | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_HedgeFund` | Hedge Fund | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_HeroicGrabBag` | Heroic Grab Bag | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_HeroicGrabBagPlus` | Heroic Grab Bag+ | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_HeroicGrabBagPlusPlus` | Heroic Grab Bag++ | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_Hustler` | Hustler | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_InvestedPlus` | Invested+ | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_InvestedPlusPlus` | Invested++ | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_IronAssets` | Iron Assets | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_ItemGrabBag` | Item Grab Bag | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_KeepingTempo` | Keeping Tempo | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_KickStart` | Kick Start | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_Kingslayer` | Kingslayer | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_KnowledgeDownloadI` | Knowledge Download | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_KnowledgeDownloadII` | Knowledge Download II | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_LateGameSpecialist` | Late Game Specialist | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_LatentForge` | Latent Forge | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_LevelUp` | Level Up! | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_LivingForge` | Living Forge | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_LoadedDice` | Loaded Dice | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_LuxurySubscription` | Luxury Subscription | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_MagicRoll` | Magic Roll | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_MaliciousMonetization` | Malicious Monetization | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_MarksmanApprentice` | Marksman Apprentice | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_MaxBuild` | Max Build | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_Min_Max` | Min-Max | generic / inspect | yes | Check grants and later triggers. |
| [ ] | `DA_MissedConnections` | Missed Connections | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_MoneyHungryPlus` | Money Hungry+ | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_MoneyHungry_NotBroken` | Money Hungry | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_MoneyMonsoon` | Money Monsoon | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_NestingAnvils` | Nesting Anvils | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_NestingAnvilsPlus` | Nesting Anvils+ | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_Oceansong19_EconAugment` | Unearthed Treasure | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_OneBuffTwoBuff` | One Buff Two Buff | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_OneTwoFive` | One, Two, Five! | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_OneTwosThree` | One Twos Three | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_PandorasBench` | Pandora's Bench | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_PandorasBox` | Supercombobulator | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_PandorasItemsI` | Pandora's Items | generic / inspect | yes | Check grants and later triggers. |
| [ ] | `DA_PandorasItemsIII` | Pandora's Items III | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_PandorasItemsIIMinus` | Pandora's Items II | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_PandorasItemsIIPlus` | Pandora's Items II+ | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_PandorasItemsIIPlusPlus` | Pandora's Items II++ | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_PatienceIsAVirtue` | Patience Is A Virtue | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_PatientStudy` | Patient Study | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_Pilfer` | Pilfer | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_PortableForge` | Portable Forge | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_PrismaticDestiny` | Prismatic Destiny | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_PrismaticDestinyPlus` | Prismatic Destiny+ | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_PrismaticTicket` | Prismatic Ticket | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_QuickStreaks` | Quick Streaks | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_RadiantRascal` | Radiant Rascal | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_RadiantRelic` | Radiant Relics | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_RanduinsOmenAugment` | Randuin's Omen | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_Recombobulator` | Recombobulator | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_Renegade19_HighRolling` | High Rolling | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_Replication` | Replication | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_ReunionShowI` | Reunion Show | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_ReunionShowII` | Reunion Show II | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_RollingForDays` | Rolling For Days | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_Royalties` | Royalties | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_SalvageBin` | Salvage Bin | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_SalvageBinPlus` | Salvage Bin+ | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_ShimmerscaleEssence` | Shimmerscale Essence | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_ShoppingSpree` | Shopping Spree | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_SilverDestiny` | Silver Destiny | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_SilverDestinyPlus` | Silver Destiny+ | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_SilverDestinyPlusPlus` | Silver Destiny++ | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_SilverSpoon` | Silver Spoon | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_Slammin` | Slammin' | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_SlamminPlus` | Slammin'+ | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_SliceOfLife` | Slice of Life | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_SlightlyMagicRoll` | Slightly Magic Roll | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_SmallGrabBag` | Small Grab Bag | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_SpeedyDoubleKill` | Speedy Double Kill | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_SpreadingRoots` | Spreading Roots | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_SpreadingRootsPlus` | Spreading Roots+ | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_StaffSmith1` | Staffsmith | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_Staffsmith` | Staffsmith II | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_StarOfTheShow` | Star of the Show | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_StatsOnStats` | Stats On Stats | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_StatsOnStatsII` | Stats On Stats II | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_Swiftstriker19_DeathByAThousandCuts` | Death by a Thousand Cuts | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_SwordSmith1` | Swordsmith | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_Swordsmith` | Swordsmith II | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_TacticiansKitchen` | Tactician's Kitchen | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_TankApprentice` | Tank Apprentice | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_TeamBuilding` | Team Building | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_TheTraitTree` | The Trait Tree | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_TheTraitTreePlus` | The Trait Tree+ | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_ThreeFourTime` | 3/4 Time | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_ThreeStepsAhead` | Three Steps Ahead | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_TimeSkip` | Time Skip | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_TradeSector` | Trade Sector | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_TradeSectorPlus` | Trade Sector+ | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_TraitLadder` | Trait Ladder | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_UpwardMobility` | Upward Mobility | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_UrfsGrabBag` | Urf's Grab Bag | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_Warpath` | Warpath | game ID reference | yes | Check grants and later triggers. |
| [ ] | `DA_WorldTour` | World Tour | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_WorththeWait` | Worth the Wait | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_WorththeWaitII` | Worth the Wait II | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_WovenMagic` | Woven Magic | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_YoungAndWildAndFree` | Young and Wild and Free | game ID reference | — | Check grants and later triggers. |
| [ ] | `DA_ZZRotAugment` | Zz'Rot Portal | generic / inspect | — | Check grants and later triggers. |
| [ ] | `DA_ZekesHeraldAugment` | Zeke's Herald | generic / inspect | — | Check grants and later triggers. |

## Outside the solo offer pool (19)

| Review | ID | Name | Route | Test ID | Check or historical flag |
|---|---|---|---|---|---|
| [ ] | `DA_19_PyramidScheme_Level2` | Pyramid Scheme, Level 2 | received only | — | Check eligibility or transfer only. |
| [ ] | `DA_19_PyramidScheme_Level3` | Pyramid Scheme, Level 3 | received only | — | Check eligibility or transfer only. |
| [ ] | `DA_19_PyramidScheme_Level4` | Pyramid Scheme, Level 4 | received only | — | Check eligibility or transfer only. |
| [ ] | `DA_19_PyramidScheme_Level5` | Pyramid Scheme, Level 5 | received only | — | Check eligibility or transfer only. |
| [ ] | `DA_19_PyramidScheme_Level6` | Pyramid Scheme, Level 6 | received only | — | Check eligibility or transfer only. |
| [ ] | `DA_19_PyramidScheme_Level7` | Pyramid Scheme, Level 7 | received only | — | Check eligibility or transfer only. |
| [ ] | `DA_19_PyramidScheme_Level8` | Pyramid Scheme, Level 8 | received only | — | Check eligibility or transfer only. |
| [ ] | `DA_BulkShipping_I` | Bulk Shipping | Double Up | — | inputs — received_uids, Check eligibility or transfer only. |
| [ ] | `DA_BulkShipping_II` | Bulk Shipping II | Double Up | — | inputs — received_uids, Check eligibility or transfer only. |
| [ ] | `DA_BulkShipping_III` | Bulk Shipping III | Double Up | — | inputs — received_uids, Check eligibility or transfer only. |
| [ ] | `DA_Diversification` | Diversification | Double Up | yes | Check eligibility or transfer only. |
| [ ] | `DA_ExperiencedShopper` | Experienced Shopper | Double Up | yes | Check eligibility or transfer only. |
| [ ] | `DA_FamilyHeirlooms` | Family Heirlooms | unsupported | yes | Check eligibility or transfer only. |
| [ ] | `DA_FastCannon_I` | Fast Cannon | Double Up | yes | Check eligibility or transfer only. |
| [ ] | `DA_FastCannon_II` | Fast Cannon II | Double Up | yes | Check eligibility or transfer only. |
| [ ] | `DA_KDA19_StarPower` | Star Power | disabled 19.2 | yes | Check eligibility or transfer only. |
| [ ] | `DA_PartnersUnited_I` | Partners United | Double Up | — | inputs — partner_active_traits, Check eligibility or transfer only. |
| [ ] | `DA_PartnersUnited_II` | Partners United II | Double Up | — | inputs — partner_active_traits, Check eligibility or transfer only. |
| [ ] | `DA_PartnersUnited_III` | Partners United III | Double Up | — | inputs — partner_active_traits, Check eligibility or transfer only. |
