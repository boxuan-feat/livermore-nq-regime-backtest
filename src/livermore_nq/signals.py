import numpy as np
import pandas as pd

from livermore_nq.indicators import (
    average_true_range,
    moving_average,
    prior_rolling_high,
    prior_rolling_low,
)


def build_livermore_signals(
    market: pd.DataFrame,
    breakout_window: int = 55,
    short_low_window: int = 20,
    long_low_window: int = 55,
    fast_ma: int = 50,
    slow_ma: int = 200,
    vix_limit: float = 25.0,
    severe_vix_limit: float = 35.0,
) -> pd.DataFrame:
    required = {"NQ_Close", "NQ_High", "NQ_Low", "ES_Close", "VIX_Close"}
    missing = required - set(market.columns)
    if missing:
        raise ValueError(f"Missing required market columns: {sorted(missing)}")

    out = market.copy()
    out["NQ_MA50"] = moving_average(out["NQ_Close"], fast_ma)
    out["NQ_MA200"] = moving_average(out["NQ_Close"], slow_ma)
    out["ES_MA200"] = moving_average(out["ES_Close"], slow_ma)
    out["VIX_MA20"] = moving_average(out["VIX_Close"], 20)
    out["NQ_ATR14"] = average_true_range(out["NQ_High"], out["NQ_Low"], out["NQ_Close"], 14)
    out["NQ_55D_HIGH"] = prior_rolling_high(out["NQ_Close"], breakout_window)
    out["NQ_20D_LOW"] = prior_rolling_low(out["NQ_Close"], short_low_window)
    out["NQ_55D_LOW"] = prior_rolling_low(out["NQ_Close"], long_low_window)
    out["ES_20D_LOW"] = prior_rolling_low(out["ES_Close"], short_low_window)

    nq_trend = (out["NQ_Close"] > out["NQ_MA200"]) & (out["NQ_MA50"] > out["NQ_MA200"])
    nq_breakout = out["NQ_Close"] > out["NQ_55D_HIGH"]
    es_confirm = (out["ES_Close"] > out["ES_MA200"]) & (out["ES_Close"] > out["ES_20D_LOW"])
    vix_confirm = (out["VIX_Close"] < vix_limit) & (out["VIX_Close"] <= out["VIX_MA20"])

    out["entry_signal"] = (nq_trend & nq_breakout & es_confirm & vix_confirm).fillna(False)

    defensive = (
        (out["NQ_Close"] < out["NQ_MA200"])
        | (out["ES_Close"] < out["ES_MA200"])
        | (out["VIX_Close"] >= vix_limit)
    )
    aggressive = nq_trend & es_confirm & (out["VIX_Close"] < 20)
    out["risk_state"] = np.select(
        [defensive.fillna(False), aggressive.fillna(False)],
        ["defensive", "aggressive"],
        default="cautious",
    )

    out["exit_signal"] = (
        (out["NQ_Close"] < out["NQ_55D_LOW"])
        | (out["NQ_Close"] < out["NQ_MA200"])
        | (out["ES_Close"] < out["ES_MA200"])
        | (out["VIX_Close"] > severe_vix_limit)
    ).fillna(False)

    out["reduce_signal"] = (
        (out["VIX_Close"] > vix_limit)
        | (out["ES_Close"] < moving_average(out["ES_Close"], fast_ma))
        | (out["NQ_Close"] < moving_average(out["NQ_Close"], 20))
    ).fillna(False)

    out["target_weight"] = _position_path(out)
    return out


def _position_path(signals: pd.DataFrame) -> pd.Series:
    weights: list[float] = []
    weight = 0.0
    entry_price: float | None = None
    last_add_price: float | None = None
    peak_price: float | None = None

    for _, row in signals.iterrows():
        close = float(row["NQ_Close"])
        atr = row["NQ_ATR14"]
        peak_price = close if peak_price is None else max(peak_price, close)
        drawdown_from_peak = 0.0 if peak_price == 0 else close / peak_price - 1.0

        if bool(row["exit_signal"]) or drawdown_from_peak <= -0.12:
            weight = 0.0
            entry_price = None
            last_add_price = None
            peak_price = None
        elif weight == 0.0 and bool(row["entry_signal"]):
            weight = 0.3
            entry_price = close
            last_add_price = close
            peak_price = close
        elif weight > 0.0:
            if bool(row["reduce_signal"]):
                weight = max(0.0, round(weight - 0.2, 10))
            elif pd.notna(atr) and last_add_price is not None and close >= last_add_price + 1.5 * float(atr):
                if bool(row["entry_signal"]) or row["risk_state"] == "aggressive":
                    weight = min(1.0, round(weight + 0.2, 10))
                    last_add_price = close

            if entry_price is not None and close < entry_price * 0.92:
                weight = 0.0
                entry_price = None
                last_add_price = None
                peak_price = None

        weights.append(weight)

    return pd.Series(weights, index=signals.index, name="target_weight")
