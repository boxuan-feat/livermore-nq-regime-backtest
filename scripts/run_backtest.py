from pathlib import Path

import pandas as pd

from livermore_nq.backtest import run_backtest
from livermore_nq.data import download_market_data
from livermore_nq.signals import build_livermore_signals


def main() -> None:
    project_root = Path(__file__).resolve().parents[1]
    processed_dir = project_root / "data" / "processed"
    processed_dir.mkdir(parents=True, exist_ok=True)

    market = download_market_data(start="2000-01-01", cache_dir=project_root / "data" / "raw")
    signals = build_livermore_signals(market)
    result = run_backtest(signals, price_col="NQ_Close", weight_col="target_weight")

    result.frame.to_csv(processed_dir / "backtest_frame.csv", index_label="Date")
    pd.Series(result.metrics, name="value").to_csv(processed_dir / "backtest_metrics.csv")

    print("Backtest metrics")
    for name, value in result.metrics.items():
        print(f"{name}: {value:.6f}" if isinstance(value, float) else f"{name}: {value}")


if __name__ == "__main__":
    main()
