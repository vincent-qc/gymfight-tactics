"""MLX model and batched inference, imported only by the coordinating process."""
import json

import mlx.core as mx
import mlx.nn as nn
import mlx.optimizers as optim
from mlx.utils import tree_flatten, tree_unflatten
import numpy as np

from matchups import AUGMENT_INDEX, CHAMP_INDEX, ITEM_INDEX, SCHEMA, utility


class Evaluator(nn.Module):
    def __init__(self, width=96):
        super().__init__()
        self.champ = nn.Embedding(len(CHAMP_INDEX)+1, width)
        self.item = nn.Embedding(len(ITEM_INDEX)+1, width)
        self.augment = nn.Embedding(len(AUGMENT_INDEX)+1, width)
        self.hex = nn.Embedding(29, width)
        self.star = nn.Embedding(4, width)
        self.side = nn.Embedding(2, width)
        self.context = nn.Linear(3, width)
        self.encoder = nn.TransformerEncoder(3, width, 4, 4*width, dropout=0., norm_first=True)
        self.head = nn.Sequential(nn.Linear(2*width, width), nn.GELU(), nn.Linear(width, 5))

    def __call__(self, x):
        b = x.shape[0]
        units, ctx = x[:, :, :9], x[:, :, 9]
        tokens = self.champ(units[..., 0]) + self.hex(units[..., 1]) + self.star(units[..., 2])
        items = units[..., 3:]
        tokens = tokens + (self.item(items)*(items != 0)[..., None]).sum(axis=-2)
        meta = self.context(ctx[..., :3].astype(mx.float32)/mx.array([5., 9., 60.]))
        aug = ctx[..., 3:]
        meta = meta + (self.augment(aug)*(aug != 0)[..., None]).sum(axis=-2)
        tokens = mx.concatenate([tokens, meta[:, :, None]], axis=2)
        tokens = tokens + self.side(mx.arange(2))[None, :, None, :]
        # Each side's final context token attends to both boards. Mask empty units.
        mask = mx.where(x[..., 0].reshape(b, 1, 1, 20) > 0, 0., -1e9)
        hidden = self.encoder(tokens.reshape(b, 20, -1), mask)
        return self.head(hidden[:, 9::10, :].reshape(b, -1))


def loss_fn(model, x, y, weights):
    logits = model(x)
    win = nn.losses.binary_cross_entropy(logits[:, 0], y[:, 0], with_logits=True, reduction='mean')
    aux = (nn.softplus(logits[:, 1:]) - y[:, 1:]/mx.array([4., 4., 4000., 4000.]))
    # Bradley-Terry preference logits use the same utility as BC screening.
    counts = nn.softplus(logits[:, 1:])
    score = (mx.sigmoid(logits[:, 0]) + .06*mx.tanh(counts[:, 0]-counts[:, 1])
             + .04*mx.tanh(counts[:, 2]-counts[:, 3]))
    gap = (score[1::2]-score[::2]) / .05
    rank = nn.softplus(-mx.sign(weights)*gap)*mx.abs(weights)
    return win + .5*mx.mean(mx.square(aux)) + mx.mean(rank)


def predict(models, x, batch=512):
    """Return [members, matchups, 5] with counts and HP in simulator units."""
    chunks = []
    for start in range(0, len(x), batch):
        a = mx.array(x[start:start+batch], dtype=mx.int32)
        logits = mx.stack([model(a) for model in models])
        raw = mx.concatenate([mx.sigmoid(logits[..., :1]),
                              nn.softplus(logits[..., 1:])*mx.array([4., 4., 4000., 4000.])], axis=-1)
        chunks.append(np.asarray(raw))
    return np.concatenate(chunks, axis=1)


def trainer(model, opt):
    grad = nn.value_and_grad(model, loss_fn)
    state = [model.state, opt.state]

    def update(inputs, targets, weights):
        loss, gradients = grad(model, inputs, targets, weights)
        opt.update(model, gradients)
        return loss

    return mx.compile(update, inputs=state, outputs=state), state


