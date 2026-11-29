"""Power arithmetic, checked against hand-computed reference values."""
import pytest

from src.analytics import experiments as X


def test_sample_size_matches_textbook_value():
    """
    p1 = 0.10, p2 = 0.12 (a 20% relative lift), alpha = 0.05 two-sided,
    power = 0.80.

      (1.959964 + 0.841621)^2 = 7.84887
      0.10*0.90 + 0.12*0.88   = 0.1956
      n = 7.84887 * 0.1956 / 0.02^2 = 3838.1  ->  3839 per arm
    """
    out = X.sample_size_two_proportions(0.10, 0.20)
    assert out["n_per_arm"] == pytest.approx(3839, abs=3)
    assert out["target_rate"] == pytest.approx(0.12, rel=1e-9)
    assert out["absolute_lift_pp"] == pytest.approx(2.0, rel=1e-9)


def test_smaller_effects_need_larger_samples():
    big = X.sample_size_two_proportions(0.10, 0.20)["n_per_arm"]
    small = X.sample_size_two_proportions(0.10, 0.05)["n_per_arm"]
    assert small > big


def test_higher_power_needs_larger_samples():
    a = X.sample_size_two_proportions(0.10, 0.20, power=0.80)["n_per_arm"]
    b = X.sample_size_two_proportions(0.10, 0.20, power=0.95)["n_per_arm"]
    assert b > a


def test_one_sided_needs_fewer_than_two_sided():
    two = X.sample_size_two_proportions(0.10, 0.20, two_sided=True)["n_per_arm"]
    one = X.sample_size_two_proportions(0.10, 0.20, two_sided=False)["n_per_arm"]
    assert one < two


def test_impossible_lift_is_rejected():
    with pytest.raises(ValueError):
        X.sample_size_two_proportions(0.90, 0.50)   # would exceed 100%
    with pytest.raises(ValueError):
        X.sample_size_two_proportions(0.0, 0.10)


def test_mde_inverts_sample_size_roughly():
    """MDE at the n returned by the sizing function should land near the
    lift that sizing was asked for."""
    sized = X.sample_size_two_proportions(0.10, 0.20)
    back = X.minimum_detectable_effect(0.10, sized["n_per_arm"])
    assert back["mde_relative_pct"] == pytest.approx(20, abs=3)


def test_duration_respects_minimum_weeks():
    """Purchase cycles mean a 1-week test is meaningless even if powered."""
    d = X.duration_weeks(10, 100_000, min_weeks=4)
    assert d["recommended_weeks"] >= 4


def test_duration_flags_infeasible_pool():
    d = X.duration_weeks(50_000, 1_000)
    assert d["feasible"] is False


def test_two_proportion_readout_detects_a_real_difference():
    out = X.analyse_two_proportions(100, 1000, 200, 1000)
    assert out["significant"] is True
    assert out["p_value"] < 0.001
    assert out["absolute_difference_pp"] == pytest.approx(10.0, rel=1e-9)
    assert out["ci_lower_pp"] > 0


def test_two_proportion_readout_handles_a_null_result():
    out = X.analyse_two_proportions(100, 1000, 102, 1000)
    assert out["significant"] is False
    assert out["ci_lower_pp"] < 0 < out["ci_upper_pp"]


def test_designs_are_fully_specified(results):
    """Every design must carry the fields a reviewer would demand."""
    import json
    from src import config
    path = config.DATA_PROCESSED / "experiment_designs.json"
    designs = json.loads(path.read_text())
    assert len(designs) == 3
    required = ["business_objective", "hypothesis", "target_audience",
                "eligibility_criteria", "control_group", "treatment_group",
                "primary_kpi", "primary_kpi_definition", "secondary_kpis",
                "guardrail_metrics", "statistical_test", "success_criteria",
                "stopping_criteria", "threats_to_validity", "baseline",
                "sizing", "duration"]
    for d in designs:
        for field in required:
            assert d.get(field), f"design {d['code']} missing {field}"
        assert len(d["guardrail_metrics"]) >= 3
        assert len(d["stopping_criteria"]) >= 2


def test_baselines_come_from_measured_data(results):
    """Designs must be sized on measured rates, not invented ones."""
    b = results["experiment_baselines"]
    assert 0 < b["category_adoption_rate"] <= 1
    assert 0 < b["brand_adoption_rate"] <= 1
    assert b["category_eligible_pool"] > 0
    assert b["basket_spend_mean"] > 0
