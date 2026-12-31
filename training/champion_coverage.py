"""Compare the active champion configuration to a local Set 19.2 export."""
import argparse
import hashlib
import importlib
import json
import math
from pathlib import Path

from env.combat.engine import CHAMPIONS
from env.combat.timing import PROFILES
from env.combat.patch19_2 import PATCH

FIELDS = dict(health='hp', armor='armor', magic_resist='magicResist', attack_damage='damage',
              attack_speed='attackSpeed', attack_range='range', starting_mana='initialMana', max_mana='mana')
URL = 'https://static.communitydragon.org/tft/19.2/cdragon/tft/en_us.json'


def same(a, b):
    return a == b or (isinstance(a, (float, int)) and isinstance(b, (float, int))
                      and math.isclose(a, b, abs_tol=1e-5))


def role(name):
    return (name.split('Role_')[-1].split('_')[0].replace('Magic', 'AP').replace('Attack', 'AD')
            .replace('Hybrid', 'H').replace('Marksman', 'Carry').replace('Assassin', 'Reaper'))


def normalized(key):
    return key.lower().replace('_', '').replace(' ', '')


def audit(path):
    raw = path.read_bytes()
    data = next(s for s in json.loads(raw)['setData'] if s['mutator'] == 'TFTSet19')
    source = {u['apiName']: u for u in data['champions']}
    traits = json.loads(Path('data/rules/traits.data.json').read_text())
    rows, details = [], []
    for cid, row in sorted(CHAMPIONS.items()):
        ref = source[cid]
        mod = importlib.import_module('env.combat.champions.' + row['module'])
        stats = dict(row['base_stats'])
        stats.update(getattr(mod, 'BASE_STATS_OVERRIDES', {}))
        checks = {k: (stats[k], ref['stats'][v]) for k, v in FIELDS.items()}
        checks.update(cost=(row['cost'], ref['price']), role=(role(row['role_source']), ref['role']),
                      traits=(sorted(traits[t]['name'] for t in row['traits']), sorted(ref['traits'])))
        gaps = [f'{k} {a} vs {b}' for k, (a, b) in checks.items() if not same(a, b)]
        names = {normalized(v['name']): v['value'][1:4] for v in ref['ability']['variables']}
        variables = getattr(mod, 'SOURCE_VARIABLES', {})
        if cid == 'DA_19_Ahri':
            primary, secondary = mod.PLAN['cast']
            variables = {
                'APDamage': [None, *primary['values']],
                'APDamage_Secondary': [None, *secondary['values']],
                'FoxFiresPerCast': [None, *mod.FOX_FIRES_PER_CAST],
                'HexRangeAroundTarget': [None] + [secondary['radius']] * 3,
                'BaseFoxFires': [None] + [primary['hits_default']] * 3,
                'MaxFoxFires': [None] + [mod.MAX_FOX_FIRES] * 3,
            }
        matched, used = [], set()
        for key, values in variables.items():
            field = normalized(key)
            if field not in names and field.endswith('base'):
                field = field[:-4]
            if field == 'pumpeduppercenthealthgain':
                field += 'minusone'
            other = names.get(field)
            used.add(field)
            for scale in (1, 100):
                if other and len(other) == len(values[1:4]) == 3 and all(
                        y is not None and same(x, y * scale) for x, y in zip(values[1:4], other)):
                    matched.append(key + (' (×100)' if scale == 100 else ''))
                    break
            else:
                gaps.append(f'{key} {values[1:4]} vs {other}')
        extra = sorted(set(names) - used)
        cast = PROFILES[cid]['cast']
        timing = []
        for key, field in [('cast_seconds', 'castSeconds'), ('effect_seconds', 'hitSeconds'),
                           ('mana_lock_seconds', 'lockSeconds')]:
            actual, expected = mod.PLAN.get(key), cast.get(field)
            timing.append(str(actual) if actual is not None else '–')
            if expected is None or not same(actual, expected):
                gaps.append(f'{key} {actual} vs {expected}')
        rows.append(f"| {cid} | {ref['price']} {ref['role']} | {', '.join(ref['traits'])} | "
                    f"{sum(same(a,b) for a,b in checks.values())}/11 | {len(matched)}/{len(variables)} | "
                    f"{' / '.join(timing)} | {cast.get('attackLaunchFraction')} | {len(gaps)} |")
        details.append(f"### {cid}\n\n" + '\n'.join([
            '- Matched spell fields — ' + (', '.join(matched) or 'none'),
            '- Review — ' + (' · '.join(gaps) or 'no direct mismatches'),
            '- Other source fields — ' + (', '.join(extra) or 'none')]))
    return '\n'.join([
        f'# Champion checklist for {PATCH}', '',
        f'Compared {len(rows)} loaded modules with [CommunityDragon]({URL}) '
        f'(`{hashlib.sha256(raw).hexdigest()}`). Regenerate with `python -m training.champion_coverage`.',
        '', 'Configuration covers HP, armor, MR, AD, attack speed, range, starting and maximum mana, purchase price (four 7-gold units use cost tier 5), role and traits. '
        'Spells compare normalized source arrays (ignore case, spaces, underscores and fallback Base suffix, use MinusOne for Pumped Up health gain, flag percent conversions) at stars 1–3. A zero denominator means no comparison. '
        'Other fields may be hardcoded or unused. Review entries show local vs reference, including unit differences, '
        'missing data and intentional Riot overrides. Timing compares the local plan with the pinned timing profile. '
        'Launch is the reference fraction only. All behavior still needs independent fight validation.', '',
        '| Champion | Cost and role | Traits | Config | Spells | Cast / hit / lock (s) | Launch | Review |',
        '|---|---|---|---|---|---|---|---|', *rows, '', *[d + '\n' for d in details]])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path('data/sources/cdragon-19.2.data.json'))
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    output = Path('CHAMPIONS.md')
    report = audit(args.source)
    if args.check:
        if output.read_text() != report:
            raise SystemExit('Champion inventory is stale')
    else:
        output.write_text(report)
