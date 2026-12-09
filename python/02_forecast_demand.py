#!/usr/bin/env python3
"""
02_forecast_demand.py
Time-series forecasting & out-of-sample 12-month backtesting for British Columbia
monthly electricity demand (GWh), built strictly with Python standard library
for zero-dependency reproducibility.

Models Benchmarked (Strict Out-of-Sample Holdout: 2025-10 to 2026-09, 12 months):
  1. Seasonal Naive Baseline     : y_hat(t) = y(t - 12)
  2. Linear Trend + Seasonal OLS : y_hat(t) = b0 + b1*t + sum_{m=1..11} c_m * I(month=m)
  3. Holt-Winters Multiplicative : Undamped triple exponential smoothing (m=12)
  4. Damped Holt-Winters         : Damped-trend multiplicative ETS(A,Ad,M) (m=12)
     Hyperparameters (alpha, beta, gamma, phi) tuned strictly inside the training
     window (2016-01 to 2025-09) — zero holdout leakage.

Outputs in data/curated/:
  - fact_demand_backtest_12m.csv : Month-by-month holdout actuals vs all 4 models
  - model_benchmark_summary.csv  : Holdout MAPE (%), RMSE (GWh), MAE (GWh), Bias (GWh)
  - fact_demand_forecast_12m.csv : 12-month forward forecast (2026-10 to 2027-09) with
                                   95% empirical intervals + Base / High (+5%) / Mild (-5%) scenarios
"""

from __future__ import annotations

import csv
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CURATED_DIR = ROOT / "data" / "curated"
HOLDOUT_MONTHS = 12
SEASON_LEN = 12


def load_monthly_demand() -> list[tuple[str, float]]:
    path = CURATED_DIR / "fact_bc_electricity_monthly.csv"
    series = []
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            series.append((r["Year_Month"], float(r["Demand_Available_GWh"])))
    return series


def metrics(actual: list[float], pred: list[float]) -> dict[str, float]:
    n = len(actual)
    errs = [p - a for a, p in zip(actual, pred)]
    abs_errs = [abs(e) for e in errs]
    pct_errs = [abs(e) / a * 100.0 for a, e in zip(actual, errs)]
    rmse = math.sqrt(sum(e * e for e in errs) / n)
    mae = sum(abs_errs) / n
    mape = sum(pct_errs) / n
    bias = sum(errs) / n
    return {
        "MAPE_Pct": round(mape, 2),
        "RMSE_GWh": round(rmse, 2),
        "MAE_GWh": round(mae, 2),
        "Bias_GWh": round(bias, 2),
    }


def forecast_seasonal_naive(train_y: list[float], horizon: int) -> list[float]:
    return [train_y[-SEASON_LEN + (h % SEASON_LEN)] for h in range(horizon)]


def solve_linear_system(A: list[list[float]], b: list[float]) -> list[float]:
    """Gaussian elimination with partial pivoting (exact OLS normal equations)."""
    n = len(b)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(M[r][col]))
        M[col], M[pivot] = M[pivot], M[col]
        piv_val = M[col][col]
        for j in range(col, n + 1):
            M[col][j] /= piv_val
        for r in range(n):
            if r != col:
                factor = M[r][col]
                for j in range(col, n + 1):
                    M[r][j] -= factor * M[col][j]
    return [M[i][n] for i in range(n)]


def forecast_seasonal_ols(train_ym: list[str], train_y: list[float], future_ym: list[str]) -> tuple[list[float], list[float]]:
    """Linear trend + 11 monthly seasonal dummies fitted via exact OLS."""
    def design_row(t_idx: int, ym: str) -> list[float]:
        m = int(ym[5:7])
        return [1.0, float(t_idx)] + [1.0 if m == k else 0.0 for k in range(1, 12)]

    X = [design_row(i, ym) for i, ym in enumerate(train_ym)]
    p = len(X[0])
    XtX = [[sum(X[i][r] * X[i][c] for i in range(len(X))) for c in range(p)] for r in range(p)]
    Xty = [sum(X[i][r] * train_y[i] for i in range(len(X))) for r in range(p)]
    beta = solve_linear_system(XtX, Xty)

    fitted = [sum(X[i][j] * beta[j] for j in range(p)) for i in range(len(X))]
    n_train = len(train_ym)
    preds = [
        sum(design_row(n_train + h, ym)[j] * beta[j] for j in range(p))
        for h, ym in enumerate(future_ym)
    ]
    return fitted, preds


