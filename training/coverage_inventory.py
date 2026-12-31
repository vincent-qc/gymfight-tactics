"""Generate a reproducible mechanics review queue from active simulator registries."""
import inspect
import json
from pathlib import Path
import re

from env.combat import augments, heroes, items, traits
from env.game.augments import MODE_EXCLUDED, RECEIVED_ONLY, SUPPORTED
from env.game.loot import CONSUMABLE_NAMES, IONIC_BOOSTS, IONIC_ENCORES
from env.game.state import ARTIFACTS

ROOT = Path(__file__).resolve().parents[1]
RULES = ROOT / 'data/rules'


def load(name):
    return json.loads((RULES / (name + '.data.json')).read_text())


def hooks(module):
    return sorted(name for name, fn in inspect.getmembers(module, inspect.isfunction)
                  if fn.__module__ == module.__name__ and not name.startswith('_'))


def generate():
    tests = '\n'.join(p.read_text() for p in (ROOT/'env/tests').glob('test*.py'))
    game = '\n'.join(p.read_text() for p in (ROOT/'env/game').glob('*.py'))
    test_ids = set(re.findall(r'[A-Za-z_][A-Za-z_0-9]+', tests))
    game_ids = set(re.findall(r'[A-Za-z_][A-Za-z_0-9]+', game))
    ia = load('item/audit')['items']
    ta = load('trait/audit')['traits']
    ga = load('game/coverage')
    combat = augments.COMBAT_IDS
    hero_ids = {k for k in combat if augments.CATALOG[k]['rule']['kind'] == 'hero'}
    artifact_ids = set(ARTIFACTS)
    all_ids = set(augments.CATALOG)
    lines = [
        '# Set 19.2 mechanics review queue',
        '',
        'Regenerate with `python -m training.coverage_inventory`. See [champion coverage](CHAMPIONS.md) for base kits.',
        '',
        f'The active simulator lists {len(items.CATALOG)} items including {len(artifact_ids)} artifacts, '
        f'{len(traits.CATALOG)} traits and {len(all_ids)} augments. '
        f'{len(combat)} augments have combat rules including {len(hero_ids)} hero variants. '
        f'{len(SUPPORTED)} augments are eligible for the solo offer pool before contextual filters.',
        '',
        '## Evidence and limits',
        '',
        'Each unchecked row needs independent validation against a same-patch client fight or game trace. '
        'A hook or rule identifies executable code. A game ID reference can be a condition or exclusion. '
        'A generic route may only parse grants. The test column counts literal ID presence in test source, '
        'so parameterized tests can be missed and a mention alone proves no behavior.',
        '',
        'For executable coverage, run the loadout and team tests in `env/tests`. They check board participation, '
        'equipment and trait activation. Every champion, nonhero combat augment and equippable item has at least '
        'three configurations, including quest markers in `test_quest_items.py`. '
        'Each hero augment has five team scenarios plus two fights that transfer an artifact between copies '
        'in `test_hero_history.py`. Active Solo Leveling uses a one-champion board. '
        'The 49 fieldable traits are checked in three matchup settings. Mystical Instrument is a shop collectible '
        'covered by `test_composer.py`. These counts describe scenarios, not verified effect accuracy. '
        '`test_offer_coverage.py` checks each of 247 eligible noncombat offers on a starter board, '
        'a team saving gold and a team with a full bench. It exercises selection, replacement, '
        'resource conservation and exclusions. '
        'For payout boundaries see `test_champion_grants.py`, `test_item_grants.py`, '
        '`test_delayed_rewards.py` and `test_augment_payouts.py`.',
        '',
        '`test_hero_edges.py` adds five focused regressions per hero. For every other combat augment, '
        '`test_augment_deltas.py` or `test_augment_triggers.py` checks a stat change or effect, and '
        '`test_shared_augments.py` checks opposing teams using the same pick. '
        '`test_economy_edges.py` checks offer rerolls and loss-to-win progression with scripted outcomes.',
        '',
        'The artifact tests cover component bonuses, individual effects, selected artifact interactions, '
        'completed and radiant builds, and mid-fight equips with augments. `test_artifact_pairs.py` '
        'also checks starting stats and four seconds of combat for all distinct pairs in both slot orders. '
        'The 33 focused pairs have separate interaction checks. Same-hit ordering follows equipment slots '
        'in these tests. Item health gains cannot revive a holder at zero HP. Both assumptions need '
        'independent validation.',
        '',
        '`test_lineup_settlement.py` plays 14 constructed matchups in both team orders and against '
        'a ghost, checking trait counts, damage, deaths, survivors and round settlement. The 28 boards '
        'include all champions and fieldable traits. Endgames assume the special units are unlocked. '
        '`test_trait_combinations.py` checks specific interactions. `test_masterwork_fights.py` '
        'checks each completed item across two fights with a radiant upgrade in between. '
        '`test_artifact_dynamics.py` treats zero-HP units awaiting death resolution as ineligible '
        'for a share of Void Gauntlet damage. The exact client ordering is unverified.',
        '',
        '### Transition regressions',
        '',
        '| Suite | Cases | What can change during the test |',
        '|---|---:|---|',
        '| `test_champion_interrupts.py` | 188 | Each champion has an attack or passive timing check '
        'and a spell release or passive check. Casts are compared with a caster killed before release. |',
        '| `test_equipment_transitions.py` | 108 | Mid-fight equipment, component replacement and '
        'replay timing for 34 recipes. Quicksilver and Thief’s Gloves have separate timing restrictions. |',
        '| `test_emblem_transitions.py` | 96 | Bench swaps, duplicates, merges and sales '
        'for 23 emblem IDs and one dual-emblem build. |',
        '| `test_economy_pairs.py` | 91 | Thirteen early picks paired with seven later picks, '
        'using scripted results to check income, XP and rerolls through carousel. |',
        '| `test_artifact_ownership.py` | 66 | Each artifact goes through a duplicate merge '
        'and a salvage sale followed by crafting on a new holder. |',
        '| `test_roster_copies.py` | 188 | Every champion gets a full-bench upgrade test and a '
        'duplication and sale test with all other copies held by opponents. |',
        '| `test_overtime_loadouts.py` | 180 | Six interactions with ordinary and radiant builds '
        'at each overtime second, including delayed damage, healing and shield decay. |',
        '| `test_hero_matchups.py` | 168 | All 42 ordered pairs of different hero augments at levels '
        '5–8, with an artifact on the attacking hero. |',
        '| `test_path_cases.py` | 160 | Mirrored pursuit and target changes, with shortest paths '
        'checked by a separate flood fill. |',
        '| `test_augment_transfer.py` | 116 | Nonhero combat picks after deployment and equipment '
        'changes, alongside a second augment. Double Up teammate context is supplied by the test. |',
        '| `test_cast_reactions.py` | 94 | Each champion between Eternal Pact and Ionic Spark. '
        'Covers actual mana spent, passive attacks, free casts and interruption by lethal damage. |',
        '| `test_replay_accounting.py` | 94 | Reconstruct team fights from serialized inputs for each '
        'champion as an artifact holder. Check events across sampling rates and reconcile attacks, '
        'casts and damage with every snapshot. |',
        '| `test_combined_augments.py` | 232 | Three combat picks interact across shared timers, '
        'per-unit history, formation bonuses, equipment and overheal caps. |',
        '| `test_artifact_procs.py` | 198 | Nine damaging artifacts each encounter 22 defenses, '
        'trigger restrictions and takedown scenarios. |',
        '| `test_trait_thresholds.py` | 180 | Check stat changes at and below 34 breakpoints '
        'across ten traits, including duplicates and one or two emblems. |',
        '| `test_inventory_rerolls.py` | 153 | Each equippable ID goes through Pandora’s Items, '
        'benching, removal and reforging. Check legal actions, observation values and draw pools. |',
        '| `test_hero_reflections.py` | 126 | All seven heroes at three star levels in six '
        'formations. Compare landing cells and damage recipients after rotating both teams. |',
        '| `test_support_overlap.py` | 111 | Twelve formations with ordered pairs of three support '
        'auras plus three triple-aura cases. Compare both teams with unequipped controls. |',
        '',
        'For the 22 consumable IDs, see `test_duplicators.py`, `test_item_chests.py`, '
        '`test_ionic_consumables.py` and `test_removers.py`. The two Tiny Duplicator IDs share a charge. '
        'The six Stats on Stats actions are separate and covered in `test_boosters.py`. '
        'Consumable tests exercise planning actions, including rejected targets, overflow and stacking.',
        '',
        'Historical flags come from `data/rules/item/audit.data.json`, `trait/audit.data.json` and '
        '`augments.data.json`. They are review prompts from 19.1 and may already be resolved by 19.2 changes. '
        'The active registries include patch overlays. This inventory cannot detect entities absent from every local catalog.',
        '',
        '## Independent catalog comparison',
        '',
        'One-time comparison with [CommunityDragon 19.2](https://static.communitydragon.org/tft/19.2/cdragon/tft/en_us.json), '
        'using distinct IDs in the TFTSet19 record. All 172 item IDs, 50 trait IDs and seven hero augment IDs '
        'were present locally. Of 348 distinct augment IDs, 337 matched directly. The other 11 have matching '
        'display names under these local IDs. Display names alone do not establish equal variant behavior.',
        '',
        '- `DA_VIPAccess` family → `DA_BlindBox` family (five variants)',
        '- `DA_DangerousDuet` family → `DA_StrangeDuet` family (three variants)',
        '- `DA_Steamroll` → `DA_KeepingTempo`',
        '- `DA_KnowledgeDownload` → `DA_KnowledgeDownloadI`',
        '- `DA_BundleOShrooms` → `DA_BundleOShroomsSilver`',
        '',
        '47 local augment IDs were absent under their exact ID in that record, including alternate names and '
        'non-solo entries. Recheck offer eligibility before treating the solo pool as a client distribution.',
        '',
        '## Priority checks',
        '',
        '- [ ] Replay targeting ties, path conflicts, move speed, projectile landing, crowd control, interrupted casts, '
        'shield expiry, execute versus revive ordering, summons and simultaneous deaths.',
        '- [ ] Compare duplicate-item state, aura overlap and generated-item pools. Check Fishbones target rerolls '
        'and Indomitable pulls during blocked movement. Both flags now have engine consumers.',
        '- [ ] Check all hero variants with duplicate holders, emblems, attack resets and mana locks. '
        'Compare strongest-unit ties and event order for Slay at exactly 100% crit and 12% target health.',
        '- [ ] Compare generic reward parsing with actual inventory deltas, including full benches and merges. '
        'Aim High estimates item pools by role. Pandora’s Bench uses combination weights. Cloning retains an estimated fallback.',
        '- [ ] Verify True Damage quest patterns, Ionic Spark signatures and reward delivery across rounds. '
        'The True Damage pattern is a single example. Verify Cheat Code payouts independently at stages 5 and 6+.',
        '',
        '## Match scope',
        '',
        'Excluded in the base research mode — ' + ', '.join(ga['intentionally_excluded']) + '.',
        '',
        'Historical game approximation areas from `data/rules/game/coverage.data.json`',
        '',
    ]
    lines.extend('- [ ] ' + row['area'] for row in ga['approximations'])

    def table(name, ids, describe):
        lines.extend(['', f'## {name} ({len(ids)})', '',
                      '| Review | ID | Name | Route | Test ID | Check or historical flag |',
                      '|---|---|---|---|---|---|'])
        for key in sorted(ids):
            label, route, check = describe(key)
            values = ['[ ]', f'`{key}`', label, route, 'yes' if key in test_ids else '—', check]
            lines.append('| ' + ' | '.join(str(v).replace('|', r'\|').replace('\n',' ') for v in values) + ' |')

    def item(key):
        row = items.CATALOG[key]
        if items.is_consumable(key):
            if key in IONIC_BOOSTS or key in IONIC_ENCORES:
                effect = 'copy' if key in IONIC_ENCORES else IONIC_BOOSTS[key][0]
                return row['name'], 'Ionic Spark / ' + effect, 'Check reward weights, persistence and emblem targeting.'
            if key == 'DA_ScissorSalvager':
                return row['name'], 'return_gear / salvage', 'Check special items without recipes.'
            kind = CONSUMABLE_NAMES[row['name']]
            check = 'Verify targeting and grant timing.'
            if kind == 'reforger':
                check = 'The action rerolls one loose item. Reforging an entire equipped set is not modeled.'
            elif kind.endswith('lucky_chest'):
                check = 'Armory uses three role-based recommendations. Check per-champion offers.'
            return row['name'], 'use_consumable / ' + kind, check
        family = items.REGISTRY.get(key)
        calls = hooks(items.MODULES[key]) if key in items.MODULES else []
        route = f'{family} / ' + (', '.join(calls) or 'no local hook') if family else 'missing family'
        if key in traits.EMBLEMS:
            route += ' / ' + ', '.join(traits.EMBLEMS[key])
        flag = ' '.join(ia.get(key, {}).get('unresolved', []))
        if key in {'DA_Artifact_Fishbones','DA_Artifact_TheIndomitable'}:
            flag = 'Check targeting cadence and range against footage.'
        elif key == 'DA_Artifact_EternalPact':
            flag = 'Binding uses final starting health. Verify equal-health ties and six-second shield duration.'
        elif key == 'DA_Artifact_Manazane':
            flag = 'Check whether mana gained during a cast lock is lost, deferred or applied.'
        elif key in {'DA_Artifact_CappaJuice', 'DA_Artifact_SeekersArmguard'}:
            flag = 'Credits living damage contributors. Verify assist window and non-damage assists.'
            if key == 'DA_Artifact_CappaJuice':
                flag += ' Hats persist on equipped copies. Verify removal, transfers and death rounding.'
        elif key == 'DA_Heavenscale19_HeavenlyPrayer':
            flag = 'Role pools approximate recommended items. Verify champion lists and roll timing.'
        elif key == 'DA_Heavenscale19_DangerousItem':
            flag = 'Check XP rounding and level 11 shop odds. The special finale is unmodeled.'
        elif key in items.TACTICIANS:
            flag = 'Verify payout eligibility for dead or benched holders and temporary copies.'
        elif key == items.BARD_HORN:
            flag = 'Check first acquisition, meep count and XP sale timing. The model sells after combat.'
        elif key in {'DA_Artifact_WitsEnd','DA_Artifact_LichBane','DA_Artifact_TitanicHydra','DA_Artifact_HellfireHatchet'}:
            flag = 'Compare stage boundaries and on-hit order against client.'
        return row['name'], route, flag or 'Check stats, stacking and acquisition.'

    def trait(key):
        row = traits.RESEARCH.get(key, traits.CATALOG[key])
        module = traits.MODULES.get(key)
        route = ', '.join(hooks(module)) if module else 'missing module'
        if row.get('unique'):
            route += ' / review champion delegation'
        flag = ' '.join(ta.get(key, {}).get('unresolved', []))
        if key == 'DA_Heavenscale19':
            flag = 'Check timing of the one-time scroll choice and the level 11 finale.'
        elif key in {'DA_MysticInstrument19', 'DA_Malzahar19_UniqueTrait'}:
            flag = 'Shop collection, team AP and Baron unlock. Check offer odds, price, eligibility and damage credit.'
        elif key in {traits.INDIE, traits.RISING_STAR, traits.SUPERSTAR}:
            flag = 'Check follower draw weights, note targeting, timing and retained upgrades.'
        return row['name'], route, flag or 'Check tiers and event timing.'

    def augment(key):
        row = augments.CATALOG[key]
        rule = row.get('rule') or {}
        route = (rule.get('kind') or ('game ID reference' if key in game_ids else 'generic / inspect'))
        if key not in SUPPORTED:
            route = ('Double Up' if key in MODE_EXCLUDED else 'received only' if key in RECEIVED_ONLY
                     else 'disabled 19.2' if key == 'DA_KDA19_StarPower' else 'unsupported')
        checks = list(row.get('verification', {}).get('unresolved', []))
        if key in {'DA_DemonVision19_Deathbringer', 'DA_DemonVision19_RockAllNite'}:
            checks.append('Infernal Idol effects unavailable without the summon')
        if key in hero_ids:
            mode = rule['params']['mode']
            route += ' / ' + mode
            checks = list(heroes.PROFILES[mode]['assumptions'])
        if rule.get('requires'):
            checks.append('inputs — ' + ', '.join(rule['requires']))
        if key not in SUPPORTED:
            checks.append('Check eligibility or transfer only.')
        return row['name'], route, ', '.join(checks) or ('Check combat triggers.' if rule else 'Check grants and later triggers.')

    table('Artifacts', artifact_ids, item)
    table('Other items, consumables and emblems', set(items.CATALOG)-artifact_ids, item)
    table('Traits', set(traits.CATALOG) | set(traits.RESEARCH), trait)
    table('Hero augments', hero_ids, augment)
    table('Other solo combat augments', (combat & SUPPORTED)-hero_ids, augment)
    table('Solo economy and board augments', SUPPORTED-combat, augment)
    table('Outside the solo offer pool', all_ids-SUPPORTED, augment)
    return '\n'.join(lines)+'\n'


if __name__ == '__main__':
    (ROOT/'MECHANICS.md').write_text(generate())
