import json
import os
import requests
import pandas as pd
from datetime import datetime, timezone

# ==========================================
# KONFIGURATION
# ==========================================

API_KEY = os.getenv("GROQ_API_KEY")

API_URL = "https://api.groq.com/openai/v1/chat/completions"

MODEL = "openai/gpt-oss-20b"


# ==========================================
# CSV-DATEIEN EINLESEN
# ==========================================

def load_csv(filename):

    if not os.path.exists(filename):
        return None

    try:
        return pd.read_csv(filename)

    except Exception as e:
        print(f"Fehler beim Lesen von {filename}: {e}")
        return None


# ==========================================
# DATEN AUFBEREITEN
# ==========================================

def prepare_data():

    momentum = load_csv(
        "crypto_momentum_ranking.csv"
    )

    risk = load_csv(
        "crypto_risiko_rendite_ranking.csv"
    )

    backtest = load_csv(
        "backtest_gesamtergebnis.csv"
    )

    data = {}

    # Nur relevante Kennzahlen übertragen
    columns = [
        "symbol",
        "close",
        "return_30d",
        "return_90d",
        "return_180d",
        "return_365d",
        "volatility",
        "max_drawdown",
        "sharpe",
        "sortino",
        "rsi14",
        "technical_signal"
    ]

    if momentum is not None:

        available = [
            c for c in columns
            if c in momentum.columns
        ]

        data["momentum_top10"] = (
            momentum[available]
            .head(10)
            .round(4)
            .to_dict(orient="records")
        )

    if risk is not None:

        available = [
            c for c in columns
            if c in risk.columns
        ]

        data["risiko_rendite_top10"] = (
            risk[available]
            .head(10)
            .round(4)
            .to_dict(orient="records")
        )

        if "technical_signal" in risk.columns:

            signals = risk[
                risk["technical_signal"]
                .astype(str)
                .str.lower()
                == "true"
            ]

            data["technische_signale"] = (
                signals[available]
                .head(15)
                .round(4)
                .to_dict(orient="records")
            )

    if backtest is not None:

        data["backtest"] = (
            backtest
            .round(3)
            .to_dict(orient="records")
        )

    return data


# ==========================================
# KI-ANALYSE
# ==========================================

def analyze_with_ai(data):

    if not API_KEY:
        raise RuntimeError(
            "GROQ_API_KEY fehlt. GitHub Secret prüfen."
        )

    system_prompt = """
Du bist ein sachlicher und unabhängiger
Krypto-Marktanalyst und Risikokontrolleur.

Du analysierst ausschließlich die übergebenen Daten.

Aufgaben:

1. Erstelle eine Management Summary.
2. Bewerte die aktuelle Marktsituation.
3. Analysiere die stärksten Momentum-Coins.
4. Bewerte die Risiko-Rendite-Rankings.
5. Prüfe die vorhandenen technischen Kaufsignale.
6. Bewerte die Backtest-Ergebnisse für 7, 14 und 30 Tage.
7. Erkenne auffällige Risiken.
8. Benenne Datenlücken und Unsicherheiten.
9. Formuliere konkrete Beobachtungsszenarien.

Wichtige Regeln:

- Erfinde keine Kursdaten.
- Erfinde keine Kennzahlen.
- Unterscheide Fakten von Interpretationen.
- Historische Renditen sind keine Prognosen.
- Ein technisches Signal ist keine Kaufempfehlung.
- Bei fehlenden Daten ausdrücklich darauf hinweisen.
- Keine automatischen Handelsentscheidungen treffen.
- Keine garantierten Renditen behaupten.

Bericht auf Deutsch verfassen.

Struktur:

# KI-Krypto-Managementbericht

## 1. Executive Summary

## 2. Marktüberblick

## 3. Momentum-Analyse

## 4. Risiko-Rendite-Analyse

## 5. Technische Signale

## 6. Backtest-Bewertung

## 7. Risikowarnungen

## 8. Beobachtungsszenarien

## 9. Gesamtbewertung
"""

    response = requests.post(

        API_URL,

        headers={
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json"
        },

        json={

            "model": MODEL,

            "messages": [
                {
                    "role": "system",
                    "content": system_prompt
                },
                {
                    "role": "user",
                    "content": json.dumps(
    data,
    ensure_ascii=False
)
                }
            ],

            "temperature": 0.2,

            "max_completion_tokens": 2000

        },

        timeout=120

    )

    if response.status_code != 200:

        raise RuntimeError(
            f"Groq API Fehler {response.status_code}: "
            f"{response.text[:1500]}"
        )

    result = response.json()

    return result["choices"][0]["message"]["content"]


# ==========================================
# BERICHT SPEICHERN
# ==========================================

def save_report(report):

    date = datetime.now(
        timezone.utc
    ).strftime("%Y-%m-%d %H:%M UTC")

    with open(
        "ki_report.md",
        "w",
        encoding="utf-8"
    ) as f:

        f.write(
            f"# KI-Marktüberwachung\n\n"
            f"Erstellt: {date}\n\n"
        )

        f.write(report)

    print("KI-Bericht erfolgreich gespeichert.")


# ==========================================
# HAUPTPROGRAMM
# ==========================================

def main():

    print("Starte KI-Marktüberwachung...")

    data = prepare_data()

    if not data:
        raise RuntimeError(
            "Keine Analysedateien gefunden."
        )

    print("Analysedaten geladen.")

    report = analyze_with_ai(data)

    save_report(report)

    print("KI-Analyse abgeschlossen.")


if __name__ == "__main__":
    main()
