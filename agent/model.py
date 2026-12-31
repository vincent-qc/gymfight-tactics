"""Recurrent player-view policy. All input fields have batch and time axes."""
import torch
from torch import nn
from torch.utils.checkpoint import checkpoint
from env.game.gym import CHAMPION_IDS, AUGMENT_IDS, ITEM_IDS, CONSUMABLES
from .actions import ActionHead
from .data import FIELDS


def numeric(x):
    x = x.float()
    return x.sign() * x.abs().log1p()


def transformer(d, layers):
    block = nn.TransformerEncoderLayer(d, 4, 4*d, dropout=0., batch_first=True, norm_first=True)
    return nn.TransformerEncoder(block, layers, norm=nn.LayerNorm(d), enable_nested_tensor=False)


class Policy(nn.Module):
    def __init__(self, width=128, board_layers=3, lobby_layers=2, memory=256):
        super().__init__()
        self.config = dict(width=width, board_layers=board_layers, lobby_layers=lobby_layers, memory=memory)
        d = width
        self.champ = nn.Embedding(len(CHAMPION_IDS)+1, d, padding_idx=0)
        self.item = nn.Embedding(len(ITEM_IDS)+1, d, padding_idx=0)
        self.aug = nn.Embedding(len(AUGMENT_IDS)+1, d, padding_idx=0)
        self.player = nn.Linear(11, d)
        self.unit = nn.Linear(5, d)
        self.context = nn.Linear(10 + len(CONSUMABLES), d)
        self.position = nn.Embedding(37, d)
        self.bank = nn.Embedding(5, d)
        self.activation_checkpointing = True
        self.board = transformer(d, board_layers)
        self.lobby = transformer(d, lobby_layers)
        self.gru = nn.GRU(d, memory, batch_first=True)
        self.readout = nn.Linear(memory, d)
        self.head = ActionHead(d)

    def forward(self, observations, hidden=None, labels=None, greedy=False, stats=None):
        batch, steps = observations['context'].shape[:2]
        o = {k: observations[k].flatten(0, 1) for k in FIELDS}
        context = o['context'].float().clone()
        viewer = context[:, 3].long()
        context[:, 3] = 0  # Do not learn a preference for a particular seat.
        row = torch.arange(len(viewer), device=viewer.device)
        u = o['units']
        units = self.champ(u[..., 0].long()) + self.item(u[..., 2:5].long()).sum(-2)
        units = units + self.position.weight + self.unit(numeric(u[..., [1, 5, 6, 7, 8]]))
        players = self.player(numeric(o['players'])) + self.aug(o['augments'].long()).sum(-2)
        boards = torch.cat([players.unsqueeze(2), units], 2).flatten(0, 1)
        if self.activation_checkpointing and self.training and torch.is_grad_enabled():
            # The board encoder processes all eight players. Its layers have zero
            # dropout, so recomputation needs no RNG snapshots.
            for layer in self.board.layers:
                boards = checkpoint(layer, boards, use_reentrant=False, preserve_rng_state=False)
            boards = self.board.norm(boards)
        else:
            boards = self.board(boards)
        boards = boards.reshape(len(viewer), 8, 38, -1)
        own = boards[row, viewer]
        global_info = self.context(numeric(torch.cat([context, o['consumables'].float()], -1)))
        carousel = o['carousel'].long()
        choices = {
            'shop': self.champ(o['shop'].long()),
            'item': self.item(o['items'].long()),
            'offer': self.aug(o['offers'].long()),
            'armory': self.item(o['armory'].long()) + self.champ(o['armory_champions'].long()),
            'carousel': self.champ(carousel[..., 0]) + self.item(carousel[..., 1]),
        }
        tokens = [global_info[:, None] + own[:, :1], boards[:, :, 0]]
        for i, values in enumerate(choices.values()):
            tokens.append(values + self.bank.weight[i] + self.position.weight[:values.size(1)])
        encoded = self.lobby(torch.cat(tokens, dim=1))
        parts = encoded.split([x.size(1) for x in tokens], dim=1)
        banks = dict(zip(choices, parts[2:]))
        banks['slot'] = own[:, 1:]
        recurrent, hidden = self.gru(encoded[:, 0].reshape(batch, steps, -1), hidden)
        state = self.readout(recurrent.flatten(0, 1)) + encoded[:, 0]
        actions, nll = self.head(state, banks, o['action_mask'].bool(),
                                 None if labels is None else labels.flatten(), greedy, stats)
        return actions.view(batch, steps), nll.view(batch, steps), hidden

    @torch.no_grad()
    def act(self, obs, hidden=None, greedy=True):
        device = next(self.parameters()).device
        batch = {k: torch.as_tensor(obs[k], device=device)[None, None] for k in FIELDS}
        actions, _, hidden = self(batch, hidden, greedy=greedy)
        return actions.item(), hidden
