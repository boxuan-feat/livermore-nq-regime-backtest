from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class BacktestResult:
    frame: pd.DataFrame
    metrics: dict[str, float]


def run_backtest(
    frame: pd.DataFrame,
    price_col: str = "NQ_Close",
    weight_col: str = "target_weight",
    periods_per_year: int = 252,
) -> BacktestResult:
    required = {price_col, weight_col}
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"Missing required backtest columns: {sorted(missing)}")

    out = frame.copy()
    out["asset_return"] = out[price_col].pct_change().fillna(0.0)
    out["strategy_return"] = out[weight_col].shift(1).fillna(0.0) * out["asset_return"]
    out["equity"] = (1.0 + out["strategy_return"]).cumprod()
    out["benchmark_equity"] = (1.0 + out["asset_return"]).cumprod()
    out["drawdown"] = out["equity"] / out["equity"].cummax() - 1.0

    total_return = float(out["equity"].iloc[-1] - 1.0)
    years = max(len(out) / periods_per_year, 1 / periods_per_year)
    annual_return = float(out["equity"].iloc[-1] ** (1 / years) - 1.0)
    volatility = float(out["strategy_return"].std(ddof=0) * np.sqrt(periods_per_year))
    sharpe = float(annual_return / volatility) if volatility else 0.0
    max_drawdown = float(out["drawdown"].min())
    trades = int(((out[weight_col] > 0) & (out[weight_col].shift(1).fillna(0) == 0)).sum())
    active_returns = out.loc[out[weight_col].shift(1).fillna(0) > 0, "strategy_return"]
    win_rate = float((active_returns > 0).mean()) if len(active_returns) else 0.0

    metrics = {
        "total_return": round(total_return, 10),
        "annual_return": annual_return,
        "volatility": volatility,
        "sharpe": sharpe,
        "max_drawdown": max_drawdown,
        "trades": trades,
        "win_rate": win_rate,
    }
    return BacktestResult(frame=out, metrics=metrics)
