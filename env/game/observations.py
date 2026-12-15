"""Complete player-view mechanics in a deterministic numeric tree.

Engineered channels in gym.py remain convenient inputs for ordinary policies.
This supplementary fixed-size tree preserves nested/new mechanic fields without
hash collisions, process-local vocabularies, string Gym spaces or silent loss.
Policies may flatten it or apply a tree/sequence encoder with the length mask.
"""
from dataclasses import asdict
import math
import numpy as np
from gymnasium import spaces

NULL, BOOL, INT, FLOAT, STRING, LIST, DICT, BIGINT = range(8)
DEFAULT_NODES = 8192
DEFAULT_TEXT = 65536
PUBLIC_PROGRESS = ('manager_hexes', 'instrument_hexes', 'beach_hexes',
                   'dummy_positions', 'bias_uid', 'bias_uids', 'true_damage_side')


def canonical(value):
    if isinstance(value, dict):
        return {str(k): canonical(v) for k, v in sorted(value.items(), key=lambda x: str(x[0]))}
    if isinstance(value, (set, frozenset)):
        return [canonical(x) for x in sorted(value, key=repr)]
    if isinstance(value, (list, tuple)):
        return [canonical(x) for x in value]
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    raise TypeError('Unsupported observation value: ' + type(value).__name__)


def player_view(game, viewer, *, steps=0, round_actions=0, max_steps=3000, max_actions=64):
    """Visible boards/history plus the viewer's complete private mechanics.

    Excludes RNG, seed, shared-pool reservations, pre-sampled loot/augment
    schedules and other players' private inventories, shops and augment state.
    This remains a partially observed game, not privileged simulator state.
    """
    players = []
    for player in game.players:
        if player.index == viewer:
            row = asdict(player)
        else:
            row = player.snapshot(False)
            row['history'] = player.history
            row['last_opponents'] = player.last_opponents
            row['public_progress'] = {k: player.progress[k] for k in PUBLIC_PROGRESS
                                      if k in player.progress}
        players.append(row)
    state = getattr(game, 'matchmaking_state', {})
    return canonical({
        'schema_version': 2,
        'match': {'stage': game.stage, 'round': game.round, 'phase': game.phase,
                  'round_index': game.round_index, 'combat_index': game.combat_index,
                  'finished': game.finished, 'carousel': game.carousel,
                  'carousel_order': game.carousel_order, 'collab_roster': game.collab_roster},
        'players': players,
        'matchmaking': {k: state.get(k, default) for k, default in
                       [('real_history', {}), ('ghost_counts', {}),
                        ('last_ghost', None), ('ghost_donors', {})]},
        'decision': {'viewer': viewer, 'steps': steps, 'round_actions': round_actions,
                     'max_steps': max_steps, 'max_actions_per_round': max_actions},
    })


def observation_spaces(max_nodes=DEFAULT_NODES, max_text=DEFAULT_TEXT):
    return {
        'mechanics_nodes': spaces.Box(-1, max(max_nodes, max_text, 8), (max_nodes, 6), np.int32),
        'mechanics_values': spaces.Box(-1e300, 1e300, (max_nodes,), np.float64),
        'mechanics_text': spaces.Box(0, 255, (max_text,), np.uint8),
        'mechanics_lengths': spaces.MultiDiscrete([max_nodes + 1, max_text + 1]),
    }


def encode(view, max_nodes=DEFAULT_NODES, max_text=DEFAULT_TEXT):
    nodes = np.zeros((max_nodes, 6), np.int32)
    values = np.zeros(max_nodes, np.float64)
    text = bytearray()
    interned = {}
    count = 0

    def intern(value):
        if value not in interned:
            data = value.encode('utf-8')
            if len(text) + len(data) > max_text:
                raise ValueError('Mechanics observation exceeds max_observation_text; increase capacity')
            interned[value] = (len(text), len(data))
            text.extend(data)
        return interned[value]

    def visit(value, parent=-1, key=None):
        nonlocal count
        if count >= max_nodes:
            raise ValueError('Mechanics observation exceeds max_observation_nodes; increase capacity')
        index = count
        count += 1
        nodes[index, 0] = parent
        if key is not None:
            nodes[index, 2:4] = intern(key)
        if value is None:
            kind = NULL
        elif isinstance(value, bool):
            kind = BOOL; values[index] = value
        elif isinstance(value, int):
            kind = INT if abs(value) <= 2**53 else BIGINT
            if kind == INT: values[index] = value
            else: nodes[index, 4:6] = intern(str(value))
        elif isinstance(value, float):
            if not math.isfinite(value) or abs(value) > 1e300:
                raise ValueError('Nonfinite mechanics observation')
            kind = FLOAT; values[index] = value
        elif isinstance(value, str):
            kind = STRING; nodes[index, 4:6] = intern(value)
        elif isinstance(value, list):
            kind = LIST
            for child in value: visit(child, index)
        elif isinstance(value, dict):
            kind = DICT
            for name, child in value.items(): visit(child, index, name)
        else:
            raise TypeError(type(value).__name__)
        nodes[index, 1] = kind
    visit(canonical(view))
    buffer = np.zeros(max_text, np.uint8)
    buffer[:len(text)] = np.frombuffer(text, np.uint8)
    return {'mechanics_nodes': nodes, 'mechanics_values': values,
            'mechanics_text': buffer,
            'mechanics_lengths': np.array([count, len(text)], np.int64)}


def decode(observation):
    """Inspectable schema reference and lossless round-trip check."""
    count, _ = observation['mechanics_lengths']
    rows = observation['mechanics_nodes'][:count]
    numbers = observation['mechanics_values']
    text = observation['mechanics_text'].tobytes()
    result = []
    for i, (parent, kind, ko, kl, vo, vl) in enumerate(rows):
        value = (None if kind == NULL else bool(numbers[i]) if kind == BOOL else
                 int(numbers[i]) if kind == INT else float(numbers[i]) if kind == FLOAT else
                 text[vo:vo + vl].decode('utf-8') if kind == STRING else
                 int(text[vo:vo + vl]) if kind == BIGINT else [] if kind == LIST else {})
        result.append(value)
        if parent >= 0:
            container = result[parent]
            if isinstance(container, list): container.append(value)
            else: container[text[ko:ko + kl].decode('utf-8')] = value
    return result[0]
