import requests
import pandas as pd
import numpy as np
import time
import os
from datetime import datetime, timezone
BASE = "https://api.kraken.com/0"
LIMIT = 120
BUY_COST = 0.002
SELL_COST = 0.002
HOLDING_PERIODS = [7, 14, 30]
PRICE_HISTORY_FILE = "crypto_preise_historie.csv"
# ==========================================
# 1. KRAKEN API
# ==========================================
def api(path, params=None):
    r = requests.get(
        BASE + path,
        params=params,
        timeout=30
    )
    r.raise_for_status()
    data = r.json()
    if data.get("error"):
        raise RuntimeError(str(data["error"]))
    return data["result"]
# ==========================================
# 2. MARKTAUSWAHL
# ==========================================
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
# ==========================================
# 3. HISTORISCHE DATEN
# ==========================================
def history(symbol):
    result = api(
        "/public/OHLC",
        {
            "pair": symbol,
            "interval": 1440
        }
    )
    key = next(
        k for k in result if k != "last"
    )
    d = pd.DataFrame(
        result[key],
        columns=[
            "time", "open", "high", "low",
            "close", "vwap", "volume", "count"
        ]
    )
    d["date"] = pd.to_datetime(
        d["time"],
        unit="s",
        utc=True
    )
    for col in [
        "open", "high", "low",
        "close", "volume"
    ]:
        d[col] = pd.to_numeric(
            d[col],
            errors="coerce"
        )
    d = d[
        [
            "date", "open", "high",
            "low", "close", "volume"
        ]
    ]
    # Nur vollständig abgeschlossene Tageskerzen
    today = pd.Timestamp.now(
        tz="UTC"
    ).normalize()
    d = d[d["date"] < today]
    return d.reset_index(drop=True)
# ==========================================
# 4. DAUERHAFTE KURSHISTORIE
# ==========================================
def save_price_history(records):
    if not records:
        print("Keine neuen Kursdaten zum Speichern.")
        return
    new_data = pd.DataFrame(records)
    if os.path.exists(PRICE_HISTORY_FILE):
        try:
            old_data = pd.read_csv(
                PRICE_HISTORY_FILE
            )
            required_columns = {
                "date", "symbol", "close"
            }
            if not required_columns.issubset(
                old_data.columns
            ):
                raise ValueError(
                    "Ungültige Spalten in der Kurshistorie."
                )
        except Exception as e:
            raise RuntimeError(
                "Vorhandene Kurshistorie konnte nicht "
                f"sicher gelesen werden: {e}"
            )
    else:
        old_data = pd.DataFrame(
            columns=[
                "date", "symbol", "close"
            ]
        )
    combined = pd.concat(
        [old_data, new_data],
        ignore_index=True
    )
    combined["date"] = pd.to_datetime(
        combined["date"],
        utc=True,
        errors="coerce"
    )
    combined["symbol"] = (
        combined["symbol"].astype(str)
    )
    combined["close"] = pd.to_numeric(
        combined["close"],
        errors="coerce"
    )
    combined = combined.dropna(
        subset=[
            "date", "symbol", "close"
        ]
    )
    combined = combined[
        combined["close"] > 0
    ]
    # Ein Eintrag je Coin und UTC-Kalendertag
    combined["date"] = (
        combined["date"].dt.strftime("%Y-%m-%d")
    )
    combined = combined.drop_duplicates(
        subset=["date", "symbol"],
        keep="last"
    )
    combined = combined.sort_values(
        ["symbol", "date"]
    )
    combined.to_csv(
        PRICE_HISTORY_FILE,
        index=False
    )
    print(
        "Kurshistorie gespeichert:",
        len(combined),
        "Datensätze"
    )
# ==========================================
# 5. TECHNISCHE INDIKATOREN
# ==========================================
def calculate(d):
    d = d.copy()
    d["sma50"] = (
        d["close"].rolling(50).mean()
    )
    d["sma200"] = (
        d["close"].rolling(200).mean()
    )
    delta = d["close"].diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(
        alpha=1 / 14,
        adjust=False,
        min_periods=14
    ).mean()
    avg_loss = loss.ewm(
        alpha=1 / 14,
        adjust=False,
        min_periods=14
    ).mean()
    rs = (
        avg_gain /
        avg_loss.replace(0, np.nan)
    )
    d["rsi14"] = (
        100 - 100 / (1 + rs)
    )
    ema12 = d["close"].ewm(
        span=12,
        adjust=False
    ).mean()
    ema26 = d["close"].ewm(
        span=26,
        adjust=False
    ).mean()
    d["macd"] = ema12 - ema26
    d["macd_signal"] = (
        d["macd"].ewm(
            span=9,
            adjust=False
        ).mean()
    )
    returns = d["close"].pct_change()
    for n in [30, 90, 180, 365]:
        d[f"return_{n}d"] = (
            d["close"].pct_change(n)
        )
    d["volatility"] = (
        returns.rolling(90).std()
        * np.sqrt(365)
    )
    rolling_mean = returns.rolling(90).mean()
    rolling_std = returns.rolling(90).std()
    d["sharpe"] = (
        rolling_mean /
        rolling_std.replace(0, np.nan)
    ) * np.sqrt(365)
    downside = returns.clip(upper=0)
    downside_deviation = np.sqrt(
        (downside ** 2).rolling(90).mean()
    )
    d["sortino"] = (
        rolling_mean /
        downside_deviation.replace(0, np.nan)
    ) * np.sqrt(365)
    rolling_peak = d["close"].rolling(
        365,
        min_periods=30
    ).max()
    d["drawdown"] = (
        d["close"] / rolling_peak - 1
    )
    d["max_drawdown"] = (
        d["drawdown"].rolling(
            365,
            min_periods=30
        ).min()
    )
    # Einheitliche technische Signalregel
    d["technical_signal"] = (
        (d["close"] > d["sma50"])
        & (d["close"] > d["sma200"])
        & (d["macd"] > d["macd_signal"])
        & (d["rsi14"].between(40, 70))
    )
    return d
