"""Accepted training approximation, informed by historical community tracking rules.

Recent-opponent windows and ghost fairness are project rules, not a claim of
Riot-client parity. Scheduling consumes RNG/history once per PvP round.
"""


def perfect_matchings(players):
    if not players:
        yield []
        return
    first = players[0]
    for index in range(1, len(players)):
        other = players[index]
        rest = players[1:index] + players[index + 1:]
        for pairs in perfect_matchings(rest):
            yield [(first, other, False)] + pairs


def pairings(game):
    ids = tuple(sorted(p.index for p in game.living_players))
    if len(ids) < 2:
        return []
    state = getattr(game, 'matchmaking_state', None)
    if state is None:
        state = game.matchmaking_state = {
            'roster': (), 'real_history': {i: [] for i in range(8)},
            'ghost_counts': {i: 0 for i in range(8)},
            'last_ghost': None, 'ghost_donors': {}, 'cycle': [],
        }
    changed = tuple(state['roster']) != ids
    if changed:
        state['roster'] = ids
        state['cycle'] = []
        # Retain actual history through eliminations; only the small-lobby
        # rotation is rebuilt. Never treat a ghost as a real matchup.
    n = len(ids)
    ghost = None
    if n == 2:
        pairs = [(ids[0], ids[1], False)]
    elif n == 3:
        if not state['cycle']:
            order = list(ids)
            game.rng.shuffle(order)
            if order[0] == state['last_ghost']:
                order[0], order[1] = order[1], order[0]
            state['cycle'] = order
        ghost = state['cycle'].pop(0)
        real = [i for i in ids if i != ghost]
        pairs = [(real[0], real[1], False)]
    elif n == 4:
        if not state['cycle']:
            rounds = list(perfect_matchings(list(ids)))
            game.rng.shuffle(rounds)
            # At a cycle boundary prefer not to repeat the preceding pairing.
            for index, candidate in enumerate(rounds):
                if all(not state['real_history'][a] or
                       state['real_history'][a][-1] != b for a, b, _ in candidate):
                    rounds[0], rounds[index] = rounds[index], rounds[0]
                    break
            state['cycle'] = rounds
        pairs = state['cycle'].pop(0)
    else:
        recipients = [None] if n % 2 == 0 else [i for i in ids if i != state['last_ghost']]
        # Search all global pairings before relaxing the oldest exclusion.
        # This prevents a greedy early pair from forcing an avoidable rematch.
        for window in range(n - 4, -1, -1):
            candidates = []
            for recipient in recipients:
                real = [i for i in ids if i != recipient]
                for candidate in perfect_matchings(real):
                    if all(window == 0 or
                           (b not in state['real_history'][a][-window:] and
                            a not in state['real_history'][b][-window:])
                           for a, b, _ in candidate):
                        candidates.append((recipient, candidate))
            if candidates:
                if n % 2:
                    fewest = min(state['ghost_counts'][i] for i, _ in candidates)
                    candidates = [(i, rows) for i, rows in candidates
                                  if state['ghost_counts'][i] == fewest]
                ghost, pairs = game.rng.choice(candidates)
                if window < n - 4:
                    game.emit('matchmaking_relaxed', requested_window=n - 4, used_window=window)
                break
    if ghost is not None:
        donors = [i for i in ids if i != ghost]
        previous = state['ghost_donors'].get(ghost)
        varied = [i for i in donors if i != previous]
        donor = game.rng.choice(varied or donors)
        pairs.append((ghost, donor, True))
        state['ghost_counts'][ghost] += 1
        state['ghost_donors'][ghost] = donor
    for a, b, is_ghost in pairs:
        if not is_ghost:
            state['real_history'][a] = (state['real_history'][a] + [b])[-4:]
            state['real_history'][b] = (state['real_history'][b] + [a])[-4:]
    state['last_ghost'] = ghost
    return pairs
