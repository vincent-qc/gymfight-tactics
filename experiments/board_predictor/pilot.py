"""Historical final-board proxy baseline, not a live TFT combat predictor."""
from __future__ import annotations

import argparse
import hashlib
import inspect
import json
import pickle
from collections import Counter
from pathlib import Path

LABEL_KIND = 'final_board_proxy'


def _digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def _board(seat, set_number):
    return {'set':set_number,'units':[{'champion_id':u['character_id'],'star':u['tier'],
                                     'rarity':u['rarity'],'items':list(u.get('items',[])),
                                     'position':None} for u in seat['units']],
            'positions_known':False,'augments':None,'augments_known':False}


def load_reference_pairs(paths):
    """Deduplicate whole matches before extracting top-two same-round proxies."""
    seen, provenance, sources = {}, {}, []
    raw_pairs=0
    for path in map(Path,paths):
        raw=path.read_bytes()
        payload=json.loads(raw)
        sources.append({'path':str(path.resolve()),'sha256':hashlib.sha256(raw).hexdigest(),
                        'matches':len(payload['matches']),'provenance':payload.get('provenance',{})})
        for match in payload['matches']:
            mid=match['match_id']
            by={seat['placement']:seat for seat in match['participants']}
            raw_pairs += 1 in by and 2 in by and by[1]['last_round']==by[2]['last_round']
            if mid in seen and seen[mid]!=match:
                raise ValueError(f'conflicting duplicate match: {mid}')
            seen[mid]=match
            provenance.setdefault(mid,[]).append(path.name)
    records=[]
    excluded=Counter()
    for mid,match in sorted(seen.items()):
        if match.get('queue_id')!=1100 or match.get('tft_game_type')!='standard':
            excluded['non_ranked_standard_queue']+=1
            continue
        placements=[seat['placement'] for seat in match['participants']]
        if sorted(placements)!=list(range(1,9)):
            excluded['invalid_eight_player_placements']+=1
            continue
        by={seat['placement']:seat for seat in match['participants']}
        if 1 not in by or 2 not in by:
            excluded['missing_top_two']+=1
            continue
        if by[1]['last_round']!=by[2]['last_round']:
            excluded['different_final_round']+=1
            continue
        set_number=match['tft_set_number']
        winner,loser=_board(by[1],set_number),_board(by[2],set_number)
        # A/B assignment is independent of winner/board content and stable.
        a_wins=int(_digest('orientation:'+mid)[0],16)%2
        a,b=(winner,loser) if a_wins else (loser,winner)
        record={'schema_version':1,'match_id':mid,'round':by[1]['last_round'],
                'set':set_number,'patch':match['game_version'],'game_datetime':match.get('game_datetime'),
                'board_a':a,'board_b':b,'outcome':a_wins,'label_kind':LABEL_KIND,
                'provenance':{'source':'Riot Match-V1 post-game final snapshots',
                              'files':provenance[mid],
                              'outcome_evidence':'First/second placement and same reported last_round; actual round-start boards unobserved.',
                              'limitations':['Positions unknown.','Augments missing; empty source arrays do not prove none.',
                                             'Persistent state and exact combat-start equipment may be missing.',
                                             'Final placement is a proxy for final-fight outcome.']}}
        board_features(a)
        board_features(b)
        records.append(record)
    audit={'source_files':sources,'raw_matches':sum(s['matches'] for s in sources),
           'unique_matches':len(seen),'duplicate_matches':sum(s['matches'] for s in sources)-len(seen),
           'same_final_round_pairs_before_dedup':raw_pairs,'unique_proxy_pairs':len(records),
           'excluded':dict(excluded),'label_kind':LABEL_KIND}
    return records,audit


def split_records(records,seed=0):
    ids=[row['match_id'] for row in records]
    if len(ids)!=len(set(ids)):
        raise ValueError('split requires unique match IDs')
    ordered=sorted(records,key=lambda row:_digest(f'split:{seed}:{row["match_id"]}'))
    n=len(ordered)
    first=int(n*.70)
    second=first+int(n*.15)
    return {'train':ordered[:first],'validation':ordered[first:second],'test':ordered[second:]}


