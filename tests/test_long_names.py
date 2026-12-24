"""Names of groups and samples that are whole sentences."""
import matplotlib.pyplot as plt
import pandas as pd
import pytest

from geochem.diagrams import boxplot, dendrogram, violin

LONG = "Tephra 5, June Lake, core 11B-2U-2, 64-66.5 cm (CU2008)"


@pytest.mark.parametrize("plot", [boxplot, violin, dendrogram])
def test_labels_under_the_axis_stay_short(plot):
    df = pd.DataFrame({"Sample": [LONG + str(i) for i in range(8)], "Rock_type": [LONG, "Basalt"] * 4,
                       "Sr": [410, 380, 400, 350, 300, 420, 390, 310.], "Y": [20, 25, 21, 30, 33, 19, 22, 31.],
                       "Zr": [100, 140, 110, 150, 170, 90, 120, 160.]})
    fig = plot(df, **({} if plot is dendrogram else {"group_col": "Rock_type"}))
    fig.canvas.draw()
    texts = [t.get_text() for t in fig.axes[0].get_xticklabels()]
    plt.close(fig)
    assert any(t.startswith("Tephra 5, June") and t.endswith("…") for t in texts)
    assert max(map(len, texts)) <= 24
    assert plot is dendrogram or "Basalt" in texts
