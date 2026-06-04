import pandas as pd

from livermore_nq.backtest import run_backtest


def test_backtest_uses_yesterday_weight_for_today_return():
    dates = pd.date_range("2024-01-01", periods=4, freq="B")
    frame = pd.DataFrame(
        {
            "NQ_Close": [100.0, 110.0, 121.0, 108.9],
            "target_weight": [0.0, 1.0, 1.0, 0.0],
        },
        index=dates,
    )

    result = run_backtest(frame, price_col="NQ_Close", weight_col="target_weight")

    assert result.frame.loc[dates[1], "strategy_return"] == 0.0
    assert round(result.frame.loc[dates[2], "strategy_return"], 6) == 0.1
    assert round(result.frame.loc[dates[3], "strategy_return"], 6) == -0.1
    assert result.metrics["total_return"] == -0.01


def test_backtest_reports_drawdown_and_trade_count():
    dates = pd.date_range("2024-01-01", periods=6, freq="B")
    frame = pd.DataFrame(
        {
            "NQ_Close": [100.0, 105.0, 100.0, 110.0, 99.0, 120.0],
            "target_weight": [0.0, 1.0, 1.0, 0.0, 1.0, 0.0],
        },
        index=dates,
    )

    result = run_backtest(frame, price_col="NQ_Close", weight_col="target_weight")

    assert result.metrics["max_drawdown"] < 0
    assert result.metrics["trades"] == 2
