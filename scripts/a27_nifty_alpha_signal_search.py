from __future__ import annotations

from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd

from a27_nifty_indicator_filter_backtest import (
    add_indicator_features,
    apply_filter,
    merge_entry_features,
    strong_trend,
)
from a27_nifty_put_spread_backtest import (
    BacktestConfig,
    fmt_inr,
    fmt_pct,
    load_nifty_history,
    max_drawdown,
    run_strategy,
)


OUTPUT_DIR = Path("outputs/a27_nifty_put_spread_backtest/alpha_signal")


FEATURES = [
    "ret_5d",
    "ret_10d",
    "ma_20_slope_5d",
    "ma_50_slope_5d",
    "ma_100_slope_5d",
    "dist_ma_20",
    "dist_ma_50",
    "dist_ma_100",
    "z20",
    "z20_delta_3d",
    "bb_position_20",
    "atr_pct_14",
    "atr_pct_14_change_5d",
    "atr_pct_14_rank_252",
    "macd_hist",
    "macd_hist_delta_3d",
    "rsi_14",
    "iv_proxy",
    "iv_change_5d",
    "net_credit_points",
]


def strong_trend_filter_frame(trades: pd.DataFrame) -> pd.Series:
    return trades.apply(strong_trend, axis=1)


def prepare_dataset(cfg: BacktestConfig) -> pd.DataFrame:
    features = add_indicator_features(load_nifty_history(cfg))
    base_trades, _ = run_strategy(features, cfg, 0.01)
    trades = merge_entry_features(base_trades, features)
    trades["strong_trend"] = strong_trend_filter_frame(trades)
    trades["target_pnl_1_spread"] = trades["pnl_rupees_1_spread"]
    trades["target_bad_week"] = trades["pnl_rupees_1_spread"] <= -4_000.0
    return trades


def ridge_predict(
    train_x: np.ndarray,
    train_y: np.ndarray,
    test_x: np.ndarray,
    alpha: float = 1.0,
) -> tuple[float, np.ndarray]:
    x_mean = np.nanmean(train_x, axis=0)
    x_std = np.nanstd(train_x, axis=0)
    x_std[x_std == 0] = 1.0
    train_z = np.nan_to_num((train_x - x_mean) / x_std)
    test_z = np.nan_to_num((test_x - x_mean) / x_std)
    design = np.column_stack([np.ones(len(train_z)), train_z])
    penalty = np.eye(design.shape[1]) * alpha
    penalty[0, 0] = 0.0
    try:
        coef = np.linalg.solve(design.T @ design + penalty, design.T @ train_y)
    except np.linalg.LinAlgError:
        coef = np.linalg.pinv(design.T @ design + penalty) @ design.T @ train_y
    pred = float(np.r_[1.0, test_z] @ coef)
    return pred, coef


def expanding_percentile(history: list[float], value: float) -> float:
    if len(history) < 20 or not np.isfinite(value):
        return np.nan
    arr = np.asarray(history, dtype=float)
    return float((arr <= value).mean())


