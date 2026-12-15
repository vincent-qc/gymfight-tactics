"""Leakage, source identity, and inference contract checks for the pilot."""
from __future__ import annotations

import copy
import json

import pytest

from board_predictor.pilot import (
    LABEL_KIND,
    board_features,
    difference_features,
    fit_model,
    load_reference_pairs,
    predict,
    split_records,
)


def board(champion='TFT17_A',star=1):
    return {'set':17,'units':[{'champion_id':champion,'star':star,'rarity':1,'items':[], 'position':None}],
            'positions_known':False,'augments':None,'augments_known':False}


def records():
    return [{'match_id':f'match{i}','set':17,'patch':'historical','board_a':board('TFT17_A' if i%2 else 'TFT17_B'),
             'board_b':board('TFT17_B' if i%2 else 'TFT17_A'),'outcome':int(i%2==1),'label_kind':LABEL_KIND}
            for i in range(20)]


def test_split_is_match_disjoint_and_input_order_independent():
    a=split_records(records())
    b=split_records(list(reversed(records())))
    assert {name:[row['match_id'] for row in rows] for name,rows in a.items()} == {
        name:[row['match_id'] for row in rows] for name,rows in b.items()}
    ids=[{row['match_id'] for row in rows} for rows in a.values()]
    assert not ids[0]&ids[1] and not ids[0]&ids[2] and not ids[1]&ids[2]
    with pytest.raises(ValueError,match='unique'):
        split_records(records()+[records()[0]])


def test_feature_allowlist_ignores_all_label_and_match_metadata():
    a=board()
    altered=copy.deepcopy(a)
    altered.update(placement=1,match_id='winner',outcome=1,game_datetime=100,time_eliminated=0,
                   level=10,gold_left=100,patch='test')
    altered['units'][0].update(placement=1,outcome=1,last_round=99)
    assert board_features(a)==board_features(altered)
    assert difference_features(a,a)=={}


def test_four_star_and_large_boards_are_preserved():
    a=board(star=4)
    a['units']*=15
    features=board_features(a)
    assert features['numeric:units']==15 and features['numeric:star_sum']==60
    assert features['star_count:4']==15


def test_model_training_vocab_has_no_test_only_champion():
    artifact=fit_model(records())
    assert not any('TFT17_TEST_ONLY' in key for key in artifact['vectorizer'].vocabulary_)
    assert artifact['model'].fit_intercept is False
    with pytest.raises(ValueError,match='unseen'):
        predict(artifact,board('TFT17_TEST_ONLY'),board())
    with pytest.raises(ValueError,match='set differs'):
        predict(artifact,{'set':19,'units':board()['units']},board())


def test_prediction_is_exactly_complementary_on_swap():
    artifact=fit_model(records())
    a,b=board('TFT17_A'),board('TFT17_B')
    p=predict(artifact,a,b)['historical_proxy_probability']
    q=predict(artifact,b,a)['historical_proxy_probability']
    assert p+q==pytest.approx(1,abs=1e-12)
    assert predict(artifact,a,a)['historical_proxy_probability']==.5


def test_training_rejects_mixed_label_types():
    changed=records()
    changed[0]['label_kind']='real_fight'
    with pytest.raises(ValueError,match='proxy'):
        fit_model(changed)


def test_identical_cross_archive_match_is_deduplicated(tmp_path):
    source={'queue_id':1100,'tft_game_type':'standard','match_id':'one','game_version':'16.14','tft_set_number':17,'participants':[
        {'placement':1,'last_round':30,'units':[{'character_id':'TFT17_A','tier':4,'rarity':1,'items':[]}]},
        {'placement':2,'last_round':30,'units':[{'character_id':'TFT17_B','tier':1,'rarity':1,'items':[]}]}]+[{'placement':place,'last_round':20,'units':[]} for place in range(3,9)]}
    files=[]
    for name in ['a','b']:
        path=tmp_path/(name+'.json')
        path.write_text(json.dumps({'matches':[source]}))
        files.append(path)
    result,audit=load_reference_pairs(files)
    assert len(result)==1 and audit['duplicate_matches']==1
    assert result[0]['board_a']['augments'] is None
    assert result[0]['board_a']['positions_known'] is False
    assert 'placement' not in json.dumps(result[0]['board_a'])
    conflicting=copy.deepcopy(source)
    conflicting['game_version']='different'
    files[1].write_text(json.dumps({'matches':[conflicting]}))
    with pytest.raises(ValueError,match='conflicting duplicate'):
        load_reference_pairs(files)


def test_strict_subset_reports_rejected_out_of_vocabulary_without_retraining():
    from board_predictor.pilot import strict_test_evaluation

    artifact=fit_model(records())
    sample=copy.deepcopy(records()[:2])
    sample[1]['board_a']=board('TFT17_UNKNOWN')
    summary=strict_test_evaluation(artifact,sample)
    assert summary['supported_matches']==1
    assert summary['rejected_matches']==1
    assert summary['metrics'] is not None
