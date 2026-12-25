"""
Geological ages for the stratigraphic log: names, order and colors of the units of the
International Chronostratigraphic Chart.

Source: International Commission on Stratigraphy, data of the online chart,
https://github.com/i-c-stratigraphy/chart (chart.ttl, commit 6c565a0, 1 December 2026), licence CC BY 4.0.
Cite: Cohen, Harper, Gibbard & Car (2025), Episodes 48:105-115, doi:10.18814/epiiugs/2025/025001.
Changes: 'Protéozoïque', 'Pennsylvanie', 'Séries 2' and 'Koungourien' are written 'Protérozoïque', 'Pennsylvanien',
'série 2' and 'Kungurien'; the unnamed Cambrian units carry the name of their system; the Mississippian, the
Pennsylvanian and the Pridoli stand among the series, the Precambrian among the eonothems.
"""
from __future__ import annotations
import re
from dataclasses import dataclass
from typing import NamedTuple

from .pictos import plain
from .profile import read_marks

RANKS = {"eon": ("Eonothem", "Éonothème"), "era": ("Erathem", "Érathème"), "period": ("System", "Système"),
         "epoch": ("Series", "Série"), "age": ("Stage", "Étage")}

USUAL_RANKS = ["period", "epoch", "age"]


class Unit(NamedTuple):
    name: str
    french: str
    rank: str
    parent: str
    color: str


