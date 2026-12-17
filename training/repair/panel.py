"""Only accept explicitly supplied development cases, split by broadcast."""
from urllib.parse import urlsplit, parse_qs

from training.runner import read, readiness
from training.timed_items import derive


def broadcast(uri):
    parsed = urlsplit(uri)
    host = (parsed.hostname or '').removeprefix('www.')
    if host in ('twitch.tv', 'm.twitch.tv') and parsed.path.startswith('/videos/'):
        return 'tv_' + parsed.path.split('/')[2]
    if host in ('youtube.com', 'm.youtube.com', 'youtu.be'):
        return 'yt_' + (parse_qs(parsed.query).get('v', [''])[0] or parsed.path.strip('/').split('/')[-1])
    return host + parsed.path.rstrip('/')


def load(paths, validation, timing):
    train, dev, seen = {}, {}, set()
    for path in paths:
        data = read(path)
        if 'id' in data:
            data = {data['id']: data}
        for cid, raw in data.items():
            src = raw['source']
            group = broadcast(src['uri'])
            if (src.get('split', 'train') != 'train' or raw.get('split', 'train') != 'train'
                    or group in ('tv_2954056092', 'tv_2955905692') or src.get('game_id') in ('game_three', 'game_two')):
                raise ValueError(f'{cid}: only training broadcasts allowed')
            key = group, src['game_id'], src['round']
            if not all(key) or key in seen or cid != raw['id'] or cid in train or cid in dev:
                raise ValueError(f'{cid}: missing identity or duplicate fight')
            seen.add(key)
            case = derive(raw, timing)
            if case.get('comparison', {}).get('approximate') and not case['config'].get('item_events'):
                raise ValueError(f'{cid}: missing timed equipment evidence')
            reasons = readiness(case)
            if reasons:
                raise ValueError(f'{cid}: {reasons}')
            (dev if group in validation else train)[cid] = case
    if not train or not dev or {broadcast(c['source']['uri']) for c in dev.values()} != set(validation):
        raise ValueError('Provide training cases and distinct --validation broadcast IDs present in the panel')
    if {c['source']['game_id'] for c in train.values()} & {c['source']['game_id'] for c in dev.values()}:
        raise ValueError('Overlapping game IDs across splits')
    return train, dev