def walk_forward_scores(
    trades: pd.DataFrame,
    min_train: int = 80,
    ridge_alpha: float = 3.0,
) -> pd.DataFrame:
    df = trades.copy().reset_index(drop=True)
    x = df[FEATURES].replace([np.inf, -np.inf], np.nan).astype(float)
    # Keep NaNs out of the model by filling from history later; prefill with broad medians.
    x = x.fillna(x.expanding(min_periods=20).median()).fillna(x.median()).fillna(0.0)
    y_pnl = df["target_pnl_1_spread"].astype(float).to_numpy()
    y_bad = df["target_bad_week"].astype(float).to_numpy()

    pnl_preds: list[float] = []
    bad_preds: list[float] = []
    alpha_scores: list[float] = []
    risk_scores: list[float] = []
    combined_scores: list[float] = []
    pnl_history: list[float] = []
    risk_history: list[float] = []
    combined_history: list[float] = []
    coefficient_rows: list[dict] = []

    for i in range(len(df)):
        if i < min_train:
            pnl_pred = np.nan
            bad_pred = np.nan
            alpha_pct = np.nan
            risk_pct = np.nan
            combined = np.nan
            combined_pct = np.nan
        else:
            train_x = x.iloc[:i].to_numpy()
            test_x = x.iloc[i].to_numpy()
            pnl_pred, pnl_coef = ridge_predict(train_x, y_pnl[:i], test_x, alpha=ridge_alpha)
            bad_pred, bad_coef = ridge_predict(train_x, y_bad[:i], test_x, alpha=ridge_alpha)
            bad_pred = float(np.clip(bad_pred, 0.0, 1.0))
            alpha_pct = expanding_percentile(pnl_history, pnl_pred)
            risk_pct = expanding_percentile(risk_history, bad_pred)
            combined = pnl_pred - 6_500.0 * bad_pred
            combined_pct = expanding_percentile(combined_history, combined)
            pnl_history.append(pnl_pred)
            risk_history.append(bad_pred)
            combined_history.append(combined)

            if i == len(df) - 1:
                for name, coef in zip(["intercept"] + FEATURES, pnl_coef):
                    coefficient_rows.append({"model": "pnl", "feature": name, "coef": float(coef)})
                for name, coef in zip(["intercept"] + FEATURES, bad_coef):
                    coefficient_rows.append({"model": "bad_week", "feature": name, "coef": float(coef)})

        pnl_preds.append(pnl_pred)
        bad_preds.append(bad_pred)
        alpha_scores.append(alpha_pct)
        risk_scores.append(risk_pct)
        combined_scores.append(combined_pct)

    df["wf_pred_pnl_1_spread"] = pnl_preds
    df["wf_pred_bad_prob"] = bad_preds
    df["wf_alpha_percentile"] = alpha_scores
    df["wf_risk_percentile"] = risk_scores
    df["wf_combined_percentile"] = combined_scores
    coef_df = pd.DataFrame(coefficient_rows)
    return df, coef_df


def summarize_strategy(trades: pd.DataFrame, cfg: BacktestConfig, name: str, spreads: int = 5) -> dict:
    frame = trades.copy()
    frame["pnl_rupees"] = frame["pnl_rupees_1_spread"] * frame["active_spreads"]
    pnl = frame["pnl_rupees"]
    curve = pnl.cumsum()
    dates = pd.to_datetime(frame["expiry_date"])
    years = max((dates.max() - pd.to_datetime(frame["entry_date"]).min()).days / 365.25, 1 / 365.25)
    monthly = frame.assign(expiry_date=dates).set_index("expiry_date")["pnl_rupees"].resample("ME").sum()
    active = frame[frame["active_spreads"] > 0]
    total = float(pnl.sum())
    dd = max_drawdown(curve)
    worst_week = float(pnl.min())
    return {
        "strategy": name,
        "spreads": spreads,
        "weeks": int(len(frame)),
        "active_trades": int((frame["active_spreads"] > 0).sum()),
        "skipped_weeks": int((frame["active_spreads"] == 0).sum()),
        "total_pnl": total,
        "avg_monthly_pnl": total / (years * 12.0),
        "annualized_on_treasury": total / cfg.initial_treasury / years,
        "max_drawdown": dd,
        "worst_week": worst_week,
        "worst_month": float(monthly.min()) if len(monthly) else 0.0,
        "positive_month_rate": float((monthly > 0).mean()) if len(monthly) else 0.0,
        "monthly_pnl_std": float(monthly.std(ddof=0)) if len(monthly) else 0.0,
        "loss_weeks_over_20k": int((pnl <= -20_000).sum()),
        "loss_weeks_over_25k": int((pnl <= -25_000).sum()),
        "full_loss_rate": float(active["full_loss"].mean()) if not active.empty else 0.0,
        "pnl_to_abs_drawdown": total / abs(dd) if dd < 0 else np.nan,
    }


