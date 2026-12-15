# Combat model decisions

This is an executable Set 19 combat hypothesis. It does not reproduce the Riot
client identically. Every champion module carries `estimate=True`. The calibration
loop must treat a result as a prediction, not as ground truth.

## Scope and sources

The input contains two completed boards. The engine omits shops, unlock gates,
carousels, inter-round transitions, and augments. A consumable is not equipment:
apply its permanent effect to the supplied board before combat. Quest items and
team-size items have no extra combat effect beyond supplied state and sourced stats.
All source identities remain addressable. The item catalog also retains source-only
entries, including a placeholder emblem, with their provenance.

The current units endpoint matches the existing snapshot hash. The live item and
trait API requests returned HTTP 403, so this version uses the December 13 source
snapshots. The source manifest records that fallback. It does not claim a fresh
item or trait download. The catalog targets patch 19.1, but mixed sources have no
single certified build identifier.

The earlier local simulator, Avadaa's simulator, and TFTMuZeroAgent informed the
separation of board geometry, combat state, champion hooks, item hooks, and traces.
This kernel is a new standard-library implementation. It imports no legacy engine
and copies no third-party combat implementation. Older code remains in an archive.

## Geometry and scheduling

Each input board uses local rows 0–3, front to back, and columns 0–6 from that
player's viewpoint. Team 0 maps onto global rows 3–0. Team 1 maps onto rows 4–7
and reverses columns. Global coordinates use odd-row offset hexes. Movement uses
breadth-first search, blocked occupied hexes, and a 0.25-second movement cooldown.
Ties use stable IDs. A seeded shuffle orders actors on each 0.05-second tick.
This resolves sequential same-tick actions. It does not claim Riot's tie policy.

Attacks resolve immediately. Casts use available source cast durations, or 0.5
seconds if absent. Projectile flight, animation cancellation, attack windup,
exact line/cone collision, and client subframe order remain approximations.
Damage applies armor or MR, durability, then shields. Negative resistance uses
2 - 100 / (100 - resistance). Attack crit chance starts at 25% with 1.4x damage.
An attack gains 5 mana for Tanks, 7 for Casters, or 10 for other roles. Casters
also regenerate 2 mana per second. Tank damage mana uses 7% of actual HP loss,
capped at 42.5 per packet. These are calibration parameters, not certified timing.

Health scales by 1, 1.8, 3.24 across stars. AD scales by 1, 1.5, 2.25. Tibbers has
zero health in one source, so the initial summoned/body hypothesis uses 1000.
## Overtime and combat timeout (replaces the initial placeholder)

Riot patch 13.22 establishes a per-second overtime ramp, 10% damage and attack
speed growth, 10-percentage-point healing/shield and CC-duration reductions,
and a 70% reduction cap. It explicitly removes the old flat AP/AD boost.
The current TFTips combat reference supplies additional detail: a first stack
at 30 seconds, multiplicative damage/AS growth, +700 movement speed over a
500 baseline, and CC immunity from 38 seconds. Thirty seconds plus 15 seconds
of overtime sets the hard combat deadline at 45 seconds.

`overtime.py` holds the rule constants. At 30.0 seconds, damage and AS multiply
by 1.1, then by another 1.1 at each integer second. Healing/shielding and CC
retain 90% at 30 seconds, 80% at 31 seconds, down to 30% at 36 seconds. The
38-second immunity prevents new CC. The implementation clears existing stun,
root, slow and disarm at that boundary. The source establishes immunity but
does not independently specify every existing-CC interaction, so that cleanse
policy remains a documented decision. Sona's intrinsic inability to attack
persists. Wound and resistance debuffs are not CC for this rule.

The engine applies damage scaling to damage packets, not to base AD/AP. It
reduces newly received heals and shields, rather than shrinking an existing
shield retroactively. Wound multiplies with overtime healing reduction. The
existing five-attacks-per-second cap remains in place. Movement cooldown falls
by the 1200/500 speed ratio. This preserves the kernel's approximate base
movement model. Remaining attack and movement timers rescale at a new stack.
Cast delays do not accelerate. Precise client frame/timer interpolation remains
unverified. Summons receive the current global overtime rules as well.

At 45 seconds, remaining combat actions and queued impacts stop. If both teams
remain alive, the result has no winner and both team outcomes are losses. The
replay preserves surviving units for diagnosis. The combat-only engine does not
subtract player HP, since stage and player-health accounting remain out of scope.
An explicit debugging limit below 45 seconds returns `simulation_limit` with
`truncated=true` and unknown team outcomes. It is not a real TFT double loss.
A requested longer limit cannot extend combat beyond 45 seconds.

## Champion behavior hypotheses

Each of the 94 source champion identities has its own Python module with the
same seven hooks: on_start, on_attack, on_cast, on_tick,
modify_incoming_damage, on_death, and on_kill. `PLAN` contains
explicit operations. `SOURCE_VARIABLES` retains source values for later corrections.
Shared operations own damage, shields, healing, growth, buffs, stun, and burn.
A correction to a champion belongs in that champion's module. A correction to a
primitive belongs in the shared behavior runner or kernel.

Initial plans derive ordered packets from numeric tooltips. AP-tagged packet
numbers scale with AP / 100. Physical packet values scale with current AD /
base AD at that star. Mixed AD/AP equations are not reconstructed exactly.
The source equations remain in data for a later correction. Shields and heals
use the first visible numeric packet, rather than a certified underlying formula.
The broad cone/line approximation is a radius around the caster or target.
Channel packets resolve together after cast delay. Ground zones are not exact
persistent collision objects. Conditional upgrade tooltip packets can appear in
an initial plan without the exact upgrade gate. This can materially overestimate
some champions. All such plans remain estimates.

