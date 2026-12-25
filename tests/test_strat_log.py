"""Stratigraphic log: subdivisions, lithology, curves, bands and marks."""
import numpy as np
import pandas as pd
import pytest
from matplotlib import pyplot as plt
from matplotlib.collections import PathCollection
from matplotlib.colors import to_hex

from geochem import customize
from geochem.diagrams import strat_log
from geochem.diagrams.strat import read_beds, read_curves, read_layers

LAYERS = "Epoch\n10 - 20 : Stage 1 #F4C27A\nUnits\n10 - 14,5 : U1\n14.5-20 : U2"
BEDS = "10 - 12 : sable, glauconie\n12 - 12.4 : lignite, bed 2\n12.4 - 15 : argile, racines, coquilles\n15 - 16 : lacune\n16 - 20 : calcaire, 80 %"


@pytest.fixture(autouse=True)
def close_figures():
    yield
    plt.close("all")


@pytest.fixture
def core():
    depth = np.arange(10, 20.5, 0.5)
    wave = np.sin(depth)
    return pd.DataFrame({"Depth": depth, "Hg": 0.03 + 0.02 * wave, "Zr": 100 + 50 * wave,
                         "TOC (%)": 1 + wave, "d13C bulk (‰ VPDB)": -26 + wave, "d13C n-C27 (‰ VPDB)": -30 + 2 * wave,
                         "D199Hg (‰)": 0.1 * wave, "Site": "A"})


def panels(fig):
    return [ax for ax in fig.axes if ax.get_label().startswith("curves")]


def words(fig):
    return {t.get_text() for t in fig.findobj(plt.Text) if t.get_text()}


def curves_of(ax):
    return [line for line in ax.lines if line.get_label() == "_curve"]


# ── Reading what is typed ──

def test_curves_are_read_one_column_per_line(core):
    columns, ignored = read_curves("d13C bulk + d13C n-C27\nhg : 50 ; 20 à 30 fond\nHg/TOC si TOC > 0,5 : 30\nTOC log\nNb", core)
    assert ignored == ["Nb"]
    assert [[s.title for s in c.series] for c in columns] == [["δ¹³C bulk", "δ¹³C n-C27"], ["Hg"], ["Hg/TOC"], ["TOC"]]
    assert columns[1].marks == [(50, None, ""), (20, 30, "fond")]
    assert [c.unit for c in columns] == ["‰ VPDB", "ppb", "ppb/%", "%"] and columns[3].log
    kept = columns[2].series[0].values.notna()
    assert (kept == (core["TOC (%)"] > 0.5)).all() and not kept.all()


def test_a_ratio_is_in_the_units_that_are_shown(core):
    columns, _ = read_curves("Hg/TOC", core)
    assert columns[0].series[0].values[0] == pytest.approx(1000 * core["Hg"][0] / core["TOC (%)"][0])


def test_a_name_that_holds_a_slash_is_not_a_ratio(core):
    df = core.assign(**{"87Sr/86Sr": np.linspace(0.70, 0.71, len(core))})
    columns, ignored = read_curves("87Sr/86Sr", df)
    assert not ignored and columns[0].series[0].values.equals(df["87Sr/86Sr"])


def test_capital_and_small_delta_are_two_things(core):
    columns, _ = read_curves("D199Hg\nd13C bulk", core)
    assert [c.series[0].title for c in columns] == ["Δ¹⁹⁹Hg", "δ¹³C bulk"]


def test_layers_are_under_their_heading():
    assert read_layers(LAYERS) == [("Epoch", [(10, 20, "Stage 1", "#F4C27A")]),
                                   ("Units", [(10, 14.5, "U1", None), (14.5, 20, "U2", None)])]


def test_beds_are_read_in_french_and_in_english():
    beds = read_beds(BEDS)
    assert [b.rock for b in beds] == ["Sand", "Lignite", "Clay", "Gap", "Limestone"]
    assert beds[2].symbols == ["Roots", "Shells"] and beds[4].width == 0.8
    assert beds[1].label == "bed 2"                      # a word it does not know is written beside
    assert [b.rock for b in read_beds("1-2: Sands\n2-3 : claystone\n3-4 : coquilles\n4-5 : machin")] == ["Sand", "Clay", None, None]


# ── Drawing ──

