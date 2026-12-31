"""Shared board geometry: global row0 is bottom; even rows are shifted right.

Local rows start at each team's front. Team1 columns are viewed from that team.
The visible lattice and melee adjacency are documented in batch002's diagnosis.
"""
import math


def cube(position):
    row, column = position
    x = column - (row + (row & 1)) // 2
    return x, -x - row, row


def from_cube(position):
    x, _, row = position
    return row, x + (row + (row & 1)) // 2


def distance(a, b):
    return max(abs(x - y) for x, y in zip(cube(a), cube(b)))


def neighbors(position):
    row, column = position
    diagonal = -1 if row & 1 else 1
    for dr, dc in ((0, -1), (0, 1), (-1, 0), (1, 0), (-1, diagonal), (1, diagonal)):
        candidate = row + dr, column + dc
        if 0 <= candidate[0] < 8 and 0 <= candidate[1] < 7:
            yield candidate


def xy(position):
    row, column = position
    return column + .5 * (1 - (row & 1)), row * math.sqrt(3) / 2


def to_global(team, position):
    row, column = position
    return (3 - row, column) if team == 0 else (4 + row, 6 - column)


def to_local(team, position):
    row, column = position
    return (3 - row, column) if team == 0 else (row - 4, 6 - column)


def landing_key(team, origin, cell):
    """Prefer closer cells, breaking ties in the acting team's frame."""
    row, col = to_local(team, cell)
    return distance(origin, cell), -row, col