Multiplicity overrides cover missiles, feathers, bullets, repeated strikes,
fox-fires, and multi-target abilities. Passive hooks cover key on-hit, regeneration,
revival, transformation, and periodic behaviors. Complex mechanics such as paint,
marks, escalating multi-casts, rewind history, persistent swords, full form changes,
projectile ricochets, infection zombies, and learned upgrades are incomplete
approximations of the source text. Their `PLAN` and source variables are the
calibration surface. A module is executable coverage, not full mechanic fidelity.

Baron summons attack-only orchestra and herald actors. Rakan creates two attack-only
clones on the first cast. Summon stats and spawn order are estimates. The engine
caps total combat actors at 100. Summons do not inherit item hooks or active casts.

## Items and traits

The 175-entry item union includes source stats, named hook families, components,
emblems, consumables, and noncombat items. The item coverage report separates them.
Missing stats do not silently become source-confirmed zeros: their coverage record
marks the missing evidence. Many effects use explicit estimated magnitudes.
Radiant variants share the normal family with an estimated multiplier. Exact
radiant exceptions require correction. Generated gloves use a seeded item choice.
They apply child stats and common hooks but not every child start-of-combat effect.

Stat items, attack procs, mana items, shields, heals, burn/wound, shred/sunder,
revival, crit, stacking, auras, summons, and representative artifact behaviors
execute through shared hooks. Artifact rules such as delayed damage storage,
shield conversion, attack targeting changes, and resurrection use simplified
substitutes. No item has client-certified behavior. Consumables explicitly reject
equipment use. Cosmetic/quest/economy effects do not alter combat by themselves.

Traits count unique champion identities, including emblem grants. Source thresholds
and variables drive implemented stat families. Dynamic trait choices, history,
progression, fame, hype, sliders, headliners, exact trait-specific upgrades and
prismatic quests require richer input state. The current stat and proc hypotheses
approximate those systems. Unique traits without a separate stat mapping rely on
champion behavior and source variables. They are not fully simulated as independent
systems. `--no-traits` supports isolated champion calibration.

## Replay and validation

The output retains every emitted combat event and snapshots every 0.25 seconds.
Quarter-second snapshots permit comparison at 5, 10, and 15 seconds without a
second simulation. The event log explains divergence between snapshots. Input
state, seed, code hash, and active trait values accompany each result.

Tests exercise all champion hooks at stars 1–3 and every item policy, plus replay
determinism, mitigation, shields, movement, occupancy, invalid input and terminal
results. These tests establish executable coverage and invariants. They do not
establish agreement with real TFT. No video conformance benchmark has passed.


## Rule arrangement refactor

The refactor separates champion, item-family, and trait behavior from combat
primitives. It preserves the existing coefficients, targeting approximations,
stacking policies, and source evidence. The shared runner now reads explicit
scaling and area-origin policies from each plan. An enabled gate permits a local
operation to remain present but inactive. Conditional Python behavior stays local
to the owning module. See [arrangement.md](arrangement.md) for the interfaces.

Four source entries, Locke, Shyvana, Sona, and Tibbers, have zero health. The old
shared fallback gave each 1000 base health. Their local overrides preserve that estimate. The
source catalog still records zero so the distinction remains visible.

Trait initialization now follows canonical-ID order. The previous iteration
over sets could change the initialization event order across Python processes.
Canonical order defines the behavior when one trait scales a stat that another
trait changes. This is a deterministic hypothesis, not evidence of client order.

Each unit owns champion, item, trait, and kernel state maps. Legacy flat counters
remain compatible through an ownership map. This separates systems without a
change to the previous holder-wide item stacks. The replay adds causal rule IDs,
plan evaluations, damage calculations, and a hash of rules, data, and configuration.
The separate [update harness](harness/readme.md) now supplies a data bank, candidate
evaluation, score requests, and explicit promotion. It does not invoke an update
agent or train a neural model.

The refactor does not correct known combat approximations. For example, Jax still
executes the second EDM tooltip packet under its existing unconditional plan. A
future evidence-based correction can change that gate in Jax's module. Structural
coverage remains separate from validation against actual combat.


## Update harness decisions

Evidence and simulator snapshots use content hashes. Raw labels remain immutable.
A corrected label supersedes an earlier revision without deletion. The source
group binds every combat from a game to one dataset split. Holdout observations
remain absent from proposing and scoring agent requests. The harness reserves
them for an explicit audit.

The initial scorer uses confidence-weighted normalized observation errors. It
retains complete per-observation differences and nearby causal events for an
external agent to judge. Acceptance requires a training improvement, no worse
regression case, successful simulator tests, and an external accept response by
default. A separate metrics mode supports debugging. These checks do not prove
causality or agreement with TFT.

Fresh sequential worker processes load pinned model files. Replays are reusable
across label revisions because their cache keys depend on the model, initial
boards, simulator settings, seed, and worker code rather than annotation values.
The harness records its own version separately from the combat model.

Promotion selects a pinned model. An explicit apply option also changes the live
simulator after a baseline check. New evidence or a newer selected model blocks
stale promotion. Synthetic end-to-end fixtures test acceptance and rejection
without an edit to the live combat rules. No real combat labels enter the bank
through a synthetic demonstration.


## Final source-formula pass, December 14, 2026

The authoritative numerical audit and remaining behavior assumptions are in
[formulas_and_stats.md](formulas_and_stats.md). Known AP, AD, and HP components
are evaluated separately, and source coefficients are not fitting knobs. Source
conflicts retain primary values pending review; missing health retains explicit
estimates. Item and trait audits distinguish supported effects from unresolved
ones. This pass stops at formulas, stats, and verification; it starts no training
or further video collection.