def fit(models, data, val, args, folder, info, best, resume):
    x, y, confidence = data
    delta = np.diff(utility(y).reshape(-1, 2)).ravel()
    weights = np.where(np.abs(delta) > .001, np.clip(delta/.05, -1, 1)*confidence, 0)
    opts = [optim.AdamW(learning_rate=1e-4) for _ in models]
    checkpoint = folder/'latest.safetensors'
    if resume:
        saved = mx.load(str(checkpoint))
        for i, opt in enumerate(opts):
            prefix = f'o{i}.'
            opt.state = tree_unflatten([(k[len(prefix):], v) for k,v in saved.items() if k.startswith(prefix)])
    steps = [trainer(m, o) for m, o in zip(models, opts)]
    for epoch in range(info['epoch'], args.epochs):
        if info['stale'] >= args.patience:
            break
        total = 0.
        for i, (model, (step, state)) in enumerate(zip(models, steps)):
            model.train()
            rng = np.random.default_rng([args.seed, info['round'], epoch, i])
            order = rng.permutation(len(weights))
            for start in range(0, len(order), args.batch):
                pairs = order[start:start+args.batch]
                ids = (2*pairs[:, None]+np.arange(2)).ravel()
                loss = step(mx.array(x[ids], dtype=mx.int32), mx.array(y[ids]), mx.array(weights[pairs]))
                mx.eval(loss, state)
                total += loss.item()*len(pairs)
            model.eval()
        if not np.isfinite(total):
            raise ValueError('Nonfinite training loss')
        metrics = evaluate(models, *val)
        score = ranking(metrics)
        info.update(epoch=epoch+1, validation=metrics, loss=total/len(weights)/len(models),
                    stale=0 if score > tuple(info['local_best']) else info['stale']+1)
        if not info['stale']:
            info['local_best'] = score
        if score > best:
            best = score
            save(folder.parent/'best.safetensors', models, info)
        save(checkpoint, models, info, opts)
        print(f"Epoch {epoch+1}/{args.epochs} | loss {info['loss']:.4f} | rank {metrics['rank_accuracy']} "
              f"| win MSE {metrics['win_mse']:.4f} | patience {info['stale']}/{args.patience}", flush=True)
    save(folder/'ensemble.safetensors', models, info)
    return best


def ranking(metrics):
    rank = metrics['rank_accuracy']
    return (-1 if rank is None else rank, -metrics['win_mse'])


def evaluate(models, x, y):
    members = predict(models, x)
    pred = members.mean(axis=0)
    # Adjacent rows are the original and modified board versus the same opponent.
    actual = np.diff(utility(y).reshape(-1, 2)).ravel()
    estimated = np.diff(utility(members).mean(axis=0).reshape(-1, 2)).ravel()
    informative = np.abs(actual) > .001
    return dict(win_mse=float(np.mean((pred[:, 0]-y[:, 0])**2)),
                survivor_mae=float(np.abs(pred[:, 1:3]-y[:, 1:3]).mean()),
                hp_mae=float(np.abs(pred[:, 3:]-y[:, 3:]).mean()),
                ranked_pairs=int(informative.sum()),
                rank_accuracy=float((estimated[informative]*actual[informative] > 0).mean())
                if informative.any() else None)


def save(path, models, info, opts=()):
    temp = path.with_suffix('.tmp.safetensors')
    weights = {f'm{i}.{k}': v for i, model in enumerate(models) for k, v in tree_flatten(model.parameters())}
    for i, opt in enumerate(opts):
        weights.update({f'o{i}.{k}': v for k, v in tree_flatten(opt.state)})
    mx.save_safetensors(str(temp), weights, metadata={'info': json.dumps(dict(info, schema=SCHEMA, members=len(models)))})
    temp.replace(path)


def load(path):
    weights, metadata = mx.load(str(path), return_metadata=True)
    info = json.loads(metadata['info'])
    if info['schema'] != SCHEMA:
        raise ValueError('Mismatched TFT vocabularies')
    models = []
    for i in range(info['members']):
        model = Evaluator()
        prefix = f'm{i}.'
        model.load_weights([(k[len(prefix):], v) for k,v in weights.items() if k.startswith(prefix)])
        model.eval()
        models.append(model)
    return models, info
