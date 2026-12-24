"""Published compositions a sample can be normalized to."""
import matplotlib.pyplot as plt
import pandas as pd
import pytest

from geochem.catalog import DIAGRAMS
from geochem.diagrams import ree_normalized, spider_normalized
from geochem.diagrams.normalization import CHONDRITE_MCDONOUGH1995, REE_ORDER, SPIDER_ORDER_PM
from geochem.diagrams.standards import REE_STANDARDS, SPIDER_STANDARDS, STANDARDS

REE_OTHER, SPIDER_OTHER = "Spectre, autre normalisation", "Spider, autre normalisation"


def curve(fig):
    """{element: height} of the bold line"""
    ax = fig.axes[0]
    line = next(l for l in ax.lines if not str(l.get_gid()).startswith("group:"))
    found = dict(zip([t.get_text() for t in ax.get_xticklabels()], line.get_ydata()))
    plt.close(fig)
    return found


@pytest.mark.parametrize("key", STANDARDS)
def test_a_standard_says_where_it_comes_from(key):
    standard = STANDARDS[key]
    assert standard.reference.endswith(")") and standard.reference[-5:-1].isdigit()
    assert standard.reference[-5:-1] == key[-4:]
    assert standard.source and standard.family and standard.label and standard.name
    assert set(standard.values) <= set(SPIDER_ORDER_PM)
    assert all(v > 0 for v in standard.values.values())


def test_no_two_standards_read_the_same():
    shown = [(s.family, s.label, s.reference) for s in STANDARDS.values()]
    assert len(set(shown)) == len(shown) >= 40


@pytest.mark.parametrize("key", REE_STANDARDS)
def test_even_and_odd_rare_earths_alternate(key):
    """Oddo-Harkins: a value typed in the wrong column breaks the saw teeth."""
    v = STANDARDS[key].values
    for low, high in [("La", "Ce"), ("Pr", "Ce"), ("Pr", "Nd"), ("Eu", "Sm"), ("Eu", "Gd"),
                      ("Tb", "Gd"), ("Tb", "Dy"), ("Ho", "Dy"), ("Ho", "Er"), ("Tm", "Er"),
                      ("Tm", "Yb"), ("Lu", "Yb")]:
        if low in v and high in v:
            assert v[low] < v[high], (low, high)


@pytest.mark.parametrize("key", REE_STANDARDS)
def test_heavy_rare_earths_stay_smooth(key):
    """Over CI chondrite, no heavy rare earth stands out from its two neighbours."""
    v = STANDARDS[key].values
    ratio = [v[e] / CHONDRITE_MCDONOUGH1995[e] for e in REE_ORDER[6:] if e in v]
    for left, middle, right in zip(ratio, ratio[1:], ratio[2:]):
        assert middle == pytest.approx((left * right) ** 0.5, rel=0.2)


@pytest.mark.parametrize("key", [k for k, s in STANDARDS.items() if {"Zr", "Hf"} <= set(s.values)])
def test_zirconium_goes_with_hafnium(key):
    assert 25 < STANDARDS[key].values["Zr"] / STANDARDS[key].values["Hf"] < 48


def test_values_two_compilations_agree_on():
    assert STANDARDS["PAAS_McLennan1989"].values["La"] == 38.2
    assert STANDARDS["OIB_Sun1989"].values["Nb"] == 48
    assert STANDARDS["UCC_Rudnick2003"].values["Th"] == 10.5
    assert STANDARDS["CI_Palme2014"].values["Yb"] == 0.1687
    assert CHONDRITE_MCDONOUGH1995["Ce"] == 0.613       # 0.612 is Sun & McDonough (1989)
    assert STANDARDS["CI_Sun1989"].values["Ce"] == 0.612


def test_lists_hold_what_each_diagram_can_draw():
    assert "PAAS_McLennan1989" in REE_STANDARDS and "PAAS_McLennan1989" not in SPIDER_STANDARDS
    assert "MORB_Pearce1983" in SPIDER_STANDARDS and "MORB_Pearce1983" not in REE_STANDARDS
    assert set(REE_STANDARDS) | set(SPIDER_STANDARDS) == set(STANDARDS)


@pytest.mark.parametrize("key", REE_STANDARDS)
def test_a_standard_over_itself_is_flat_rare_earths(key):
    fig = ree_normalized(pd.DataFrame([STANDARDS[key].values] * 2), standard=key)
    assert STANDARDS[key].reference in fig.axes[0].get_ylabel()
    assert list(curve(fig).values()) == pytest.approx([1] * len(set(REE_ORDER) & set(STANDARDS[key].values)))


@pytest.mark.parametrize("key", SPIDER_STANDARDS)
def test_a_standard_over_itself_is_flat_spider(key):
    fig = spider_normalized(pd.DataFrame([STANDARDS[key].values] * 2), standard=key)
    assert STANDARDS[key].name in fig.axes[0].get_title()
    assert list(curve(fig).values()) == pytest.approx([1] * len(STANDARDS[key].values))


def test_both_diagrams_are_in_the_catalog():
    assert DIAGRAMS[REE_OTHER][0] is ree_normalized
    assert DIAGRAMS[SPIDER_OTHER][0] is spider_normalized


def test_unknown_standard_is_refused():
    with pytest.raises(ValueError, match="required"):
        ree_normalized(pd.DataFrame({"La": [1], "Ce": [2], "Nd": [3]}), standard="MORB_Pearce1983")
