"""Independent audit of the historical final-board prediction pilot."""

import copy
import json
from collections import Counter
from pathlib import Path

import pytest

from board_predictor import pilot

ROOT = Path(__file__).resolve().parents[1]
REFERENCES = sorted((ROOT / 'tft_env/tft_rl/data/reference').glob('*_full.json'))


@pytest.fixture(scope='module')
def source_pairs():
    result = {}
    for path in REFERENCES:
        for match in json.loads(path.read_text())['matches']:
            seats = {seat['placement']: seat for seat in match['participants']}
            if seats[1]['last_round'] == seats[2]['last_round']:
                result[match['match_id']] = (match, seats[1], seats[2])
    return result


@pytest.fixture(scope='module')
def records():
    result, _audit = pilot.load_reference_pairs(REFERENCES)
    return result


def source_units(board):
    return Counter((unit['character_id'], unit['tier'], tuple(sorted(unit.get('items', []))))
                   for unit in board['units'])


def record_units(board):
    return Counter((unit['champion_id'], unit['star'], tuple(sorted(unit.get('items', []))))
                   for unit in board['units'])


def test_real_records_deduplicate_matches_and_preserve_observed_boards(records, source_pairs):
    assert len(source_pairs) == 1967
    assert len(records) == 1967
    assert {record['match_id'] for record in records} == set(source_pairs)
    assert len({record['match_id'] for record in records}) == len(records)
    for record in records:
        _match, winner, loser = source_pairs[record['match_id']]
        a, b = record['board_a'], record['board_b']
        observed_winner, observed_loser = (a, b) if record['outcome'] == 1 else (b, a)
        assert record_units(observed_winner) == source_units(winner)
        assert record_units(observed_loser) == source_units(loser)
        assert record['label_kind'] == 'final_board_proxy'
        assert record['set'] == 17
    assert sum(any(unit['star'] == 4 for key in ('board_a', 'board_b')
                   for unit in record[key]['units']) for record in records) == 59
    assert sum(any(len(record[key]['units']) > 14 for key in ('board_a', 'board_b'))
               for record in records) == 3


def test_missing_fight_state_stays_explicitly_unknown(records):
    for record in records:
        for key in ('board_a', 'board_b'):
            board = record[key]
            assert board['positions_known'] is False
            assert board['augments_known'] is False
            assert board['augments'] is None
            assert all(unit['position'] is None for unit in board['units'])


def test_match_splits_are_disjoint_complete_and_order_independent(records):
    first = pilot.split_records(records, seed=0)
    second = pilot.split_records(list(reversed(records)), seed=0)
    assert set(first) == {'train', 'validation', 'test'}
    groups = {name: {record['match_id'] for record in rows} for name, rows in first.items()}
    assert all(groups[name] for name in groups)
    assert not groups['train'] & groups['validation']
    assert not groups['train'] & groups['test']
    assert not groups['validation'] & groups['test']
    assert set.union(*groups.values()) == {record['match_id'] for record in records}
    assert groups == {name: {record['match_id'] for record in rows} for name, rows in second.items()}


def test_outcome_and_postgame_metadata_never_enter_board_features(records):
    board = copy.deepcopy(records[0]['board_a'])
    original = pilot.board_features(board)
    board.update(placement=1, outcome=1, gold_left=999, time_eliminated=0,
                 match_id='LABEL_LEAK', label_kind='final_board_proxy', players_eliminated=7)
    assert pilot.board_features(board) == original
    for unit in board['units']:
        unit.update(placement=1, outcome=1, source='LABEL_LEAK')
    assert pilot.board_features(board) == original


def test_difference_features_are_antisymmetric_and_identical_boards_are_zero(records):
    a, b = records[0]['board_a'], records[0]['board_b']
    forward = pilot.difference_features(a, b)
    reverse = pilot.difference_features(b, a)
    for key in set(forward) | set(reverse):
        assert forward.get(key, 0) == pytest.approx(-reverse.get(key, 0))
    assert all(value == 0 for value in pilot.difference_features(a, a).values())


def test_train_vocabulary_does_not_change_when_evaluating_unknown_identity(records):
    training = records[:80]
    artifact = pilot.fit_model(training, C=1.0)
    before = tuple(artifact['vectorizer'].get_feature_names_out())
    unknown = copy.deepcopy(training[0]['board_a'])
    unknown['units'][0]['champion_id'] = 'UNSEEN_SENTINEL_NOT_IN_TRAIN'
    with pytest.raises(ValueError):
        pilot.predict(artifact, unknown, training[0]['board_b'])
    assert tuple(artifact['vectorizer'].get_feature_names_out()) == before
    assert not any('UNSEEN_SENTINEL_NOT_IN_TRAIN' in feature for feature in before)


def test_probabilities_reverse_exactly_and_identical_boards_are_half(records):
    artifact = pilot.fit_model(records[:80], C=1.0)
    rows = records[:20]
    forward = pilot.probabilities(artifact, rows)
    reversed_rows = [dict(row, board_a=row['board_b'], board_b=row['board_a']) for row in rows]
    backward = pilot.probabilities(artifact, reversed_rows)
    assert all(a + b == pytest.approx(1, abs=1e-12) for a, b in zip(forward, backward))
    board = rows[0]['board_a']
    assert pilot.probabilities(artifact, [{'board_a': board, 'board_b': board}])[0] == pytest.approx(.5)
    assert artifact['model'].fit_intercept is False
    assert set(artifact['training_match_ids']) == {row['match_id'] for row in records[:80]}
    other_set = copy.deepcopy(board)
    other_set['set'] = 19
    with pytest.raises(ValueError, match='set'):
        pilot.predict(artifact, other_set, rows[0]['board_b'])


def test_report_count_baseline_uses_actual_winning_board_and_half_credit_ties(records, source_pairs, tmp_path):
    subset = records[:100]
    report = pilot.train(subset, tmp_path, seed=0)
    splits = pilot.split_records(subset, seed=0)
    expected, ties = 0, 0
    for row in splits['test']:
        _match, winner, loser = source_pairs[row['match_id']]
        difference = len(winner['units']) - len(loser['units'])
        expected += 1 if difference > 0 else .5 if difference == 0 else 0
        ties += difference == 0
    baseline = report['baselines']['more_units']
    assert baseline['accuracy_ties_half_credit'] == pytest.approx(expected / len(splits['test']))
    assert baseline['ties'] == ties
    stored = json.loads((tmp_path / 'splits.json').read_text())
    assert {key: set(value) for key, value in stored.items()} == {
        key: {row['match_id'] for row in value} for key, value in splits.items()
    }
    assert report['label_kind'] == 'final_board_proxy'
    assert report['train_vocabulary_only'] is True


def test_nonstandard_queue_cannot_create_a_false_top_two_opponent_proxy(source_pairs, tmp_path):
    source = copy.deepcopy(next(iter(source_pairs.values()))[0])
    source['queue_id'] = 1160
    path = tmp_path / 'double_up.json'
    path.write_text(json.dumps({'provenance': {}, 'matches': [source]}))
    rows, _audit = pilot.load_reference_pairs([path])
    assert rows == []