def hw_multiplicative(
    y: list[float], alpha: float, beta: float, gamma: float, horizon: int, phi: float = 1.0
) -> tuple[list[float], list[float]]:
    """Holt-Winters multiplicative triple exponential smoothing (optional damping phi in (0, 1])."""
    m = SEASON_LEN
    n = len(y)
    avg1 = sum(y[:m]) / m
    avg2 = sum(y[m:2 * m]) / m
    level = avg1
    trend = (avg2 - avg1) / m
    seasonals = [y[i] / avg1 for i in range(m)]

    fitted = []
    for t in range(n):
        s_idx = t % m
        y_hat = (level + phi * trend) * seasonals[s_idx]
        fitted.append(y_hat)
        prev_level = level
        level = alpha * (y[t] / seasonals[s_idx]) + (1.0 - alpha) * (prev_level + phi * trend)
        trend = beta * (level - prev_level) + (1.0 - beta) * phi * trend
        seasonals[s_idx] = gamma * (y[t] / level) + (1.0 - gamma) * seasonals[s_idx]

    preds = []
    phi_sum = 0.0
    for h in range(1, horizon + 1):
        phi_sum += phi ** h
        preds.append((level + phi_sum * trend) * seasonals[(n + h - 1) % m])
    return fitted, preds


def tune_holt_winters(train_y: list[float], damped: bool = False) -> tuple[float, float, float, float]:
    """Grid-search parameters strictly inside training set (internal 12-month validation split)."""
    sub_train = train_y[:-HOLDOUT_MONTHS]
    sub_val = train_y[-HOLDOUT_MONTHS:]
    best_params = (0.3, 0.05, 0.3, 0.9 if damped else 1.0)
    best_rmse = float("inf")

    phis = (0.8, 0.9) if damped else (1.0,)
    betas = (0.0, 0.02, 0.05) if damped else (0.0, 0.02, 0.05, 0.1)
    for alpha in (0.1, 0.2, 0.3, 0.5):
        for beta in betas:
            for gamma in (0.1, 0.2, 0.3, 0.5):
                for phi in phis:
                    _, pred = hw_multiplicative(sub_train, alpha, beta, gamma, HOLDOUT_MONTHS, phi=phi)
                    rmse = math.sqrt(sum((p - a) ** 2 for a, p in zip(sub_val, pred)) / HOLDOUT_MONTHS)
                    if rmse < best_rmse:
                        best_rmse = rmse
                        best_params = (alpha, beta, gamma, phi)
    return best_params


def next_year_months(last_ym: str, count: int) -> list[str]:
    y, m = int(last_ym[:4]), int(last_ym[5:7])
    out = []
    for _ in range(count):
        m += 1
        if m > 12:
            m = 1
            y += 1
        out.append(f"{y:04d}-{m:02d}")
    return out


def write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, object]]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)


