"""
Cached loaders for the dashboard.

The dashboard reads pre-computed outputs from data/processed/ rather than
recomputing from the 1.4M-row file. That keeps page loads instant and - more
importantly - guarantees the dashboard shows exactly the numbers the tested
pipeline produced, not a second implementation that could drift from it.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
QRES = PROC / "query_results"


def _require(path: Path) -> Path:
    if not path.exists():
        st.error(
            f"Missing `{path.relative_to(ROOT)}`.\n\n"
            "Run the pipeline first:\n\n"
            "```\npython -m src.download_data\npython -m src.pipeline\n```"
        )
        st.stop()
    return path


@st.cache_data(show_spinner=False)
def csv(name: str, folder: str = "processed") -> pd.DataFrame:
    base = PROC if folder == "processed" else QRES
    return pd.read_csv(_require(base / f"{name}.csv"))


@st.cache_data(show_spinner=False)
def results() -> dict:
    return json.loads(_require(PROC / "pipeline_results.json").read_text())


@st.cache_data(show_spinner=False)
def dq() -> dict:
    return json.loads(_require(PROC / "dq_report.json").read_text())


@st.cache_data(show_spinner=False)
def designs() -> list:
    return json.loads(_require(PROC / "experiment_designs.json").read_text())


DATASET_NOTE = (
    "<b>What this data is.</b> dunnhumby / 84.51 <i>The Complete Journey</i>: one "
    "year of whole-store grocery transactions from 2,469 US households, January "
    "2017 to January 2018, with coupon, campaign and in-store promotion history. "
    "These are <b>households</b>, not retailers. The methods transfer to a B2B "
    "retailer base; the numbers describe this grocer's shoppers only."
)

WASHOUT_NOTE = (
    "<b>The washout design.</b> Weeks 1-13 are used only to observe what a "
    "household already buys. Adoption is measured in weeks 14-53 among households "
    "active in both windows that did <i>not</i> buy the category in the look-back. "
    "Without this, every household's first purchase in the file would be called a "
    "'first purchase' when most are routine repeats that happen to be the first "
    "one visible."
)

BRAND_NOTE = (
    "<b>What 'brand' means here.</b> The dataset's <code>brand</code> column holds "
    "only <i>National</i> or <i>Private</i> - a tier flag, not a brand name. Brands "
    "are therefore proxied by <code>manufacturer_id</code> within a category "
    "(anonymised, so brands can be tracked but not named). Categories where one "
    "manufacturer covers more than 70% of lines are excluded, because there "
    "'adopting the brand' is the same event as adopting the category."
)

LEFT_CENSOR_NOTE = (
    "<b>Left-censoring.</b> The file covers one year. Purchases before 2017 are "
    "unobserved, so 'first observed purchase' is not 'first ever purchase'. The "
    "washout removes the larger error, but adoption rates here remain <i>upper "
    "bounds</i> on true new-to-category behaviour."
)
