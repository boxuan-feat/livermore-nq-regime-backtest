# Livermore NQ Regime Backtest

Livermore-style trend-following research project for Nasdaq 100 futures using:

- `NQ=F` as the primary attack signal
- `ES=F` as broad-market confirmation
- `^VIX` as the volatility risk filter
- `QQQ` as an optional ETF execution proxy and benchmark

The project uses `uv` for dependency management and keeps the strategy logic in tested Python modules. The notebook is the research surface.

## Run

```bash
uv sync
uv run pytest
uv run jupyter notebook notebooks/livermore_nq_strategy.ipynb
```

To run the notebook headlessly:

```bash
uv run --extra notebook jupyter nbconvert --to notebook --execute notebooks/livermore_nq_strategy.ipynb --output executed_livermore_nq_strategy.ipynb
```

To run the backtest without notebook plotting dependencies:

```bash
uv run python scripts/run_backtest.py
```

## Strategy Summary

The model follows Jesse Livermore's core ideas: trade only when the market proves the trend, start with a probe position, add only to winners, and exit quickly when key points fail.

Long exposure is allowed when:

1. `NQ=F` closes above its 200-day moving average.
2. `NQ=F` 50-day moving average is above its 200-day moving average.
3. `NQ=F` breaks above its prior 55-day closing high.
4. `ES=F` closes above its 200-day moving average.
5. `ES=F` does not break its 20-day closing low.
6. `^VIX` is below 25 and not above its 20-day moving average.

Risk is reduced or removed when VIX rises, ES weakens, NQ loses short-term trend, or a Livermore key point fails.

## Data

Historical data is downloaded from Yahoo Finance through `yfinance` and cached under `data/raw/`. The notebook can refresh the cache.

If Yahoo Finance rate-limits `ES=F` or `^VIX`, the data loader can fall back to official Cboe CSVs:

- `SPX_CBOE.csv` as the broad-market confirmation proxy for `ES=F`
- `VIX_CBOE.csv` as the volatility filter proxy for `^VIX`

In this fallback mode the strategy still trades `NQ=F`; only the confirmation and volatility inputs are proxied.

## Disclaimer

This is a research project, not financial advice. Futures and options involve substantial risk.
