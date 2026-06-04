from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen
import re
import subprocess

import pandas as pd


HAOETF_513100_URL = "https://www.haoetf.com/qdii/513100"
HISTORY_ROW_PATTERN = re.compile(
    r"(?P<date>\d{4}-\d{2}-\d{2})\s+"
    r"(?P<close>\d+(?:\.\d+)?)\s+"
    r"(?P<nav>\d+(?:\.\d+)?)\s+"
    r"(?P<estimate>\d+(?:\.\d+)?)\s+"
    r"(?P<estimate_error>[+-]?\d+(?:\.\d+)?)%\s+"
    r"(?P<premium>[+-]?\d+(?:\.\d+)?)%"
)


def fetch_haoetf_html(url: str = HAOETF_513100_URL, timeout: int = 30, attempts: int = 3) -> str:
    request = Request(
        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0 Safari/537.36"
            )
        },
    )
    last_error: Exception | None = None
    for _ in range(attempts):
        try:
            with urlopen(request, timeout=timeout) as response:
                return response.read().decode("utf-8", errors="replace")
        except (TimeoutError, URLError) as exc:
            last_error = exc

    try:
        completed = subprocess.run(
            ["curl", "-L", "--max-time", str(timeout), "--silent", "--show-error", url],
            check=True,
            capture_output=True,
            text=True,
        )
        return completed.stdout
    except (OSError, subprocess.CalledProcessError) as exc:
        if last_error is not None:
            raise RuntimeError(f"Failed to fetch HaoETF with urllib and curl fallback: {last_error}; {exc}") from exc
        raise


def parse_haoetf_history(html: str) -> pd.DataFrame:
    text = _html_to_text(html)
    rows = []
    for match in HISTORY_ROW_PATTERN.finditer(text):
        rows.append(
            {
                "Date": pd.Timestamp(match.group("date")),
                "Close": float(match.group("close")),
                "NAV": float(match.group("nav")),
                "PremiumRate": float(match.group("premium")) / 100.0,
            }
        )
    if not rows:
        raise ValueError("No 513100 ETF history rows found in HaoETF response.")

    return pd.DataFrame(rows).drop_duplicates(subset=["Date"], keep="last").sort_values("Date").reset_index(drop=True)


def merge_etf_history(path: str | Path, new_frame: pd.DataFrame) -> pd.DataFrame:
    path = Path(path)
    frames = []
    if path.exists():
        frames.append(pd.read_csv(path, parse_dates=["Date"]))
    frames.append(_normalize_etf_frame(new_frame))

    merged = (
        pd.concat(frames, ignore_index=True)
        .drop_duplicates(subset=["Date"], keep="last")
        .sort_values("Date")
        .reset_index(drop=True)
    )
    return merged[["Date", "Close", "NAV", "PremiumRate"]]


def update_513100_etf_cache(path: str | Path, url: str = HAOETF_513100_URL) -> pd.DataFrame:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fetched = parse_haoetf_history(fetch_haoetf_html(url=url))
    merged = merge_etf_history(path, fetched)
    merged.to_csv(path, index=False, date_format="%Y-%m-%d")
    return merged


def _normalize_etf_frame(frame: pd.DataFrame) -> pd.DataFrame:
    required = {"Date", "Close", "NAV", "PremiumRate"}
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"Missing required ETF cache columns: {sorted(missing)}")

    out = frame.copy()
    out["Date"] = pd.to_datetime(out["Date"])
    out["Close"] = out["Close"].astype(float)
    out["NAV"] = out["NAV"].astype(float)
    out["PremiumRate"] = out["PremiumRate"].astype(float)
    return out[["Date", "Close", "NAV", "PremiumRate"]]


def _html_to_text(html: str) -> str:
    text = re.sub(r"<[^>]+>", " ", html)
    return re.sub(r"\s+", " ", text)
