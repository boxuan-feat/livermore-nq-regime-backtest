import pandas as pd

from livermore_nq.signals import build_livermore_signals


def test_livermore_entry_requires_prior_rolling_high_breakout():
    dates = pd.date_range("2024-01-01", periods=260, freq="B")
    nq = [100.0 + i * 0.1 for i in range(260)]
    es = [200.0 + i * 0.05 for i in range(260)]
    vix = [18.0 for _ in range(260)]
    frame = pd.DataFrame(
        {
            "NQ_Close": nq,
            "NQ_High": [x + 1 for x in nq],
            "NQ_Low": [x - 1 for x in nq],
            "ES_Close": es,
            "VIX_Close": vix,
        },
        index=dates,
    )

    signals = build_livermore_signals(frame)

    assert signals.loc[dates[198], "entry_signal"] == False
    assert signals.loc[dates[255], "entry_signal"] == True
    first_entry_date = signals.index[signals["target_weight"].gt(0)].min()
    assert signals.loc[first_entry_date, "target_weight"] == 0.3


def test_livermore_entry_is_blocked_by_vix_filter():
    dates = pd.date_range("2024-01-01", periods=260, freq="B")
    nq = [100.0 + i * 0.1 for i in range(260)]
    es = [200.0 + i * 0.05 for i in range(260)]
    vix = [18.0 for _ in range(240)] + [30.0 for _ in range(20)]
    frame = pd.DataFrame(
        {
            "NQ_Close": nq,
            "NQ_High": [x + 1 for x in nq],
            "NQ_Low": [x - 1 for x in nq],
            "ES_Close": es,
            "VIX_Close": vix,
        },
        index=dates,
    )

    signals = build_livermore_signals(frame)

    assert signals.loc[dates[255], "entry_signal"] == False
    assert signals.loc[dates[255], "risk_state"] == "defensive"