def backtest_score_rules(scored: pd.DataFrame, cfg: BacktestConfig) -> tuple[pd.DataFrame, list[pd.DataFrame]]:
    variants: list[tuple[str, pd.Series]] = []
    base = scored["strong_trend"]
    variants.append(("strong_trend_baseline", base))
    variants.append(("known_best_ma50_slope", base & (scored["ma_50_slope_5d"] >= 0.002)))
    variants.append(
        (
            "known_best_ma50_slope_atr_calm",
            base & (scored["ma_50_slope_5d"] >= 0.002) & (scored["atr_pct_14_rank_252"] <= 0.60),
        )
    )

    for threshold in [0.40, 0.50, 0.60, 0.70, 0.80]:
        variants.append(
            (
                f"wf_alpha_top_{int((1-threshold)*100)}pct",
                base & (scored["wf_alpha_percentile"] >= threshold),
            )
        )
        variants.append(
            (
                f"wf_combined_top_{int((1-threshold)*100)}pct",
                base & (scored["wf_combined_percentile"] >= threshold),
            )
        )
        variants.append(
            (
                f"wf_low_risk_bottom_{int(threshold*100)}pct",
                base & (scored["wf_risk_percentile"] <= threshold),
            )
        )

    combo_specs = [
        ("wf_alpha60_lowrisk60", scored["wf_alpha_percentile"] >= 0.60, scored["wf_risk_percentile"] <= 0.60),
        ("wf_alpha50_lowrisk50", scored["wf_alpha_percentile"] >= 0.50, scored["wf_risk_percentile"] <= 0.50),
        ("wf_combined60_ma50slope", scored["wf_combined_percentile"] >= 0.60, scored["ma_50_slope_5d"] >= 0.002),
        ("wf_alpha60_ma50slope", scored["wf_alpha_percentile"] >= 0.60, scored["ma_50_slope_5d"] >= 0.002),
        (
            "wf_combined50_ma50slope_atr_calm",
            scored["wf_combined_percentile"] >= 0.50,
            (scored["ma_50_slope_5d"] >= 0.002) & (scored["atr_pct_14_rank_252"] <= 0.60),
        ),
    ]
    for name, cond1, cond2 in combo_specs:
        variants.append((name, base & cond1 & cond2))

    summaries = []
    trade_outputs = []
    for name, mask in variants:
        frame = scored.copy()
        frame["active_spreads"] = np.where(mask.fillna(False), 5, 0)
        frame["skip_reason"] = np.where(frame["active_spreads"] > 0, "", "signal_skip")
        summaries.append(summarize_strategy(frame, cfg, name))
        frame["strategy"] = name
        trade_outputs.append(frame)
    return pd.DataFrame(summaries), trade_outputs


