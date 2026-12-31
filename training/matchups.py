"""Synthetic multi-stage boards for paired combat checks. Print Monte Carlo input."""
from itertools import combinations
import json

# Main tank first, primary carry first in the back row.
TEAMS = {
    "Beach Pop": ("Zac Taric Renekton Graves", "Ashe Syndra Zoe Lulu", "marksman"),
    "K/DA": ("Leona Lillia Gragas Evelynn", "Ahri DA_Kaisa19 Neeko Lulu", "caster"),
    "Rock": ("Swain Olaf Camille Locke", "Vayne Varus Draven Bard", "marksman"),
    "Classical": ("Thresh Nasus Katarina Galio", "Jhin DA_RenataGlasc19 Samira Lucian", "sniper"),
    "Pentakill": ("Yorick Olaf Viego Swain", "Kayle Karthus Gnar Bard", "magic"),
    "Heartsteel": ("DA_KSante19 Sett Yone Kayn", "Alune Ezreal Lux Neeko", "caster"),
    "Ionic Spark": ("Shyvana Annie Elise Briar", "Jinx Lux Yunara Lucian", "marksman"),
    "Illbeats": ("Braum Illaoi Ekko Galio", "Yuumi Draven Ezreal Bard", "caster"),
}
OPENERS = {
    "Beach Pop": ("Taric Renekton", "Ashe Zoe", "marksman"),
    "Hyperpop": ("Kobuko Elise", "Ziggs Lulu", "magic"),
    "K/DA": ("Lillia Gragas", "Neeko Lux", "caster"),
    "Heartsteel": ("Sett Kayn", "Ezreal Varus", "sniper"),
    "Pentakill": ("Olaf Annie", "Karthus Gnar", "caster"),
    "Classical": ("Nasus Katarina", "Samira DA_RenataGlasc19", "sniper"),
}
FINISHERS = {
    "True Damage": ("Ekko Kennen Yasuo Qiyana DA_Akali_TrueDamage19", "Senna Jinx Lux Yunara", "sniper"),
    "Gu Feng": ("Wukong DA_LeeSin19 Garen Vi Braum", "Xayah Janna Lux Lucian", "sniper"),
    "Heartsteel": ("DA_KSante19 Sett Yone Kayn DA_DrMundo19", "Aphelios Alune Ezreal Malzahar", "marksman"),
    "Beach Pop": ("Zac Taric Renekton Graves Galio", "Taliyah Ashe Syndra Lucian", "caster"),
    "Pentakill": ("Yorick Olaf Viego Mordekaiser Swain", "Kayle Karthus Gnar Zeri", "magic"),
    "K/DA": ("Leona Lillia Gragas Evelynn DA_AkaliKDA19", "Ahri DA_Kaisa19 Neeko DA_TwistedFate19", "caster"),
}
MIDGAME = {
    # First two frontline and three backline units form the level-five core.
    "Jazz": ("Galio Illaoi Braum", "Bard Lucian Ashe Draven", "magic"),
    "Hyperpop": ("Kobuko Annie Swain", "Tristana Ziggs Lulu Lucian", "marksman"),
    "True Damage": ("Ekko Kennen Qiyana", "Senna Lucian Lux Ezreal", "sniper"),
    "Classical": ("Nasus Katarina Jax", "Samira DA_RenataGlasc19 Draven Lucian", "sniper"),
    "Prodigy": ("Ekko Annie Elise", "Malzahar Lux Neeko Lulu", "caster"),
    "Beach Pop": ("Taric Renekton Jax", "Syndra Ashe Zoe Lulu", "caster"),
    "Slayer": ("Olaf Camille Briar", "Varus Ezreal Gnar Draven", "sniper"),
    "Heartsteel": ("DA_KSante19 Sett Kayn", "Ezreal Varus Lucian Bard", "sniper"),
}
POOLS = {4: OPENERS, 5: MIDGAME, 6: MIDGAME, 7: MIDGAME, 8: TEAMS, 9: FINISHERS}
STAGES = {4: 2, 5: 2, 6: 3, 7: 3, 8: 4, 9: 5}
BUILDS = {
    "marksman": ("GuinsoosRageblade", "LastWhisper", "InfinityEdge"),
    "sniper": ("SpearOfShojin", "LastWhisper", "InfinityEdge"),
    "caster": ("SpearOfShojin", "JeweledGauntlet", "ArchangelsStaff"),
    "magic": ("GuinsoosRageblade", "JeweledGauntlet", "ArchangelsStaff"),
}


def board(name, flip=False, size=8):
    front, back, build = POOLS[size][name]
    if size in (5, 6, 7):
        front = " ".join(front.split()[:2 if size == 5 else 3])
        back = " ".join(back.split()[:4 if size == 7 else 3])
    units = []
    for row, line, columns in [(0, front, (3, 1, 5, 2, 4)), (3, back, (0, 5, 2, 6))]:
        for i, champion in enumerate(line.split()):
            col = columns[i]
            gear = BUILDS[build] if row else ("GargoyleStoneplate", "WarmogsArmor")
            if size == 4:
                gear = gear[:1] if row else ()
            elif size < 8:
                gear = gear[:(size - 4 if row else size - 5)]
            star = 1 if (size <= 5 and i == 0) or (size in (6, 7, 9) and i >= 2) else 2
            units.append(dict(champion=champion, star=star, position=[row, 6-col if flip else col],
                              items=[] if i else ["DA_" + item for item in gear]))
    return units


def cases(size=8):
    for a, b in combinations(POOLS[size], 2):
        for flip in (False, True):
            boards = [board(a, size=size), board(b, flip, size)]
            for side in (0, 1):
                yield dict(name=f"{a} vs {b} flip={int(flip)} side={side}", stage=STAGES[size],
                           boards=boards[::-1] if side else boards, domain_randomization=True)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size", type=int, choices=POOLS, default=8)
    print(json.dumps(list(cases(parser.parse_args().size))))
