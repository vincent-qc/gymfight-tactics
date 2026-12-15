# Arrangement verification

The earlier preservation results below concern the arrangement refactor. The later
[source-formula pass](formulas_and_stats.md) intentionally corrects behavior and
does not claim preservation of those old trajectories.

The simulator arrangement passed implementation checks on December 14, 2026.
These checks do not establish agreement with real TFT combat.

## Automated checks

The simulator suites passed 32 tests:

```sh
python3 -m unittest env.test_combat env.test_overtime env.test_arrangement
```

The visualizer integration suite passed two tests:

```sh
python3 -m unittest discover -s env/visualizer
```

The new tests cover complete catalog registration, independent mechanic state,
causal attack and delayed-cast links, deferred context restoration, damage
calculations, local champion damage modifiers, holder-wide item kill hooks,
editable operation gates and scaling, explicit area origins, immutable snapshots,
model fingerprints, and replay equality across three Python hash seeds.

## Differential checks

A saved pre-refactor baseline contains 535 seeded cases:

| Cases | Scope |
| --- | --- |
| 94 | Each champion against Sett |
| 153 | Each equippable catalog entry on Jax against Alistar |
| 282 | Each champion's cast and attack hooks at stars 1–3, followed by combat |
| 6 | The example duel and teamfight across three seeds |

All 535 cases preserve the previous combat trajectories. The comparison checks
all previous snapshot fields and event values, including winners and durations.
It ignores new diagnostic fields, version fields, and namespace fields. It also
ignores the order of initialization events at time zero, because canonical trait
order intentionally replaces the previous set iteration order. The comparison
does not ignore the order of events after time zero.

The checks confirm preservation on this sample. They do not establish equality
for every possible board. Canonical trait order can affect a combination in which
one effect scales a stat after another effect changes it. That interaction remains
a documented hypothesis until footage provides evidence.

The next retest should use independently annotated real combats. No video score,
training harness, or automatic rule update forms part of this verification.


The later [harness verification](harness/verification.md) records the complete
update-loop tests and synthetic acceptance and rejection results.