# Youngest first, each unit before those it holds
_CHART = """
Phanerozoic|Phanérozoïque|eon||#9AD9DD
Cenozoic|Cénozoïque|era|Phanerozoic|#F2F91D
Quaternary|Quaternaire|period|Cenozoic|#F9F97F
Holocene|Holocène|epoch|Quaternary|#FEEBD2
Meghalayan|Meghalayen|age|Holocene|#FDEDEC
Northgrippian|Northgrippien|age|Holocene|#FDECE4
Greenlandian|Greenlandien|age|Holocene|#FEECDB
Pleistocene|Pléistocène|epoch|Quaternary|#FFEFAF
Upper Pleistocene|Pléistocène supérieur|age|Pleistocene|#FFF2D3
Chibanian|Chibanien|age|Pleistocene|#FFF2C7
Calabrian|Calabrien|age|Pleistocene|#FFF2BA
Gelasian|Gélasien|age|Pleistocene|#FFEDB3
Neogene|Néogène|period|Cenozoic|#FFE619
Pliocene|Pliocène|epoch|Neogene|#FFFF99
Piacenzian|Plaisancien|age|Pliocene|#FFFFBF
Zanclean|Zancléen|age|Pliocene|#FFFFB3
Miocene|Miocène|epoch|Neogene|#FFFF00
Messinian|Messinien|age|Miocene|#FFFF73
Tortonian|Tortonien|age|Miocene|#FFFF66
Serravallian|Serravallien|age|Miocene|#FFFF59
Langhian|Langhien|age|Miocene|#FFFF4D
Burdigalian|Burdigalien|age|Miocene|#FFFF41
Aquitanian|Aquitanien|age|Miocene|#FFFF33
Paleogene|Paléogène|period|Cenozoic|#FD9A52
Oligocene|Oligocène|epoch|Paleogene|#FEC07A
Chattian|Chattien|age|Oligocene|#FEE6AA
Rupelian|Rupélien|age|Oligocene|#FED99A
Eocene|Éocène|epoch|Paleogene|#FDB46C
Priabonian|Priabonien|age|Eocene|#FDCDA1
Bartonian|Bartonien|age|Eocene|#FDC091
Lutetian|Lutétien|age|Eocene|#FDB482
Ypresian|Yprésien|age|Eocene|#FCA773
Paleocene|Paléocène|epoch|Paleogene|#FDA75F
Thanetian|Thanétien|age|Paleocene|#FDBF6F
Selandian|Sélandien|age|Paleocene|#FEBF65
Danian|Danien|age|Paleocene|#FDB462
Mesozoic|Mésozoïque|era|Phanerozoic|#67C5CA
Cretaceous|Crétacé|period|Mesozoic|#7FC64E
Upper Cretaceous|Crétacé supérieur|epoch|Cretaceous|#A6D84A
Maastrichtian|Maastrichtien|age|Upper Cretaceous|#F2FA8C
Campanian|Campanien|age|Upper Cretaceous|#E6F47F
Santonian|Santonien|age|Upper Cretaceous|#D9EF74
Coniacian|Coniacien|age|Upper Cretaceous|#CCE968
Turonian|Turonien|age|Upper Cretaceous|#BFE35D
Cenomanian|Cénomanien|age|Upper Cretaceous|#B3DE53
Lower Cretaceous|Crétacé inférieur|epoch|Cretaceous|#8CCD57
Albian|Albien|age|Lower Cretaceous|#CCEA97
Aptian|Aptien|age|Lower Cretaceous|#BFE48A
Barremian|Barrémien|age|Lower Cretaceous|#B3DF7F
Hauterivian|Hauterivien|age|Lower Cretaceous|#A6D975
Valanginian|Valanginien|age|Lower Cretaceous|#99D36A
Berriasian|Berriasien|age|Lower Cretaceous|#8CCD60
Jurassic|Jurassique|period|Mesozoic|#34B2C9
Upper Jurassic|Jurassique supérieur|epoch|Jurassic|#B3E3EE
Tithonian|Tithonien|age|Upper Jurassic|#D9F1F7
Kimmeridgian|Kimméridgien|age|Upper Jurassic|#CCECF4
Oxfordian|Oxfordien|age|Upper Jurassic|#BFE7F1
Middle Jurassic|Jurassique moyen|epoch|Jurassic|#80CFD8
Callovian|Callovien|age|Middle Jurassic|#BFE7E5
Bathonian|Bathonien|age|Middle Jurassic|#B3E2E3
Bajocian|Bajocien|age|Middle Jurassic|#A6DDE0
Aalenian|Aalénien|age|Middle Jurassic|#9AD9DD
Lower Jurassic|Jurassique inférieur|epoch|Jurassic|#42AED0
Toarcian|Toarcien|age|Lower Jurassic|#99CEE3
Pliensbachian|Pliensbachien|age|Lower Jurassic|#80C5DD
Sinemurian|Sinémurien|age|Lower Jurassic|#67BCD8
Hettangian|Hettangien|age|Lower Jurassic|#4EB3D3
Triassic|Trias|period|Mesozoic|#812B92
Upper Triassic|Trias supérieur|epoch|Triassic|#BD8CC3
Rhaetian|Rhétien|age|Upper Triassic|#E3B9DB
Norian|Norien|age|Upper Triassic|#D6AAD3
Carnian|Carnien|age|Upper Triassic|#C99BCB
Middle Triassic|Trias moyen|epoch|Triassic|#B168B1
Ladinian|Ladinien|age|Middle Triassic|#C983BF
Anisian|Anisien|age|Middle Triassic|#BC75B7
Lower Triassic|Trias inférieur|epoch|Triassic|#983999
Olenekian|Olénékien|age|Lower Triassic|#B051A5
Induan|Indusien|age|Lower Triassic|#A4469F
Paleozoic|Paléozoïque|era|Phanerozoic|#99C08D
Permian|Permien|period|Paleozoic|#F04028
Lopingian|Lopingien|epoch|Permian|#FBA794
Changhsingian|Changhsingien|age|Lopingian|#FCC0B2
Wuchiapingian|Wuchiapingien|age|Lopingian|#FCB4A2
Guadalupian|Guadalupien|epoch|Permian|#FB745C
Capitanian|Capitanien|age|Guadalupian|#FB9A85
Wordian|Wordien|age|Guadalupian|#FB8D76
Roadian|Roadien|age|Guadalupian|#FB8069
Cisuralian|Cisuralien|epoch|Permian|#EF5845
Kungurian|Kungurien|age|Cisuralian|#E38776
Artinskian|Artinskien|age|Cisuralian|#E37B68
Sakmarian|Sakmarien|age|Cisuralian|#E36F5C
Asselian|Assélien|age|Cisuralian|#E36350
Carboniferous|Carbonifère|period|Paleozoic|#67A599
Pennsylvanian|Pennsylvanien|epoch|Carboniferous|#7EBCC6
Upper Pennsylvanian|Pennsylvanien supérieur|epoch|Pennsylvanian|#BFD0BA
Gzhelian|Gzhélien|age|Upper Pennsylvanian|#CCD4C7
Kasimovian|Kasimovien|age|Upper Pennsylvanian|#BFD0C5
Middle Pennsylvanian|Pennsylvanien moyen|epoch|Pennsylvanian|#A6C7B7
Moscovian|Moscovien|age|Middle Pennsylvanian|#B3CBB9
Lower Pennsylvanian|Pennsylvanien inférieur|epoch|Pennsylvanian|#8CBEB4
Bashkirian|Bashkirien|age|Lower Pennsylvanian|#99C2B5
Mississippian|Mississippien|epoch|Carboniferous|#678F66
Upper Mississippian|Mississippien supérieur|epoch|Mississippian|#B3BE6C
Serpukhovian|Serpukhovien|age|Upper Mississippian|#BFC26B
Middle Mississippian|Mississippien moyen|epoch|Mississippian|#99B46C
Visean|Viséen|age|Middle Mississippian|#A6B96C
Lower Mississippian|Mississippien inférieur|epoch|Mississippian|#80AB6C
Tournaisian|Tournaisien|age|Lower Mississippian|#8CB06C
Devonian|Dévonien|period|Paleozoic|#CB8C37
Upper Devonian|Dévonien supérieur|epoch|Devonian|#F1E19D
Famennian|Famennien|age|Upper Devonian|#F2EDB3
Frasnian|Frasnien|age|Upper Devonian|#F2EDAD
Middle Devonian|Dévonien moyen|epoch|Devonian|#F1C868
Givetian|Givétien|age|Middle Devonian|#F1E185
Eifelian|Eifélien|age|Middle Devonian|#F1D576
Lower Devonian|Dévonien inférieur|epoch|Devonian|#E5AC4D
Emsian|Emsien|age|Lower Devonian|#E5D075
Pragian|Pragien|age|Lower Devonian|#E5C468
Lochkovian|Lochkovien|age|Lower Devonian|#E5B75A
Silurian|Silurien|period|Paleozoic|#B3E1B6
Pridoli|Pridoli|epoch|Silurian|#E6F5E1
Ludlow|Ludlow|epoch|Silurian|#BFE6CF
Ludfordian|Ludfordien|age|Ludlow|#D9F0DF
Gorstian|Gorstien|age|Ludlow|#CCECDD
Wenlock|Wenlock|epoch|Silurian|#B3E1C2
Homerian|Homérien|age|Wenlock|#CCEBD1
Sheinwoodian|Sheinwoodien|age|Wenlock|#BFE6C3
Llandovery|Llandovery|epoch|Silurian|#99D7B3
Telychian|Télychien|age|Llandovery|#BFE6CF
Aeronian|Aéronien|age|Llandovery|#B3E1C2
Rhuddanian|Rhuddanien|age|Llandovery|#A6DCB5
Ordovician|Ordovicien|period|Paleozoic|#009270
Upper Ordovician|Ordovicien supérieur|epoch|Ordovician|#7FCA93
Hirnantian|Hirnantien|age|Upper Ordovician|#A6DBAB
Katian|Katien|age|Upper Ordovician|#99D69F
Sandbian|Sandbien|age|Upper Ordovician|#8CD094
Middle Ordovician|Ordovicien moyen|epoch|Ordovician|#4DB47E
Darriwilian|Darriwilien|age|Middle Ordovician|#74C69C
Dapingian|Dapingien|age|Middle Ordovician|#66C092
Lower Ordovician|Ordovicien inférieur|epoch|Ordovician|#1A9D6F
Floian|Floien|age|Lower Ordovician|#41B087
Tremadocian|Trémadocien|age|Lower Ordovician|#33A97E
Cambrian|Cambrien|period|Paleozoic|#7FA056
Furongian|Furongien|epoch|Cambrian|#B3E095
Cambrian Stage 10|Cambrien étage 10|age|Furongian|#E6F5C9
Jiangshanian|Jiangshanien|age|Furongian|#D9F0BB
Paibian|Paibien|age|Furongian|#CCEBAE
Miaolingian|Miaolingien|epoch|Cambrian|#A6CF86
Guzhangian|Guzhangien|age|Miaolingian|#CCDFAA
Drumian|Drumien|age|Miaolingian|#BFD99D
Wuliuan|Wuliuen|age|Miaolingian|#B3D492
Cambrian Series 2|Cambrien série 2|epoch|Cambrian|#99C078
Cambrian Stage 4|Cambrien étage 4|age|Cambrian Series 2|#B3CA8E
Cambrian Stage 3|Cambrien étage 3|age|Cambrian Series 2|#A6C583
Terreneuvian|Terreneuvien|epoch|Cambrian|#8CB06C
Cambrian Stage 2|Cambrien étage 2|age|Terreneuvian|#A6BA80
Fortunian|Fortunien|age|Terreneuvian|#99B575
Precambrian|Précambrien|eon||#F74370
Proterozoic|Protérozoïque|eon|Precambrian|#F73563
Neoproterozoic|Néoprotérozoïque|era|Proterozoic|#FEB342
Ediacaran|Édiacarien|period|Neoproterozoic|#FED96A
Cryogenian|Cryogénien|period|Neoproterozoic|#FECC5C
Tonian|Tonien|period|Neoproterozoic|#FEBF4E
Mesoproterozoic|Mésoprotérozoïque|era|Proterozoic|#FDB462
Stenian|Sténien|period|Mesoproterozoic|#FED99A
Ectasian|Ectasien|period|Mesoproterozoic|#FDCC8A
Calymmian|Calymmien|period|Mesoproterozoic|#FDC07A
Paleoproterozoic|Paléoprotérozoïque|era|Proterozoic|#F74370
Statherian|Stathérien|period|Paleoproterozoic|#F875A7
Orosirian|Orosirien|period|Paleoproterozoic|#F76898
Rhyacian|Rhyacien|period|Paleoproterozoic|#F75B89
Siderian|Sidérien|period|Paleoproterozoic|#F74F7C
Archean|Archéen|eon|Precambrian|#F0047F
Neoarchean|Néoarchéen|era|Archean|#F99BC1
Mesoarchean|Mésoarchéen|era|Archean|#F768A9
Paleoarchean|Paléoarchéen|era|Archean|#F4449F
Eoarchean|Éoarchéen|era|Archean|#DA037F
Hadean|Hadéen|eon|Precambrian|#AE027E
"""
UNITS = {unit.name: unit for unit in (Unit(*line.split("|")) for line in _CHART.split("\n") if line)}

