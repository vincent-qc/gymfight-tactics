# Simulator issues and hypotheses

Updated 2026-12-15. Set 19 only. This is the human-readable register of observed
mismatches, possible causes, and conflicting sources. Record every new diagnosis
here with a stable ID, status, evidence, alternatives, and a discriminating check.
Do not equate a better replay score with a verified mechanic. Keep resolved entries
and explain why their status changed. Implementing a newly proposed behavior fix
still requires approval under the combat-debug skill.

The [gap registry](data/rules/agents/gaps.data.json) remains the machine-readable
mechanic inventory; it does not establish causes for particular fights.

## Hero landing positions

**HERO-01 · Fixed side asymmetry, client tie order unverified.** In
[`test_hero_reflections.py`](env/tests/test_hero_reflections.py), switching sides
changed 54 of 126 landing positions and 21 sets of damage recipients. The old
rule sorted equally good cells by global coordinates. The shared landing rule
now breaks ties from the acting team’s perspective for Annie’s dismount,
Elise’s follow-up bite, Kennen’s dash, Lillia’s dash and Renekton’s rescue.
Reinstating global ordering in memory reproduces the differences. A same-patch
fight with two equally distant free cells would help identify the client rule.

## Triggered casts

**CAST-01 · Fixed in the simulator, client ordering unverified.** Pyke’s automatic
execute and Smeech’s four-second cast incremented the cast counter but bypassed
item reactions. Pyke also lacked a replay cast event. In
[`test_cast_reactions.py`](env/tests/test_cast_reactions.py), the bound ally’s
cast previously left Eternal Pact at ordinary regeneration and Lich Bane unarmed.
Both item descriptions key off ability use. The shared cast path now gives
Pact 10 mana and empowers one attack. Zero mana spent produces no Ionic Spark
hit, Prodigy health or Manager mana. A client trace with a bound caster and
one subsequent attack would independently check whether free casts are exempt.

## Mel: online audit, 2026-12-15

### What agrees with the implementation

