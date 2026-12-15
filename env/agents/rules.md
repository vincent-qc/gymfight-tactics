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

Ordinary targeting uses hex distance, role preference, estimated surface distance,
then stable ID. The radius estimate is 0.25 hex units with 10% growth per extra
star and an explicit kernel-state override. This is accepted by project decision.
Post-move target re-evaluation and documented older system rules count as confirmed
with a recheck flag. No prior-set global movement initiative was imported.

## Remaining corrections

Only `open` entries in `gaps.data.json` enter the default investigation backlog.
They cover missing first effects, projectile travel, multihit spacing, Jhin's
attack phase, cast-speed interpolation, interruption, spell geometry and target
choice, movement contention, proc interactions, damage-to-mana, and summons.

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

The rebuild preserves original media and annotations. It archives the superseded
trainer and Markdown. It uses no direct-measurement training, automated parameter
search, learned scorer, proposal queue, or train/holdout split machinery.

## Current collection contract

The [collection skill](../../training/agents/collect/SKILL.md) defaults to five seconds and
accepts another interval. New cases tag augments on each side and record positions
for every tracked actor, including a complete terminal roster with death locations.
Combat augments are allowed in collected footage. The trainer records unsupported
effects separately. It does not fit ordinary combat rules to compensate.

## Project layout

The simulator code lives in `env/`. Trainer code and collection instructions live
in root `training/`. Root `data/` contains rule assets, source snapshots, cases,
frames, videos, frozen baselines, and comparison outputs. Every structured record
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

The current ranges in `combat/domain.py` are engineering judgments, not measured confidence bounds:

- Source-null first-effect delays vary by 20 percent with a minimum width of 0.05 seconds and a floor of zero.
- Jhin's missing attack-launch fraction varies from 0.1 to 0.3 of the attack period.
- Ziggs and Ashe use a curve exponent from 0.8 to 1.2, with unchanged animation endpoints.
- Otherwise equal target choices use a seeded order instead of stable actor IDs.

Passive-only abilities and hero-augment cast plans keep their current delays.
Known stats, damage coefficients, reported timings, attack periods, role priorities,
and surface-distance priorities stay fixed.
Other open gaps retain their current behavior and remain in the gap list.