_PARTS = {"lower": "lower|early|inferieur", "middle": "middle|mid|moyen", "upper": "upper|late|superieur", "end": "basal|terminal"}
_IN_FRENCH = {"Lower": "inférieur", "Middle": "moyen", "Upper": "supérieur"}
_PART_RE = {part: re.compile(rf"\b(?:{words})\b") for part, words in _PARTS.items()}
_OTHER_NAMES = {"koungourien": "Kungurian", "maestrichtien": "Maastrichtian", "maestrichtian": "Maastrichtian", "piacenzien": "Piacenzian"}


def _plain_name(text: str) -> tuple[str, ...]:
    """How two spellings are compared: 'Late Cretaceous' as 'Upper Cretaceous', 'Palaeogene' as 'Paleogene'."""
    text = re.sub(r"[?,]", " ", plain(text)).replace("ae", "e")
    for part, words in _PART_RE.items():
        text = words.sub(part, text)
    return tuple(sorted(text.split()))


_NAMES = {_plain_name(spelling): unit for unit in UNITS.values() for spelling in (unit.name, unit.french)}
_NAMES |= {_plain_name(spelling): UNITS[name] for spelling, name in _OTHER_NAMES.items()}


def match_age(text: str) -> tuple[Unit | None, bool]:
    """The unit a text names, and whether it is the whole of it: 'Upper Cenomanian' is a part of the Cenomanian."""
    typed = _plain_name(text)
    if unit := _NAMES.get(typed):
        return unit, True
    return _NAMES.get(tuple(word for word in typed if word not in _PARTS)), False


