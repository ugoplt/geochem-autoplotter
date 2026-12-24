"""Les diagrammes disent la même chose que les publications qu'ils citent."""
import numpy as np
import pandas as pd
import pytest
from matplotlib.path import Path as Polygon

import geochem
from geochem.diagrams import (
    afm, boxplot, correlation_heatmap, dendrogram, fertility_crossplot, harker, histogram, k2o_sio2, la_yb,
    nb_y_zr_y, pb_pb, pca_biplot, ree_pattern, scatter_matrix, shand, spider_pm,
    sr_nd, sr_y, tas,
    th_yb_nb_yb, violin, zr_ti,
)
from geochem.diagrams import major, normalization, trace


@pytest.fixture(scope="module")
def sample():
    return geochem.load("examples/sample_data.csv").canonical_df()


def points(ax):
    """Coordonnées de tous les points de données (zorder 5) d'un graphique."""
    return np.vstack([np.asarray(c.get_offsets()) for c in ax.collections
                      if c.get_zorder() == 5])


def text_position(ax, text):
    return next(t.get_position() for t in ax.texts if text in t.get_text())


# ── Valeurs de normalisation ──────────────────────────────────────────────────

def test_primitive_mantle_is_sun_and_mcdonough_1989():
    pm = normalization.PRIMITIVE_MANTLE_SUN1989
    # 0.0795 et 0.0203 sont les valeurs de McDonough & Sun (1995)
    assert pm["Th"] == 0.085
    assert pm["U"] == 0.021
    # rapports que l'article donne quasi chondritiques
    assert pm["Nb"] / pm["Ta"] == pytest.approx(17.4, abs=0.1)
    assert pm["Zr"] / pm["Hf"] == pytest.approx(36.2, abs=0.1)


# ── TAS ───────────────────────────────────────────────────────────────────────

def tas_fields_at(sio2, alkali):
    return [name for name, verts in major.TAS_FIELDS.items()
            if Polygon(verts).contains_point((sio2, alkali))]


@pytest.mark.parametrize("sio2, alkali, field", [
    (43, 1.5, "Picrobasalt"), (49, 3, "Basalt"), (47, 4.5, "Basalt"),
    (54.5, 4, "Basaltic andesite"), (60, 5, "Andesite"), (66, 6, "Dacite"),
    (75, 8, "Rhyolite"), (49, 5.8, "Trachybasalt"),
    (53, 7, "Basaltic trachyandesite"), (58, 8.5, "Trachyandesite"),
    (64, 11, "Trachyte / Trachydacite"), (44.5, 6, "Tephrite / Basanite"),
    (49, 9.3, "Phonotephrite"), (53, 11.7, "Tephriphonolite"),
    (57, 14, "Phonolite"), (42, 12, "Foidite"),
])
def test_tas_field(sio2, alkali, field):
    assert tas_fields_at(sio2, alkali) == [field]


def test_tas_fields_neither_overlap_nor_leave_gaps():
    rng = np.random.default_rng(0)
    pts = np.column_stack([rng.uniform(41, 80, 4000), rng.uniform(0, 16, 4000)])
    counts = sum(Polygon(v).contains_points(pts).astype(int)
                 for v in major.TAS_FIELDS.values())
    assert set(counts) == {1}


@pytest.mark.parametrize("sio2, alkali", [(45, 2.8), (50, 4.75), (55, 6.4), (60, 8.0), (65, 9.6)])
def test_alkaline_boundary_is_irvine_and_baragar(sio2, alkali):
    assert major.alkaline_boundary(sio2) == pytest.approx(alkali, abs=0.01)


def test_tas_keeps_every_sample_in_view():
    df = pd.DataFrame({"SiO2": [30, 88], "Na2O": [9, 1], "K2O": [9, 1]})
    ax = tas(df).axes[0]
    assert ax.get_xlim()[0] <= 30 and ax.get_xlim()[1] >= 88
    assert ax.get_ylim()[1] >= 18


# ── AFM ───────────────────────────────────────────────────────────────────────

def test_afm_plots_total_iron_as_feo():
    base = {"Na2O": [3.0], "K2O": [1.0], "MgO": [6.0]}
    as_feo = points(afm(pd.DataFrame({**base, "FeOT": [8.998]})).axes[0])
    as_fe2o3 = points(afm(pd.DataFrame({**base, "Fe2O3T": [10.0]})).axes[0])
    split = points(afm(pd.DataFrame({**base, "Fe2O3": [2.0], "FeO": [7.1984]})).axes[0])
    np.testing.assert_allclose(as_fe2o3, as_feo)
    np.testing.assert_allclose(split[0], major.afm_to_xy(4.0, 8.998, 6.0), atol=1e-3)


