import requests
import pandas as pd
import numpy as np
import time
from datetime import datetime, timezone

BASE = "https://api.kraken.com/0"
LIMIT = 120


def api(path, params=None):
    r = requests.get(BASE + path, params=params, timeout=30)
    r.raise_for_status()
    data = r.json()

    if data.get("error"):
        raise RuntimeError(str(data["error"]))

    return data["result"]


def universe():
    pairs = api("/public/AssetPairs")
    tickers = api("/public/Ticker")

    excluded = {
        "USDT", "USDC", "DAI", "EURC",
        "USDG", "USDE", "PYUSD", "FDUSD"
    }

    assets = []

    for key, value in pairs.items():

        if value.get("quote") not in ("ZUSD", "USD"):
            continue

        if value.get("status") != "online":
            continue

        ticker = tickers.get(key)

        if not ticker:
            continue

        base_asset = value.get("base", "")

        if base_asset in excluded:
            continue

        volume = float(ticker["v"][1])
        price = float(ticker["c"][0])

        assets.append({
            "symbol": key,
            "volume": volume * price
        })

    assets.sort(
        key=lambda x: x["volume"],
        reverse=True
    )

    return assets[:LIMIT]


def history(symbol):

    result = api("/public/OHLC", {
        "pair": symbol,
        "interval": 1440
    })

    key = next(k for k in result if k != "last")

    d = pd.DataFrame(
        result[key],
        columns=[
            "time", "open", "high", "low",
            "close", "vwap", "volume", "count"
        ]
    )

    d["date"] = pd.to_datetime(
        d["time"], unit="s", utc=True
    )

    for col in ["open", "high", "low", "close", "volume"]:
        d[col] = pd.to_numeric(d[col], errors="coerce")

    d = d[
        ["date", "open", "high", "low", "close", "volume"]
    ]

    # Nur vollständig abgeschlossene Tageskerzen verwenden.
    today = pd.Timestamp.now(tz="UTC").normalize()
    d = d[d["date"] < today]

    return d.reset_index(drop=True)


def calculate(d):

    d["sma50"] = d["close"].rolling(50).mean()
    d["sma200"] = d["close"].rolling(200).mean()

    delta = d["close"].diff()

    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.ewm(
        alpha=1/14,
        adjust=False,
        min_periods=14
    ).mean()

    avg_loss = loss.ewm(
        alpha=1/14,
        adjust=False,
        min_periods=14
    ).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)

    d["rsi14"] = 100 - 100 / (1 + rs)

    ema12 = d["close"].ewm(
        span=12, adjust=False
    ).mean()

    ema26 = d["close"].ewm(
        span=26, adjust=False
    ).mean()

    d["macd"] = ema12 - ema26

    d["macd_signal"] = d["macd"].ewm(
        span=9, adjust=False
    ).mean()

    returns = d["close"].pct_change()

    d["daily_return"] = returns

    for n in [30, 90, 180, 365]:
        d[f"return_{n}d"] = d["close"].pct_change(n)

    # Annualisierte Volatilität über 90 Tage
    d["volatility"] = (
        returns.rolling(90).std() * np.sqrt(365)
    )

    # Sharpe Ratio, risikofreier Zins = 0
    rolling_mean = returns.rolling(90).mean()
    rolling_std = returns.rolling(90).std()

    d["sharpe"] = (
        rolling_mean / rolling_std.replace(0, np.nan)
    ) * np.sqrt(365)

    # Sortino Ratio
    downside = returns.clip(upper=0)

    downside_deviation = np.sqrt(
        (downside ** 2).rolling(90).mean()
    )

    d["sortino"] = (
        rolling_mean / downside_deviation.replace(0, np.nan)
    ) * np.sqrt(365)

    # Maximaler Drawdown über die letzten 365 Tage
    rolling_peak = d["close"].rolling(
        365, min_periods=30
    ).max()

    d["drawdown"] = d["close"] / rolling_peak - 1

    d["max_drawdown"] = d["drawdown"].rolling(
        365, min_periods=30
    ).min()

    return d


def percentile(series, higher=True):

    return series.rank(
        pct=True,
        ascending=higher
    ) * 100


