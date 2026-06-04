import pandas as pd

from livermore_nq.alerts import (
    build_etf_execution_metrics,
    build_operation_alert,
    classify_weight_change,
)


def test_classify_weight_change_for_etf_operations():
    assert classify_weight_change(0.0, 0.3) == "buy"
    assert classify_weight_change(0.3, 0.5) == "add"
    assert classify_weight_change(0.5, 0.3) == "reduce"
    assert classify_weight_change(0.3, 0.0) == "exit"
    assert classify_weight_change(0.3, 0.3) == "hold"


def test_build_operation_alert_uses_last_two_signal_rows():
    frame = pd.DataFrame(
        {
            "Date": pd.to_datetime(["2026-06-02", "2026-06-03"]),
            "NQ_Close": [21000.0, 21200.0],
            "target_weight": [0.3, 0.5],
            "risk_state": ["cautious", "aggressive"],
            "entry_signal": [False, True],
            "exit_signal": [False, False],
            "reduce_signal": [False, False],
        }
    )

    alert = build_operation_alert(frame, execution_name="国泰纳斯达克100ETF", execution_code="513100.SH")

    assert alert.action == "add"
    assert alert.execution_code == "513100.SH"
    assert alert.previous_weight == 0.3
    assert alert.target_weight == 0.5
    assert "国泰纳斯达克100ETF" in alert.message
    assert "加仓" in alert.message


def test_etf_execution_metrics_reports_daily_premium_change_and_trend_context():
    frame = pd.DataFrame(
        {
            "Date": pd.to_datetime(["2026-06-02", "2026-06-03"]),
            "Close": [1.20, 1.25],
            "NAV": [1.18, 1.20],
        }
    )

    metrics = build_etf_execution_metrics(frame)

    assert round(metrics.price_change_rate, 6) == round(1.25 / 1.20 - 1, 6)
    assert round(metrics.premium_rate, 6) == round(1.25 / 1.20 - 1, 6)
    assert round(metrics.premium_change, 6) == round((1.25 / 1.20 - 1) - (1.20 / 1.18 - 1), 6)
    assert metrics.premium_trend == "widening"
    assert "价格上涨且溢价扩大" in metrics.trend_context


def test_operation_alert_includes_etf_premium_change_context():
    signal_frame = pd.DataFrame(
        {
            "Date": pd.to_datetime(["2026-06-02", "2026-06-03"]),
            "NQ_Close": [21000.0, 21200.0],
            "target_weight": [0.3, 0.5],
            "risk_state": ["cautious", "aggressive"],
            "entry_signal": [False, True],
            "exit_signal": [False, False],
            "reduce_signal": [False, False],
        }
    )
    etf_frame = pd.DataFrame(
        {
            "Date": pd.to_datetime(["2026-06-02", "2026-06-03"]),
            "Close": [1.20, 1.25],
            "NAV": [1.18, 1.20],
        }
    )
    metrics = build_etf_execution_metrics(etf_frame)

    alert = build_operation_alert(signal_frame, etf_metrics=metrics)

    assert "当日溢价率" in alert.message
    assert "溢价变化" in alert.message
    assert "价格上涨且溢价扩大" in alert.message