def board_features(board):
    """Allowlist only unit identities, stars, rarity categories, and item IDs."""
    if not isinstance(board,dict) or not isinstance(board.get('units'),list):
        raise TypeError('board must contain a units list')
    features=Counter({'numeric:units':len(board['units']),'numeric:star_sum':0,'numeric:items':0})
    for unit in board['units']:
        identity,star=unit['champion_id'],unit['star']
        if not isinstance(identity,str) or not identity or type(star) is not int or star<1:
            raise ValueError('unit requires champion_id and positive integer star')
        rarity=unit.get('rarity')
        if rarity is not None and (type(rarity) is not int or rarity<0):
            raise ValueError('rarity must be a nonnegative source category')
        items=unit.get('items',[])
        if not isinstance(items,list) or any(not isinstance(item,str) or not item for item in items):
            raise ValueError('items must be a list of nonempty IDs')
        features['numeric:star_sum']+=star
        features['numeric:items']+=len(items)
        features[f'star_count:{star}']+=1
        if rarity is not None:
            features[f'rarity_count:{rarity}']+=1
        features[f'champion:{identity}']+=1
        features[f'champion_star:{identity}:{star}']+=1
        for item in items:
            features[f'item:{item}']+=1
            features[f'champion_item:{identity}:{item}']+=1
    return dict(features)


def difference_features(a,b):
    left,right=board_features(a),board_features(b)
    return {key:left.get(key,0)-right.get(key,0) for key in left.keys()|right.keys()
            if left.get(key,0)!=right.get(key,0)}


def fit_model(train_records,C=1.0):
    from sklearn.feature_extraction import DictVectorizer
    from sklearn.linear_model import LogisticRegression

    if not train_records or any(row.get('label_kind')!=LABEL_KIND for row in train_records):
        raise ValueError('training accepts nonempty final_board_proxy records only')
    sets={row['set'] for row in train_records}
    if len(sets)!=1:
        raise ValueError('train one historical set at a time')
    dictionaries=[]
    labels=[]
    for row in train_records:
        feature=difference_features(row['board_a'],row['board_b'])
        dictionaries.extend([feature,{key:-value for key,value in feature.items()}])
        labels.extend([row['outcome'],1-row['outcome']])
    vectorizer=DictVectorizer(sparse=True)
    matrix=vectorizer.fit_transform(dictionaries)
    regularization={'alpha':1/C} if 'alpha' in inspect.signature(LogisticRegression).parameters else {'C':C}
    model=LogisticRegression(**regularization,fit_intercept=False,max_iter=3000,solver='lbfgs',random_state=0)
    model.fit(matrix,labels)
    import sklearn
    champions={u['champion_id'] for row in train_records for side in ('board_a','board_b') for u in row[side]['units']}
    items={item for row in train_records for side in ('board_a','board_b') for u in row[side]['units'] for item in u.get('items',[])}
    return {'schema_version':1,'label_kind':LABEL_KIND,'training_set':next(iter(sets)),
            'vectorizer':vectorizer,'model':model,'C':C,'seen_champions':champions,
            'seen_items':items,'sklearn_version':sklearn.__version__,
            'training_match_ids':[row['match_id'] for row in train_records],
            'limitations':['Historical post-game final-board proxy only.',
                           'Unknown positioning, augments and persistent state.',
                           'Not validated for live combat or another set/patch.']}


def probabilities(artifact,records):
    matrix=artifact['vectorizer'].transform([difference_features(row['board_a'],row['board_b']) for row in records])
    return artifact['model'].predict_proba(matrix)[:,1]


def metrics(labels,probs):
    from sklearn.metrics import (
        accuracy_score,
        brier_score_loss,
        log_loss,
        roc_auc_score,
    )

    return {'accuracy':float(accuracy_score(labels,[p>.5 for p in probs])),
            'log_loss':float(log_loss(labels,probs,labels=[0,1])),
            'brier':float(brier_score_loss(labels,probs)),
            'auroc':float(roc_auc_score(labels,probs)) if len(set(labels))==2 else None}