def test_afm_apexes():
    top = major.afm_to_xy(0, 1, 0)
    left, right = major.afm_to_xy(1, 0, 0), major.afm_to_xy(0, 0, 1)
    assert top[1] > left[1] == right[1] == 0       # F en haut
    assert left[0] < top[0] < right[0]             # A à gauche, M à droite


def test_afm_draws_the_tholeiitic_calc_alkaline_boundary(sample):
    ax = afm(sample).axes[0]
    curve = next(l for l in ax.lines if "Irvine" in str(l.get_label()))
    np.testing.assert_allclose(np.asarray(curve.get_xydata())[2],
                               major.afm_to_xy(29.6, 52.6, 17.8), atol=1e-6)


# ── Autres diagrammes de majeurs ──────────────────────────────────────────────

def test_harker_shows_iron_whichever_way_it_is_reported():
    df = pd.DataFrame({"SiO2": [50.0, 60.0], "FeOT": [8.998, 4.499]})
    ax = harker(df).axes[0]
    np.testing.assert_allclose(points_any(ax)[:, 1], [10.0, 5.0])


def points_any(ax):
    return np.vstack([np.asarray(c.get_offsets()) for c in ax.collections])


@pytest.mark.parametrize("name, sio2", [
    ("alkalic / alkali-calcic", 51), ("alkali-calcic / calc-alkalic", 56),
    ("calc-alkalic / calcic", 61),
])
def test_mali_boundaries_cross_zero_at_peacock_values(name, sio2):
    assert major.mali_boundary(name, sio2) == pytest.approx(0, abs=0.1)


def test_k2o_series_are_ordered_and_rise_with_silica():
    x = np.linspace(48, 70, 30)
    mids = [np.interp(x, *np.transpose(up)) / 2 + np.interp(x, *np.transpose(lo)) / 2
            for up, lo in major.K2O_BANDS.values()]
    for lower, upper in zip(mids, mids[1:]):
        assert (upper > lower).all()
    assert all((np.diff(m) > 0).all() for m in mids)
    # une andésite médium-K d'arc (60 % SiO2, 1.6 % K2O) est bien entre les deux premières
    assert np.interp(60, x, mids[0]) < 1.6 < np.interp(60, x, mids[1])


def test_shand_labels_sit_in_their_own_quadrant(sample):
    ax = shand(sample).axes[0]
    x, y = text_position(ax, "Peralkaline")
    assert y < 1                                   # A/NK < 1
    x, y = text_position(ax, "Metaluminous")
    assert x < 1 < y
    x, y = text_position(ax, "Peraluminous")
    assert x > 1 and y > 1


def test_shand_removes_the_calcium_of_apatite():
    # apatite pure en plus : 10/3 mol CaO par mol P2O5, A/CNK ne doit pas bouger
    rock = {"Al2O3": [15.0], "CaO": [3.0], "Na2O": [3.5], "K2O": [3.0]}
    p2o5 = 0.5
    apatite_cao = p2o5 / 141.94 * 10 / 3 * 56.08
    plain = points(shand(pd.DataFrame(rock)).axes[0])
    with_ap = points(shand(pd.DataFrame(
        {**rock, "CaO": [3.0 + apatite_cao], "P2O5": [p2o5]})).axes[0])
    np.testing.assert_allclose(with_ap, plain)


# ── Traces ────────────────────────────────────────────────────────────────────

SM89 = pd.DataFrame({                     # Sun & McDonough (1989)
    "Rock_type": ["N-MORB", "E-MORB", "OIB"],
    "Th": [0.12, 0.60, 4.00], "Nb": [2.33, 8.30, 48.0], "Yb": [3.05, 2.37, 2.16],
    "Zr": [74, 73, 280], "Y": [28, 22, 29],
})


def test_oceanic_basalts_fall_inside_the_morb_oib_array():
    low, high = trace.MORB_OIB_TH_NB
    ratio = SM89["Th"] / SM89["Nb"]
    assert ((ratio > low) & (ratio < high)).all()


def test_iceland_line_separates_morb_from_oib():
    delta = trace.delta_nb(SM89["Nb"], SM89["Zr"], SM89["Y"])
    assert delta[0] < 0 < delta[2]


def test_nb_y_zr_y_does_not_claim_winchester_and_floyd(sample):
    ax = nb_y_zr_y(sample).axes[0]
    assert "Winchester" not in ax.get_title()
    assert not any("Rhyolite" in t.get_text() for t in ax.texts)


