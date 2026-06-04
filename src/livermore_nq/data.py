from pathlib import Path

import pandas as pd
import yfinance as yf


DEFAULT_TICKERS = {
    "NQ": "NQ=F",
    "ES": "ES=F",
    "VIX": "^VIX",
    "QQQ": "QQQ",
}


def download_market_data(
    start: str = "2000-01-01",
    end: str | None = None,
    cache_dir: str | Path = "data/raw",
    refresh: bool = False,
) -> pd.DataFrame:
    cache_path = Path(cache_dir)
    cache_path.mkdir(parents=True, exist_ok=True)
    frames: list[pd.DataFrame] = []

    for label, ticker in DEFAULT_TICKERS.items():
        file_path = cache_path / f"{label}.csv"
        if file_path.exists() and not refresh:
            data = pd.read_csv(file_path, parse_dates=["Date"], index_col="Date")
        else:
            try:
                data = yf.download(
                    ticker,
                    start=start,
                    end=end,
                    auto_adjust=False,
                    progress=False,
                    threads=False,
                )
            except Exception:
                data = pd.DataFrame()
            if data.empty:
                fallback = _load_cboe_fallback(label, cache_path)
                if fallback is None:
                    if label == "QQQ":
                        continue
                    raise RuntimeError(
                        f"No data downloaded for {ticker}. Yahoo may be rate-limited; "
                        "retry later or provide a cached CSV in data/raw."
                    )
                data = fallback
            else:
                if isinstance(data.columns, pd.MultiIndex):
                    data.columns = data.columns.get_level_values(0)
                data.to_csv(file_path, index_label="Date")

        renamed = data.rename(
            columns={
                "Open": f"{label}_Open",
                "High": f"{label}_High",
                "Low": f"{label}_Low",
                "Close": f"{label}_Close",
                "Adj Close": f"{label}_Adj_Close",
                "Volume": f"{label}_Volume",
            }
        )
        frames.append(renamed[[column for column in renamed.columns if column.startswith(f"{label}_")]])

    combined = pd.concat(frames, axis=1).sort_index()
    needed = ["NQ_Close", "NQ_High", "NQ_Low", "ES_Close", "VIX_Close"]
    return combined.dropna(subset=needed)


def _load_cboe_fallback(label: str, cache_path: Path) -> pd.DataFrame | None:
    if label == "VIX":
        file_path = cache_path / "VIX_CBOE.csv"
        if not file_path.exists():
            return None
        data = pd.read_csv(file_path, parse_dates=["DATE"])
        data = data.rename(
            columns={
                "DATE": "Date",
                "OPEN": "Open",
                "HIGH": "High",
                "LOW": "Low",
                "CLOSE": "Close",
            }
        )
        return data.set_index("Date").sort_index()

    if label == "ES":
        file_path = cache_path / "SPX_CBOE.csv"
        if not file_path.exists():
            return None
        data = pd.read_csv(file_path, parse_dates=["DATE"])
        data = data.rename(columns={"DATE": "Date", "SPX": "Close"})
        data["Open"] = data["Close"]
        data["High"] = data["Close"]
        data["Low"] = data["Close"]
        data["Volume"] = 0
        return data.set_index("Date").sort_index()

    return None