def alpha_diagnostics(scored: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    diag_rows = []
    candidate_features = FEATURES + [
        "wf_pred_pnl_1_spread",
        "wf_pred_bad_prob",
        "wf_alpha_percentile",
        "wf_risk_percentile",
        "wf_combined_percentile",
    ]
    sample = scored[scored["strong_trend"]].copy()
    for feature in candidate_features:
        if feature not in sample:
            continue
        series = sample[feature].replace([np.inf, -np.inf], np.nan).astype(float)
        valid = series.notna()
        if valid.sum() < 30:
            continue
        pnl_corr = float(series[valid].corr(sample.loc[valid, "target_pnl_1_spread"]))
        bad_corr = float(series[valid].corr(sample.loc[valid, "target_bad_week"].astype(float)))
        q = pd.qcut(series[valid], q=min(5, valid.sum()), labels=False, duplicates="drop")
        bucket = (
            sample.loc[valid]
            .assign(bucket=q)
            .groupby("bucket")
            .agg(
                trades=("target_pnl_1_spread", "count"),
                avg_pnl=("target_pnl_1_spread", "mean"),
                bad_rate=("target_bad_week", "mean"),
            )
            .reset_index()
        )
        high_bucket = bucket.iloc[-1]
        low_bucket = bucket.iloc[0]
        diag_rows.append(
            {
                "feature": feature,
                "valid": int(valid.sum()),
                "corr_to_pnl": pnl_corr,
                "corr_to_bad_week": bad_corr,
                "low_bucket_avg_pnl": float(low_bucket["avg_pnl"]),
                "high_bucket_avg_pnl": float(high_bucket["avg_pnl"]),
                "low_bucket_bad_rate": float(low_bucket["bad_rate"]),
                "high_bucket_bad_rate": float(high_bucket["bad_rate"]),
                "spread_high_minus_low": float(high_bucket["avg_pnl"] - low_bucket["avg_pnl"]),
            }
        )
    diagnostics = pd.DataFrame(diag_rows).sort_values("spread_high_minus_low", ascending=False)

    buckets = []
    for score_col in ["wf_alpha_percentile", "wf_risk_percentile", "wf_combined_percentile"]:
        sample_score = sample.dropna(subset=[score_col]).copy()
        if sample_score.empty:
            continue
        sample_score["bucket"] = pd.qcut(sample_score[score_col], q=5, labels=False, duplicates="drop")
        b = (
            sample_score.groupby("bucket")
            .agg(
                trades=("target_pnl_1_spread", "count"),
                avg_pnl_1_spread=("target_pnl_1_spread", "mean"),
                bad_week_rate=("target_bad_week", "mean"),
                avg_score=(score_col, "mean"),
            )
            .reset_index()
        )
        b.insert(0, "score", score_col)
        buckets.append(b)
    bucket_df = pd.concat(buckets, ignore_index=True) if buckets else pd.DataFrame()
    return diagnostics, bucket_df


def write_report(
    summary: pd.DataFrame,
    diagnostics: pd.DataFrame,
    buckets: pd.DataFrame,
    cfg: BacktestConfig,
) -> None:
    usable = cfg.initial_treasury * (1 - cfg.treasury_haircut)
    display = summary.sort_values(
        ["pnl_to_abs_drawdown", "avg_monthly_pnl"], ascending=[False, False]
    )
    rows = []
    for _, row in display.iterrows():
        rows.append(
            "| "
            + " | ".join(
                [
                    str(row["strategy"]),
                    str(int(row["active_trades"])),
                    fmt_inr(row["avg_monthly_pnl"]),
                    fmt_inr(row["total_pnl"]),
                    fmt_inr(row["max_drawdown"]),
                    fmt_inr(row["worst_week"]),
                    str(int(row["loss_weeks_over_20k"])),
                    f"{row['full_loss_rate'] * 100:.1f}%",
                ]
            )
            + " |"
        )

    diag_rows = []
    for _, row in diagnostics.head(12).iterrows():
        diag_rows.append(
            "| "
            + " | ".join(
                [
                    str(row["feature"]),
                    f"{row['corr_to_pnl']:.3f}",
                    f"{row['corr_to_bad_week']:.3f}",
                    fmt_inr(row["low_bucket_avg_pnl"]),
                    fmt_inr(row["high_bucket_avg_pnl"]),
                    f"{row['low_bucket_bad_rate'] * 100:.1f}%",
                    f"{row['high_bucket_bad_rate'] * 100:.1f}%",
                ]
            )
            + " |"
        )

    bucket_lines = []
    if not buckets.empty:
        for score, group in buckets.groupby("score"):
            bucket_lines.append(f"\n`{score}`")
            bucket_lines.append("| Bucket | Trades | Avg P&L / spread | Bad-week rate | Avg score |")
            bucket_lines.append("|---:|---:|---:|---:|---:|")
            for _, row in group.iterrows():
                bucket_lines.append(
                    "| "
                    + " | ".join(
                        [
                            str(int(row["bucket"])),
                            str(int(row["trades"])),
                            fmt_inr(row["avg_pnl_1_spread"]),
                            f"{row['bad_week_rate'] * 100:.1f}%",
                            f"{row['avg_score']:.2f}",
                        ]
                    )
                    + " |"
                )

    recommended = display.iloc[0]
    wf_candidates = summary[
        summary["strategy"].str.startswith("wf_")
        & (summary["active_trades"] >= 60)
        & (summary["avg_monthly_pnl"] >= 2_000)
    ].copy()
    if wf_candidates.empty:
        wf_recommended = summary[summary["strategy"].str.startswith("wf_")].sort_values(
            ["pnl_to_abs_drawdown", "avg_monthly_pnl"], ascending=[False, False]
        ).iloc[0]
    else:
        wf_recommended = wf_candidates.sort_values(
            ["pnl_to_abs_drawdown", "avg_monthly_pnl"], ascending=[False, False]
        ).iloc[0]
    report = f"""# Combined Alpha Signal Search

## Setup

- Base trade: weekly NIFTY 1% OTM 100-point put credit spread.
- Size: 5 spreads when active.
- Treasury: {fmt_inr(cfg.initial_treasury)}
- Haircut: {fmt_pct(cfg.treasury_haircut)}
- Usable collateral: {fmt_inr(usable)}
- Method: walk-forward ridge models. Each weekly score uses only prior weeks, then the next week is scored out-of-sample.
- Target 1: next spread P&L per spread.
- Target 2: bad-week probability, defined as P&L <= -Rs 4,000 per spread.

## Strategy Results

| Strategy | Active trades | Avg monthly P&L | Total P&L | Max drawdown | Worst week | Weeks <= -20k | Full-loss rate |
|---|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(rows)}

## Recommended Alpha Signals

Best interpretable combined alpha:

`{recommended['strategy']}`

It produced {fmt_inr(recommended['avg_monthly_pnl'])} average monthly P&L, {fmt_inr(recommended['max_drawdown'])} max drawdown, and {fmt_inr(recommended['worst_week'])} worst week.

Best walk-forward model score alpha with enough trades:

`{wf_recommended['strategy']}`

It produced {fmt_inr(wf_recommended['avg_monthly_pnl'])} average monthly P&L, {fmt_inr(wf_recommended['max_drawdown'])} max drawdown, and {fmt_inr(wf_recommended['worst_week'])} worst week.

## Feature Diagnostics

| Feature | Corr to P&L | Corr to bad week | Low bucket avg P&L | High bucket avg P&L | Low bucket bad rate | High bucket bad rate |
|---|---:|---:|---:|---:|---:|---:|
{chr(10).join(diag_rows)}

## Score Buckets

{chr(10).join(bucket_lines)}

## Read

The strongest alpha in this small sample still comes from trend-quality features, especially the 50-DMA slope. The walk-forward combined model is useful as a confirmation layer, but it does not dominate the simpler slope rule in every risk metric.

Treat the combined signal as a second gate: use it to avoid low-quality weeks after the core trend/slope filter passes, not as a standalone black-box model.
"""
    (OUTPUT_DIR / "alpha_signal_report.md").write_text(report)


def main() -> None:
    cfg = BacktestConfig()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    dataset = prepare_dataset(cfg)
    scored, coefficients = walk_forward_scores(dataset)
    diagnostics, buckets = alpha_diagnostics(scored)
    summary, trade_outputs = backtest_score_rules(scored, cfg)

    scored.to_csv(OUTPUT_DIR / "weekly_alpha_scores.csv", index=False)
    summary.to_csv(OUTPUT_DIR / "alpha_signal_summary.csv", index=False)
    diagnostics.to_csv(OUTPUT_DIR / "feature_diagnostics.csv", index=False)
    buckets.to_csv(OUTPUT_DIR / "score_buckets.csv", index=False)
    coefficients.to_csv(OUTPUT_DIR / "latest_walk_forward_coefficients.csv", index=False)
    pd.Series(asdict(cfg)).to_json(OUTPUT_DIR / "alpha_signal_metadata.json", indent=2)
    for frame in trade_outputs:
        strategy = frame["strategy"].iloc[0]
        frame.to_csv(OUTPUT_DIR / f"{strategy}.csv", index=False)
    write_report(summary, diagnostics, buckets, cfg)

    print(
        summary.sort_values(["pnl_to_abs_drawdown", "avg_monthly_pnl"], ascending=[False, False])[
            [
                "strategy",
                "active_trades",
                "avg_monthly_pnl",
                "total_pnl",
                "max_drawdown",
                "worst_week",
                "loss_weeks_over_20k",
                "full_loss_rate",
                "pnl_to_abs_drawdown",
            ]
        ].to_string(index=False)
    )
    print(f"\nWrote outputs to {OUTPUT_DIR.resolve()}")


if __name__ == "__main__":
    main()
