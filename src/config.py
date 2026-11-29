"""
Central configuration: paths, dataset provenance, cleaning rules and the
analysis windows.

Every exclusion below was derived from an actual inspection of the downloaded
tables (see docs/DATA_QUALITY_REPORT.md), not assumed.
"""
from __future__ import annotations

from pathlib import Path

# ----------------------------------------------------------------------------
# Paths
# ----------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_RAW = PROJECT_ROOT / "data" / "raw"
DATA_PROCESSED = PROJECT_ROOT / "data" / "processed"
SQL_DIR = PROJECT_ROOT / "sql"
REPORTS_DIR = PROJECT_ROOT / "reports"
DOCS_DIR = PROJECT_ROOT / "docs"

DUCKDB_PATH = DATA_PROCESSED / "journey.duckdb"
CLEAN_TX = DATA_PROCESSED / "transactions_clean.parquet"

RAW_TABLES = [
    "transactions", "products", "demographics",
    "campaigns", "campaign_descriptions",
    "coupons", "coupon_redemptions", "promotions",
]

# ----------------------------------------------------------------------------
# Dataset provenance
# ----------------------------------------------------------------------------
DATASET_NAME = "The Complete Journey"
DATASET_OWNER = "84.51 / dunnhumby"
DATASET_CITATION = (
    "84.51 (2017). The Complete Journey. Accessed via the `completejourney` "
    "data package (Boehmke, B. & Mortimer, S.), CC0 1.0 Universal."
)
DATASET_URL = "https://github.com/bradleyboehmke/completejourney"
DATASET_LICENCE = "CC0 1.0 Universal (public domain dedication)"

# Integrity expectations, verified by src/clean.py against the downloaded data.
EXPECTED_ROWS = {
    "transactions": 1_469_307,
    "products": 92_331,
    "campaigns": 6_589,
    "campaign_descriptions": 27,
    "coupons": 116_204,
    "coupon_redemptions": 2_102,
    "demographics": 801,
    "promotions": 20_940_529,
}
EXPECTED_HOUSEHOLDS = 2_469
EXPECTED_DATE_MIN = "2017-01-01"
EXPECTED_DATE_MAX = "2018-01-01"

# ----------------------------------------------------------------------------
# Exclusions
#
# The transaction file is a whole-store record and contains lines that are not
# shoppable FMCG demand. Each is excluded for a stated reason.
# ----------------------------------------------------------------------------

# Fuel is dispensed, not basket-shopped. Its `quantity` is a fractional volume
# measure (values up to 89,638 against a basket median of 1), so leaving it in
# destroys every unit-based metric.
EXCLUDED_DEPARTMENTS = {"FUEL"}

# A catch-all bucket holding gasoline, gift-card activations and manual
# till adjustments - financial instruments and corrections, not product demand.
EXCLUDED_CATEGORIES = {"COUPON/MISC ITEMS"}

# Gift cards appearing outside that bucket.
EXCLUDED_PRODUCT_TYPE_PATTERNS = ("GIFT CARD", "GIFT CERTIFICATE")

# ----------------------------------------------------------------------------
# Analysis windows
#
# The file covers one year. "First purchase in the data" is NOT "first ever
# purchase" - the household's prior history is unobserved (left-censoring).
#
# Mitigation: a washout period. Weeks 1-13 are used ONLY to observe what a
# household already buys. Adoption is measured in weeks 14-53 among households
# that were active in the washout but did not buy the category there. This does
# not eliminate left-censoring - a household could have bought the category in
# 2016 - but it removes the much larger error of calling a routine repeat
# purchase a "first purchase" simply because it is the first one in the file.
# ----------------------------------------------------------------------------
WASHOUT_WEEKS = (1, 13)
MEASUREMENT_WEEKS = (14, 53)

# Week 1 covers only 2 calendar days (2017-01-01 to 2017-01-02) and is partial.
# It is usable inside the washout look-back but excluded from weekly rates.
PARTIAL_WEEKS = {1}

# ----------------------------------------------------------------------------
# Brand definition
#
# The `brand` column holds only 'National' / 'Private' - a tier flag, not a
# brand name. `manufacturer_id` is an anonymised manufacturer identifier with
# 6,471 distinct values; within a product category its distinct values behave
# as distinct competing brands. That is the brand proxy used throughout, and it
# is always reported as a proxy. Caveat: one manufacturer may own several real
# brands, so this under-counts brand variety.
# ----------------------------------------------------------------------------
BRAND_KEY = "manufacturer_id"

# A category needs this many distinct brand proxies to support brand analysis.
MIN_BRANDS_PER_CATEGORY = 3
# ... and this many buying households to be reported at all.
MIN_HOUSEHOLDS_PER_CATEGORY = 100
# A brand needs this many buyers before its rates are reported.
MIN_BUYERS_PER_BRAND = 30

# A category whose single largest brand proxy covers more than this share of
# its transaction lines is treated as NOT brand-differentiated. In such a
# category "adopting the brand" is the same event as "adopting the category",
# so a brand adoption rate there is an artefact, not a finding. 60 of the 300
# categories breach this, including several at exactly 100%.
MAX_TOP_BRAND_SHARE = 0.70

# ----------------------------------------------------------------------------
# Repeat-behaviour windows (days after first observed purchase)
# ----------------------------------------------------------------------------
REPEAT_WINDOWS_DAYS = (30, 60, 90)
HEADLINE_REPEAT_WINDOW_DAYS = 90   # window used for the headline repeat rate and opportunity scores

# ----------------------------------------------------------------------------
# Market basket parameters
# ----------------------------------------------------------------------------
MIN_SUPPORT = 0.01        # pair must appear in >=1% of baskets
MIN_CONFIDENCE = 0.10
MIN_LIFT = 1.20
MIN_PAIR_BASKETS = 200    # absolute floor, guards against tiny-denominator lift

# ----------------------------------------------------------------------------
# Experiment defaults
# ----------------------------------------------------------------------------
DEFAULT_ALPHA = 0.05
DEFAULT_POWER = 0.80