def _oov(artifact,records):
    vocabulary=artifact['vectorizer'].vocabulary_
    rows=[difference_features(row['board_a'],row['board_b']) for row in records]
    return {'examples_with_unseen_features':sum(any(key not in vocabulary for key in row) for row in rows),
            'distinct_unseen_features':len({key for row in rows for key in row if key not in vocabulary}),
            'unseen_champions':sorted({u['champion_id'] for record in records for side in ('board_a','board_b')
                                       for u in record[side]['units'] if u['champion_id'] not in artifact['seen_champions']}),
            'examples_with_unseen_champions':sum(any(u['champion_id'] not in artifact['seen_champions']
                                                   for side in ('board_a','board_b') for u in row[side]['units']) for row in records),
            'seen_champion_count':len(artifact['seen_champions'])}


def strict_test_evaluation(artifact,records):
    supported=[]
    rejected=Counter()
    for row in records:
        try:
            result=predict(artifact,row['board_a'],row['board_b'])
        except ValueError as exc:
            rejected[str(exc).split(':',1)[0]]+=1
        else:
            supported.append((row['outcome'],result['historical_proxy_probability']))
    return {'policy':'Same strict inference guard as CLI; eligibility uses only training vocabulary/set.',
            'supported_matches':len(supported),'rejected_matches':sum(rejected.values()),
            'rejection_reasons':dict(rejected),
            'class_counts':dict(Counter(y for y,p in supported)),
            'metrics':metrics([y for y,p in supported],[p for y,p in supported]) if supported else None}