def test_winchester_floyd_diagram_names_its_fields(sample):
    ax = zr_ti(sample).axes[0]
    names = " ".join(t.get_text() for t in ax.texts)
    for rock in ("Rhyolite", "Andesite", "Alkali\nbasalt", "Trachyte"):
        assert rock in names
    # limite subalcalin / alcalin, verticale à Nb/Y = 0.64
    assert any(np.allclose(l.get_xdata(), 0.6409) for l in ax.lines)


# ── Isotopes ──────────────────────────────────────────────────────────────────

@pytest.fixture
def isotopes_df():
    return pd.DataFrame({
        "87Sr/86Sr": [0.703, 0.705], "143Nd/144Nd": [0.5130, 0.5126],
        "206Pb/204Pb": [18.0, 19.5], "207Pb/204Pb": [15.5, 15.7],
        "208Pb/204Pb": [38.0, 39.5],
    })


def test_sr_nd_reference_lines(isotopes_df):
    ax = sr_nd(isotopes_df).axes[0]
    assert any(np.allclose(l.get_ydata(), 0.512638) for l in ax.lines)   # CHUR
    assert any(np.allclose(l.get_xdata(), 0.7045) for l in ax.lines)     # Terre globale


def test_sr_nd_reference_lines_follow_the_epsilon_axis(isotopes_df):
    ax = sr_nd(isotopes_df.assign(eNd=[7.1, -0.7])).axes[0]
    assert any(np.allclose(l.get_ydata(), 0) for l in ax.lines)
    low, high = ax.get_ylim()
    assert low < -0.7 and high < 20            # échelle en ε, pas en rapport


def test_sr_nd_draws_no_unsourced_reservoir(isotopes_df):
    ax = sr_nd(isotopes_df).axes[0]
    assert not any(t.get_text() in ("EM1", "EM2", "HIMU", "PREMA") for t in ax.texts)


def test_pb_pb_draws_the_northern_hemisphere_reference_line(isotopes_df):
    left, right = pb_pb(isotopes_df).axes
    x, y = left.lines[0].get_data()
    np.testing.assert_allclose(y, 0.1084 * np.asarray(x) + 13.491)
    x, y = right.lines[0].get_data()
    np.testing.assert_allclose(y, 1.209 * np.asarray(x) + 15.627)


# ── Fertilité ─────────────────────────────────────────────────────────────────

def test_adakite_thresholds_are_richards_and_kerrich(sample):
    assert any(np.allclose(l.get_ydata(), 20) for l in sr_y(sample).axes[0].lines)
    # La/Yb ≥ 20 porte sur le rapport brut : 13.6 une fois normalisé aux chondrites
    assert any(np.allclose(l.get_ydata(), 13.59, atol=0.01)
               for l in la_yb(sample).axes[0].lines)
    ax = fertility_crossplot(sample).axes[0]
    assert any(np.allclose(l.get_xdata(), 13.59, atol=0.01) for l in ax.lines)


# ── Statistiques ──────────────────────────────────────────────────────────────

def test_grouped_boxplot_names_its_groups(sample):
    ax = boxplot(sample, group_col="Rock_type", elements=["SiO2"]).axes[0]
    names = [t.get_text() for t in ax.get_xticklabels()]
    assert names == sorted(names)
    # la boîte au-dessus de chaque nom est bien celle du groupe
    medians = [l.get_ydata()[0] for l in ax.lines if l.get_linewidth() == 1.4]
    assert medians == sample.groupby("Rock_type")["SiO2"].median()[names].tolist()


def test_oxide_total_counts_iron_once():
    from geochem import quality
    basalt = {"SiO2": 50.0, "TiO2": 1.5, "Al2O3": 15.0, "CaO": 10.0, "MgO": 7.0,
              "Na2O": 3.0, "K2O": 1.0, "Fe2O3T": 12.0, "FeO": 8.0, "FeOT": 10.8}
    _, report = quality.clean(pd.DataFrame([basalt]), check_totals=True,
                              total_range=(98, 101))
    assert report.flags == []                      # 99.5 %


# ── Mise en forme ─────────────────────────────────────────────────────────────