# ==========================================
# 6. RANKINGS
# ==========================================
def percentile(series, higher=True):
    return series.rank(
        pct=True,
        ascending=higher
    ) * 100
def create_rankings(df):
    df = df.copy()
    # Momentum-Ranking
    df["momentum_score"] = (
        0.30 * percentile(df["return_90d"])
        + 0.30 * percentile(df["return_180d"])
        + 0.15 * percentile(
            df["volatility"], False
        )
        + 0.15 * percentile(
            df["max_drawdown"]
        )
        + 0.10 * percentile(
            df["return_365d"]
        )
    )
    # Risiko-Rendite-Ranking
    df["risk_return_score"] = (
        0.20 * percentile(df["return_90d"])
        + 0.30 * percentile(df["return_180d"])
        + 0.15 * percentile(df["sharpe"])
        + 0.15 * percentile(df["sortino"])
        + 0.10 * percentile(
            df["max_drawdown"]
        )
        + 0.10 * percentile(
            df["volatility"], False
        )
    )
    df["momentum_rank"] = (
        df["momentum_score"]
        .rank(ascending=False, method="min")
    )
    df["risk_return_rank"] = (
        df["risk_return_score"]
        .rank(ascending=False, method="min")
    )
    return df
# ==========================================
# 7. BACKTEST
# ==========================================
def run_backtest(d, symbol, holding_days):
    trades = []
    last_entry = -1
    for i in range(len(d)):
        if not bool(d.iloc[i]["technical_signal"]):
            continue
        entry_index = i + 1
        exit_index = entry_index + holding_days
        if exit_index >= len(d):
            continue
        if entry_index <= last_entry:
            continue
        entry_price = float(
            d.iloc[entry_index]["open"]
        )
        exit_price = float(
            d.iloc[exit_index]["close"]
        )
        if entry_price <= 0 or exit_price <= 0:
            continue
        net_return = (
            (exit_price * (1 - SELL_COST))
            /
            (entry_price * (1 + BUY_COST))
        ) - 1
        gross_return = (
            exit_price / entry_price
        ) - 1
        trades.append({
            "symbol": symbol,
            "holding_days": holding_days,
            "signal_date": str(
                d.iloc[i]["date"].date()
            ),
            "entry_date": str(
                d.iloc[entry_index]["date"].date()
            ),
            "exit_date": str(
                d.iloc[exit_index]["date"].date()
            ),
            "entry_price": entry_price,
            "exit_price": exit_price,
            "gross_return": gross_return,
            "net_return": net_return,
            "net_return_pct": net_return * 100
        })
        last_entry = exit_index
    return trades
# ==========================================
# 8. BACKTEST-ZUSAMMENFASSUNG
# ==========================================
def summarize_backtest(trades):
    results = []
    if not trades:
        return pd.DataFrame()
    df = pd.DataFrame(trades)
    for period in HOLDING_PERIODS:
        subset = df[
            df["holding_days"] == period
        ]
        if subset.empty:
            continue
        returns = subset["net_return"]
        results.append({
            "holding_days": period,
            "number_of_trades": len(subset),
            "average_return_pct": (
                returns.mean() * 100
            ),
            "median_return_pct": (
                returns.median() * 100
            ),
            "win_rate_pct": (
                (returns > 0).mean() * 100
            ),
            "best_trade_pct": (
                returns.max() * 100
            ),
            "worst_trade_pct": (
                returns.min() * 100
            ),
            "compounded_return_pct": (
                ((1 + returns).prod() - 1) * 100
            )
        })
    return pd.DataFrame(results)
