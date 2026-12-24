"""One sample drawn its own way: customize(point_styles={group: {place in the group: style}})."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest
from matplotlib.colors import to_hex

import geochem
from geochem.customize import customize
from geochem.diagrams.major import harker, tas
from geochem.diagrams.ree import ree_pattern
from geochem.markers import marker_path


@pytest.fixture
def df():
    return pd.DataFrame({"SiO2": [50, 55, 60, 65], "Na2O": [2, 3, 4, 5], "K2O": [1, 2, 3, 4], "MgO": [8, 6, 4, 2],
                         "La": [10, 20, 30, 40], "Ce": [20, 40, 60, 80], "Sm": [3, 4, 5, 6], "Yb": [1, 2, 3, 4],
                         "Group": ["A", "A", "B", "B"]})


def own(ax):
    return [c for c in ax.collections if c.get_gid() == "point"]


def test_one_point_gets_its_own_look_at_its_place(df):
    fig = tas(df, group_col="Group")
    before = fig.axes[0].get_xlim(), fig.axes[0].get_ylim()
    customize(fig, marker_size=50, point_styles={"B": {1: {"color": "#ff0000", "marker": "s", "size": 120}}})
    point, = own(fig.axes[0])
    assert point.get_offsets().tolist() == [[65, 9]]
    assert to_hex(point.get_facecolor()[0]) == "#ff0000" and point.get_sizes().tolist() == [120]
    np.testing.assert_allclose(point.get_paths()[0].vertices, marker_path("s").vertices)
    group = next(c for c in fig.axes[0].collections if c.get_label() == "B")
    assert np.ma.getmaskarray(group.get_offsets())[:, 0].tolist() == [False, True]     # not drawn twice
    assert (fig.axes[0].get_xlim(), fig.axes[0].get_ylim()) == before


def test_what_is_not_given_comes_from_the_group(df):
    fig = tas(df, group_col="Group")
    customize(fig, marker_size=50, group_styles={"A": {"color": "#00ff00", "marker": "^"}},
              point_styles={"A": {0: {"size": 90}}})
    point, = own(fig.axes[0])
    assert to_hex(point.get_facecolor()[0]) == "#00ff00"
    np.testing.assert_allclose(point.get_paths()[0].vertices, marker_path("^").vertices)


def test_the_legend_does_not_change(df):
    def swatches(**own):
        legend = customize(tas(df, group_col="Group"), marker_size=50, **own).axes[0].get_legend()
        return [(text.get_text(), swatch.get_sizes().tolist(), swatch.get_facecolor().tolist())
                for text, swatch in zip(legend.get_texts(), legend.legend_handles) if len(text.get_text()) == 1]

    changed = swatches(point_styles={"A": {0: {"color": "#ff0000"}}, "B": {0: {"size": 200}}})
    assert len(changed) == 2 and changed == swatches()


def test_every_panel_and_figures_without_groups(df):
    fig = harker(df)
    customize(fig, point_styles={"": {2: {"color": "#ff0000"}}})
    used = [ax for ax in fig.axes if own(ax)]
    assert len(used) == 3 and all(own(ax)[0].get_offsets()[0, 0] == 60 for ax in used)


def test_its_name_stays_next_to_it(df):
    fig = tas(df, group_col="Group")
    customize(fig, point_names={"B": [None, "last"]}, point_styles={"B": {1: {"color": "#ff0000"}}})
    text, = [t for t in fig.axes[0].texts if t.get_text() == "last"]
    assert text.xy == (65, 9)


def test_the_curve_of_one_sample(df):
    fig = ree_pattern(df, group_col="Group")
    customize(fig, point_styles={"B": {0: {"color": "#ff0000"}}})
    curve, = [line for line in fig.axes[0].lines if line.get_gid() == "point"]
    assert to_hex(curve.get_color()) == "#ff0000"
    haze = next(line for line in fig.axes[0].lines if line.get_gid() == "group:B")
    n = len(curve.get_ydata())
    np.testing.assert_allclose(curve.get_ydata(), haze.get_ydata()[:n])
    plt.close("all")


def test_a_point_without_value_or_out_of_reach_is_ignored(df):
    df.loc[0, "K2O"] = np.nan
    fig = tas(df, group_col="Group")
    customize(fig, point_styles={"A": {0: {"color": "#ff0000"}, 7: {"size": 9}}, "Z": {0: {"size": 9}}})
    assert not own(fig.axes[0])


def test_the_quality_filter_says_which_rows_are_kept(df):
    df.loc[1, "SiO2"] = -5
    _, report = geochem.quality.clean(df, action="drop")
    assert report.kept == [0, 2, 3]