def test_point_style_leaves_reference_lines_alone(sample):
    from geochem.customize import customize
    fig = th_yb_nb_yb(sample)
    ax = fig.axes[0]
    refs = [a for a in (*ax.lines, *ax.collections) if a.get_gid() == "reference"]
    before = [(np.copy(np.atleast_1d(a.get_linewidth())), str(a.get_color())
               if hasattr(a, "get_color") else a.get_facecolor().copy()) for a in refs]
    customize(fig, marker_color="#ff0000", marker_size=200, line_width=5)
    after = [(np.copy(np.atleast_1d(a.get_linewidth())), str(a.get_color())
              if hasattr(a, "get_color") else a.get_facecolor().copy()) for a in refs]
    assert len(refs) >= 5
    for (w0, c0), (w1, c1) in zip(before, after):
        np.testing.assert_array_equal(w0, w1)
        np.testing.assert_array_equal(c0, c1)


@pytest.mark.parametrize("diagram", [tas, afm, shand, zr_ti, nb_y_zr_y, sr_y, la_yb])
def test_every_boundary_is_marked_as_reference(diagram, sample):
    ax = diagram(sample).axes[0]
    assert ax.lines and all(l.get_gid() == "reference" for l in ax.lines)


@pytest.mark.parametrize("diagram", [sr_y, la_yb, fertility_crossplot])
def test_fertility_axes_fit_the_data(diagram, sample):
    ax = diagram(sample).axes[0]
    y = points(ax)[:, 1]
    low, high = ax.get_ylim()
    assert low < y.min() and y.max() < high < 200


def test_a_group_keeps_its_color_from_one_figure_to_the_next(sample):
    from matplotlib.colors import to_rgb
    scatter = {c.get_label(): tuple(c.get_facecolor()[0][:3])
               for c in tas(sample, group_col="Rock_type").axes[0].collections
               if c.get_zorder() == 5}
    ax = boxplot(sample, group_col="Rock_type", elements=["SiO2"]).axes[0]
    names = [t.get_text() for t in ax.get_xticklabels()]
    boxes = {n: to_rgb(p.get_facecolor()) for n, p in zip(names, ax.patches)}
    assert set(boxes) == set(scatter)
    for name, color in scatter.items():
        assert boxes[name] == pytest.approx(color)


@pytest.fixture
def twelve_groups():
    rng = np.random.default_rng(1)
    return pd.DataFrame({
        "SiO2": rng.normal(60, 5, 48), "MgO": rng.normal(4, 1, 48),
        "K2O": rng.normal(2, 0.4, 48), "Rock_type": [f"unité {i % 12:02d}" for i in range(48)],
    })


def test_no_sample_is_lost_beyond_eight_groups(twelve_groups):
    df = twelve_groups
    hist = histogram(df, group_col="Rock_type").axes[0]
    assert sum(p.get_height() for p in hist.patches) == len(df)

    matrix = scatter_matrix(df, group_col="Rock_type").axes[1]
    assert sum(len(c.get_offsets()) for c in matrix.collections) == len(df)

    pca = pca_biplot(df, group_col="Rock_type").axes[0]
    assert sum(len(c.get_offsets()) for c in pca.collections) == len(df)

    dots = [c for c in violin(df, group_col="Rock_type").axes[0].collections
            if c.get_zorder() == 3]
    assert sum(len(c.get_offsets()) for c in dots) == len(df)


def test_dendrogram_stays_readable_with_many_samples():
    rng = np.random.default_rng(2)
    df = pd.DataFrame(rng.normal(size=(600, 4)), columns=["SiO2", "MgO", "K2O", "CaO"])
    ax = dendrogram(df).axes[0]
    leaves = [t.get_text() for t in ax.get_xticklabels()]
    assert len(leaves) == 100
    # "(12)" = 12 échantillons sous la branche ; un nombre seul = un échantillon
    counts = [int(t.strip("()")) if t.startswith("(") else 1 for t in leaves]
    assert sum(counts) == 600
    assert "600" in ax.get_title()


def test_dendrogram_names_every_sample_of_a_small_set(sample):
    ax = dendrogram(sample).axes[0]
    assert {t.get_text() for t in ax.get_xticklabels()} == set(sample["Sample"])


def test_multivariate_plots_use_chemistry_only():
    rng = np.random.default_rng(3)
    df = pd.DataFrame(rng.normal(10, 1, size=(20, 7)),
                      columns=["SiO2", "MgO", "K2O", "Latitude", "Longitude", "Age", "Total"])
    names = {t.get_text() for t in pca_biplot(df).axes[0].texts}
    assert names == {"SiO2", "MgO", "K2O"}


def test_pca_says_how_many_samples_it_kept():
    rng = np.random.default_rng(4)
    df = pd.DataFrame(rng.normal(size=(20, 3)), columns=["SiO2", "MgO", "K2O"])
    df.loc[:4, "MgO"] = np.nan
    assert "15/20" in pca_biplot(df).axes[0].get_title()


