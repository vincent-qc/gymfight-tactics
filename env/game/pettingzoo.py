"""Eight externally controlled seats over the shared Match engine (PettingZoo AEC).

Gymnasium remains in gym.py. Only scheduling, per-seat budgets and AEC lifecycle
live here; actions, legality and player-view encoding are shared with that adapter.
"""
from copy import deepcopy
import numpy as np
from gymnasium import spaces
from gymnasium.utils import seeding
from pettingzoo import AECEnv
from pettingzoo.utils import wrappers
from env.game.engine import Match
from env.game.gym import ACTIONS, TFTEnv
from env.game.observations import DEFAULT_NODES, DEFAULT_TEXT


class TFTAECEnv(AECEnv):
    metadata = {'name': 'tft_set19_v0', 'render_modes': ['ansi'],
                'render_fps': 1, 'is_parallelizable': False}

    def __init__(self, render_mode=None, max_steps=24000,
                 max_actions_per_round=64, snapshot_interval=5.,
                 combat_backend=None, max_observation_nodes=DEFAULT_NODES,
                 max_observation_text=DEFAULT_TEXT, shuffle_seats=True,
                 domain_randomization=True, priors=None):
        super().__init__()
        if render_mode not in (None, 'ansi'):
            raise ValueError('Supported render mode: ansi')
        if max_steps < 1 or max_actions_per_round < 1:
            raise ValueError('Decision budgets must be positive')
        self.render_mode = render_mode
        self.max_steps = max_steps
        self.max_actions_per_round = max_actions_per_round
        self.domain_randomization = domain_randomization
        self.shuffle_seats = shuffle_seats
        self.possible_agents = ['player_' + str(i) for i in range(8)]
        self.agent_name_mapping = {name: i for i, name in enumerate(self.possible_agents)}
        self._interface = TFTEnv(
            render_mode=render_mode, max_steps=max_steps,
            max_actions_per_round=max_actions_per_round,
            snapshot_interval=snapshot_interval, combat_backend=combat_backend,
            max_observation_nodes=max_observation_nodes,
            max_observation_text=max_observation_text,
            domain_randomization=domain_randomization, priors=priors)
        self.action_spaces = {agent: spaces.Discrete(len(ACTIONS))
                              for agent in self.possible_agents}
        self.observation_spaces = {agent: self._interface.observation_space
                                   for agent in self.possible_agents}
        self.game = None
        self.agents = []
        self.agent_selection = None
        self.np_random, _ = seeding.np_random()

    def action_space(self, agent):
        return self.action_spaces[agent]

    def observation_space(self, agent):
        return self.observation_spaces[agent]

    def action_id(self, action):
        return self._interface.action_id(action)

    def reset(self, seed=None, options=None):
        if seed is not None:
            self.np_random, _ = seeding.np_random(seed)
        actual_seed = int(seed) if seed is not None else int(self.np_random.integers(0, 2**31))
        self.game = Match(actual_seed, combat_backend=self._interface.combat_backend,
                          snapshot_interval=self._interface.snapshot_interval,
                          domain_randomization=self.domain_randomization, priors=self._interface.priors)
        self._interface.game = self.game
        self.steps = 0
        self.round_actions = {agent: 0 for agent in self.possible_agents}
        self.agents = self.possible_agents[:]
        self.rewards = {agent: 0. for agent in self.agents}
        self._cumulative_rewards = dict(self.rewards)
        self.terminations = {agent: False for agent in self.agents}
        self.truncations = dict(self.terminations)
        self._seat_order = self.possible_agents[:]
        if self.shuffle_seats:
            self.np_random.shuffle(self._seat_order)
        self._cursor = -1
        self._skip_agent_selection = None
        for index, agent in enumerate(self.possible_agents):
            self.action_spaces[agent].seed(actual_seed + index)
        self.agent_selection = self._next_live_agent()
        self._update_infos()
        # AEC reset intentionally returns None, unlike Gymnasium reset.

    def _next_live_agent(self):
        available = {agent for agent in self.agents
                     if not self.terminations[agent] and not self.truncations[agent]
                     and self.game.action_phase(self.game.players[self.agent_name_mapping[agent]])
                     not in ('waiting', 'terminal')}
        if self.game.phase == 'carousel' and self.game.carousel_order:
            owner = self.possible_agents[self.game.carousel_order[0]]
            if owner in available:
                return owner
        for offset in range(1, 9):
            candidate = self._seat_order[(self._cursor + offset) % 8]
            if candidate in available:
                return candidate
        if any(not self.terminations[a] and not self.truncations[a] for a in self.agents):
            raise RuntimeError('Living players have no settled decision')
        return None

    def _update_infos(self, acted=None, illegal=None, forced=False):
        self.infos = {}
        for agent in self.agents:
            player = self.game.players[self.agent_name_mapping[agent]]
            self.infos[agent] = {'round': self.game.round_name,
                                 'phase': self.game.action_phase(player),
                                 'placement': player.placement,
                                 'forced_end': bool(forced and agent == acted),
                                 'illegal': illegal if agent == acted else None}

    def _view(self, agent):
        if self.game is None:
            raise RuntimeError('Call reset before observing')
        index = self.agent_name_mapping[agent]
        self._interface.steps = self.steps
        self._interface.round_actions = self.round_actions[agent]
        return index

    def observe(self, agent):
        index = self._view(agent)
        result = self._interface.observe(index)
        if agent != self.agent_selection or self.terminations.get(agent, True) or self.truncations.get(agent, True):
            result['action_mask'][:] = 0
        return result

    def action_masks(self, agent=None):
        agent = self.agent_selection if agent is None else agent
        index = self._view(agent)
        if agent != self.agent_selection or self.terminations.get(agent, True) or self.truncations.get(agent, True):
            return np.zeros(len(ACTIONS), dtype=np.int8)
        return self._interface.action_masks(index)

    def step(self, action):
        if not self.agents:
            raise RuntimeError('Call reset after episode completion')
        agent = self.agent_selection
        if self.terminations[agent] or self.truncations[agent]:
            self._was_dead_step(action)
            if not self.agents:
                self.agent_selection = None
            return
        if not self.action_space(agent).contains(action):
            raise ValueError('Action outside action space')
        self._cumulative_rewards[agent] = 0.
        self._clear_rewards()
        self.steps += 1
        before = self.game.round_index
        index = self.agent_name_mapping[agent]
        illegal = None
        forced = False
        if not self.action_masks(agent)[int(action)]:
            self.rewards[agent] = -.01
            illegal = 'masked action'
        else:
            self.game.apply(index, deepcopy(ACTIONS[int(action)]))
            self.round_actions[agent] += 1
            player = self.game.players[index]
            if (self.round_actions[agent] >= self.max_actions_per_round
                    and self.game.action_phase(player) == 'planning'
                    and self.game.can_end(player)):
                self.game.apply(index, {'type': 'end'})
                forced = True
        if self.game.round_index != before:
            self.round_actions = {name: 0 for name in self.possible_agents}
        for name in self.agents:
            player = self.game.players[self.agent_name_mapping[name]]
            if player.placement and not self.terminations[name]:
                self.terminations[name] = True
                self.rewards[name] += (4.5 - player.placement) / 3.5
            if self.steps >= self.max_steps and not self.terminations[name]:
                self.truncations[name] = True
        self._cursor = self._seat_order.index(agent)
        self.agent_selection = self._next_live_agent()
        self._update_infos(agent, illegal, forced)
        self._accumulate_rewards()
        self._deads_step_first()

    def combat_replays(self):
        return deepcopy(self.game.last_combats)

    def get_state(self):
        if self.game is None:
            raise RuntimeError('Call reset before saving state')
        names = ('game', 'steps', 'round_actions', 'agents', 'rewards',
                 '_cumulative_rewards', 'terminations', 'truncations', 'infos',
                 '_seat_order', '_cursor', 'agent_selection', '_skip_agent_selection')
        return deepcopy({'fields': {key: getattr(self, key) for key in names},
                         'rng': self.np_random.bit_generator.state,
                         'action_rng': {a: s.np_random.bit_generator.state
                                        for a, s in self.action_spaces.items()}})

    def set_state(self, state):
        saved = deepcopy(state)
        for key, value in saved['fields'].items():
            setattr(self, key, value)
        self.np_random.bit_generator.state = saved['rng']
        for agent, value in saved['action_rng'].items():
            self.action_spaces[agent].np_random.bit_generator.state = value
        self._interface.game = self.game

    def render(self):
        return self._interface.render()

    def close(self):
        self._interface.close()


def raw_env(**kwargs):
    return TFTAECEnv(**kwargs)


def env(**kwargs):
    """Standard PettingZoo bounds/order guards; illegal masked actions cost .01."""
    return wrappers.OrderEnforcingWrapper(wrappers.AssertOutOfBoundsWrapper(raw_env(**kwargs)))
