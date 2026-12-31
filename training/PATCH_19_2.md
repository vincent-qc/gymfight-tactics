# Research baseline for 19.2

Use [Riot’s December 18 update](https://teamfighttactics.leagueoflegends.com/en-us/news/game-updates/teamfight-tactics-patch-19-2/) for balance changes and [CommunityDragon 19.2](https://static.communitydragon.org/tft/19.2/cdragon/tft/en_us.json) for configuration.

## Reproduction

Keep the exported JSON at `data/sources/cdragon-19.2.data.json` or pass its location with `--source`. The export is outside version control. From the project root run

```sh
python -m training.champion_coverage --check
python -m training.coverage_inventory
python -m unittest env.tests.test_patch19_2 env.tests.test_traits_19_2 env.tests.test_items_19_2 env.tests.test_monte_carlo
```

Regenerate the champion report by omitting `--check`. The [champion inventory](../CHAMPIONS.md) checks 11 configuration fields per unit and 265 selected spell arrays. Four units lack source HP (Locke, Shyvana, Sona and Tibbers). Their local values remain provisional. Use purchase price for Baron Nashor, Rakan, Smeech and Sona, which have cost tier 5 and price 7. Timing profiles report cast and mana lock for all 94 units, first effects for 68 and attack fractions for 91. The accepted profiles predate this patch.

## Interpret the runtime

- [Champion overlay](../env/combat/patch19_2.py) updates source arrays, base stats and cast terms at import. For compound packets the terms drive combat. Historical aggregate literals may still show old estimates. Handwritten effects live in their champion modules. Riot overrides include Annie and Jax’s mid-patch changes, Ashe’s 45% on-hit scaling and Kayle’s 4.5 seconds.
- [Trait overlay](../env/combat/trait/patch_19_2.py) and individual hooks apply breakpoint and quest changes. Ionic targeting, cadence and ramp, Pentakill attribution and Illbeats default split need footage. Encore assumes immediate same-target copies without duplicating CC or movement.
- [Artifact and augment checklist](../MECHANICS.md) separates registration from validation. Fishbones rolls among reachable enemies when an attack starts. Indomitable attempts a pull once per acquired target. Verify cadence, blocked hexes and immunity in client fights. Aegis stage scaling, shop-card loot for Twisted Fate, Mel missile reassignment, and several augment rewards and offer weights remain open.
- Combat-only scenarios cannot establish shop, inventory or multi-round reward behavior. Test those in the game environment. Original training snapshots and patch-specific fit scores are historical evidence.

## Replaying boards with progression

- Seraphine upgrades at one and four distinct three-star champions. In a match the count includes benched and previously sold champions. For standalone fights, set `state.three_star_count` on Seraphine to include prior upgrades. The fielded count is a lower bound. The export supplies the number and damage of the extra notes. Their timing, nearby target order and retention at Superstar are estimates. Follower draws sample uniformly among eligible champions within the chosen group.
- Gu Feng uses the player's level in matches. Set `state.player_level` on a Gu Feng member in a standalone fight. Otherwise the simulator estimates level from team size, capped at ten. The game offers one scroll choice when the fourth distinct member is fielded. Heavenly Prayer approximates recommended items by role.
- The Beast grants 20% of current health as XP on selection, then 4 XP per PvP win below level 10 and 200 per win toward 999 at level 10. Two consecutive PvP losses eliminate the player. This path uses whole XP rounded down and level 10 shop odds at level 11. Exact armory timing, rounding and level 11 shop odds need verification. The special finale remains unmodeled.
- Takedowns credit the killer and living champions that damaged the victim. The assist window and non-damaging contributions are unverified. Cappa Juice retains hats per equipped copy on the same piece. Removing the equipment or moving it to another holder resets that history. Deadlier item bonuses also track the holder, so item transfers need a separate check.
- Tactician gear grants team size in inventory. Gold rolls require a fielded holder. Crown assumes a win still pays after the holder dies, Cape requires survival until 10 seconds and Shield rolls on death. Ordinary item draws exclude team size recipes and consumables. Pandora rerolls sample uniformly within item families. The training action for Reforger still targets one loose item.
- Slice of Life uses the stage number for cost and assumes rounds 1 and 5 for the two grants. Dance Party includes neutral wins. True Damage requires consecutive losses with B-Side active. These timing and eligibility assumptions need independent verification.
- Mystical Instruments cannot be fielded. Composer grants 3 AP per collected rarity and twice as much to Malzahar. A standalone board can set `state.ensemble_members` on Malzahar from 0 to 5. Baron requires all five rarities and 60,000 damage from the strongest Malzahar. Equal star and item counts break ties by board order. The shop model estimates a 2-in-10 replacement chance from the two exported shop counters while Malzahar is fielded. It uses the fourth slot's rolled tier for rarity and price, skips owned rarities and exposes the offer in private progress for the usual buy action. Exact odds, prices and eligibility are unknown.
- Heart of Steel stores only new ten-second grants. Deathbringer carries credited kills between fights. Its assist attribution and the Infernal Idol summon remain unverified. Capital Gains includes 3-3 interest and Invested uses the post-income balance in the current model. Verify that ordering independently.
- Bard's Horn adds 130 maximum mana and 2, 7 or 20 mana per attack by star level. It comes off when benched and is inactive against monsters. The model grants one Horn on first fielding and assumes immediate sale of one meep per economy cast at combat settlement for 1 XP. Exact item acquisition and sale timing are unverified.
- When copies merge, spent stat boosters add together. To avoid counting the same rounds twice, the upgraded piece inherits the highest recorded value for each augment counter. Combined histories and the fate of bonuses on equipment removed or sold still need client checks.
- The nine Ionic Spark boosts match the 19.2 item effect fields. The game draws uniformly from these boosts and the two Encores after qualifying performances. Actual reward weights, boost persistence and eligibility through emblems are unverified. Gifts and Salvager use the existing item action without taking an equipment slot.
- Lucky Item Chests open a choice of three role-based items. The exact champion lists and number of options are provisional. Golden Item Remover converts new regular removers to Reforgers and leaves existing charges untouched.
