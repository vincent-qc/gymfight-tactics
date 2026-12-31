"""Ordered unit intersections on a hex-board projectile segment.

The first-hit rule is sourced behavior. Circular hitboxes reuse the accepted
unit-radius estimate; missile width and exact curved/backward paths remain
explicit approximations owned by the calling champion.
"""
import math


from env.lib.hex import xy


def _hit_order(distance, enemy):
    # Tiny projection differences must not break geometric ties before the ID.
    return round(distance, 10), enemy.uid, enemy


def radius(unit):
    value = unit.kernel_state.get('targeting_radius_hex', .25 * (1 + .1 * (unit.star - 1)))
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        return .25 * (1 + .1 * (unit.star - 1))
    return value


def segment_hits(sim, caster, destination, width):
    start = xy(caster.pos)
    end = xy(destination)
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = math.hypot(dx, dy)
    if not length:
        return []
    dx, dy = dx / length, dy / length
    hits = []
    for enemy in sim.enemies(caster):
        if enemy.status.get('untargetable', 0) > sim.t:
            continue
        px, py = xy(enemy.pos)
        vx, vy = px - start[0], py - start[1]
        along = vx * dx + vy * dy
        perpendicular = abs(vx * dy - vy * dx)
        extent = radius(enemy) + width
        if perpendicular > extent + 1e-10:
            continue
        # At tangency, taking the square root amplifies floating-point noise.
        reach = 0. if perpendicular >= extent - 1e-10 else math.sqrt(extent**2 - perpendicular**2)
        if along + reach < 0 or along - reach > length:
            continue
        hits.append(_hit_order(max(0, along - reach), enemy))
    return [row[2] for row in sorted(hits)]


def ray_hits(sim, caster, origin, aim, *, angle=0., width=0., length=12., attacks=False):
    """Rotate a forward ray through aim by angle radians. Distances are in hexes."""
    x, y = xy(origin)
    ax, ay = xy(aim)
    heading = math.atan2(ay - y, ax - x) + angle
    dx, dy = math.cos(heading), math.sin(heading)
    hits = []
    for enemy in sim.enemies(caster):
        if enemy.status.get('untargetable', 0) > sim.t:
            continue
        if attacks and enemy.status.get('attack_untargetable', 0) > sim.t:
            continue
        px, py = xy(enemy.pos)
        vx, vy = px - x, py - y
        along = vx * dx + vy * dy
        if along <= 1e-8 or along > length + 1e-8:
            continue
        if abs(vx * dy - vy * dx) <= radius(enemy) + width + 1e-8:
            hits.append(_hit_order(along, enemy))
    return [row[2] for row in sorted(hits)]


def relocate(sim, unit, pos, reason):
    """Instant movement for spells, without spending a normal movement action."""
    if not unit.alive or pos == unit.pos or not (0 <= pos[0] < 8 and 0 <= pos[1] < 7):
        return False
    if any(v.alive and v.pos == pos for v in sim.units):
        return False
    previous = unit.pos
    unit.pos = pos
    sim.emit('move', unit, previous=list(previous), position=list(pos), reason=reason)
    return True


def move_adjacent(sim, unit, target, reason, *, acting_team):
    """Resolve free neighbors in the caster's frame, including forced pulls."""
    from env.lib.hex import distance, landing_key, neighbors
    if distance(unit.pos, target.pos) <= 1:
        return
    for pos in sorted(neighbors(target.pos), key=lambda p: landing_key(acting_team, unit.pos, p)):
        if relocate(sim, unit, pos, reason):
            return


def dash_to_target(sim, unit, target, reason):
    if unit.status.get('root', 0) <= sim.t:
        move_adjacent(sim, unit, target, reason, acting_team=unit.team)


def cone_hits(sim, caster, aim, reach, half_angle=60):
    """Forward sector on the staggered board. Angular width is estimated."""
    from env.lib.hex import distance
    x, y = xy(caster.pos)
    ax, ay = xy(aim)
    cutoff = math.cos(math.radians(half_angle)) * math.hypot(ax-x, ay-y)
    victims = []
    for enemy in sim.nearest(caster):
        px, py = xy(enemy.pos)
        dot = (ax-x)*(px-x) + (ay-y)*(py-y)
        if distance(caster.pos, enemy.pos) <= reach and dot + 1e-8 >= cutoff * math.hypot(px-x, py-y):
            victims.append(enemy)
    return victims
