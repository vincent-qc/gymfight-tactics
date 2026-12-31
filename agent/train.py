"""Behavioral cloning and supervised updates over aggregated DAgger episodes."""
import os
from pathlib import Path
import random
import tempfile

import numpy as np
import torch

from .data import SCHEMA, load_episode
from .model import Policy, FIELDS


DEFAULT_BATCH_SIZE = 16
DEFAULT_STEPS = 8


def cursor():
    return dict(epoch=0, start=0, offset=0, hidden=None, total=0., count=0, correct=0)


def fit(model, optimizer, episodes, *, epochs=1, batch_size=DEFAULT_BATCH_SIZE, steps=DEFAULT_STEPS, seed=0,
        progress=None, after_step=None):
    """Resume at the next unprocessed chunk. after_step returns True to stop."""
    episodes = list(episodes)
    if not episodes or min(epochs, batch_size, steps) < 1:
        raise ValueError('Need episodes and positive training settings')
    device = next(model.parameters()).device
    pos = cursor() if progress is None else progress
    model.train()
    history = []
    while pos['epoch'] < epochs:
        order = episodes.copy()
        random.Random(seed + pos['epoch']).shuffle(order)
        start = pos['start']
        while start < len(order):
            # A saved GRU state belongs to exactly the old batch. Finish its
            # suffix with shorter chunks before switching to the requested size.
            hidden = pos['hidden']
            width = hidden.shape[1] if hidden is not None else batch_size
            chunk = min(steps, max(1, batch_size*steps//width))
            group = [x if isinstance(x, dict) else load_episode(x)
                     for x in order[start:start+width]]
            lengths = np.array([len(e['labels']) for e in group])
            if hidden is not None:
                hidden = hidden.to(device)
            for offset in range(pos['offset'], int(max(lengths)), chunk):
                time = np.arange(offset, min(offset + chunk, max(lengths)))
                keep = time[None, :] < lengths[:, None]
                # Repeat the last legal state for padding, with zero loss weight.
                indices = np.minimum(time[None, :], lengths[:, None]-1)
                batch = {k: torch.as_tensor(np.stack([e[k][idx] for e, idx in zip(group, indices)]),
                                            device=device) for k in (*FIELDS, 'labels')}
                optimizer.zero_grad(set_to_none=True)
                stats = {}
                _, costs, hidden = model(batch, hidden, labels=batch['labels'].long(), stats=stats)
                hidden = hidden.detach()
                mask = torch.as_tensor(keep, device=device)
                loss = costs[mask].mean()
                loss.backward()
                norm = torch.nn.utils.clip_grad_norm_(model.parameters(), 1., error_if_nonfinite=True)
                optimizer.step()

                n = int(keep.sum())
                pos['total'] += loss.item() * n
                pos['count'] += n
                pos['correct'] += int(stats['correct'].view_as(mask)[mask].sum().item())
                finished = offset + chunk >= max(lengths)
                end_epoch = bool(finished and start + width >= len(order))
                metrics = dict(epoch=pos['epoch']+1, batch=start//batch_size+1,
                               batches=(len(order)+batch_size-1)//batch_size,
                               decisions=pos['count'], nll=pos['total']/pos['count'],
                               accuracy=pos['correct']/pos['count'], grad_norm=norm.item(),
                               chunk=n, end_epoch=end_epoch)
                if end_epoch:
                    history.append(dict(decisions=pos['count'], nll=metrics['nll']))
                    pos.update(cursor(), epoch=pos['epoch']+1)
                elif finished:
                    pos.update(start=start+width, offset=0, hidden=None)
                else:
                    pos.update(offset=offset+chunk, hidden=hidden)
                if after_step and after_step(metrics):
                    return history
            start += width
    return history


def save_checkpoint(path, model, optimizer, run=None):
    """Never expose a partially written checkpoint, even if serialization fails."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
    try:
        with tmp.open('wb') as f:
            torch.save(dict(schema=SCHEMA, config=model.config, policy=model.state_dict(),
                            optimizer=optimizer.state_dict(), run=run), f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def restore(path, device='cpu', *, with_run=False):
    state = torch.load(path, map_location='cpu', weights_only=True)
    if state['schema'] != SCHEMA:
        raise ValueError('Checkpoint vocabulary mismatch')
    model = Policy(**state['config']).to(device)
    model.load_state_dict(state['policy'])
    optimizer = torch.optim.AdamW(model.parameters())
    optimizer.load_state_dict(state['optimizer'])
    return (model, optimizer, state.get('run')) if with_run else (model, optimizer)


if __name__ == '__main__':
    from .cli import main
    main()
