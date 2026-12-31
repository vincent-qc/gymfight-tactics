"""Synthetic stage-four boards for paired combat checks. Print Monte Carlo input."""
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
BUILDS = {
    "marksman": ("GuinsoosRageblade", "LastWhisper", "InfinityEdge"),
    "sniper": ("SpearOfShojin", "LastWhisper", "InfinityEdge"),
    "caster": ("SpearOfShojin", "JeweledGauntlet", "ArchangelsStaff"),
    "magic": ("GuinsoosRageblade", "JeweledGauntlet", "ArchangelsStaff"),
}


def board(name, flip=False):
    front, back, build = TEAMS[name]
    units = []
    for row, line, columns in [(0, front, (3, 1, 5, 2)), (3, back, (0, 5, 2, 6))]:
        for i, (champion, col) in enumerate(zip(line.split(), columns, strict=True)):
            gear = BUILDS[build] if row else ("GargoyleStoneplate", "WarmogsArmor")
            units.append(dict(champion=champion, star=2, position=[row, 6-col if flip else col],
                              items=[] if i else ["DA_" + item for item in gear]))
    return units


def cases():
    for a, b in combinations(TEAMS, 2):
        for flip in (False, True):
            boards = [board(a), board(b, flip)]
            for side in (0, 1):
                yield dict(name=f"{a} vs {b} flip={int(flip)} side={side}", stage=4,
                           boards=boards[::-1] if side else boards, domain_randomization=True)


if __name__ == "__main__":
    print(json.dumps(list(cases())))