def test_the_whole_log(core):
    fig = strat_log(core, unit="m", layers=LAYERS, beds=BEDS, curves="d13C bulk + d13C n-C27\nHg : 50\nD199Hg : -0.05 à 0.05 No MIF",
                    marks="11 - 13 : F\n14 - 14.2\nHg | 18 : Peak\nd13C bulk | 13 - 11 : Drop")
    assert {"Epoch", "Stage 1", "U1", "U2", "Depth (m)", "bed 2", "Hg (ppb)", "Δ¹⁹⁹Hg (‰)", "F", "Peak", "Drop", "No MIF",
            "Sand", "Glauconite", "Lignite", "Roots", "δ¹³C (‰ VPDB)", "bulk", "n-C27"} <= words(fig)
    assert len(panels(fig)) == 3 and [len(curves_of(ax)) for ax in panels(fig)] == [4, 2, 2]     # cut by the gap
    low, high = panels(fig)[0].get_ylim()
    assert low > high


def test_height_goes_up(core):
    low, high = panels(strat_log(core.rename(columns={"Depth": "Height"})))[0].get_ylim()
    assert low < high


def test_a_curve_does_not_cross_a_gap(core):
    fig = strat_log(core, curves="Zr", beds="14.9 - 16.1 : gap")
    levels = [line.get_ydata() for line in curves_of(panels(fig)[0])]
    assert [(min(y), max(y)) for y in levels] == [(10, 14.5), (16.5, 20)]


def test_without_a_word_it_draws_what_it_finds(core):
    fig = strat_log(core)
    assert len(panels(fig)) == 5 and {"δ¹³C (‰ VPDB)", "Δ¹⁹⁹Hg (‰)", "TOC (%)", "Hg (ppb)", "Zr (ppm)"} <= words(fig)


def test_names_that_are_not_there_are_reported(core):
    fig = strat_log(core, curves="Hg\nPb/Nb")
    assert len(panels(fig)) == 1 and fig._ignored == ["Pb/Nb"]


def test_mark_of_a_curve_is_on_the_curve(core):
    fig = strat_log(core, curves="Zr", marks="Zr | 12 : II")
    mark = next(t for t in panels(fig)[0].texts if t.get_text() == "II")
    assert mark.xy == (pytest.approx(core["Zr"][4]), 12)


def test_groups_one_above_the_other_are_a_column(core):
    core["Unit"] = ["Mud"] * 10 + ["Silt"] * 11
    assert {"Mud", "Silt"} <= words(strat_log(core, group_col="Unit"))


def test_cores_that_overlap_are_one_color_each(core):
    both = pd.concat([core, core.assign(Site="B", Zr=core["Zr"] * 2)], ignore_index=True)
    fig = strat_log(both, group_col="Site", curves="Zr")
    assert len(curves_of(panels(fig)[0])) == 2 and [t.get_text() for t in fig.legends[0].get_texts()] == ["A", "B"]
    alone = strat_log(both, group_col="Site", only="B", curves="Zr")
    assert len(curves_of(panels(alone)[0])) == 1 and not alone.legends


def test_each_curve_keeps_its_color_when_styled(core):
    fig = strat_log(core, group_col="Site", curves="d13C bulk + d13C n-C27")
    wanted = [to_hex(line.get_color()) for line in curves_of(panels(fig)[0])]
    customize(fig, group_styles={"A": {"color": "#ff0000", "size": 80}}, marker_color="#ff0000")
    dots = [c for c in panels(fig)[0].collections if isinstance(c, PathCollection)]
    assert [to_hex(c.get_facecolor()[0]) for c in dots] == wanted and wanted[0] != wanted[1]
    assert dots[0].get_sizes()[0] == pytest.approx(32)


def test_points_can_be_left_out(core):
    assert not [c for c in panels(strat_log(core, points=False))[0].collections if isinstance(c, PathCollection)]


@pytest.mark.parametrize("text", ["", "abc", "10 : \n:::", "- - -", "10 - : sable", "20 - 10 : sable", "900 - 950 : sable", "10-10 : sable"])
def test_half_typed_text_never_stops_the_figure(core, text):
    fig = strat_log(core, layers=text, beds=text, marks=text + "\nZr | \n| 12 : x\nHg|12", curves=text)
    fig.canvas.draw()


@pytest.mark.parametrize("change", [lambda d: d.drop(columns="Depth"), lambda d: d.head(1), lambda d: d[["Depth", "Site"]]])
def test_what_it_needs_is_said(core, change):
    with pytest.raises(ValueError, match="required|need"):
        strat_log(change(core))


def test_intervals_pasted_from_a_spreadsheet():
    assert [(b.start, b.end, b.rock) for b in read_beds("10\t12,5\tsable\n12,5\t14\targile")] == [(10, 12.5, "Sand"), (12.5, 14, "Clay")]
    assert read_layers("Unit\n10\t12\tA") == [("Unit", [(10, 12, "A", None)])]