def in_french(name: str) -> str | None:
    """'Cenomanian' → 'Cénomanien', 'Upper Cenomanian' → 'Cénomanien supérieur'."""
    part, _, rest = name.partition(" ")
    if name in UNITS:
        return UNITS[name].french
    return f"{UNITS[rest].french} {_IN_FRENCH[part]}" if part in _IN_FRENCH and rest in UNITS else None


@dataclass
class AgeBed:
    start: float
    end: float
    typed: str
    unit: Unit | None = None
    whole: bool = False
    color: str | None = None        # typed, wins over the one of the chart

    @property
    def name(self) -> str:
        """In English, or as it was typed when it says more: a doubt, a name of one's own."""
        if self.unit is None or "?" in self.typed:
            return self.typed
        if self.whole:
            return self.unit.name
        more = [word.capitalize() for word in _plain_name(self.typed) if word in _PARTS]
        return f"{more[0]} {self.unit.name}" if len(more) == 1 and more[0] in _IN_FRENCH else self.typed

    @property
    def rank(self) -> str:
        if self.unit is None:
            return "age"
        ranks = list(RANKS)                         # a part of a system stands among the series
        return self.unit.rank if self.whole else ranks[min(ranks.index(self.unit.rank) + 1, len(ranks) - 1)]


def read_ages(text: str) -> list[AgeBed]:
    """'10 - 18 : Cénomanien', in English or in French; a color can end the line."""
    ages = []
    for start, end, typed in read_marks(text):
        color = re.search(r"#[0-9A-Fa-f]{6}\b", typed)
        typed = " ".join((typed.replace(color[0], "") if color else typed).split())
        if end is not None and start != end and (typed or color):
            ages.append(AgeBed(min(start, end), max(start, end), typed, *match_age(typed), color[0] if color else None))
    return ages