def main():

    assets = universe()

    results = []
    errors = []

    for i, asset in enumerate(assets):

        symbol = asset["symbol"]

        try:

            d = history(symbol)

            if len(d) < 400:

                errors.append({
                    "symbol": symbol,
                    "error": "Zu wenig historische Daten"
                })

                continue

            d = calculate(d)

            last = d.iloc[-1]

            results.append({

                "symbol": symbol,
                "date": str(last["date"].date()),

                "close": last["close"],

                "return_30d": last["return_30d"],
                "return_90d": last["return_90d"],
                "return_180d": last["return_180d"],
                "return_365d": last["return_365d"],

                "volatility": last["volatility"],
                "max_drawdown": last["max_drawdown"],

                "sharpe": last["sharpe"],
                "sortino": last["sortino"],

                "rsi14": last["rsi14"],

                "sma50": last["sma50"],
                "sma200": last["sma200"],

                "macd": last["macd"],
                "macd_signal": last["macd_signal"],

                "volume_24h_usd": asset["volume"]

            })

            print(i + 1, symbol, "OK")

        except Exception as e:

            errors.append({
                "symbol": symbol,
                "error": str(e)
            })

            print(symbol, "FEHLER:", e)

        time.sleep(0.3)

    df = pd.DataFrame(results)

    if df.empty:
        raise RuntimeError("Keine Analyseergebnisse vorhanden.")

    # ----------------------------------
    # RANKING A: MOMENTUM
    # ----------------------------------

    df["momentum_score"] = (

        0.30 * percentile(df["return_90d"])

        + 0.30 * percentile(df["return_180d"])

        + 0.15 * percentile(df["volatility"], False)

        + 0.15 * percentile(df["max_drawdown"])

        + 0.10 * percentile(df["return_365d"])

    )

    # ----------------------------------
    # RANKING B: RISIKO-RENDITE
    # ----------------------------------

    df["risk_return_score"] = (

        0.20 * percentile(df["return_90d"])

        + 0.30 * percentile(df["return_180d"])

        + 0.15 * percentile(df["sharpe"])

        + 0.15 * percentile(df["sortino"])

        + 0.10 * percentile(df["max_drawdown"])

        + 0.10 * percentile(df["volatility"], False)

    )

    # ----------------------------------
    # TECHNISCHE SIGNALE
    # ----------------------------------

    df["technical_signal"] = (

        (df["close"] > df["sma50"])

        & (df["close"] > df["sma200"])

        & (df["macd"] > df["macd_signal"])

        & (df["rsi14"].between(40, 70))

    )

    df["momentum_rank"] = (
        df["momentum_score"]
        .rank(ascending=False, method="min")
    )

    df["risk_return_rank"] = (
        df["risk_return_score"]
        .rank(ascending=False, method="min")
    )

    df = df.sort_values(
        "risk_return_score",
        ascending=False
    )

    # ----------------------------------
    # CSV-DATEIEN
    # ----------------------------------

    df.to_csv(
        "crypto_kennzahlen.csv",
        index=False
    )

    df.sort_values(
        "momentum_score",
        ascending=False
    ).to_csv(
        "crypto_momentum_ranking.csv",
        index=False
    )

    df.sort_values(
        "risk_return_score",
        ascending=False
    ).to_csv(
        "crypto_risiko_rendite_ranking.csv",
        index=False
    )

    pd.DataFrame(errors).to_csv(
        "crypto_download_fehler.csv",
        index=False
    )

    # ----------------------------------
    # MANAGEMENTBERICHT
    # ----------------------------------

    with open(
        "crypto_report.md",
        "w",
        encoding="utf-8"
    ) as f:

        f.write("# Täglicher Krypto-Managementbericht\n\n")

        f.write(
            f"Analysedatum: "
            f"{datetime.now(timezone.utc).date()}\n\n"
        )

        f.write(
            f"Analysierte Märkte: {len(df)}\n\n"
        )

        f.write(
            f"Nicht analysierte Märkte: {len(errors)}\n\n"
        )

        f.write("## 1. Top 20 Momentum-Ranking\n\n")

        momentum = df.sort_values(
            "momentum_score",
            ascending=False
        )

        f.write(
            momentum.head(20).to_markdown(index=False)
        )

        f.write("\n\n## 2. Top 20 Risiko-Rendite-Ranking\n\n")

        risk = df.sort_values(
            "risk_return_score",
            ascending=False
        )

        f.write(
            risk.head(20).to_markdown(index=False)
        )

        f.write("\n\n## 3. Technische Signale\n\n")

        signals = df[df["technical_signal"]]

        if signals.empty:

            f.write("Keine technischen Signale vorhanden.\n")

        else:

            f.write(
                signals.to_markdown(index=False)
            )

        f.write("\n\n## 4. Methodische Hinweise\n\n")

        f.write(
            "- Scores sind relative Perzentil-Rankings.\n"
            "- Sharpe und Sortino verwenden einen risikofreien "
            "Zins von 0.\n"
            "- Volatilität und Risikokennzahlen basieren "
            "auf historischen Tagesrenditen.\n"
            "- Historische Ergebnisse sind keine Prognosen.\n"
        )

    print("Analyse abgeschlossen.")
    print("Analysierte Märkte:", len(df))
    print("Fehler:", len(errors))


if __name__ == "__main__":
    main()