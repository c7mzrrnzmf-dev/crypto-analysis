import os
import json
from datetime import datetime, timezone

import pandas as pd

SNAPSHOT_FILE = "crypto_letzter_stand.json"
REPORT_FILE = "tagesvergleich.md"

FILES = {
    "Momentum": "crypto_momentum_ranking.csv",
    "Risiko-Rendite": "crypto_risiko_rendite_ranking.csv",
    "Kennzahlen": "crypto_kennzahlen.csv",
}


def load_csv(path):
    if not os.path.exists(path):
        return pd.DataFrame()

    try:
        return pd.read_csv(path)
    except Exception as e:
        print(f"Fehler beim Lesen von {path}: {e}")
        return pd.DataFrame()


def find_symbol_column(df):
    candidates = [
        "symbol", "pair", "asset", "coin",
        "name", "base", "ticker"
    ]

    columns = {str(c).lower(): c for c in df.columns}

    for candidate in candidates:
        if candidate in columns:
            return columns[candidate]

    return None


def extract_ranking(path):
    df = load_csv(path)

    if df.empty:
        return []

    symbol_col = find_symbol_column(df)

    if symbol_col is None:
        print(f"Keine Coin-Spalte gefunden: {path}")
        return []

    return [
        str(value).strip()
        for value in df[symbol_col].dropna().head(10)
    ]


def extract_signals(path):
    df = load_csv(path)

    if df.empty:
        return []

    symbol_col = find_symbol_column(df)

    if symbol_col is None:
        return []

    signal_col = None

    for col in df.columns:
        name = str(col).lower()

        if "signal" in name:
            signal_col = col
            break

    if signal_col is None:
        return []

    signals = []

    for _, row in df.iterrows():
        value = str(row[signal_col]).strip().lower()

        if value in ["true", "1", "yes", "buy", "kaufen"]:
            signals.append(str(row[symbol_col]).strip())

    return sorted(set(signals))


def build_snapshot():
    return {
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "momentum": extract_ranking(FILES["Momentum"]),
        "risiko_rendite": extract_ranking(FILES["Risiko-Rendite"]),
        "signale": extract_signals(FILES["Kennzahlen"]),
    }


def compare_lists(old, new):
    old_set = set(old)
    new_set = set(new)

    return {
        "neu": sorted(new_set - old_set),
        "verschwunden": sorted(old_set - new_set),
        "unveraendert": sorted(old_set & new_set),
    }


def format_list(values):
    if not values:
        return "- Keine Veränderungen"

    return "\n".join(f"- {value}" for value in values)


def main():
    current = build_snapshot()

    previous = None

    if os.path.exists(SNAPSHOT_FILE):
        try:
            with open(SNAPSHOT_FILE, "r", encoding="utf-8") as file:
                previous = json.load(file)
        except Exception as e:
            print(f"Vorheriger Datenstand konnte nicht gelesen werden: {e}")

    report = [
        "# Täglicher Marktvergleich",
        "",
        f"**Aktueller Stand:** {current['date']}",
        "",
    ]

    if previous:
        report.extend([
            f"**Vergleichsstand:** {previous.get('date', 'unbekannt')}",
            "",
            "## Momentum Top 10",
        ])

        result = compare_lists(
            previous.get("momentum", []),
            current["momentum"]
        )

        report.extend([
            "### Neu",
            format_list(result["neu"]),
            "",
            "### Nicht mehr vertreten",
            format_list(result["verschwunden"]),
            "",
            "## Risiko-Rendite Top 10",
        ])

        result = compare_lists(
            previous.get("risiko_rendite", []),
            current["risiko_rendite"]
        )

        report.extend([
            "### Neu",
            format_list(result["neu"]),
            "",
            "### Nicht mehr vertreten",
            format_list(result["verschwunden"]),
            "",
            "## Technische Signale",
        ])

        result = compare_lists(
            previous.get("signale", []),
            current["signale"]
        )

        report.extend([
            "### Neue Signale",
            format_list(result["neu"]),
            "",
            "### Verschwundene Signale",
            format_list(result["verschwunden"]),
            "",
        ])

    else:
        report.extend([
            "Noch kein vorheriger Datenstand vorhanden.",
            "Dieser Lauf dient als Ausgangsbasis für den nächsten Vergleich.",
            "",
        ])

    report.extend([
        "## Aktuelle Top-10-Rankings",
        "",
        "### Momentum",
        format_list(current["momentum"]),
        "",
        "### Risiko-Rendite",
        format_list(current["risiko_rendite"]),
        "",
        "### Aktive technische Signale",
        format_list(current["signale"]),
    ])

    with open(REPORT_FILE, "w", encoding="utf-8") as file:
        file.write("\n".join(report))

    with open(SNAPSHOT_FILE, "w", encoding="utf-8") as file:
        json.dump(current, file, ensure_ascii=False, indent=2)

    print("Tagesvergleich erfolgreich erstellt.")


if __name__ == "__main__":
    main()