# ── Everything can be changed ──

def box_of(fig, ax):
    box = ax.get_position()
    return box.width * fig.get_figwidth(), box.height * fig.get_figheight()


def fills(fig):
    return {to_hex(p.get_facecolor()) for p in fig.findobj(plt.Rectangle)}


def text_of(fig, words_):
    return next(t for t in fig.findobj(plt.Text) if t.get_text() == words_)


def test_a_curve_carries_its_color_its_dashes_and_its_name(core):
    columns, ignored = read_curves('d13C bulk #AA0000 + d13C n-C27 #00aa00 tirets\nHg "Mercury (ng/g)" pointillés : 50 limit #0000FF', core)
    first, second = columns[0].series
    assert not ignored and (first.color, second.color, second.style) == ("#AA0000", "#00aa00", "--")
    assert (columns[1].series[0].name, columns[1].series[0].style) == ("Mercury (ng/g)", ":")
    fig = strat_log(core, curves='d13C bulk #AA0000 + d13C n-C27 #00aa00 tirets\nHg "Mercury: a + b" : 50 limit #0000FF')
    left, right = panels(fig)
    assert [to_hex(line.get_color()) for line in curves_of(left)] == ["#aa0000", "#00aa00"]
    assert [line.get_linestyle() for line in curves_of(left)] == ["-", "--"]
    assert "Mercury: a + b" in words(fig) and "limit" in words(fig)
    assert "#0000ff" in {to_hex(line.get_color()) for line in right.lines}


@pytest.mark.parametrize("typed, expected", [("[0 - 60]", (0, 60)), ("[0,60]", (0, 60)), ("[0,5 à 2]", (0.5, 2)), ("[60 - 0]", (60, 0))])
def test_the_ends_of_an_axis(core, typed, expected):
    assert panels(strat_log(core, curves=f"Hg {typed}"))[0].get_xlim() == expected


def test_a_log_axis_cannot_start_at_zero(core):
    low, high = panels(strat_log(core, curves="Zr [0 - 1000] log"))[0].get_xlim()
    assert low > 0 and high == 1000


def test_units_in_brackets_are_not_the_ends_of_an_axis():
    df = pd.DataFrame({"Depth": [1, 2, 3], "TOC [%]": [1, 2, 3]})
    assert read_curves("TOC [%]", df)[0][0].limits is None


def test_marks_and_beds_carry_their_color(core):
    fig = strat_log(core, beds="10 - 14 : argile #CCDDFF, coquilles\n14 - 20 : lignite #112233",
                    marks="11 - 12 : Zone #00FF00\n13 - 13.5 #FF00FF\n15 : Level #123456\nHg | 18 : Peak #654321", curves="Hg")
    assert {"#ccddff", "#112233", "#00ff00", "#ff00ff"} <= fills(fig)
    assert {"Zone", "Level", "Peak"} <= words(fig)
    assert to_hex(text_of(fig, "Level").get_color()) == "#123456" and to_hex(text_of(fig, "Peak").get_color()) == "#654321"


def test_the_key_can_be_renamed_and_recolored(core):
    beds = "10 - 14 : argile, coquilles\n14 - 20 : sable"
    fig = strat_log(core, beds=beds, key="coquilles : Unio shells #AA0000\nargile : Silty clay #DDEEFF\nsable :")
    assert {"Unio shells", "Silty clay"} <= words(fig)
    assert not {"Shells", "Clay", "Sand"} & words(fig)
    assert "#ddeeff" in fills(fig)
    assert "#aa0000" in {to_hex(c) for ax in fig.axes for drawn in ax.collections for c in drawn.get_edgecolor()}


def test_the_key_can_be_moved_or_hidden(core):
    kw = {"beds": "10 - 14 : argile\n14 - 20 : sable", "curves": "Hg"}
    under, beside, without = (strat_log(core, key_place=place, **kw) for place in ("bottom", "right", "none"))
    assert "Clay" in words(under) and "Clay" in words(beside) and "Clay" not in words(without)
    assert beside.get_figwidth() > under.get_figwidth() and beside.get_figheight() < under.get_figheight()
    assert without.get_figheight() < under.get_figheight()


def test_the_sizes(core):
    kw = {"curves": "Hg\nZr", "layers": LAYERS, "beds": BEDS}
    fig = strat_log(core, height=4, curve_width=1, layer_width=0.6, log_width=1.2, **kw)
    assert box_of(fig, panels(fig)[0]) == pytest.approx((1, 4))
    usual = strat_log(core, curve_width=1, **kw)
    assert fig.get_figwidth() - usual.get_figwidth() == pytest.approx(2 * (0.6 - 0.42) + (1.2 - 0.8))


