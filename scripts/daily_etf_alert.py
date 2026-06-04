from pathlib import Path

import pandas as pd

from livermore_nq.alerts import build_etf_execution_metrics, build_operation_alert
from livermore_nq.backtest import run_backtest
from livermore_nq.data import download_market_data
from livermore_nq.etf_data import update_513100_etf_cache
from livermore_nq.signals import build_livermore_signals


def main() -> None:
    project_root = Path(__file__).resolve().parents[1]
    processed_dir = project_root / "data" / "processed"
    reports_dir = project_root / "reports"
    processed_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)

    market = download_market_data(start="2000-01-01", cache_dir=project_root / "data" / "raw")
    signals = build_livermore_signals(market)
    result = run_backtest(signals, price_col="NQ_Close", weight_col="target_weight")

    frame = result.frame.reset_index().rename(columns={"index": "Date"})
    etf_data_path = project_root / "data" / "raw" / "513100_etf.csv"
    try:
        update_513100_etf_cache(etf_data_path)
    except Exception as exc:
        print(f"ETF data refresh failed; using local cache if available: {exc}")

    etf_metrics = None
    if etf_data_path.exists():
        etf_frame = pd.read_csv(etf_data_path, parse_dates=["Date"])
        etf_metrics = build_etf_execution_metrics(etf_frame)

    alert = build_operation_alert(
        frame,
        execution_name="国泰纳斯达克100ETF",
        execution_code="513100.SH",
        etf_metrics=etf_metrics,
    )

    alert_row = pd.DataFrame(
        [
            {
                "signal_date": alert.signal_date.date(),
                "execution_name": alert.execution_name,
                "execution_code": alert.execution_code,
                "action": alert.action,
                "previous_weight": alert.previous_weight,
                "target_weight": alert.target_weight,
                "nq_close": alert.nq_close,
                "risk_state": alert.risk_state,
                "entry_signal": alert.entry_signal,
                "exit_signal": alert.exit_signal,
                "reduce_signal": alert.reduce_signal,
                "etf_close": alert.etf_metrics.close if alert.etf_metrics else None,
                "etf_price_change_rate": alert.etf_metrics.price_change_rate if alert.etf_metrics else None,
                "etf_premium_rate": alert.etf_metrics.premium_rate if alert.etf_metrics else None,
                "etf_previous_premium_rate": (
                    alert.etf_metrics.previous_premium_rate if alert.etf_metrics else None
                ),
                "etf_premium_change": alert.etf_metrics.premium_change if alert.etf_metrics else None,
                "etf_premium_trend": alert.etf_metrics.premium_trend if alert.etf_metrics else None,
                "etf_trend_context": alert.etf_metrics.trend_context if alert.etf_metrics else None,
            }
        ]
    )
    alert_row.to_csv(processed_dir / "daily_etf_alert.csv", index=False)
    (reports_dir / "daily_etf_alert.txt").write_text(alert.message + "\n", encoding="utf-8")

    print(alert.message)


if __name__ == "__main__":
    main()
