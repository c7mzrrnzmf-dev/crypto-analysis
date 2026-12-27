import json
import os
import re
import requests
import pandas as pd

from datetime import datetime, timezone

# ==========================================
# KONFIGURATION
# ==========================================

API_KEY = os.getenv("GROQ_API_KEY")

API_URL = "https://api.groq.com/openai/v1/chat/completions"

MODEL = "openai/gpt-oss-20b"

HISTORY_FILE = "ki_warnungsverlauf.json"

COMPARISON_FILE = "tagesvergleich.md"

REPORT_FILE = "ki_report.md"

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
# TAGESVERGLEICH EINLESEN
# ==========================================

def load_comparison():

    if not os.path.exists(COMPARISON_FILE):
        return "Kein Tagesvergleich vorhanden."

    try:
        with open(
            COMPARISON_FILE,
            "r",
            encoding="utf-8"
        ) as f:

            return f.read()[:5000]

    except Exception as e:

        print(f"Fehler beim Tagesvergleich: {e}")

        return "Tagesvergleich konnte nicht gelesen werden."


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

    data["tagesvergleich"] = load_comparison()

    return data


# ==========================================
# HISTORISCHE WARNUNGEN LADEN
# ==========================================

def load_history():

    if not os.path.exists(HISTORY_FILE):
        return []

    try:

        with open(
            HISTORY_FILE,
            "r",
            encoding="utf-8"
        ) as f:

            return json.load(f)

    except Exception as e:

        print(f"Fehler beim Laden der Historie: {e}")

        return []


# ==========================================
# FRÜHERE WARNUNGEN ÜBERPRÜFEN
# ==========================================

def evaluate_previous_warnings(history, current_data):

    momentum = load_csv(
        "crypto_momentum_ranking.csv"
    )

    if momentum is None or "symbol" not in momentum.columns:
        return []

    if "close" not in momentum.columns:
        return []

    prices = {}

    for _, row in momentum.iterrows():

        try:

            prices[str(row["symbol"])] = float(row["close"])

        except (ValueError, TypeError):
            continue

    evaluations = []

    for warning in history:

        if warning.get("evaluated"):
            continue

        symbol = warning.get("symbol")

        old_price = warning.get("close")

        if symbol not in prices or old_price is None:
            continue

        try:

            old_price = float(old_price)
            new_price = prices[symbol]

            if old_price <= 0:
                continue

            change = (
                (new_price / old_price) - 1
            ) * 100

            if change <= -2:

                result = "Warnung bestätigt"

            elif change >= 2:

                result = "Warnung nicht bestätigt"

            else:

                result = "Keine eindeutige Entwicklung"

            warning["evaluated"] = True

            warning["evaluation_date"] = (
                datetime.now(timezone.utc).strftime("%Y-%m-%d")
            )

            warning["price_change_pct"] = round(change, 2)

            warning["evaluation"] = result

            evaluations.append({
                "symbol": symbol,
                "warning_level": warning.get("level"),
                "price_change_pct": round(change, 2),
                "evaluation": result
            })

        except (ValueError, TypeError):
            continue

    return evaluations


# ==========================================
# KI-ANALYSE
# ==========================================

def analyze_with_ai(data, evaluations):

    if not API_KEY:

        raise RuntimeError(
            "GROQ_API_KEY fehlt. GitHub Secret prüfen."
        )

    system_prompt = """
Du bist ein unabhängiger Krypto-Marktanalyst
und Risikokontrolleur.

Du analysierst ausschließlich die übergebenen Daten.

AUFGABEN:

1. Erstelle eine Management Summary.
2. Bewerte die aktuelle Marktsituation.
3. Analysiere die stärksten Momentum-Coins.
4. Bewerte die Risiko-Rendite-Rankings.
5. Prüfe technische Signale.
6. Analysiere Veränderungen gegenüber dem Vortag.
7. Erkenne kritische Risiken.
8. Bewerte die Backtest-Ergebnisse.
9. Berücksichtige die Überprüfung früherer Warnungen.
10. Erstelle konkrete Beobachtungsszenarien.

RISIKO-AMPELSYSTEM:

ROT:
Deutliche Risikoveränderungen oder mehrere
zusammentreffende negative Indikatoren.

GELB:
Erhöhte Risiken, nachlassendes Momentum
oder auffällige Veränderungen.

GRÜN:
Keine auffälligen Risiken in den vorliegenden Daten.

WICHTIGE REGELN:

- Erfinde keine Kursdaten.
- Erfinde keine Kennzahlen.
- Unterscheide Fakten von Interpretationen.
- Historische Renditen sind keine Prognosen.
- Ein technisches Signal ist keine Kaufempfehlung.
- Fehlende Daten ausdrücklich benennen.
- Keine automatischen Handelsentscheidungen.
- Keine garantierten Renditen behaupten.
- Warnungen nur aus vorhandenen Daten ableiten.
- Bei unzureichender Datenlage GELB verwenden.

AUSGABE:

Antworte ausschließlich mit gültigem JSON.

Verwende genau diese Struktur:

{
  "risk_level": "GRUEN",
  "risk_summary": "Kurze Begründung",
  "report": "Vollständiger deutscher Marktbericht in Markdown",
  "warnings": [
    {
      "symbol": "BTC",
      "level": "GELB",
      "reason": "Begründung anhand der Daten"
    }
  ]
}

Für risk_level und level sind ausschließlich
GRUEN, GELB und ROT erlaubt.

Wenn keine Warnungen vorliegen,
verwende eine leere warnings-Liste.
"""

    user_data = {
        "marktdaten": data,
        "ueberpruefung_frueherer_warnungen": evaluations
    }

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
                        user_data,
                        ensure_ascii=False
                    )
                }
            ],

            "temperature": 0.2,

            "max_completion_tokens": 2500

        },

        timeout=120

    )

    if response.status_code != 200:

        raise RuntimeError(
            f"Groq API Fehler {response.status_code}: "
            f"{response.text[:1500]}"
        )

    result = response.json()

    content = result["choices"][0]["message"]["content"]

    # JSON aus der KI-Antwort extrahieren

    content = content.strip()

    content = re.sub(
        r"^```(?:json)?\s*",
        "",
        content
    )

    content = re.sub(
        r"\s*```$",
        "",
        content
    )

    try:

        return json.loads(content)

    except json.JSONDecodeError as e:

        raise RuntimeError(
            f"KI-Antwort enthält kein gültiges JSON: {e}"
        )


