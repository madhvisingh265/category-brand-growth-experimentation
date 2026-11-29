"""
Numbers quoted in the README and reports must equal what the pipeline produced.
Stale documentation was found once during the build; this keeps it from recurring.
"""
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _text(*names):
    return "\n".join((ROOT / n).read_text() for n in names)


def test_km_figures_in_docs_match_results(results):
    rb = results["repeat_behaviour"]
    docs = _text("README.md", "reports/MEASURED_VS_SIMULATED.md", "reports/BUSINESS_RECOMMENDATIONS.md")
    for v in (rb["category_level"]["km_repeat_by_90d_pct"],
              rb["brand_level"]["km_repeat_by_90d_pct"]):
        assert f"{v:.2f}%" in docs, f"{v} not found in docs"
    m = _text("reports/MEASURED_VS_SIMULATED.md")
    assert f"{rb['category_level']['km_repeat_by_30d_pct']:.2f}% / " in m
    assert f"{rb['brand_level']['km_repeat_by_30d_pct']:.2f}% / " in m


def test_headline_counts_in_docs_match_results(results):
    h = results["headline"]
    m = _text("reports/MEASURED_VS_SIMULATED.md")
    assert f"{h['raw_transaction_rows']:,}" in m
    assert f"{h['pct_rows_excluded']}%" in m
    assert f"{h['pct_spend_excluded']}%" in m
    assert f"{h['adoption_base_households']:,}" in m
    assert f"{results['brand_adoption']['median_brand_adoption_rate_pct']}%" in m


def test_median_brand_repeat_in_recommendations(results):
    v = results["brand_adoption"]["median_post_adoption_repeat_pct"]
    assert f"{v}%" in _text("reports/BUSINESS_RECOMMENDATIONS.md")


def test_no_pound_signs_in_docs():
    assert "£" not in _text("README.md", "reports/MEASURED_VS_SIMULATED.md",
                            "reports/BUSINESS_RECOMMENDATIONS.md", "docs/DATA_DICTIONARY.md")
