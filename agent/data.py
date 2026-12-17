"""One episode per non-pickled NPZ. Labels always refer to the pre-action state."""
from hashlib import sha256
import json
import operator
from pathlib import Path

import numpy as np
from env.game.gym import ACTIONS, CHAMP_INDEX, ITEM_INDEX, AUGMENT_INDEX, CONSUMABLES

FIELDS = ('players', 'units', 'augments', 'shop', 'items', 'offers', 'armory',
          'armory_champions', 'carousel', 'context', 'consumables', 'action_mask')

SCHEMA = sha256(json.dumps([FIELDS, ACTIONS, CHAMP_INDEX, ITEM_INDEX, AUGMENT_INDEX,
                            CONSUMABLES], sort_keys=True).encode()).hexdigest()


def check_action(obs, action):
    if isinstance(action, (bool, np.bool_)):
        raise ValueError('Expected a Gym action ID')
    action = operator.index(action)
    if not 0 <= action < len(ACTIONS) or not obs['action_mask'][action]:
        raise ValueError(f'Illegal expert action {action}')
    return action


def episode(observations, labels, executed=None):
    """Build one trajectory in chronological order, starting with reset()."""
    observations = list(observations)
    if not observations:
        raise ValueError('Empty episode')
    result = {k: np.stack([o[k] for o in observations]) for k in FIELDS}
    for key, actions in [('labels', labels), ('executed', labels if executed is None else executed)]:
        if len(actions) != len(observations):
            raise ValueError('Expected one action per observation')
        result[key] = np.array([check_action(o, a) for o, a in zip(observations, actions)], dtype=np.int64)
    return result


def save_episode(path, data):
    with Path(path).open('xb') as out:
        np.savez_compressed(out, schema=SCHEMA, **data)


def load_episode(path):
    with np.load(path, allow_pickle=False) as f:
        if f['schema'].item() != SCHEMA:
            raise ValueError(f'Incompatible action or entity vocabulary in {path}')
        data = {k: f[k] for k in (*FIELDS, 'labels', 'executed')}
    n = len(data['labels'])
    if not n or any(len(v) != n for v in data.values()):
        raise ValueError('Empty or inconsistent episode')
    mask = data['action_mask']
    if mask.shape != (n, len(ACTIONS)) or not np.isin(mask, (0, 1)).all():
        raise ValueError('Invalid action mask')
    for key in ('labels', 'executed'):
        ids = data[key]
        if (ids.shape != (n,) or ids.dtype.kind not in 'iu' or
                (ids < 0).any() or (ids >= len(ACTIONS)).any() or
                not mask[np.arange(n), ids].all()):
            raise ValueError(f'Invalid {key} in {path}')
    return data
