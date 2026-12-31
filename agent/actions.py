"""Factor Gym IDs into a type and up to two masked entity pointers."""
import torch
from torch import nn
from torch.nn import functional as F
from env.game.gym import ACTIONS, CONSUMABLES, DUMMY_AUGMENTS

# Each argument names its Gym field and a bank of contextualized tokens.
SPEC = {
    'end': (), 'reroll': (), 'buy_xp': (), 'lock': (),
    'buy': (('index', 'shop'),), 'sell': (('slot', 'slot'),),
    'move': (('source', 'slot'), ('target', 'slot')),
    'equip': (('item', 'item'), ('slot', 'slot')),
    'combine': (('a', 'item'), ('b', 'item')),
    'choose_augment': (('index', 'offer'),),
    'reroll_augment': (('index', 'offer'),),
    'choose_carousel': (('index', 'carousel'),),
    'choose_item': (('index', 'armory'),),
    'bias': (('index', 'option'), ('slot', 'slot')),
    'instrument': (('index', 'option'), ('slot', 'slot')),
    'record_side': (('side', 'option'),),
    'place_dummy': (('augment', 'option'), ('slot', 'slot')),
    'consumable': (('consumable', 'option'), ('slot', 'slot')),
}
ENUM = {'side': ('A', 'B'), 'augment': DUMMY_AUGMENTS, 'consumable': CONSUMABLES}
KINDS = tuple(SPEC)
WIDTH = 37
N = len(ACTIONS)


def tables():
    # Missing branches point to a permanently masked sentinel.
    tree = torch.full((len(KINDS), WIDTH, WIDTH), N)
    paths = []
    for i, action in enumerate(ACTIONS):
        kind = action['type']
        args = [ENUM[k].index(action[k]) if k in ENUM else action[k] for k, _ in SPEC[kind]]
        path = (KINDS.index(kind), *(args + [0] * (2 - len(args))))
        if tree[path] != N:
            raise ValueError(f'Duplicate action path {action}')
        tree[path] = i
        paths.append(path)
    return tree, torch.tensor(paths)


def choose(scores, legal, target, greedy):
    scores = scores.masked_fill(~legal, -torch.inf)
    if target is None:
        target = scores.argmax(-1) if greedy else torch.multinomial(scores.softmax(-1), 1).squeeze(1)
    return target, F.cross_entropy(scores, target, reduction='none'), scores.argmax(-1) == target


class ActionHead(nn.Module):
    def __init__(self, d):
        super().__init__()
        tree, paths = tables()
        self.register_buffer('tree', tree, persistent=False)
        self.register_buffer('paths', paths, persistent=False)
        self.kind = nn.Linear(d, len(KINDS))
        self.kind_embedding = nn.Embedding(len(KINDS), d)
        self.query = nn.ModuleList(nn.Linear(d, d) for _ in range(2))
        self.condition = nn.Linear(d, d)
        self.options = nn.Embedding(WIDTH, d)

    def forward(self, state, banks, mask, labels=None, greedy=False, stats=None):
        """Teacher forcing returns joint negative log probability in Gym ID order."""
        if not mask.any(-1).all():
            raise ValueError('No legal action')
        if labels is not None:
            if ((labels < 0) | (labels >= N)).any() or not mask.gather(1, labels[:, None]).all():
                raise ValueError('Illegal expert action')
            targets = self.paths[labels].unbind(1)
        else:
            targets = (None, None, None)
        valid = F.pad(mask, (0, 1), value=False)[:, self.tree]
        kind, loss, correct = choose(self.kind(state), valid.any(-1).any(-1), targets[0], greedy)
        row = torch.arange(len(state), device=state.device)
        valid = valid[row, kind]
        state = state + self.kind_embedding(kind)
        banks = dict(banks, option=self.options.weight.expand(len(state), -1, -1))
        # The sixth special-shop action is "skip", with no item or champion
        # token. Give it a learned score using the existing option embedding.
        banks['armory'] = torch.cat((banks['armory'], banks['option'][:, 5:6]), dim=1)
        # A reforger targets an inventory index, other consumables target units.
        keys = list(banks)
        tokens = torch.stack([F.pad(b, (0, 0, 0, WIDTH - b.size(1))) for b in banks.values()], 1)
        selected = []
        for level, layer in enumerate(self.query):
            names = [args[level][1] if level < len(args) else 'option' for args in SPEC.values()]
            index = kind.new_tensor([keys.index(name) for name in names])[kind]
            if level == 1:
                reforge = (kind == KINDS.index('consumable')) & (selected[0] == CONSUMABLES.index('reforger'))
                index = torch.where(reforge, keys.index('item'), index)
            candidates = tokens[row, index]
            scores = (candidates * layer(state)[:, None]).sum(-1) / state.size(-1)**0.5
            arg, cost, matched = choose(scores, valid.any(-1) if level == 0 else valid, targets[level+1], greedy)
            loss = loss + cost
            correct = correct & matched
            selected.append(arg)
            if level == 0:
                state = state + self.condition(candidates[row, arg])
                valid = valid[row, arg]
        # Greedy decoding matches iff every teacher-forced prefix matches.
        if stats is not None:
            stats["correct"] = correct
        return self.tree[kind, selected[0], selected[1]], loss
