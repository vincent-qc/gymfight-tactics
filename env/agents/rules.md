# Simulator rules and gaps

Updated December 15, 2026. We have a working Set 19 combat environment with
explicit approximations. The active [gap list](../../data/rules/agents/gaps.data.json) records the remaining
behavior questions, code locations, and accepted categories. It replaces the
older narrative backlogs. Detailed champion, item, and trait audit JSON remains
source history rather than an independently current completion checklist.

## Fixed and accepted

Champion stats, source ability coefficients, item values, trait values, and
accepted timing values stay fixed. The existing source guards compare edits
against `data/baseline`. They protect the pinned primary export,
reviewed official facts, literal source variables, reference health overrides,
and accepted plan timings. These guards inspect selected code and data. They do
not prove that arbitrary Python preserves every sourced formula at runtime.

The pinned roster contains 94 champions, 175 item entries, and 50 traits. Four
raw zero-health fields retain their source bytes. Runtime overrides fix Locke,
Shyvana, Sona, and Tibbers at 1000 base health from Set 19 public references.
The user accepts TFTraits timings. Its export reports 94 cast durations, 94 mana
locks, 68 first effects, and 91 attack-phase fraction pairs. A null first effect
is distinct from a known cast duration. It is not a zero or a free damage stat.

For completion reports, count these statuses as confirmed:

- `confirmed_source`: the specific rule or value has an accepted source.
- `confirmed_inherited`: older documentation applies unless contradicted.
- `confirmed_project_decision`: the user accepts a concrete approximation.
- `confirmed_likely_negligible`: the user accepts a bounded low-impact detail.

Keep the original source and patch visible. These labels express project
acceptance, not a new client measurement. The seven negligible categories cover
extreme overflow, fine restoration frames, Prodigy rounding, tiny phase errors,
fine hit boundaries, cosmetic motion, and numerical precision. Their exact
bounds appear in `gaps.data.json`. Reopen one if it causes a material contradiction.

Global row 0 is the bottom row; even rows are shifted right by half a hex.
`env/lib/hex.py` owns distances, neighbors, cube conversion, projectile projection,
and local/global transforms. Combat and snapshot scoring share this geometry.
The board viewer uses the same even-row stagger. See the batch002 diagnosis for
the visible-grid and melee-adjacency evidence; later pathfinding remains under review.

Ordinary targeting uses hex distance, role preference, estimated surface distance,
then stable ID. The radius estimate is 0.25 hex units with 10% growth per extra
star and an explicit kernel-state override. This is accepted by project decision.
Ranged basic attacks, attack retargeting and chase destinations use center
distance less both estimated radii and a 0.1 hex ranged allowance. Each ranged
unit waits before chasing only if a foe starts within one step of reach.
Amumu may cast halfway from attack launch to action unlock. His movement
and attack clocks are unchanged. Melee keeps hex adjacency. This is a
[measured project estimate](../../combat-reviews/core/CORE-ranged-reach.json).
Spells and snapshot scoring retain their prior geometry.
Post-move target re-evaluation and documented older system rules count as confirmed
with a recheck flag. No prior-set global movement initiative was imported.

## Diagnosis register

Use per-video Markdown logs for video reviews. Maintain [ISSUES.md](../../ISSUES.md) for other mismatch hypotheses,
source conflict and source-backed implementation gap. Give findings stable IDs,
link the replay/video evidence, separate causes from candidates, and retain
resolved entries. A source conflict does not automatically replace accepted values.

## Remaining corrections

Only `open` entries in `gaps.data.json` enter the default investigation backlog.
They cover missing first effects, projectile travel, multihit spacing, Jhin's
attack phase, cast-speed interpolation, interruption, spell geometry and target
choice, movement contention, proc interactions and summons. Damage-to-mana is inherited and stays fixed.

Ziggs and Ashe currently use bounded inverse attack-speed interpolation between
published animation endpoints. The curve remains an assumption. Mana locks stay
independent. A small within-hex tolerance is accepted. A line or cone that hits
different units remains material. A wholly missing windup is not a tiny error.

An incorrect starting board, combat augment, upgrade, or persistent counter is an
input problem. Keep it separate from a rule defect. A survival discrepancy can
suggest several causes. It does not justify a change to fixed damage or health.

## Minimal environment design

Keep the current Python rule engine. Each champion retains one module with the
same hooks. Source catalogs and literal coefficients encode fixed facts. Existing
`PLAN` fields hold local uncertain numbers. Champion hooks and shared timing,
combat, item, and trait helpers encode behavior choices. A behavior correction
can require code rather than a scalar parameter.

Do not introduce a second parameter language or a global trainable stat vector.
Put an uncertain number beside its behavior and link its gap entry. Reuse a
helper when several implemented behaviors need it. Keep one copy of each rule.
The trainer changes no combat formulas. It supplies timestamped discrepancies
and relevant gaps for a direct code edit, followed by the same replay comparison.

## Source provenance

