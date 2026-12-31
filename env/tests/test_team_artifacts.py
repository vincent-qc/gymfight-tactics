"""Three full fights per artifact, with one pinned 19.2 stat per holder."""
import unittest

from env.combat import augments
from env.combat.engine import Combat
from training.loadouts import ART
from training.matchups import STAGES, board


# (team, holder) by board size. Each artifact uses one early board, one
# midgame board and a finisher, always with three different holders.
HOLDERS = {
    'tank': [('Jazz', 'Galio'), ('Jazz', 'Galio'), ('Beach Pop', 'Taric'),
             ('Beach Pop', 'Zac'), ('Pentakill', 'Yorick')],
    'fighter': [('Slayer', 'Olaf'), ('Slayer', 'Olaf'), ('Slayer', 'Camille'),
                ('Rock', 'Camille'), ('True Damage', 'Yasuo')],
    'caster': [('Prodigy', 'Malzahar'), ('Prodigy', 'Malzahar'), ('Beach Pop', 'Syndra'),
               ('Illbeats', 'Yuumi'), ('K/DA', 'Ahri')],
    'carry': [('Hyperpop', 'Tristana'), ('Hyperpop', 'Tristana'), ('Heartsteel', 'Ezreal'),
              ('Rock', 'Vayne'), ('Gu Feng', 'Xayah')],
}
# Each entry is (role, stat, expected grant). AS is a fraction of base speed.
GRANTS = {
    'AegisOfDawn': ('tank', 'armor', 50),
    'AegisOfDusk': ('tank', 'mr', 70),
    'BlightingJewel': ('caster', 'mana_regen', 2),
    'CappaJuice': ('carry', 'ap', 25),
    'Dawncore': ('caster', 'mana_regen', 1),
    'DeathsDefiance': ('fighter', 'vamp', .25),
    'EternalPact': ('caster', 'ap', 35),
    'Fishbones': ('carry', 'as', .25),
    'ForbiddenIdol': ('tank', 'max_hp', 500),
    'GamblersBlade': ('carry', 'as', .55),
    'GoldCollector': ('carry', 'crit', .2),
    'HellfireHatchet': ('fighter', 'vamp', .2),
    'HorizonFocus': ('tank', 'mana_regen', 2),
    'Hullcrusher': ('tank', 'armor', 60),
    'InfinityForce': ('fighter', 'ap', 30),
    'LichBane': ('caster', 'ap', 55),
    'LightshieldCrest': ('tank', 'mr', 55),
    'LudensTempest': ('caster', 'ap', 55),
    'Manazane': ('caster', 'mana_regen', 1),
    'Mittens': ('fighter', 'amp', .15),
    'MogulsMail': ('tank', 'max_hp', 300),
    'NavoriFlickerblade': ('carry', 'as', .2),
    'RapidFireCannon': ('carry', 'as', .55),
    'SeekersArmguard': ('caster', 'vamp', .25),
    'SilvermereDawn': ('fighter', 'vamp', .3),
    'SnipersFocus': ('carry', 'mana_regen', 3),
    'StatikkShiv': ('carry', 'ap', 25),
    'TheIndomitable': ('tank', 'max_hp', 500),
    'TitanicHydra': ('fighter', 'max_hp', 300),
    'VoidGauntlet': ('tank', 'durability', .1),
    'WitsEnd': ('fighter', 'mr', 20),
    'ZhonyasParadox': ('caster', 'armor', 25),
    'TalismanOfAscension': ('fighter', 'max_hp', 450),
}


class TeamArtifactTests(unittest.TestCase):
    def check_fight(self, cid, size, side, opponent, bonus):
        name = cid.rsplit('_', 1)[1]
        role, stat, expected = GRANTS[name]
        team, champion = HOLDERS[role][size - 5]
        allies = board(team, flip=bool(side), size=size)
        slot = next(i for i, unit in enumerate(allies) if unit['champion'] == champion)
        allies[slot]['items'][2:] = [cid]
        boards = [allies, board(opponent, flip=not side, size=size)]
        bonuses = [[bonus], ['Healing Orbs']]
        sim = Combat(boards[::-1] if side else boards, stage=STAGES[size], seed=1900 + size,
                     augments=bonuses[::-1] if side else bonuses)
        holder = list(augments.units(sim, side))[slot]
        self.assertIn(cid, holder.items)
        grants = [e['value'] for e in sim.events if e['rule_id'] == f'items.{cid}.base_stats'
                  and e['source'] == holder.uid and e.get('stat') == stat]
        self.assertEqual(len(grants), 1)
        self.assertAlmostEqual(grants[0], expected * holder.base_as if stat == 'as' else expected)
        if name in ('Fishbones', 'RapidFireCannon'):
            extra = 2 if name == 'Fishbones' else 1
            self.assertGreaterEqual(holder.stat('range'), holder.definition['base_stats']['attack_range'] + extra)
        result = sim.run()
        self.assertFalse(result['truncated'])
        self.assertGreater(holder.attacks + holder.casts, 0)
        self.assertGreater(holder.damage, 0)
        if name == 'LightshieldCrest':
            self.assertTrue(any(e['rule_id'] == f'items.{cid}.periodic' and e['kind'] == 'shield'
                                and e['t'] == 3 and e['amount'] > 0 for e in result['events']))
        if name == 'NavoriFlickerblade':
            stacks = [e for e in result['events'] if e['rule_id'] == f'items.{cid}.on_attack_primary'
                      and e.get('stat') == 'as' and e['source'] == holder.uid]
            self.assertEqual(len(stacks), holder.attacks)
        if name in ('WitsEnd', 'TitanicHydra', 'StatikkShiv'):
            self.assertTrue(any(e['rule_id'] == f'items.{cid}.on_attack_primary'
                                and e['kind'] == 'damage' and e['source'] == holder.uid
                                for e in result['events']))


def regression(cid, parity):
    def test(self):
        for size, side, opponent, bonus in (
            (5 + parity, 0, 'True Damage', 'Boxing Lessons'),
            (7 + parity, 1, 'Classical' if parity else 'Jazz', 'DA_StandUnited'),
            (9, 0, 'Heartsteel', 'DA_CyberneticImplants_Gold'),
        ):
            with self.subTest(size=size, side=side, opponent=opponent):
                self.check_fight(cid, size, side, opponent, bonus)
    return test


for index, artifact in enumerate(ART):
    setattr(TeamArtifactTests, 'test_' + artifact.rsplit('_', 1)[1], regression(artifact, index % 2))
