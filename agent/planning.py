"""Optional, ordered planning for the learner seat in a Gym match."""
from collections import Counter

import numpy as np

from env.game.gym import ACTIONS, TFTEnv


STAGES = ('shop', 'position', 'items')
KINDS = (
    {'buy', 'sell', 'reroll', 'buy_xp', 'lock'},
    {'move', 'place_dummy', 'instrument', 'bias', 'record_side'},
    {'equip', 'combine', 'consumable'},
)
ALLOWED = tuple(np.array([a['type'] in kinds or a['type'] == 'end' for a in ACTIONS])
                for kinds in KINDS)
SELL = np.array([a['type'] == 'sell' for a in ACTIONS])
END = ACTIONS.index({'type': 'end'})


def budgets(p, action, moves):
    """Keys are stable across swaps, including bench swaps and duplicate champions."""
    kind = action['type']
    if kind == 'move':
        for key in ('source', 'target'):
            unit = p.slots[action[key]]
            if unit is not None:
                yield ('unit', unit.uid), moves
    elif kind in ('lock', 'record_side', 'place_dummy', 'instrument', 'bias'):
        # These selectors are reversible and would otherwise allow infinite loops.
        yield (kind, action.get('augment', action.get('index'))), 1


class OrderedPlanningEnv(TFTEnv):
    """End passes the current stage. Only the last pass commits the round."""

    def __init__(self, *, moves_per_unit=1, **kwargs):
        if type(moves_per_unit) is not int or moves_per_unit not in (1, 2):
            raise ValueError('moves_per_unit must be 1 or 2')
        super().__init__(**kwargs)
        self.moves_per_unit = moves_per_unit

    def reset(self, **kwargs):
        self.stage = 0
        self.uses = Counter()
        return super().reset(**kwargs)

    def action_masks(self, player=None):
        mask = super().action_masks(player)
        if player is not None and player != self.player:
            return mask
        p = self.game.players[self.player]
        if self.game.action_phase(p) != 'planning':
            return mask
        filtered = mask & ALLOWED[self.stage]
        for i in np.flatnonzero(filtered):
            if any(self.uses[key] >= limit for key, limit in budgets(p, ACTIONS[i], self.moves_per_unit)):
                filtered[i] = 0
        if not filtered.any():
            # A late capacity change can make ending illegal with a full bench.
            # Permit only the sale needed to make room, never reopen the shop.
            return mask & SELL
        return filtered

    def info(self, **extra):
        info = super().info(**extra)
        info['planning_stage'] = STAGES[self.stage] if info['phase'] == 'planning' else None
        return info

    def step(self, action):
        if self._done or not self.action_space.contains(action):
            return super().step(action)
        p = self.game.players[self.player]
        before = self.game.round_index
        action = int(action)
        if (action == END and self.stage < len(STAGES)-1
                and self.game.action_phase(p) == 'planning' and self.game.can_end(p)):
            self.stage += 1
            # A pass is a policy decision, but doesn't spend an in-game action.
            self.steps += 1
            self._done = self.steps >= self.max_steps
            return self.observe(), 0., False, self._done, self.info(illegal=None, forced_end=False)

        spent = [key for key, _ in budgets(p, ACTIONS[action], self.moves_per_unit)]
        obs, reward, done, truncated, info = super().step(action)
        if self.game.round_index != before:
            self.stage = 0
            self.uses.clear()
            info['planning_stage'] = STAGES[0] if info['phase'] == 'planning' else None
        elif not info['illegal'] and spent:
            self.uses.update(spent)
        else:
            return obs, reward, done, truncated, info
        # The parent observed the post-action board before our bookkeeping.
        obs['action_mask'] = self.action_masks()
        return obs, reward, done, truncated, info

    def get_state(self):
        return super().get_state(), self.stage, self.uses.copy()

    def set_state(self, state):
        base, self.stage, uses = state
        self.uses = uses.copy()
        super().set_state(base)
