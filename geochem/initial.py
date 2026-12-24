"""
Initial Sr and Nd isotope ratios: what the rock had when it formed.

A measured ratio also holds the 87Sr and the 143Nd made since by 87Rb and 147Sm.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

# Decay constants per year, IUPAC-IUGS: Villa et al. (2015) and Villa et al. (2020)
LAMBDA_87RB = 1.3972e-11
LAMBDA_147SM = 6.524e-12

# Chondritic reservoir today: Jacobsen & Wasserburg (1980), for 146Nd/144Nd = 0.7219
CHUR_143ND_144ND = 0.512638
CHUR_147SM_144ND = 0.1967

# Basaltic achondrites, Papanastassiou & Wasserburg (1969). A rock of the Earth cannot start
# below: its age is wrong, or its Rb and Sr moved after it formed
BABI = 0.69897

EARTH_AGE = 4567     # Ma

RB_SR, SM_ND = "87Rb/86Sr", "147Sm/144Nd"
SR, ND = "87Sr/86Sr", "143Nd/144Nd"

# Atomic weights and abundances: IUPAC. 86Sr/88Sr = 0.1194: Nier (1938), used by every laboratory
_RB = 0.2783 / 85.4678                  # moles of 87Rb in a gram of Rb
_SM = 0.1499 / 150.36                   # moles of 147Sm in a gram of Sm
_ND = 0.23798 / 144.242                 # moles of 144Nd in a gram of Nd


def rb_sr(rb, sr, ratio):
    """87Rb/86Sr from the concentrations and the measured 87Sr/86Sr."""
    grams_per_86sr = 83.91343 * 0.056584 + 85.90926 + 86.90888 * ratio + 87.90561 / 0.1194
    return rb * _RB * grams_per_86sr / sr


def sm_nd(sm, nd):
    """147Sm/144Nd from the concentrations."""
    return sm * _SM / (nd * _ND)


def growth(decay, age):
    """Daughter made per parent left, after `age` Ma."""
    return np.expm1(decay * age * 1e6)


def epsilon_nd(ratio, age=0):
    """Deviation from the chondrites of the same age, in parts per 10,000."""
    chur = CHUR_143ND_144ND - CHUR_147SM_144ND * growth(LAMBDA_147SM, age)
    return (ratio / chur - 1) * 1e4


def missing_for_age(df: pd.DataFrame, age, initial=()) -> list[str]:
    """Columns the correction needs and does not find."""
    needs = [age] if isinstance(age, str) else []
    if SR not in initial:
        needs += [SR] if RB_SR in df else [SR, "Rb", "Sr"]
    if ND in df:
        needs += [] if ND in initial or SM_ND in df else ["Sm", "Nd"]
    elif "eNd" not in initial:
        needs += [ND]
    return [c for c in needs if c not in df]


def initial_ratios(df: pd.DataFrame, age, initial=()) -> pd.DataFrame:
    """
    The table with initial 87Sr/86Sr and 143Nd/144Nd, and εNd at the age of the rock.

    age     : in Ma, or the name of the column that holds the age of each sample
    initial : columns that are already initial (RecognizedDataset.initial), left as they are

    A row without age, or without Rb or Sm, gets NaN: left as measured, it would be
    read as an initial ratio. ValueError when a column is missing.
    """
    if missing := missing_for_age(df, age, initial):
        raise ValueError("Initial ratios need " + ", ".join(missing))
    if not isinstance(age, str) and not 0 <= age <= EARTH_AGE:
        raise ValueError(f"The age must be between 0 and {EARTH_AGE} Ma")
    ages = df[age].where(df[age].between(0, EARTH_AGE)) if isinstance(age, str) else age
    out = df.copy()

    def parent(given, *calculated):
        """The published parent/daughter ratio, else the one of the concentrations."""
        found = df[given] if given in df else pd.Series(np.nan, index=df.index)
        elements, ratio = calculated
        return found.fillna(ratio(*(df[c] for c in elements))) if set(elements) <= set(df) else found

    if SR not in initial:
        out[SR] = df[SR] - parent(RB_SR, ("Rb", "Sr", SR), rb_sr) * growth(LAMBDA_87RB, ages)
    if ND in df:
        if ND not in initial:
            out[ND] = df[ND] - parent(SM_ND, ("Sm", "Nd"), sm_nd) * growth(LAMBDA_147SM, ages)
        out["eNd"] = epsilon_nd(out[ND], ages)
    return out