def train(records,out,seed=0,audit=None):
    import warnings

    from sklearn.exceptions import ConvergenceWarning

    if not records or any(row.get('label_kind')!=LABEL_KIND or row.get('outcome') not in (0,1) for row in records):
        raise ValueError('only labelled final_board_proxy records may train/evaluate')
    if len({row['set'] for row in records})!=1:
        raise ValueError('mixed sets are not supported')
    split=split_records(records,seed)
    if any(not rows for rows in split.values()):
        raise ValueError('not enough matches for three nonempty splits')
    candidates=[]
    selected=None
    with warnings.catch_warnings():
        warnings.simplefilter('error',ConvergenceWarning)
        for C in (.001,.01,.1,1,10):
            artifact=fit_model(split['train'],C)
            score=metrics([r['outcome'] for r in split['validation']],probabilities(artifact,split['validation']))
            candidates.append({'C':C,'validation':score})
            if selected is None or score['log_loss']<selected[0]:
                selected=(score['log_loss'],artifact)
    artifact=selected[1]
    labels=[r['outcome'] for r in split['test']]
    probs=probabilities(artifact,split['test'])
    train_labels=[r['outcome'] for r in split['train']]
    majority=int(sum(train_labels)*2>len(train_labels))
    majority_probs=[float(majority)]*len(labels)
    counts=[(.5 if len(r['board_a']['units'])==len(r['board_b']['units']) else
             float(len(r['board_a']['units'])>len(r['board_b']['units']))) for r in split['test']]
    count_acc=sum((.5 if p==.5 else int(int(p)==y)) for p,y in zip(counts,labels,strict=True))/len(labels)
    report={'label_kind':LABEL_KIND,'training_set':artifact['training_set'],'selected_C':artifact['C'],
            'selection_metric':'validation log loss; test untouched during selection',
            'split_seed':seed,'split_unit':'match_id','mirroring':'training only; each train pair mirrored with opposite label',
            'fit_intercept':False,'train_vocabulary_only':True,'solver':'lbfgs',
            'n_iter':artifact['model'].n_iter_.tolist(),'converged':True,
            'splits':{name:{'matches':len(rows),'class_counts':dict(Counter(r['outcome'] for r in rows)),
                            'patches':dict(Counter(r['patch'] for r in rows)),
                            'game_datetime_min':min((r['game_datetime'] for r in rows if r.get('game_datetime') is not None),default=None),
                            'game_datetime_max':max((r['game_datetime'] for r in rows if r.get('game_datetime') is not None),default=None)}
                      for name,rows in split.items()},
            'feature_count':len(artifact['vectorizer'].vocabulary_),
            'validation_candidates':candidates,'test':metrics(labels,probs),
            'baselines':{'train_majority':{'predicted_class':majority,**metrics(labels,majority_probs)},
                         'train_prevalence':{'probability':sum(train_labels)/len(train_labels),
                                             **metrics(labels,[sum(train_labels)/len(train_labels)]*len(labels))},
                         'more_units':{'accuracy_ties_half_credit':count_acc,'ties':counts.count(.5),
                                       'probability_metrics':metrics(labels,counts)}},
            'test_oov':_oov(artifact,split['test']),
            'strict_inference_test':strict_test_evaluation(artifact,split['test']),'source_audit':audit,
            'limitations':artifact['limitations']+['Random held-out games across mixed historical client builds; not a future-patch test.',
                                                 'Test OOV features are ignored for evaluation and reported; interactive inference rejects them.']}
    out=Path(out)
    out.mkdir(parents=True,exist_ok=True)
    with (out/'model.pkl').open('wb') as handle:
        pickle.dump(artifact,handle)
    report['model_sha256']=hashlib.sha256((out/'model.pkl').read_bytes()).hexdigest()
    (out/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    (out/'splits.json').write_text(json.dumps({name:[r['match_id'] for r in rows] for name,rows in split.items()},indent=2)+'\n')
    (out/'dataset.jsonl').write_text(''.join(json.dumps(row,sort_keys=True)+'\n' for row in records))
    (out/'test_predictions.jsonl').write_text(''.join(json.dumps({'match_id':row['match_id'],'outcome':row['outcome'],
                                                               'historical_proxy_probability':float(prob)})+'\n'
                                                    for row,prob in zip(split['test'],probs,strict=True)))
    return report


def predict(artifact,a,b):
    if artifact.get('label_kind')!=LABEL_KIND:
        raise ValueError('unsupported model label kind')
    unknown=set()
    for board in (a,b):
        if board.get('set',artifact['training_set'])!=artifact['training_set']:
            raise ValueError('model is historical-set specific; requested set differs')
        for unit in board['units']:
            if unit['champion_id'] not in artifact['seen_champions']:
                unknown.add('champion:'+unit['champion_id'])
            unknown.update('item:'+item for item in unit.get('items',[]) if item not in artifact['seen_items'])
        board_features(board)
    unknown.update(key for key in difference_features(a,b) if key not in artifact['vectorizer'].vocabulary_
                   and not key.startswith('numeric:'))
    if unknown:
        raise ValueError('unsupported/unseen feature vocabulary: '+', '.join(sorted(unknown)))
    row={'board_a':a,'board_b':b}
    probability=float(probabilities(artifact,[row])[0])
    return {'historical_proxy_probability':probability,'label_kind':LABEL_KIND,
            'training_set':artifact['training_set'],'validated_live_combat':False,
            'positions_used':False,'augments_used':False,'limitations':artifact['limitations']}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='command',required=True)
    for name in ('prepare','train'):
        command=sub.add_parser(name)
        command.add_argument('--references',nargs='+',type=Path,required=True)
        command.add_argument('--out',type=Path,required=True)
        if name=='train':
            command.add_argument('--seed',type=int,default=0)
    command=sub.add_parser('predict')
    command.add_argument('--model',type=Path,required=True)
    command.add_argument('--board-a',type=Path,required=True)
    command.add_argument('--board-b',type=Path,required=True)
    args=parser.parse_args(argv)
    if args.command=='predict':
        # Pickle is for artifacts generated locally by this CLI, not downloads.
        with args.model.open('rb') as handle:
            artifact=pickle.load(handle)
        result=predict(artifact,json.loads(args.board_a.read_text()),json.loads(args.board_b.read_text()))
    else:
        records,audit=load_reference_pairs(args.references)
        if args.command=='prepare':
            args.out.parent.mkdir(parents=True,exist_ok=True)
            args.out.write_text(''.join(json.dumps(row,sort_keys=True)+'\n' for row in records))
            result=audit
        else:
            result=train(records,args.out,args.seed,audit)
    print(json.dumps(result,indent=2,sort_keys=True))
    return 0


if __name__=='__main__':
    raise SystemExit(main())