@pytest.mark.parametrize("diagram", [ree_pattern, spider_pm])
def test_patterns_stay_light_with_many_samples(diagram, sample):
    big = pd.concat([sample] * 100, ignore_index=True)
    small_fig, big_fig = (diagram(d, group_col="Rock_type") for d in (sample, big))
    assert len(big_fig.axes[0].lines) == len(small_fig.axes[0].lines)


@pytest.mark.parametrize("diagram", [ree_pattern, spider_pm])
def test_patterns_draw_every_sample(diagram, sample):
    ax = diagram(sample).axes[0]
    drawn = max((np.asarray(l.get_ydata(), float) for l in ax.lines), key=len)
    n_elements = len(ax.get_xticks())
    curves = drawn.reshape(len(sample), -1)[:, :n_elements]
    assert len({tuple(np.round(c, 6)) for c in curves}) == len(sample)


@pytest.mark.parametrize("diagram", [ree_pattern, spider_pm])
def test_group_style_reaches_every_curve_of_the_group(diagram, sample):
    from geochem.customize import customize
    fig = diagram(sample, group_col="Rock_type")
    customize(fig, group_styles={"Basalt": {"color": "#ff0000", "marker": "s"}})
    red = [l for l in fig.axes[0].lines if l.get_color() == "#ff0000"]
    assert len(red) == 2                              # échantillons + médiane
    assert "s" in {l.get_marker() for l in red}


@pytest.mark.parametrize("diagram", [boxplot, violin, correlation_heatmap, dendrogram])
def test_no_minor_ticks_between_categories(diagram, sample):
    geochem.apply_publication_style()
    ax = diagram(sample, group_col="Rock_type").axes[0]
    assert len(ax.xaxis.get_minorticklocs()) == 0


def test_harker_has_one_legend_that_follows_the_group_style(sample):
    from matplotlib.colors import to_hex
    from geochem.customize import customize
    fig = harker(sample, group_col="Rock_type")
    assert len(fig.legends) == 1
    assert not any(ax.get_legend() for ax in fig.axes)

    customize(fig, group_styles={"Basalt": {"color": "#ff0000"}}, legend_loc="best",
              legend_fontsize=14)
    legend, = fig.legends
    assert not any(ax.get_legend() for ax in fig.axes)
    color = {t.get_text(): to_hex(h.get_facecolor()[0])
             for t, h in zip(legend.get_texts(), legend.legend_handles)}
    assert color["Basalt"] == "#ff0000"
    assert legend.get_texts()[0].get_fontsize() == 14

    customize(fig, show_legend=False)
    assert not fig.legends


@pytest.mark.parametrize("diagram", [ree_pattern, spider_pm])
def test_medians_stay_visible_over_many_samples(diagram, sample):
    big = pd.concat([sample] * 50, ignore_index=True)
    small_ax, ax = (diagram(d, group_col="Rock_type").axes[0] for d in (sample, big))
    curves = [l for l in ax.lines if (l.get_gid() or "").startswith("group:")]
    medians = [l for l in ax.lines if l not in curves]
    assert min(m.get_zorder() for m in medians) > max(c.get_zorder() for c in curves)
    few = next(l for l in small_ax.lines if (l.get_gid() or "").startswith("group:"))
    assert all(c.get_alpha() < few.get_alpha() / 2 for c in curves)
    assert len(ax.xaxis.get_minorticklocs()) == 0


def test_pca_leaves_out_a_constant_column():
    rng = np.random.default_rng(5)
    df = pd.DataFrame(rng.normal(size=(20, 3)), columns=["SiO2", "MgO", "K2O"]).assign(Hf=10000.0)
    with np.errstate(all="raise"):
        names = {t.get_text() for t in pca_biplot(df).axes[0].texts}
    assert names == {"SiO2", "MgO", "K2O"}


def test_samples_keep_their_names_in_a_pca_with_gaps():
    from geochem.customize import customize
    rng = np.random.default_rng(1)
    df = pd.DataFrame(rng.lognormal(3, 0.4, (8, 4)), columns=["Rb", "Sr", "Zr", "Y"])
    df.loc[[1, 4], "Rb"] = np.nan
    fig = pca_biplot(df)
    customize(fig, point_names={"": [f"n{i}" for i in range(8)]})
    written = {t.get_text() for t in fig.axes[0].texts} & {f"n{i}" for i in range(8)}
    assert written == {f"n{i}" for i in (0, 2, 3, 5, 6, 7)}