The Set19 references describe a30/30/60 missile spell with19/29/200 AP-scaled
magic damage per missile, shared among the nearest three enemies, and a5% increase
for every three Blues stacks. These match the pinned coefficients and the broad
selection/stack rule in [Mel's implementation](env/combat/champions/da_mel19.py).
The basic targeting description is supported by [TFT Tools](https://tft.tools/info/units/da_mel19)
and the explicitly patch19.1 [TFT Ninja page](https://tft.ninja/sets/19/units/mel).

This does **not** establish round-robin packet allocation, acquisition time,
retargeting when a victim dies, travel time, or stack lifetime. Searches including
retargeting, projectile travel and Reddit did not produce a specific Set19 rule
for those details. Absence from these results is not proof that no documentation exists.

### Published timing conflict, not an approved correction

[TFTraits' Set19 cast table](https://tftraits.com/cast-timelines/) lists approximately
2.18s mana lock,2.18s cast animation and first effect at0.51s for Mel. This agrees
with accepted values2.179s,2.179s and0.508s in
[timing_policy.data.json](data/rules/timing_policy.data.json).
[TFT Flow's Set19 Mel page](https://tftflow.com/champions/set19/mel) instead displays
an **experimental**0.32s mana lock alongside a2.18s fixed cast time, on patch19.1c.

Status: **sources disagree**. Neither a proven simulator bug nor proof the shorter
lock applies to this recording. Shortening the lock could change subsequent casts,
but does not on its own explain why Ashe currently dies too early. No timing,
source policy or damage value was changed by this research.

### Separate source-backed implementation discrepancy

[TFT Tools' Set19 Elise page](https://tft.tools/info/units/da_elise19) describes
Cocoon as aiming at the opposing damage leader but affecting the first unit along
its path. Before the fix, [Elise's on_cast](env/combat/champions/da_elise19.py)
selected the damage leader and applied the packet without a collision query.
After explicit user approval, it now queries shared segment intersections and
applies both damage and stun to the first valid hit, emitting the intended and
actual victim in the trace. Damage, stun duration, transformation/healing and
accepted cast timings are unchanged.

Eight [Elise regressions](env/tests/test_elise.py) demonstrate the old defect and
verify the fix, including shields, CC immunity, off-path/untargetable actors,
multiple blockers, lethal impact and subsequent healing.
The shared body-radius estimate and
a0.25-hex missile radius are explicit approximations; no additional flight delay
was introduced. Implementation and full-check results are recorded in
[the fix report](data/2026-12-15/runs/elise_interception_checks_01/implementation.data.json).

## Broader open mechanics

These are investigation categories from the current gap registry, not additional
proven bugs or independent explanations for the recorded fights:

- First visible effects where the accepted source is null.
- Projectile travel, interception and victim-death handling.
- Multihit spacing within accepted ability windows.
- Jhin's missing attack-launch phase.
- Ziggs/Ashe cast-speed interpolation between sourced endpoints.
- Cast/channel/attack interruption and cancellation.
- Spell target choice, bounce order and hit geometry when victims differ.
- Contested movement, displacement landing and simultaneous actions.
- Item/proc stacking, eligibility, shield/heal accounting and effect order.
- Summon stats/formations and missing persistent history inputs.

## Resolved or partially resolved findings

| Finding | Status / remaining boundary |
| --- | --- |
| Elise Cocoon first-hit interception | Implemented and focused-regression verified; paired snapshot scores unchanged. Width/flight assumptions remain explicit. |
| Global row stagger | Approved even-row-right geometry now shared by combat, projectiles, cube inverse and scoring; viewer aligned. |
| Gambler's Blade bank-dependent attack speed | Live team-bank accounting implemented earlier. Actual unobserved bank/pickup times must still be supplied or treated as unknown inputs. |
| Zoe aimed victim versus first interception | First-intersection behavior implemented earlier. Missile width, curved/backward path and flight remain explicit approximations. |

Preserve original videos, provisional labels, diagnoses and frozen runs. A newly
confirmed implementation gap can be documented here without silently applying a
fix, changing a fixed source policy, or turning a candidate identity into a label.

## Item-added exclusion policy

Mid-combat item-addition trajectories are preserved with the `item-added` tag and excluded from training. Readiness blocks both tagged cases and observed post-start inventory gains, so DATA-02 no longer silently enters training. Raw videos, labels and previous frozen runs remain retained. Tagging provenance: [records](data/2026-12-15/runs/item_added_tagging_01/tagged.data.json).

## Set 19 roster scaling audit, 2026-12-16

Diagnostic only. [Summary](data/2026-12-16/audits/set19_scaling_summary.csv)
and [probe results](data/2026-12-16/audits/set19_scaling_audit.data.json).
Both pinned exports passed their manifest hashes. Each of 94 active modules
was exercised at stars 1–3 with (AD, AP) of (40,100), (80,100) and (40,150).
The isolated hooks use a high-health adjacent target, no traits and no crits.
The 846 primary checks and 14 supplementary checks cover selected behavior,
not entire kits. No video-based damage inference or runtime change.

- SCALE-01, open. Nine of 23 mixed AD/AP components ignore AP at all
  tested stars. K/DA Akali, Aphelios, Camille, Draven vortex, Graves,
  Jhin fourth shot, Jinx, Kai'Sa and Lee Sin. The zero AP response is
  independent of which AD denominator is used.
- SCALE-02, open for denominator verification. Ashe, Baron Nashor, Briar,
  Garen, Gnar and K'Sante divide by base AD instead of 100 on the tested
  damage. Expected values follow the current Lucian and Kayn convention.
  Independently verify AD units before a bulk correction.
- SCALE-03, open. Ashe and Lulu grant fixed attack speed at increased AP.
  Jinx fires eight missiles by default at both 0 and 70% bonus AS instead
  of 16 and 18 in the TFTraits template. The primary export leaves count
  unresolved. K/DA Akali ignite and Lee Sin spin/punch use flat numbers
  instead of percentages of the first hit. Dr. Mundo's Pumped Up attack
  changes with AP instead of maximum health.
- SCALE-04, source differences. The catalog matches primary starting mana
  for all 94. The timing export has zero instead for 40. Ahri and Indie
  Seraphine lack local variable declarations despite populated export
  variables. These observations were excluded from the 17 affected units.
  19 of 25 allowlisted fights contain at least one flagged champion. This
  does not establish whether the affected effect occurred in a fight.

## 2026-12-16 — Champion calculation recheck

This supersedes the AD interpretation in HC6 and SCALE-02. The original
audit remains available for comparison. No source constants, accepted
timings, reference stats, observations or policy locks changed.

- SCALE-01 and SCALE-02, corrected against the pinned exports. All 23
  mixed damage formulas at all three ranks reproduce the primary export's
  displayed amounts when scaleAD and scaleAP start at 100%. Using raw
  attack damage as the percentage fails that test. For example, one-star
  Lucian's unmodified raw shot is 90 + 8 = 98. The previous 35 counted
  his 30 auto damage as 30% spell scaling. Spell AD now uses current AD
  divided by unmodified AD at the current star level. Ordinary attacks
  retain raw AD. The six previously flagged AD-only ratios were correct.
  Split AD and AP for all nine collapsed packets, fixed the other AD spell
  paths and compared Yone's two multipliers on the same scale.
- SCALE-03, corrected. Ashe and Lulu speed now responds to AP. Jinx starts
  at 16 missiles with one more per full 35% bonus AS per the timing
  template. K/DA Akali and Lee Sin percentages multiply both terms.
  Mundo uses pumped max HP and flat damage, the star-specific boost,
  duration and radius. His final half-second at three stars is prorated,
  an assumption pending tick-level evidence.
- SCALE-04 remains a source conflict. Retained the primary starting mana
  for 40 timing-export zeros and the locked alias declarations for Ahri and
  Indie Seraphine. Ahri's three-star foxfire increment remains disputed.
- SCALE-05, corrected. K'Sante's upgraded attack scales from current armor
  and MR. Fixed True Damage Akali's bomb radius, Alistar, Amumu and Lee
  Sin stun times, Gwen's refund before the mana cap, Leona's beam count,
  Janna's storm threshold, Nunu's regen and Aphelios's max chakram bonus.
  The split bolt formula is corrected in Aphelios's plan. His live cast
  still lacks secondary bolt intersections. Neither export identifies
  the paths or how many of the 16 bolts hit any particular unit.

Run `python3 -m training.audit_scaling OUTPUT.data.json` at the root.
The pre/post artifacts are in `data/2026-12-16/audits/normalized_{before,after}.data.json`.
Both source SHA-256 checks passed. Three stars and three profiles per
champion gave 605/846 before and 846/846 after, one selected effect each.
The tests in `env/tests/test_champion_scaling.py` also exercise the other
37 named calculation records across ranks, including boundaries for Pyke
and isolated formula checks for Gragas and Aphelios. These are arithmetic
checks under controlled inputs. They cannot establish projectile paths,
target choice, tick timing or actual client damage from a recording.

## 2026-12-16 — Non-scaling mechanics spot check

Audit only. Reproduce with `python3 -B data/2026-12-16/audits/mechanics_spotcheck.py`
from the root. Recorded inputs and results in
`data/2026-12-16/audits/mechanics_spotcheck.data.json`. The seed-0 probes
suppress autonomous actions and allow scheduled effects. Exposure counts
use the 25 stored seed-0 replays from `runs/audit7_verified` for this date.
These counts establish opportunities for a bug, not its effect on outcomes.

Verified 25 source hashes across the primary, Riot, reference and timing
manifests. The pinned Set 19 units export and TFTraits ability templates
agree on the missing champion behaviors below. The accepted timing audit
returned zero errors across 94 champions, including 68 known first effects
and 91 reported attack phase pairs. Null values remain unresolved.
All 70 tests in test_official, test_set19_reference, test_timing,
test_overtime, test_elise, test_gnar, test_vayne_tumble and
test_video_corrections passed. Direct checks also reproduced Ashe's six
three-arrow attacks, Amumu's four targets and Samira's seven-second
Captivate on a critical strike.

- MECH-01, open. Classical at two units only grants its initial amp in
  `env/combat/trait/da_virtuosos19.py`. The pinned trait and
  [TFTraits](https://tftraits.com/traits/classical) specify 10% reduced
  outgoing damage from a Captivated enemy and another percentage point
  of amp per six seconds. In a Katarina/Jhin fixture, the same attack
  dealt 37.037 both before and during Captivate. Amp stayed at 8% at
  6.5 seconds despite continuous Captivate. Five frozen fights activated
  Classical with 49 status events, including overlapping applications.
- MECH-02, open. The same fixture produced zero captivate_seconds in
  Match.consume_combat. The engine emits status while env/game/combat.py
  reads cc. Riot tft-unlockable.data.json specifies 275 seconds for
  Thresh. Count elapsed enemy time, accounting for refreshes, overlaps
  and death. Summing nominal durations would overcount.
- MECH-03, open. K'Sante shielded, stunned and taunted in a clear lane
  but neither he nor his target moved. Five frozen fights had cast_effect
  for K'Sante. In SCALE-07 his cast at 10.8 s cannot explain the earlier
  5 s position error. The later survival effect remains unknown.
- MECH-04, open. Alune killed a 1 HP primary with two survivors outside
  her regular area. Neither received excess damage. The two-nearest
  redistribution is missing from da_alune19.on_cast.
- MECH-05, open. Camille hit the next target after her own kill but
  stayed put. When an ally killed her current target, no passive fired.
  The only callback is killer-specific in da_camille19.on_kill.
- MECH-06, open. Jhin retained his violins and gained range after four
  sequences. Attack 17 hit only the first of three collinear enemies.
  No piercing logic is present. Riot's 19.1 notes also mention piercing.
- MECH-07, open. Aurora's cast hit all four board corners and a central
  unit with no blink or line selection. Graves fired five bullets at one
  target without a dash or cone test. The source does not define exact
  widths or landing hexes. These are missing mechanics, not fine bounds.
- MECH-08, open. Aphelios fired three primary hits, then no split
  projectiles or scheduled hits after five seconds. This confirms the
  previously documented missing bolt phase. Exact intersections are unknown.
- MECH-09, conflicting references. Yuumi toppled on disc five. The pinned
  units export and [TFT Codex](https://tftcodex.com/champions/yuumi.html)
  specify five, while [TFTraits](https://tftraits.com/champions/yuumi)
  specifies four. The accepted timing policy does not settle this count.

## 2026-12-16 — Mechanics corrections and follow-up checks

The following entries update the earlier spot check. No observed boards,
labels, source manifests, fixed coefficients or accepted timing fields changed.
The source and timing guards passed. Recheck with
`python3 -m unittest env.tests.test_mechanics` and
`python3 -m training.audit_scaling OUTPUT.data.json` from the repository root.

- MECH-01 and MECH-02 implemented. Classical counts elapsed time separately
  for each living enemy before processing the next tick. Overlapping refreshes
  contribute once. Damage reduction and amp follow the active tier. Higher
  tiers heal and can recruit defeated champions. Picking the most injured
  member for roses and resetting the miss bonus each combat are estimates.
  The match adapter consumes the combat totals. Older replays use merged
  intervals clipped to death and fight end where timestamps are available.
  Tested actual Thresh unlock at 275 seconds, including a 6.5 second fixture
  with two overlapping applications. The fixture also goes from 8% to 9%
  damage amp and reduces the incoming test hit by 10%.
- MECH-03 implemented. K'Sante charges, stuns on contact, pushes into an
  open hex and follows. Blockers cannot be overwritten. The one-hex push
  is an estimate. Heartsteel defenses now start before the first attack.
- MECH-04 implemented. Alune distributes the unspent fraction of a lethal
  packet to the nearest two enemies after accounting for shields. Applying
  each secondary victim's own defenses to that fraction is an interpretation.
- MECH-05 and MECH-06 implemented. Camille responds to her target's death
  regardless of killer. Jhin converts live attack speed into AD, retains
  violins from the fourth sequence and pierces aligned enemies. The first
  piercing attack is modeled as attack 13 with multiplicative falloff.
- MECH-07 and MECH-08 implemented. Aurora selects a high-coverage line,
  blinks and returns. Graves dashes and fires a five-ray cone. Aphelios
  distributes 16 secondary bolts across primary impact points. The radial
  paths, instantaneous resolution, widths and exact landing choices are
  estimates. The exports do not specify how many bolts hit each enemy.
- MECH-09 retained five discs for the pinned build. The primary export and
  TFT Codex agree. TFTraits describes four. Transferred discs now count
  immediately and can trigger a topple without another cast. Exact transfer
  priority is unknown.
- MECH-10 implemented after a second scan of reachable champion hooks
  against directional and movement language in both exports. Corrected
  True Damage Akali's blink and cast protection, Annie's cone and Wound,
  Briar's dash, Gwen's retarget and horizontal cut, Illaoi's two-hex line,
  Locke's teleport and marks, Pyke's X and return, and Zeri's moving lasers.
  Also covered Vladimir's second Weaken status and refreshed attack windows
  for Ashe, Graves and Briar. Cone angles, the two lateral Zeri steps,
  diagonal axes for Pyke and placement under congestion remain estimates.
- MECH-11 implemented. Match combat boards emit heartsteel_upgrade but
  five champions checked only heartsteel_upgraded. All seven now use
  the same lookup, preserving legacy inputs. Tested a real match board
  with each member selected in turn and the other two unselected.
  No frozen input in this batch specified the flag.
- Test maintenance only. Updated the viewer test's import and temporary
  project root to follow the existing viewer relocation. No viewer behavior
  changes. Full discovery passed 326 tests. All 846 selected scaling checks
  passed. The stress script in `data/2026-12-16/audits/mech9_stress.py`
  ran 264 combinations of 22 affected champions, three ranks, two sides
  and sparse or fully occupied boards. Checked position uniqueness, board
  bounds and finite live stats and events. This is separate from the
  simulator-to-observation comparison.
