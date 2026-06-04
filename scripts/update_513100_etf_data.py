from pathlib import Path

from livermore_nq.etf_data import update_513100_etf_cache


def main() -> None:
    project_root = Path(__file__).resolve().parents[1]
    output_path = project_root / "data" / "raw" / "513100_etf.csv"
    frame = update_513100_etf_cache(output_path)
    latest = frame.iloc[-1]
    print(
        "Updated 513100 ETF data: "
        f"{latest['Date'].date()} close={latest['Close']:.4f} "
        f"nav={latest['NAV']:.4f} premium={latest['PremiumRate'] * 100:.2f}%"
    )


if __name__ == "__main__":
    main()
