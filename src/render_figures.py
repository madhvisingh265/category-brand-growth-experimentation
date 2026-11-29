"""
Render the README and report figures from the processed outputs.

    python -m src.render_figures

Requires kaleido for static export. Every figure reads pipeline outputs and
uses the dashboard's own theme, so the stills match what the dashboard shows.
"""
from __future__ import annotations

import sys

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from src import config

sys.path.insert(0, str(config.PROJECT_ROOT / "dashboard"))
import theme  # noqa: E402

OUT = config.REPORTS_DIR / "figures"
P = config.DATA_PROCESSED


def _save(fig, name: str, w=1200, h=620) -> None:
    fig.update_layout(width=w, height=h)
    path = OUT / name
    fig.write_image(str(path), scale=1.5)
    print(f"[figures] {path.relative_to(config.PROJECT_ROOT)}")


def penetration() -> None:
    pen = pd.read_csv(P / "category_penetration.csv").head(20).sort_values("penetration_pct")
    fig = px.bar(pen, x="penetration_pct", y="product_category", orientation="h",
                 labels={"penetration_pct": "Penetration (% of households)", "product_category": ""},
                 title="Penetration of the 20 largest categories by spend")
    fig.update_traces(marker_color=theme.ACCENT)
    fig.update_layout(margin=dict(l=300, r=40, t=70, b=60))
    _save(fig, "01_category_overview.png", h=640)


def repeat_curve() -> None:
    km = pd.read_csv(P / "km_curve_category.csv")
    km = km[km.day <= 180]
    brand = pd.read_csv(P / "km_curve_brand.csv")
    brand = brand[brand.day <= 180]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=km.day, y=100 * km.cum_repeat_prob, mode="lines",
                             line=dict(color=theme.ACCENT, width=2.5), name="Category"))
    fig.add_trace(go.Scatter(x=brand.day, y=100 * brand.cum_repeat_prob, mode="lines",
                             line=dict(color=theme.MUTED, width=2.5), name="Brand"))
    for d in (30, 60, 90):
        fig.add_vline(x=d, line=dict(color=theme.GRID, dash="dot"))
    fig.update_layout(title="Kaplan-Meier repeat curves (censoring-adjusted)",
                      xaxis_title="Days after first purchase",
                      yaxis_title="Cumulative probability of repeat (%)")
    _save(fig, "02_repeat_curves.png")


def asymmetry() -> None:
    a = pd.read_csv(P / "rule_asymmetry.csv").head(10).copy()
    a["pair"] = a.strong_direction.str.replace("→", "->").str.slice(0, 70)
    fig = go.Figure()
    fig.add_trace(go.Bar(y=a.pair, x=a.strong_confidence, orientation="h",
                         name="Strong direction", marker_color=theme.ACCENT))
    fig.add_trace(go.Bar(y=a.pair, x=a.weak_confidence, orientation="h",
                         name="Weak direction", marker_color=theme.ACCENT_LIGHT))
    fig.update_layout(barmode="group", title="Confidence by direction, most asymmetric pairs",
                      xaxis_title="Confidence", yaxis=dict(autorange="reversed"),
                      margin=dict(l=380, r=40, t=100, b=60),
                      legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0))
    _save(fig, "03_rule_asymmetry.png", h=640)


def feasibility() -> None:
    import json
    f = json.loads((P / "pipeline_results.json").read_text())["experiment_feasibility"]
    df = pd.DataFrame(f)
    short = {"A": "A. Category discovery", "B": "B. Brand incentive", "C": "C. Cross-sell"}
    df["design"] = df.code.map(short)
    fig = go.Figure()
    fig.add_trace(go.Bar(y=df.design, x=df.eligible_pool, orientation="h",
                         name="Eligible households in panel", marker_color=theme.ACCENT_LIGHT))
    fig.add_trace(go.Bar(y=df.design, x=df.n_per_arm_for_15pct_lift * 2, orientation="h",
                         name="Needed for +15% lift (both arms)", marker_color=theme.NEGATIVE))
    fig.update_layout(barmode="group", title=dict(text="Can this panel power each design?", y=0.97),
                      xaxis_title="Households", yaxis=dict(autorange="reversed"),
                      margin=dict(l=200, r=40, t=110, b=60),
                      legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0))
    _save(fig, "04_experiment_feasibility.png", h=460)


def cross_sell() -> None:
    xs = pd.read_csv(P / "cross_sell_candidates.csv").head(20)
    fig = px.scatter(xs, x="lift", y="confidence", size="headroom_households",
                     hover_name=xs.antecedent.str.slice(0, 22) + " → " + xs.consequent.str.slice(0, 22),
                     labels={"lift": "Lift", "confidence": "Confidence"},
                     title="Cross-sell candidates: lift against confidence (bubble = untried households)")
    fig.update_traces(marker=dict(color=theme.ACCENT, opacity=0.55,
                                  line=dict(width=0.5, color="white")))
    _save(fig, "05_cross_sell_candidates.png")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    penetration()
    repeat_curve()
    asymmetry()
    feasibility()
    cross_sell()
    return 0


if __name__ == "__main__":
    sys.exit(main())