Pinned exports and manifests remain under `data/sources`. The numerical policies
remain in `data/parameter_policy.data.json`, `data/official_rules.data.json`,
`data/timing_policy.data.json`, and `data/set19_reference_policy.data.json`. Their original
confidence wording is historical evidence. The acceptance rules above govern
current completion reports. Source-backed corrections require a deliberate source
revision rather than a loss-driven stat edit.

## Hillclimbing

Run [joint repair](../../training/repair/README.md) by default. Compare exact
ending boards first, then survivors, then ending loss. Start with local timing.
Always inspect all remaining open parameters in the same run, including
movement, damage application, AD/AP scaling, attack speed, equipment, traits
and summons. Test the unfixed interpretation of a sourced amount while
preserving the published amount. Record missing inputs, untested questions,
inert trials, contradictory cases and search limits. Extend the candidate
list when a plausible local cause is missing. Never infer that a global
change is necessary or impossible from an incomplete or unsuccessful search.
Shared comparisons require the champion evidence below before adoption.

## Video review

Start with the affected champion's own timing when an adjustable local
parameter could explain the event. Test it against repeats and negative
controls. Never change a sourced value or invent a per-champion offset.
If no local explanation holds, keep the discrepancy open. A shared change
requires at least two distinct champions independently supporting the same
mechanistic prediction. Extra copies, seeds, unrelated improvements and
other champions merely present on the board do not count. This applies to
automatic adoption too. Keep stricter existing review thresholds in force.

The [single-agent review skill](../../.agents/skills/tft-improve-combat/SKILL.md)
uses the [evidence contract](../../training/agents/collection.md). It retains
JSON and timestamped stills after removing private video downloads. The PR
log records each reviewed stage, including exclusions. Shared rules, even
confirmed ones, can be challenged in `combat-reviews/core/`. Video reviewers
first investigate across rounds and test tentative shared changes on isolated
copies. Preserve contradictory observations and failed trials. The [review skill](../../.agents/skills/tft-improve-combat/SKILL.md)
can adopt an automatically approved change to open behavior or a project
estimate after paired validation and tests. Other proposals use the
[separate core updater](../../.agents/skills/tft-update-core/SKILL.md)
after enough independent votes. Keep source guards intact.

## Project layout

The simulator code lives in `env/`. Trainer code and collection instructions live
in root `training/`. Root `data/` contains rule assets, source snapshots, cases,
frames, videos, frozen baselines, and comparison outputs. Every local dataset record
uses `[id].data.json`, and Git ignores every such file. Git also ignores local videos.

Evidence paths are relative to the project root. The simulator fingerprint includes
runtime code and `data/rules/`, but excludes collected cases, video, and run outputs.
The trainer freezes both simulator code and rule assets for an isolated worker.

## Domain randomization

Gymnasium, PettingZoo, and full matches default to `domain_randomization=True`.
The constructor option `domain_randomization=False` restores the baseline mechanics.
The play command accepts `--no-domain-randomization` for each mode.
Standalone combat and board-verification runs default to the baseline mechanics.

Each combat samples one parameter set from its seed through a separate random stream.
That set stays constant for the combat and applies equally to both teams.
Repeated seeds reproduce the samples, and saved match states preserve the flag.
Replays include the flag and every sampled parameter under `domain_randomization`.
The policy observation does not expose the samples.

The optional `priors` mapping selects per-combat experiments. See
[Sampling uncertain mechanics](../../training/MONTE_CARLO.md#sampling-uncertain-mechanics)
for distributions, fixed coefficients, and evidence updates.

The current ranges in `combat/domain.py` are engineering judgments, not measured confidence bounds:

- Source-null first-effect delays vary by 20 percent with a minimum width of 0.05 seconds and a floor of zero.
- Jhin's missing attack-launch fraction varies from 0.1 to 0.3 of the attack period.
- Ziggs and Ashe use a curve exponent from 0.8 to 1.2, with unchanged animation endpoints.
- Otherwise equal target choices use a seeded order instead of stable actor IDs.

Passive-only abilities and hero-augment cast plans keep their current delays.
Known stats, damage coefficients, reported timings, attack periods, role priorities,
and surface-distance priorities stay fixed.
Other open gaps retain their current behavior and remain in the gap list.

The user authorized autonomous combat correction iterations: fix a justified issue, compare paired frozen replays, investigate the next discrepancy, and repeat without approval pauses. Stop when observations agree within uncertainty or no further change has sufficient evidence; retain mixed results and stopping reasons in ISSUES.md.

## Batch005 estimates under movement_order

HC5-CHASE holds ordinary out-of-range movement for units with range above
one through the first 0.25 seconds. In-range attacks, casting and melee
movement remain available. HC5-VAYNE bounds tumble destinations to three
hexes and prefers reachable targets and safer landings. Both are provisional
estimates from paired replays. See ISSUES.md for counterexamples.

## Lucian movement estimate (HC6-DASH)

Under movement_order, Lucian's dash may land up to four hexes away on a
free cell within basic attack range of an enemy. Favor the back row and
lateral displacement. The cap and priority are estimates from batch006.
The two physical packets use the separate pinned AD and AP terms.