# ==========================================
# 9. HAUPTPROGRAMM
# ==========================================
def main():
    assets = universe()
    results = []
    errors = []
    all_trades = []
    price_history_records = []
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
            # Alle abgeschlossenen Tageskurse
            # für die dauerhafte Historie sammeln
            for _, row in d.iterrows():
                price_history_records.append({
                    "date": row["date"].strftime(
                        "%Y-%m-%d"
                    ),
                    "symbol": symbol,
                    "close": float(row["close"])
                })
            d = calculate(d)
            last = d.iloc[-1]
            results.append({
                "symbol": symbol,
                "date": str(
                    last["date"].date()
                ),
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
                "technical_signal": last["technical_signal"],
                "volume_24h_usd": asset["volume"]
            })
            for period in HOLDING_PERIODS:
                trades = run_backtest(
                    d,
                    symbol,
                    period
                )
                all_trades.extend(trades)
            print(
                i + 1,
                symbol,
                "OK"
            )
        except Exception as e:
            errors.append({
                "symbol": symbol,
                "error": str(e)
            })
            print(
                symbol,
                "FEHLER:",
                e
            )
        time.sleep(0.3)
    # ======================================
    # KURSHISTORIE SPEICHERN
    # ======================================
    save_price_history(
        price_history_records
    )
    # ======================================
    # RANKINGS SPEICHERN
    # ======================================
    df = pd.DataFrame(results)
    if df.empty:
        raise RuntimeError(
            "Keine Analyseergebnisse vorhanden."
        )
    df = create_rankings(df)
    df = df.sort_values(
        "risk_return_score",
        ascending=False
    )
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
    # ======================================
    # BACKTEST-DATEIEN
    # ======================================
    trades_df = pd.DataFrame(all_trades)
    if not trades_df.empty:
        for period in HOLDING_PERIODS:
            subset = trades_df[
                trades_df["holding_days"] == period
            ]
            subset.to_csv(
                f"backtest_{period}tage.csv",
                index=False
            )
        summary = summarize_backtest(
            all_trades
        )
        summary.to_csv(
            "backtest_gesamtergebnis.csv",
            index=False
        )
    else:
        summary = pd.DataFrame()
        for period in HOLDING_PERIODS:
            pd.DataFrame().to_csv(
                f"backtest_{period}tage.csv",
                index=False
            )
        summary.to_csv(
            "backtest_gesamtergebnis.csv",
            index=False
        )
    # ======================================
    # MANAGEMENTBERICHT
    # ======================================
    with open(
        "crypto_report.md",
        "w",
        encoding="utf-8"
    ) as f:
        f.write(
            "# Täglicher Krypto-Managementbericht\n\n"
        )
        f.write(
            "Analysedatum: "
            + str(datetime.now(timezone.utc).date())
            + "\n\n"
        )
        f.write(
            f"Analysierte Märkte: {len(df)}\n\n"
        )
        f.write(
            f"Nicht analysierte Märkte: {len(errors)}\n\n"
        )
        f.write(
            "## 1. Momentum-Ranking\n\n"
        )
        momentum = df.sort_values(
            "momentum_score",
            ascending=False
        )
        f.write(
            momentum.head(20).to_markdown(
                index=False
            )
        )
        f.write(
            "\n\n## 2. Risiko-Rendite-Ranking\n\n"
        )
        risk = df.sort_values(
            "risk_return_score",
            ascending=False
        )
        f.write(
            risk.head(20).to_markdown(
                index=False
            )
        )
        f.write(
            "\n\n## 3. Technische Signale\n\n"
        )
        signals = df[
            df["technical_signal"]
        ]
        if signals.empty:
            f.write(
                "Keine technischen Signale vorhanden.\n"
            )
        else:
            f.write(
                signals.to_markdown(
                    index=False
                )
            )
        f.write(
            "\n\n## 4. Backtest-Ergebnisse\n\n"
        )
        if summary.empty:
            f.write(
                "Keine abgeschlossenen Backtest-Trades vorhanden.\n"
            )
        else:
            f.write(
                summary.to_markdown(
                    index=False
                )
            )
        f.write(
            "\n\n## 5. Methodische Hinweise\n\n"
        )
        f.write(
            "- Einstieg am Open des Folgetages.\n"
            "- Ausstieg nach 7, 14 oder 30 Tagen.\n"
            "- Kaufkosten: 0,2 Prozent.\n"
            "- Verkaufskosten: 0,2 Prozent.\n"
            "- Keine überlappenden Positionen je Coin und Haltedauer.\n"
            "- Historische Ergebnisse sind keine Prognosen.\n"
            "- Backtests sind nicht Out-of-Sample-validiert.\n"
            "- Kurshistorie wird dauerhaft in "
            "crypto_preise_historie.csv gespeichert.\n"
        )
    print("\nANALYSE ABGESCHLOSSEN")
    print(
        "Analysierte Märkte:",
        len(df)
    )
    print(
        "Datenfehler:",
        len(errors)
    )
    print(
        "Backtest-Trades:",
        len(all_trades)
    )
    print(
        "Kurshistorie:",
        PRICE_HISTORY_FILE
    )
if __name__ == "__main__":
    main()