def test_a_part_of_the_section(core):
    fig = strat_log(core, curves="Hg", layers=LAYERS, window="12 - 14", marks="18 - 19 : far\n13 : near\nHg | 18 : out\nHg | 19 - 18 : arrow")
    ax = panels(fig)[0]
    assert sorted(ax.get_ylim()) == [12, 14]
    seen = 1000 * core["Hg"][core["Depth"].between(12, 14)]
    assert ax.get_xlim()[1] < 1.2 * seen.max()
    assert "near" in words(fig) and not {"far", "out", "arrow", "U2"} & words(fig)


def test_a_part_without_samples_is_said_and_not_drawn(core):
    fig = strat_log(core, curves="Hg", window="50 - 60")
    assert min(panels(fig)[0].get_ylim()) < 11 and fig._ignored == ["50 - 60"]


def test_the_scale(core):
    fig = strat_log(core, curves="Hg", unit="m", step=2.5, scale="Profondeur (m)")
    axis = next(ax for ax in fig.axes if ax.get_label() == "scale").yaxis
    assert [t for t in axis.get_majorticklocs() if 10 <= t <= 20] == [10, 12.5, 15, 17.5, 20]
    assert "Profondeur (m)" in words(fig) and "Depth (m)" not in words(fig)
    fig = strat_log(core, curves="Hg", step=0.0001)                  # too many graduations: as usual
    assert len(next(ax for ax in fig.axes if ax.get_label() == "scale").yaxis.get_majorticklocs()) < 30


def test_the_colors_of_the_marks_and_the_thickness_of_the_curves(core):
    fig = strat_log(core, curves="Hg", marks="11 - 12 : Zone", band="#ABCDEF", accent="#13579B", line_width=3)
    assert "#abcdef" in fills(fig) and to_hex(text_of(fig, "Zone").get_color()) == "#13579b"
    assert curves_of(panels(fig)[0])[0].get_linewidth() == 3


def test_the_size_of_the_texts(core):
    fig = strat_log(core, curves="Hg", beds="10 - 20 : sable", layers="Epoch\n10 - 20 : One", marks="11 - 12 : Zone",
                    text=7, heading=13, key_size=6)
    assert [text_of(fig, t).get_fontsize() for t in ("One", "Hg (ppb)", "Sand")] == [7, 13, 6]
    assert text_of(fig, "Zone").get_fontsize() == pytest.approx(7.7)


def test_the_poster_look(core):
    fig = strat_log(core, curves="Hg\nZr", layers=LAYERS, header="#FBBA95")
    assert "#fbba95" in fills(fig)


def test_the_names_of_the_samples(core):
    fig = strat_log(core, curves="Hg", names=[f"S{i}" if i != 3 else None for i in range(len(core))], names_size=6)
    assert "S0" in words(fig) and "S3" not in words(fig)
    heights = sorted(t.get_position()[1] for t in fig.findobj(plt.Text) if t.get_text().startswith("S"))
    assert min(np.diff(heights)) * 72 > 6                            # none over another
    crowd = strat_log(pd.concat([core] * 8, ignore_index=True), curves="Hg", names=[f"S{i}" for i in range(8 * len(core))])
    heights = sorted(t.get_position()[1] for t in crowd.findobj(plt.Text) if t.get_text().startswith("S"))
    assert len(heights) == 8 * len(core) and heights[-1] - heights[0] <= 6.5


@pytest.mark.parametrize("kw", [{"curve_width": 0.9}, {"curve_width": 1.3, "window": "11 - 15"}, {"tick_size": 14}])
def test_no_graduation_over_another(core, kw):
    fig = customize(strat_log(core, curves="d13C bulk + d13C n-C27\nHg\nTOC log\nZr", **kw), xtick_fontsize=kw.get("tick_size", 9))
    fig.draw_without_rendering()
    renderer = fig.canvas.get_renderer()
    boxes = [t.label2.get_window_extent(renderer) for ax in panels(fig) for t in (*ax.xaxis.get_major_ticks(), *ax.xaxis.get_minor_ticks())
             if t.label2.get_visible() and t.label2.get_text() and t.get_visible()
             and min(ax.get_xlim()) <= t.get_loc() <= max(ax.get_xlim())]
    assert len(boxes) > 5
    assert not any(a.overlaps(b) for i, a in enumerate(boxes) for b in boxes[:i])
