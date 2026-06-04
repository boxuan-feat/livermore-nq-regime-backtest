from dataclasses import dataclass

import pandas as pd


ACTION_LABELS = {
    "buy": "买入/开仓",
    "add": "加仓",
    "reduce": "减仓",
    "exit": "清仓",
    "hold": "继续持有/无操作",
}


@dataclass(frozen=True)
class EtfExecutionMetrics:
    date: pd.Timestamp
    close: float
    nav: float | None
    price_change_rate: float
    premium_rate: float
    previous_premium_rate: float
    premium_change: float
    premium_trend: str
    trend_context: str


@dataclass(frozen=True)
class OperationAlert:
    signal_date: pd.Timestamp
    execution_name: str
    execution_code: str
    action: str
    previous_weight: float
    target_weight: float
    nq_close: float
    risk_state: str
    entry_signal: bool
    exit_signal: bool
    reduce_signal: bool
    etf_metrics: EtfExecutionMetrics | None
    message: str


def classify_weight_change(previous_weight: float, target_weight: float) -> str:
    if target_weight > previous_weight:
        return "buy" if previous_weight == 0.0 else "add"
    if target_weight < previous_weight:
        return "exit" if target_weight == 0.0 else "reduce"
    return "hold"


def build_etf_execution_metrics(frame: pd.DataFrame) -> EtfExecutionMetrics:
    required = {"Date", "Close"}
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"Missing required ETF columns: {sorted(missing)}")
    if "PremiumRate" not in frame.columns and "NAV" not in frame.columns:
        raise ValueError("ETF data must include either PremiumRate or NAV.")
    if len(frame) < 2:
        raise ValueError("At least two ETF rows are required to compute daily premium change.")

    rows = frame.sort_values("Date").tail(2).copy()
    if "PremiumRate" not in rows.columns:
        rows["PremiumRate"] = rows["Close"] / rows["NAV"] - 1.0

    previous = rows.iloc[0]
    latest = rows.iloc[1]
    close = float(latest["Close"])
    previous_close = float(previous["Close"])
    premium_rate = float(latest["PremiumRate"])
    previous_premium_rate = float(previous["PremiumRate"])
    premium_change = premium_rate - previous_premium_rate
    price_change_rate = close / previous_close - 1.0 if previous_close else 0.0
    premium_trend = _classify_premium_trend(premium_change)
    trend_context = _describe_trend_context(price_change_rate, premium_trend)

    nav = None
    if "NAV" in rows.columns and pd.notna(latest["NAV"]):
        nav = float(latest["NAV"])

    return EtfExecutionMetrics(
        date=pd.Timestamp(latest["Date"]),
        close=close,
        nav=nav,
        price_change_rate=price_change_rate,
        premium_rate=premium_rate,
        previous_premium_rate=previous_premium_rate,
        premium_change=premium_change,
        premium_trend=premium_trend,
        trend_context=trend_context,
    )


def build_operation_alert(
    frame: pd.DataFrame,
    execution_name: str = "国泰纳斯达克100ETF",
    execution_code: str = "513100.SH",
    etf_metrics: EtfExecutionMetrics | None = None,
) -> OperationAlert:
    required = {
        "Date",
        "NQ_Close",
        "target_weight",
        "risk_state",
        "entry_signal",
        "exit_signal",
        "reduce_signal",
    }
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"Missing required alert columns: {sorted(missing)}")
    if len(frame) < 2:
        raise ValueError("At least two signal rows are required to build an operation alert.")

    rows = frame.sort_values("Date").tail(2)
    previous = rows.iloc[0]
    latest = rows.iloc[1]
    previous_weight = float(previous["target_weight"])
    target_weight = float(latest["target_weight"])
    action = classify_weight_change(previous_weight, target_weight)

    message = _format_message(
        signal_date=pd.Timestamp(latest["Date"]),
        execution_name=execution_name,
        execution_code=execution_code,
        action=action,
        previous_weight=previous_weight,
        target_weight=target_weight,
        nq_close=float(latest["NQ_Close"]),
        risk_state=str(latest["risk_state"]),
        entry_signal=bool(latest["entry_signal"]),
        exit_signal=bool(latest["exit_signal"]),
        reduce_signal=bool(latest["reduce_signal"]),
        etf_metrics=etf_metrics,
    )

    return OperationAlert(
        signal_date=pd.Timestamp(latest["Date"]),
        execution_name=execution_name,
        execution_code=execution_code,
        action=action,
        previous_weight=previous_weight,
        target_weight=target_weight,
        nq_close=float(latest["NQ_Close"]),
        risk_state=str(latest["risk_state"]),
        entry_signal=bool(latest["entry_signal"]),
        exit_signal=bool(latest["exit_signal"]),
        reduce_signal=bool(latest["reduce_signal"]),
        etf_metrics=etf_metrics,
        message=message,
    )


