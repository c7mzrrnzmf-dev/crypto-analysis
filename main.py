import requests
import pandas as pd
import numpy as np
import time
from datetime import datetime, timezone
BASE = "https://api.kraken.com/0"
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
    assets = []
    for key, value in pairs.items():
        if value.get("quote") not in ("ZUSD", "USD"):
            continue
        if value.get("status") != "online":
            continue
        ticker = tickers.get(key)
        if not ticker:
            continue
        volume = float(ticker["v"][1])
        price = float(ticker["c"][0])
        assets.append({
            "symbol": key,
            "volume": volume * price
        })
    assets.sort(key=lambda x: x["volume"], reverse=True)
    return assets[:120]
def history(symbol):
    result = api("/public/OHLC", {
        "pair": symbol,
        "interval": 1440
    })
    key = next(k for k in result if k != "last")
    rows = result[key]
    d = pd.DataFrame(rows, columns=[
        "time", "open", "high", "low",
        "close", "vwap", "volume", "count"
    ])
    d["date"] = pd.to_datetime(d["time"], unit="s", utc=True)
    for c in ["open", "high", "low", "close", "volume"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d[["date", "open", "high", "low", "close", "volume"]]
    # Die letzte Kraken-Kerze ist möglicherweise noch nicht abgeschlossen.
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
        time.sleep(0.3)
    df = pd.DataFrame(results)
    if df.empty:
        raise RuntimeError("Keine Analyseergebnisse vorhanden.")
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
    with open("crypto_report.md", "w", encoding="utf-8") as f:
        f.write("# Täglicher Krypto-Report\n\n")
        f.write(
            f"Analysedatum: {datetime.now(timezone.utc).date()}\n\n"
        )
        f.write("## Top 20 nach Risiko-Rendite-Score\n\n")
        f.write(df.head(20).to_markdown(index=False))
        f.write("\n\n## Technische Kaufsignale\n\n")
        signals = df[df["technical_signal"]]
        if signals.empty:
            f.write("Keine technischen Signale vorhanden.\n")
        else:
            f.write(signals.to_markdown(index=False))
    print("Analyse abgeschlossen.")
    print("Analysierte Coins:", len(df))
    print("Fehler:", len(errors))
if __name__ == "__main__":
    main()
