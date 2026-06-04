from pathlib import Path

import pandas as pd

from livermore_nq.etf_data import merge_etf_history, parse_haoetf_history


def test_parse_haoetf_history_extracts_close_nav_and_premium_rate():
    html = """
    历史数据
    日期 收盘价 T-1日净值 T-1日估值 估值误差 T-1日溢价率 份额(万份)
    2026-06-03 2.299 2.0870 2.0865 -0.02% 10.16% 0
    2026-06-02 2.343 2.0764 2.0760 -0.02% 12.84% 946611
    最新估值：指T-1日估值
    """

    frame = parse_haoetf_history(html)

    assert list(frame.columns) == ["Date", "Close", "NAV", "PremiumRate"]
    assert frame["Date"].dt.strftime("%Y-%m-%d").tolist() == ["2026-06-02", "2026-06-03"]
    assert frame["Close"].tolist() == [2.343, 2.299]
    assert frame["NAV"].tolist() == [2.0764, 2.0870]
    assert frame["PremiumRate"].round(4).tolist() == [0.1284, 0.1016]


def test_parse_haoetf_history_extracts_rows_from_html_table_cells():
    html = """
    <tr>
      <td>2026-06-03</td>
      <td>2.299</td>
      <td>2.0870</td>
      <td>2.0865</td>
      <td>-0.02%</td>
      <td class="text-danger">10.16%</td>
    </tr>
    """

    frame = parse_haoetf_history(html)

    assert frame.iloc[0]["Date"].strftime("%Y-%m-%d") == "2026-06-03"
    assert frame.iloc[0]["Close"] == 2.299
    assert frame.iloc[0]["NAV"] == 2.0870
    assert round(frame.iloc[0]["PremiumRate"], 4) == 0.1016


def test_merge_etf_history_deduplicates_by_date_and_prefers_new_rows(tmp_path: Path):
    existing_path = tmp_path / "513100_etf.csv"
    existing_path.write_text(
        "Date,Close,NAV,PremiumRate\n"
        "2026-06-01,2.3650,2.0646,0.1455\n"
        "2026-06-02,2.3000,2.0700,0.1111\n",
        encoding="utf-8",
    )
    new_frame = pd.DataFrame(
        {
            "Date": pd.to_datetime(["2026-06-02", "2026-06-03"]),
            "Close": [2.343, 2.299],
            "NAV": [2.0764, 2.0870],
            "PremiumRate": [0.1284, 0.1016],
        }
    )

    merged = merge_etf_history(existing_path, new_frame)

    assert merged["Date"].dt.strftime("%Y-%m-%d").tolist() == [
        "2026-06-01",
        "2026-06-02",
        "2026-06-03",
    ]
    assert merged.loc[merged["Date"].dt.strftime("%Y-%m-%d") == "2026-06-02", "Close"].item() == 2.343