def _format_message(
    signal_date: pd.Timestamp,
    execution_name: str,
    execution_code: str,
    action: str,
    previous_weight: float,
    target_weight: float,
    nq_close: float,
    risk_state: str,
    entry_signal: bool,
    exit_signal: bool,
    reduce_signal: bool,
    etf_metrics: EtfExecutionMetrics | None,
) -> str:
    action_label = ACTION_LABELS[action]
    reasons = []
    if entry_signal:
        reasons.append("入场条件成立")
    if exit_signal:
        reasons.append("退出条件触发")
    if reduce_signal:
        reasons.append("减仓条件触发")
    if not reasons:
        reasons.append("目标仓位未触发额外信号变化" if action == "hold" else "仓位路径发生变化")

    lines = [
        f"{execution_name} 日度操作提醒 - {signal_date.date()}",
        "",
        f"执行标的：{execution_name}（{execution_code}）",
        f"操作：{action_label}",
        f"NQ 收盘价：{nq_close:.2f}",
        f"昨日目标仓位：{previous_weight:.2f}",
        f"今日目标仓位：{target_weight:.2f}",
        f"风险状态：{risk_state}",
        f"原因：{'；'.join(reasons)}",
    ]
    if etf_metrics is not None:
        lines.extend(
            [
                "",
                f"ETF 收盘价：{etf_metrics.close:.4f}",
                f"ETF 当日涨跌：{_format_percent(etf_metrics.price_change_rate)}",
                f"当日溢价率：{_format_percent(etf_metrics.premium_rate)}",
                f"昨日溢价率：{_format_percent(etf_metrics.previous_premium_rate)}",
                f"溢价变化：{_format_signed_percent(etf_metrics.premium_change)}",
                f"溢价走势：{_premium_trend_label(etf_metrics.premium_trend)}",
                f"走势解释：{etf_metrics.trend_context}",
            ]
        )
    else:
        lines.extend(["", "ETF 溢价数据：未提供，无法判断当天溢价变化。"])
    lines.extend(
        [
            "",
            "说明：该提醒使用美股侧 NQ/ES/VIX 信号生成，国内 ETF 执行通常面对隔夜、汇率、溢价率和流动性差异。",
        ]
    )
    return "\n".join(lines)


def _classify_premium_trend(premium_change: float, tolerance: float = 0.0005) -> str:
    if premium_change > tolerance:
        return "widening"
    if premium_change < -tolerance:
        return "narrowing"
    return "flat"


def _describe_trend_context(price_change_rate: float, premium_trend: str) -> str:
    price_direction = "价格上涨" if price_change_rate > 0 else "价格下跌" if price_change_rate < 0 else "价格持平"
    if premium_trend == "widening":
        if price_change_rate > 0:
            return "价格上涨且溢价扩大，ETF 当天涨幅包含变贵因素，买入/加仓需要谨慎。"
        if price_change_rate < 0:
            return "价格下跌但溢价扩大，走势偏弱时仍在变贵，买入性价比下降。"
        return "价格持平但溢价扩大，ETF 估值相对净值变贵。"
    if premium_trend == "narrowing":
        if price_change_rate > 0:
            return "价格上涨但溢价收敛，涨势更多来自净值方向，追高压力相对缓和。"
        if price_change_rate < 0:
            return "价格下跌且溢价收敛，ETF 价格和估值溢价同步降温。"
        return "价格持平但溢价收敛，ETF 相对净值变得更便宜。"
    return f"{price_direction}且溢价基本持平，执行判断主要看策略目标仓位。"


def _premium_trend_label(premium_trend: str) -> str:
    return {
        "widening": "扩大",
        "narrowing": "收敛",
        "flat": "基本持平",
    }[premium_trend]


def _format_percent(value: float) -> str:
    return f"{value * 100:.2f}%"


def _format_signed_percent(value: float) -> str:
    return f"{value * 100:+.2f}%"
