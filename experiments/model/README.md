# Local TFT observation extractor

Use native Apple Silicon Python. The environment is `venv-arm`.
The model uses MLX on the Metal GPU. No inference API receives video frames.
The first model download requires an internet connection.

```sh
cd /Users/vincentqi/Developer/GitHub/tft_sim/experiments/model
./venv-arm/bin/python test.py --video clip.mp4 --model ./weights --offline
./venv-arm/bin/python compare.py reference.json test.json --output comparison.json
```

The script samples two endpoint frames by default. Use `--start`, `--end`, and
`--frames` to select a transition. Timestamps are relative to the supplied clip.
The script retains source frames and raw model responses for an audit.
A JSON validation failure produces a nonzero exit code and retains the output.

## Observation contract

Each observation contains the stage, phase, timer, viewed player, economy,
augments, units, stars, positions, equipment, inventory, shop, choices,
opponents, and visible set mechanics. Null means unknown or unreadable.
An empty array means visibly empty. Shop slots preserve their order and duplicates.
Board rows run from the front (0) to the bench (3). Columns run left to right (0–6).
Bench slots run left to right (0–8). Position describes the viewed player's board.

The schema records observations, not complete simulator state. Video cannot expose
hidden shops, random seeds, unobserved opponent inventories, or every unit modifier.
Preserve the source video to permit later annotations. Resolve static statistics
through a separate patch-specific catalog. Do not infer actions from an ambiguous gap.

## Benchmark protocol

Create reference labels before inspection of predictions. Score only readable,
independently annotated fields. Null reference values do not contribute to accuracy.
The comparison treats arrays as exact ordered values. Match entities before any
future per-unit precision or recall report. Partial field accuracy does not measure
complete state accuracy or establish readiness for agent training.

## Memory safeguards

The script requires at least 55% free memory in the macOS pressure estimate before
model load. A watchdog checks pressure and process resident memory every five
seconds. It exits only its own process if pressure headroom drops below 30% or
resident memory exceeds 6 GiB. MLX also uses a 6 GiB allocator guideline and a
128 MiB cache limit. The allocator guideline is not a hard operating-system cap.
These checks reduce risk but cannot guarantee that another app never exhausts RAM.
Run `./venv-arm/bin/python check.py` to verify the basic guards and parser.
