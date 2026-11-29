"""The synthetic funnel must be impossible to mistake for real data."""
from src.analytics import synthetic_funnel as sf


def test_every_row_is_labelled_synthetic(tx):
    ev = sf.generate_events(tx.head(20000))
    assert ev.is_synthetic.all()
    assert (ev.WARNING.str.contains("SYNTHETIC")).all()


def test_summary_carries_the_warning(tx):
    ev = sf.generate_events(tx.head(20000))
    s = sf.funnel_summary(ev)
    assert s.is_synthetic.all()
    assert (s.WARNING.str.contains("SYNTHETIC")).all()


def test_funnel_is_monotonically_narrowing(tx):
    ev = sf.generate_events(tx.head(20000))
    s = sf.funnel_summary(ev)
    assert (s.sessions_reaching.diff().dropna() <= 0).all()
    assert s.stage.tolist() == sf.STAGES


def test_generation_is_reproducible(tx):
    a = sf.generate_events(tx.head(10000), seed=7)
    b = sf.generate_events(tx.head(10000), seed=7)
    assert a.furthest_stage.tolist() == b.furthest_stage.tolist()


def test_purchase_anchor_count_matches_real_purchases(tx):
    """The only real component is the purchase anchor; it must not be invented."""
    sub = tx.head(20000)
    ev = sf.generate_events(sub)
    real = sub.groupby(["household_id", "basket_id", "product_category"]).ngroups
    assert int((ev.furthest_stage == "purchase").sum()) == real


def test_parameters_are_declared_as_chosen_not_measured():
    rec = sf.parameters_record()
    assert "SYNTHETIC" in rec["status"]
    assert "not measured" in rec["status"]
    assert rec["stage_conversion_parameters"]


def test_output_filenames_are_prefixed_synthetic():
    from src import config
    produced = list(config.DATA_PROCESSED.glob("*funnel*"))
    assert produced, "pipeline should have written funnel outputs"
    for p in produced:
        assert p.name.startswith("synthetic_")
