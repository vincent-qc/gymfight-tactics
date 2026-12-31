"""An artifact counts as gear from the first frame through subsequent equips."""
import unittest

from env.combat.augments import units
from env.combat.engine import Combat
from env.tests.test_team_artifacts import GRANTS, HOLDERS
from training.loadouts import ART
from training.matchups import board


SECOND_ITEM = {
    'tank': 'DA_BrambleVest', 'fighter': 'DA_Bloodthirster',
    'caster': 'DA_JeweledGauntlet', 'carry': 'DA_InfinityEdge',
}


class ArtifactAugments(unittest.TestCase):
    def fight(self, artifact, side):
        role, stat, grant = GRANTS[artifact.rsplit('_', 1)[1]]
        size = 6 + side
        team, name = HOLDERS[role][size - 5]
        allies = board(team, flip=bool(side), size=size)
        holder = next(i for i, unit in enumerate(allies) if unit['champion'] == name)
        allies[holder]['items'] = [artifact]
        ally = next(i for i, unit in enumerate(allies) if not unit['items'])
        teams = [board('Classical', size=size)]
        teams.insert(side, allies)
        physical = role in ('fighter', 'carry')
        cyber = 'DA_CyberneticImplants_Gold' if physical else 'DA_CyberneticUplink_Gold'
        picks = [['DA_StandUnited']]
        picks.insert(side, [cyber, 'DA_MakeshiftArmorII'])
        # The holder receives a second item while the teammate gets their first.
        events = [
            dict(t=.15, unit=f'{side}:{holder}', before=[artifact], after=[artifact, SECOND_ITEM[role]]),
            dict(t=.15, unit=f'{side}:{ally}', before=[], after=['DA_Component_GiantsBelt']),
        ]
        active = Combat(teams, stage=3, seed=218, augments=picks, item_events=events)
        picks[side] = []
        control = Combat(teams, stage=3, seed=218, augments=picks, item_events=events)
        owner = units(active, side)[holder]
        values = [e['value'] for e in active.events if e['source'] == owner.uid
                  and e['rule_id'] == f'items.{artifact}.base_stats' and e.get('stat') == stat]
        self.assertEqual(len(values), 1)
        self.assertAlmostEqual(values[0], grant * owner.base_as if stat == 'as' else grant)

        for tick in range(4):
            for slot in (holder, ally):
                a, b = (units(sim, side)[slot] for sim in (active, control))
                armed = slot == holder or tick == 3
                self.assertEqual(len(a.items), int(slot == holder) + int(tick == 3))
                for stat in ('armor', 'mr'):
                    self.assertAlmostEqual(a.stats[stat] - b.stats[stat], 0 if armed else 55)
                self.assertAlmostEqual(a.stats['max_hp'] - b.stats['max_hp'], 100 if armed else 0)
                self.assertAlmostEqual(a.stats['ad'] - b.stats['ad'], .15 * a.base_ad if armed and physical else 0)
                self.assertAlmostEqual(a.stats['mana_regen'] - b.stats['mana_regen'], 2 if armed and not physical else 0)
            if tick < 3:
                active.step()
                control.step()
        self.assertFalse(active.run()['truncated'])
        self.assertGreater(owner.attacks + owner.casts, 0)


for i, artifact in enumerate(ART):
    setattr(ArtifactAugments, 'test_' + artifact,
            lambda self, cid=artifact, side=i % 2: self.fight(cid, side))
