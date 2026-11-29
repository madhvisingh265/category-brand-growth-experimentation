"""Shared fixtures. The suite runs against the real cleaned data when it is
present; the synthetic fixture covers the logic tests so the suite still runs
on a fresh clone before the pipeline has been executed."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src import config


@pytest.fixture(scope="session")
def tx():
    """The real cleaned analysis table, or skip if the pipeline has not run."""
    if not config.CLEAN_TX.exists():
        pytest.skip("cleaned parquet not built; run `python -m src.pipeline`")
    df = pd.read_parquet(config.CLEAN_TX)
    df["transaction_date"] = pd.to_datetime(df["transaction_date"])
    return df


@pytest.fixture(scope="session")
def results():
    path = config.DATA_PROCESSED / "pipeline_results.json"
    if not path.exists():
        pytest.skip("pipeline_results.json missing; run `python -m src.pipeline`")
    import json
    return json.loads(path.read_text())


@pytest.fixture
def toy():
    """
    A tiny hand-built panel with a known answer.

    4 households, 2 categories, washout weeks 1-13 and measurement 14-53.

      hh 1  buys CAT_A in washout and measurement   -> NOT an adopter of A
      hh 2  buys CAT_A only in measurement          -> adopter of A
      hh 3  buys CAT_B in washout, CAT_A in meas.   -> adopter of A
      hh 4  buys CAT_B in washout only              -> not in measurement, so
                                                       NOT in the adoption base
    Eligible for CAT_A = {2, 3}; adopters = {2, 3}; rate = 100%.
    """
    rows = [
        (1, "CAT_A", 2, "2017-01-10", 101, 10.0),
        (1, "CAT_A", 20, "2017-05-20", 102, 12.0),
        (2, "CAT_B", 3, "2017-01-17", 103, 5.0),
        (2, "CAT_A", 25, "2017-06-25", 104, 8.0),
        (3, "CAT_B", 4, "2017-01-24", 105, 6.0),
        (3, "CAT_A", 30, "2017-07-30", 106, 9.0),
        (3, "CAT_A", 36, "2017-09-10", 107, 9.0),
        (4, "CAT_B", 5, "2017-02-01", 108, 7.0),
    ]
    df = pd.DataFrame(rows, columns=["household_id", "product_category", "week",
                                     "transaction_date", "basket_id", "sales_value"])
    df["transaction_date"] = pd.to_datetime(df.transaction_date)
    df["in_washout"] = df.week.between(*config.WASHOUT_WEEKS)
    df["in_measurement"] = df.week.between(*config.MEASUREMENT_WEEKS)
    df["brand_id"] = np.where(df.product_category == "CAT_A", 1, 2)
    df["brand_tier"] = "National"
    df["has_coupon"] = False
    df["quantity"] = 1
    df["product_id"] = df.basket_id
    df["store_id"] = 1
    return df
