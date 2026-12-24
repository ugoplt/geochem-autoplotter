from .major import harker, tas, afm, k2o_sio2, anorthite_alkali, shand
from .ree import ree_pattern, ree_normalized, la_yb_yb, eu_anomaly
from .spider import spider_pm, spider_morb, spider_normalized
from .reference import measured_vs_recommended
from .trace import nb_y_zr_y, zr_ti, th_yb_nb_yb, la_yb_nb_yb, cr_ni, zr_nb
from .isotopes import sr_nd, pb_pb, rb_sr_isochron, sm_nd_isochron, sr_nd_mantle_array
from .fertility import sr_y, la_yb, fertility_crossplot, zircon_fertility
from .zircon import zircon_redox
from .apatite import apatite_source, apatite_deposit, apatite_porphyry, apatite_halogens
from .stats import (
    boxplot, violin, histogram, correlation_heatmap,
    scatter_matrix, pca_biplot, dendrogram, density_scatter,
)
from .profile import depth_profile
from .strat import strat_log
from .environment import enrichment_factor, geoaccumulation, contamination
from .water import piper, schoeller, gibbs, ionic_balance
from .thresholds import sediment_quality, drinking_water
from .auto import auto_plot_all