def age_columns(ages: list[AgeBed], ranks: list[str] | None = None, tints: dict[str, str] = {}) -> list[tuple[str, list]]:
    """
    [(rank, [(start, end, name, color)])], the largest units first. Each unit brings the ones that hold it; what was
    typed has the last word where both say something. ranks: these alone; None: the usual ones and those typed.
    """
    typed, deduced = {}, {}
    if ranks is None:
        ranks = USUAL_RANKS + [age.rank for age in ages]
    for age in ages:
        color = age.color or tints.get(age.unit.name if age.unit else age.name) or (age.unit.color if age.unit else None)
        typed.setdefault(age.rank, []).append((age.start, age.end, age.name, color))
        above, seen = age.unit, {age.rank}
        if above and age.whole:
            above = UNITS.get(above.parent)
        while above:
            if above.rank in ranks and above.rank not in seen:
                deduced.setdefault(above.rank, []).append((age.start, age.end, above.name, tints.get(above.name, above.color)))
            seen.add(above.rank)
            above = UNITS.get(above.parent)
    columns = []
    for rank in filter(ranks.__contains__, RANKS):
        cells = list(typed.get(rank, []))
        for start, end, *rest in deduced.get(rank, []):
            cells += [(a, b, *rest) for a, b in _without(start, end, typed.get(rank, []))]
        if cells:
            columns.append((rank, _merged(cells)))
    return columns


def hidden_ages(ages: list[AgeBed], ranks: list[str] | None) -> list[str]:
    """What was typed and that none of the columns asked can show; nothing when no column of ages is asked."""
    if not any(rank in RANKS for rank in ranks or []):
        return []
    return list(dict.fromkeys(age.typed for age in ages if age.typed and not age_columns([age], ranks)))


def _without(start: float, end: float, cells: list[tuple]) -> list[tuple[float, float]]:
    """What is left of an interval once the cells are taken out."""
    left = [(start, end)]
    for a, b, *_ in cells:
        left = [piece for x, y in left for piece in ((x, min(y, a)), (max(x, b), y)) if piece[1] > piece[0]]
    return left


def _merged(cells: list[tuple]) -> list[tuple]:
    """The cells of the same name that touch, in one piece."""
    merged = []
    for start, end, name, color in sorted(cells, key=lambda c: c[:2]):
        last = merged[-1] if merged else None
        if last and last[2:] == [name, color] and start <= last[1] + 1e-9:
            last[1] = max(last[1], end)
        else:
            merged.append([start, end, name, color])
    return [tuple(cell) for cell in merged]


def chart() -> list[dict]:
    """For the page: the units by system, youngest first, then the Precambrian and the largest units."""
    families = {}
    for unit in UNITS.values():
        above = [unit]
        while above[-1].parent:
            above.append(UNITS[above[-1].parent])
        system = next((u for u in above if u.rank == "period"), None)
        family = "Précambrien" if above[-1].name == "Precambrian" else system.french if system else "Ères et éons"
        families.setdefault(family, []).append({"french": unit.french, "color": unit.color, "rank": RANKS[unit.rank][1]})
    families["Ères et éons"] = families.pop("Ères et éons")
    return [{"french": family, "units": units} for family, units in families.items()]