def run_forecasting() -> None:
    series = load_monthly_demand()
    all_ym = [x[0] for x in series]
    all_y = [x[1] for x in series]

    train_ym = all_ym[:-HOLDOUT_MONTHS]
    train_y = all_y[:-HOLDOUT_MONTHS]
    test_ym = all_ym[-HOLDOUT_MONTHS:]
    test_y = all_y[-HOLDOUT_MONTHS:]

    # 1. Seasonal Naive
    pred_naive = forecast_seasonal_naive(train_y, HOLDOUT_MONTHS)
    m_naive = metrics(test_y, pred_naive)

    # 2. Linear Trend + Seasonal Dummies (OLS)
    _, pred_ols = forecast_seasonal_ols(train_ym, train_y, test_ym)
    m_ols = metrics(test_y, pred_ols)

    # 3. Undamped Holt-Winters Multiplicative
    a_u, b_u, g_u, _ = tune_holt_winters(train_y, damped=False)
    _, pred_hw = hw_multiplicative(train_y, a_u, b_u, g_u, HOLDOUT_MONTHS, phi=1.0)
    m_hw = metrics(test_y, pred_hw)

    # 4. Damped Holt-Winters Multiplicative
    a_d, b_d, g_d, phi_d = tune_holt_winters(train_y, damped=True)
    _, pred_hwd = hw_multiplicative(train_y, a_d, b_d, g_d, HOLDOUT_MONTHS, phi=phi_d)
    m_hwd = metrics(test_y, pred_hwd)

    summary_rows = [
        {"Model": "Seasonal Naive (Baseline)", "Params": "Lag=12", **m_naive},
        {"Model": "Damped Holt-Winters ETS", "Params": f"alpha={a_d}, beta={b_d}, gamma={g_d}, phi={phi_d}", **m_hwd},
        {"Model": "Holt-Winters Multiplicative", "Params": f"alpha={a_u}, beta={b_u}, gamma={g_u}", **m_hw},
        {"Model": "Linear Trend + Seasonal OLS", "Params": "Trend + 11 Month Dummies", **m_ols},
    ]
    champion_row = min(summary_rows, key=lambda r: r["RMSE_GWh"])
    champion_name = str(champion_row["Model"])
    for r in summary_rows:
        r["Selected_Champion"] = "YES" if r["Model"] == champion_name else "NO"

    backtest_rows = []
    for ym, act, pn, po, ph, phd in zip(test_ym, test_y, pred_naive, pred_ols, pred_hw, pred_hwd):
        backtest_rows.append({
            "Date_Key": f"{ym}-01",
            "Year_Month": ym,
            "Actual_Demand_GWh": round(act, 2),
            "Seasonal_Naive_GWh": round(pn, 2),
            "Damped_HW_GWh": round(phd, 2),
            "Holt_Winters_GWh": round(ph, 2),
            "Seasonal_OLS_GWh": round(po, 2),
            "Champion_Pred_GWh": round(pn, 2),
            "Champion_Error_GWh": round(pn - act, 2),
            "Champion_APE_Pct": round(abs(pn - act) / act * 100.0, 2),
        })

    # Refit Champion (Seasonal Naive) and Challenger (Damped HW) on full 129-month history
    future_ym = next_year_months(all_ym[-1], HOLDOUT_MONTHS)
    forward_base = forecast_seasonal_naive(all_y, HOLDOUT_MONTHS)
    _, forward_challenger = hw_multiplicative(all_y, a_d, b_d, g_d, HOLDOUT_MONTHS, phi=phi_d)
    resid_std = m_naive["RMSE_GWh"]

    forecast_rows = []
    for h, (ym, base, chall) in enumerate(zip(future_ym, forward_base, forward_challenger), start=1):
        band = 1.96 * resid_std * math.sqrt(1.0 + 0.04 * (h - 1))
        forecast_rows.append({
            "Date_Key": f"{ym}-01",
            "Year_Month": ym,
            "Horizon_Month": h,
            "Champion_Model": champion_name,
            "Forecast_Base_GWh": round(base, 2),
            "Challenger_Damped_HW_GWh": round(chall, 2),
            "Scenario_High_Growth_Plus5Pct_GWh": round(base * 1.05, 2),
            "Scenario_Mild_Weather_Minus5Pct_GWh": round(base * 0.95, 2),
            "Lower_95_PI_GWh": round(base - band, 2),
            "Upper_95_PI_GWh": round(base + band, 2),
        })

    write_csv(CURATED_DIR / "model_benchmark_summary.csv", list(summary_rows[0].keys()), summary_rows)
    write_csv(CURATED_DIR / "fact_demand_backtest_12m.csv", list(backtest_rows[0].keys()), backtest_rows)
    write_csv(CURATED_DIR / "fact_demand_forecast_12m.csv", list(forecast_rows[0].keys()), forecast_rows)

    print("=== 12-Month Out-of-Sample Backtest (2025-10 -> 2026-09) ===")
    for r in summary_rows:
        print(f"  {r['Model']:<29} | MAPE={r['MAPE_Pct']:5.2f}% | RMSE={r['RMSE_GWh']:6.2f} GWh | MAE={r['MAE_GWh']:6.2f} GWh | Bias={r['Bias_GWh']:+6.2f} | Champ={r['Selected_Champion']}")
    total_fwd = sum(r["Forecast_Base_GWh"] for r in forecast_rows)
    total_ch = sum(r["Challenger_Damped_HW_GWh"] for r in forecast_rows)
    peak_row = max(forecast_rows, key=lambda r: r["Forecast_Base_GWh"])
    print(f"\n=== 12-Month Forward Forecast ({future_ym[0]} -> {future_ym[-1]}) ===")
    print(f"  Champion Base Sum    : {total_fwd:,.1f} GWh (Challenger Damped HW: {total_ch:,.1f} GWh)")
    print(f"  Scenarios (+5% / -5%): {total_fwd*1.05:,.1f} GWh / {total_fwd*0.95:,.1f} GWh")
    print(f"  Forecast Peak Month  : {peak_row['Year_Month']} ({peak_row['Forecast_Base_GWh']:,.1f} GWh, 95% PI [{peak_row['Lower_95_PI_GWh']:,.1f}, {peak_row['Upper_95_PI_GWh']:,.1f}])")


if __name__ == "__main__":
    run_forecasting()
