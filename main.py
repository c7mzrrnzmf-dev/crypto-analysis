import requests
import pandas as pd
import numpy as np
import time
from datetime import datetime, timezone

BASE = "https://api.binance.com"
LIMIT = 120

def api(path, params=None):
    r = requests.get(BASE + path, params=params, timeout=30)
    r.raise_for_status()
    return r.json()

def universe():
    info = api("/api/v3/exchangeInfo")

    allowed = {
        x["symbol"] for x in info["symbols"]
        if x["status"] == "TRADING"
        and x.get("isSpotTradingAllowed", False)
        and x["quoteAsset"] == "USDT"
        and x["baseAsset"] not in
        ["USDT", "USDC", "FDUSD", "TUSD", "DAI"]
    }

    tickers = api("/api/v3/ticker/24hr")

    data = [
        {
            "symbol": x["symbol"],
            "volume": float(x["quoteVolume"])
        }
        for x in tickers
        if x["symbol"] in allowed
    ]

    return sorted(
        data, key=lambda x: x["volume"], reverse=True
    )[:LIMIT]

def history(symbol):
    start = int(
        (datetime.now(timezone.utc).timestamp()
         - 3 * 365.25 * 86400) * 1000
    )

    rows = []

    while True:
        batch = api("/api/v3/klines", {
            "symbol": symbol,
            "interval": "1d",
            "startTime": start,
            "limit": 1000
        })

        if not batch:
            break

        rows.extend(batch)
        start = batch[-1][0] + 86400000

        if len(batch) < 1000:
            break

        time.sleep(0.1)

    if not rows:
        return pd.DataFrame()

    d = pd.DataFrame(rows)

    d = d.iloc[:, [0, 1, 2, 3, 4, 5, 7]]
    d.columns = [
        "date", "open", "high", "low",
        "close", "volume", "quote_volume"
    ]

    for c in d.columns[1:]:
        d[c] = pd.to_numeric(d[c], errors="coerce")

    return d

def calculate(d):

    d["sma50"] = d["close"].rolling(50).mean()
    d["sma200"] = d["close"].rolling(200).mean()

    delta = d["close"].diff()

    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.ewm(
        alpha=1/14, adjust=False, min_periods=14
    ).mean()

    avg_loss = loss.ewm(
        alpha=1/14, adjust=False, min_periods=14
    ).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)

    d["rsi14"] = 100 - 100 / (1 + rs)

    ema12 = d["close"].ewm(span=12, adjust=False).mean()
    ema26 = d["close"].ewm(span=26, adjust=False).mean()

    d["macd"] = ema12 - ema26
    d["macd_signal"] = d["macd"].ewm(
        span=9, adjust=False
    ).mean()

    for n in [30, 90, 180, 365]:
        d[f"return_{n}d"] = d["close"].pct_change(n)

    returns = d["close"].pct_change()

    d["volatility"] = returns.rolling(90).std() * np.sqrt(365)

    d["drawdown"] = (
        d["close"] / d["close"].cummax()
    ) - 1

    d["max_drawdown"] = d["drawdown"].rolling(
        365, min_periods=30
    ).min()

    return d

def main():

    assets = universe()

    results = []
    errors = []

    for i, asset in enumerate(assets):

        symbol = asset["symbol"]

        try:

            d = history(symbol)

            if len(d) < 210:
                continue

            d = calculate(d)

            last = d.iloc[-1]

            results.append({
                "symbol": symbol,
                "date": datetime.now(timezone.utc).date(),
                "close": last["close"],
                "return_90d": last["return_90d"],
                "return_180d": last["return_180d"],
                "return_365d": last["return_365d"],
                "volatility": last["volatility"],
                "max_drawdown": last["max_drawdown"],
                "rsi14": last["rsi14"],
                "sma50": last["sma50"],
                "sma200": last["sma200"],
                "macd": last["macd"],
                "macd_signal": last["macd_signal"],
                "volume_24h": asset["volume"]
            })

            print(i + 1, symbol, "OK")

        except Exception as e:
            errors.append({
                "symbol": symbol,
                "error": str(e)
            })

        time.sleep(0.1)

    df = pd.DataFrame(results)

    if df.empty:
        raise RuntimeError("Keine Ergebnisse vorhanden.")

    def rank(col, higher=True):
        return df[col].rank(
            pct=True, ascending=higher
        ) * 100

    df["score"] = (
        0.30 * rank("return_90d")
        + 0.30 * rank("return_180d")
        + 0.15 * rank("volatility", False)
        + 0.15 * rank("max_drawdown")
        + 0.10 * rank("return_365d")
    )

    df["technical_signal"] = (
        (df["close"] > df["sma50"])
        & (df["close"] > df["sma200"])
        & (df["macd"] > df["macd_signal"])
        & (df["rsi14"].between(40, 70))
    )

    df = df.sort_values("score", ascending=False)

    df.to_csv("crypto_kennzahlen.csv", index=False)

    pd.DataFrame(errors).to_csv(
        "crypto_download_fehler.csv", index=False
    )

    with open("crypto_report.md", "w") as f:

        f.write("# Täglicher Krypto-Report\n\n")

        f.write(
            df.head(20).to_markdown(index=False)
        )

    print("Analyse abgeschlossen.")

if __name__ == "__main__":
    main()
