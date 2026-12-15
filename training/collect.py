"""Collection interval and per-side augment tags for board observations."""
import argparse
import json
import math


def sample_times(duration, interval_seconds=5):
    for value in (duration, interval_seconds):
        if type(value) not in (int, float) or not math.isfinite(value):
            raise ValueError('Duration and interval must be finite numbers')
    if not 0 <= duration <= 45 or interval_seconds <= 0:
        raise ValueError('Use a duration in 0..45 and a positive interval')
    if duration > interval_seconds * 255:
        raise ValueError('Use an interval that produces at most 256 observations')
    count = math.floor(duration / interval_seconds) + 1
    times = [round(i * interval_seconds, 6) for i in range(count)]
    if abs(times[-1] - duration) > 1e-6:
        times.append(round(duration, 6))
    return times


def augment_reasons(case):
    tags = case.get('augments')
    if not isinstance(tags, dict) or set(tags) != {'0', '1'}:
        raise ValueError('New collections require augments for sides 0 and 1')
    reasons = []
    for team, selections in tags.items():
        if selections is None:
            reasons.append(f'Team {team} augment selections are unknown')
            continue
        if not isinstance(selections, list):
            raise ValueError('Each side has an augment list, or null when unknown')
        for tag in selections:
            if not isinstance(tag, dict) or 'combat' not in tag or (tag['combat'] is not None and type(tag['combat']) is not bool):
                raise ValueError('Each augment needs a combat true/false/null tag')
            if any(tag.get(key) is not None and (not isinstance(tag[key], str) or not tag[key]) for key in ('id', 'name')):
                raise ValueError('Augment IDs and names must be nonempty strings or null')
            identity = tag.get('id') or tag.get('name')
            if not identity or tag['combat'] is None:
                reasons.append(f'Team {team} has an unresolved augment')
            elif tag['combat']:
                # ponytail: retain tagged combat-augment footage; no augment engine is invented here.
                reasons.append(f'Team {team} combat augment is not simulated: {identity}')
    return reasons


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--interval-seconds', type=float, default=5)
    parser.add_argument('--duration', type=float, default=45)
    args = parser.parse_args()
    try:
        times = sample_times(args.duration, args.interval_seconds)
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps({'interval_seconds': args.interval_seconds, 'times': times}))


if __name__ == '__main__':
    main()