# ==========================================
# NEUE WARNUNGEN SPEICHERN
# ==========================================

def update_history(history, warnings):

    momentum = load_csv(
        "crypto_momentum_ranking.csv"
    )

    prices = {}

    if momentum is not None:

        if "symbol" in momentum.columns and "close" in momentum.columns:

            for _, row in momentum.iterrows():

                try:

                    prices[str(row["symbol"])] = float(row["close"])

                except (ValueError, TypeError):
                    continue

    today = datetime.now(
        timezone.utc
    ).strftime("%Y-%m-%d")

    for warning in warnings:

        symbol = str(
            warning.get("symbol", "")
        ).strip()

        level = str(
            warning.get("level", "GELB")
        ).upper()

        if not symbol:
            continue

        if level not in ["GRUEN", "GELB", "ROT"]:
            level = "GELB"

        entry = {
            "date": today,
            "symbol": symbol,
            "level": level,
            "reason": warning.get("reason", ""),
            "close": prices.get(symbol),
            "evaluated": False
        }

        history.append(entry)

    # Historie auf maximal 500 Einträge begrenzen

    history = history[-500:]

    with open(
        HISTORY_FILE,
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            history,
            f,
            ensure_ascii=False,
            indent=2
        )

    return history


# ==========================================
# BERICHT SPEICHERN
# ==========================================

def save_report(result, evaluations):

    date = datetime.now(
        timezone.utc
    ).strftime("%Y-%m-%d %H:%M UTC")

    level = result.get(
        "risk_level",
        "GELB"
    )

    report = result.get(
        "report",
        "Kein Bericht vorhanden."
    )

    with open(
        REPORT_FILE,
        "w",
        encoding="utf-8"
    ) as f:

        f.write(
            "# KI-Marktüberwachung\n\n"
        )

        f.write(
            f"Erstellt: {date}\n\n"
        )

        f.write(
            f"## Gesamtrisiko: {level}\n\n"
        )

        f.write(
            result.get("risk_summary", "")
            + "\n\n"
        )

        f.write(report)

        f.write(
            "\n\n# Historische Warnungsbewertung\n\n"
        )

        if evaluations:

            for item in evaluations:

                f.write(
                    f"- **{item['symbol']}**: "
                    f"{item['evaluation']} "
                    f"({item['price_change_pct']} %)\n"
                )

        else:

            f.write(
                "Noch keine früheren Warnungen auswertbar.\n"
            )

    print("KI-Bericht erfolgreich gespeichert.")


# ==========================================
# HAUPTPROGRAMM
# ==========================================

def main():

    print("Starte KI-Marktüberwachung...")

    data = prepare_data()

    if not data:

        raise RuntimeError(
            "Keine Analysedaten gefunden."
        )

    print("Analysedaten geladen.")

    history = load_history()

    evaluations = evaluate_previous_warnings(
        history,
        data
    )

    print("Frühere Warnungen überprüft.")

    result = analyze_with_ai(
        data,
        evaluations
    )

    warnings = result.get(
        "warnings",
        []
    )

    if not isinstance(warnings, list):
        warnings = []

    history = update_history(
        history,
        warnings
    )

    save_report(
        result,
        evaluations
    )

    print("KI-Frühwarnsystem abgeschlossen.")


if __name__ == "__main__":
    main()