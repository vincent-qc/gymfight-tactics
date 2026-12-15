# Board-outcome prediction pilot

This pilot tests a board-comparison model on historical Set 17 final-board records. It does not establish current-patch combat accuracy.

The source archives contain real Riot match records. The top two players with the same last round supply a proxy outcome. Their recorded boards omit positions, augments, and persistent bonuses. A final-board record does not prove the exact state at combat start. The model therefore predicts a historical final-board proxy, not a verified individual fight outcome.

The importer deduplicates matches. The split keeps each match in one partition. The feature vocabulary fits only the training partition. Validation selects the regularization strength. The test partition supplies the final metrics. Board differences and a zero-intercept model enforce complementary predictions when the boards swap sides.

## Commands

From the workspace root, train the pilot:

```sh
tft_env/tft_rl/.venv/bin/python -m board_predictor.pilot train \
  --references tft_env/tft_rl/data/reference/matches_challenger_2026-08-09_full.json \
               tft_env/tft_rl/data/reference/matches_diamond_2026-08-09_full.json \
  --out board_predictor/artifacts/pilot
```

Predict a historical board comparison:

```sh
tft_env/tft_rl/.venv/bin/python -m board_predictor.pilot predict \
  --model board_predictor/artifacts/pilot/model.pkl \
  --board-a board_a.json --board-b board_b.json
```

The model rejects unsupported champion identities. Only load model artifacts that you trust. The model file uses Python pickle.

## Current-patch data

A useful real-fight example needs both boards at combat start, actual positions, stars, items, a patch identifier, and the observed fight outcome. Augments and persistent bonuses need explicit values or unknown markers. A match ID and round ID keep related examples in one split. The schema and annotation template describe this input.

The public round-prediction project at https://github.com/hubkrieb/tft-round-prediction describes a larger historical dataset, but its raw data is not in the public repository. Its small example export lacks match identifiers. We do not treat that export as an independent evaluation dataset.

The next validation step requires fully observed current-patch fights. Historical proxy metrics do not establish positioning sensitivity, augment accuracy, or performance on Set 19.

## Initial historical result

The initial run used 1,967 unique Set 17 proxy pairs: 1,376 for training, 295 for validation, and 296 for testing. Validation selected `C=0.01`. The logistic regression converged in 30 iterations.

| Measure | Held-out result |
| --- | ---: |
| Accuracy | 76.0% |
| AUROC | 0.829 |
| Log loss | 0.513 |
| Brier score | 0.169 |
| More-units baseline accuracy (half credit for ties) | 59.3% |
| Training-majority baseline accuracy | 49.7% |

These metrics cover all test matches. Some contain feature combinations absent from training. The strict prediction interface rejects such inputs. The JSON report records feature coverage and supported-subset results separately. Match-disjoint splits prevent match reuse, but they do not establish performance on future patches or unseen players.

The [JSON report](artifacts/pilot/report.json) retains source hashes, split counts, patch distributions, baselines, convergence information, and limitations. The [split manifest](artifacts/pilot/splits.json) identifies the matches in each partition.
